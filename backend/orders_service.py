import asyncio
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import unquote
import httpx
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session
from config import requerida
import models_orders as models
from models_orders import Base, engine, get_db, SessionLocal
from database import agregar_columna

Base.metadata.create_all(bind=engine)
agregar_columna(engine, "pedidos", "creado_en", "DATETIME", "CURRENT_TIMESTAMP")  # bases anteriores al plazo de pago
agregar_columna(engine, "pedidos", "tipo_entrega", "VARCHAR", "'retiro'")  # bases anteriores a la entrega a domicilio
agregar_columna(engine, "pedidos", "direccion", "VARCHAR")
agregar_columna(engine, "pedidos", "telefono", "VARCHAR")
agregar_columna(engine, "pedidos", "estado_entrega", "VARCHAR")

RESERVA_MINUTOS = int(os.getenv("RESERVA_MINUTOS", "5"))  # plazo para pagar antes de devolver el stock
PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://localhost:8004/api/payments")


@asynccontextmanager
async def ciclo_de_vida(app):
    tarea = asyncio.create_task(barrido_periodico())
    yield
    tarea.cancel()


app = FastAPI(title="Orders Service - Big Bite", lifespan=ciclo_de_vida)
INTERNAL_SECRET = requerida("INTERNAL_API_SECRET")
PAYMENTS_SECRET = requerida("PAYMENTS_SECRET")
INVENTORY_SECRET = requerida("INVENTORY_SECRET")
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8002/api/inventory")


@app.middleware("http")
async def middleware_correlacion(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = req_id
    print(f"[ORDERS-BACKEND][req_id={req_id}] {request.method} {request.url.path}")
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    return response


def llamar_inventory(ruta: str, cuerpo: dict = None, request_id: str = "") -> dict:
    headers = {"x-inventory-secret": INVENTORY_SECRET}
    if request_id:
        headers["X-Request-ID"] = request_id
    try:
        r = httpx.post(f"{INVENTORY_URL}{ruta}", json=cuerpo,
                       headers=headers, timeout=5.0)
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Inventory no disponible, intenta más tarde")
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.json().get("detail", "Error en Inventory"))
    return r.json()


def llamar_payments(ruta: str, cuerpo: dict, request_id: str = "") -> dict:
    headers = {"x-payments-secret": PAYMENTS_SECRET}
    if request_id:
        headers["X-Request-ID"] = request_id
    try:
        r = httpx.post(f"{PAYMENTS_URL}{ruta}", json=cuerpo,
                       headers=headers, timeout=20.0)
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Payments no disponible, intenta más tarde")
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=r.json().get("detail", "Payments rechazó la operación"))
    return r.json()


def ahora() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # UTC sin zona, como se guarda en la BD


def iso(momento: Optional[datetime]) -> Optional[str]:
    if not momento:
        return None
    return momento.strftime("%Y-%m-%dT%H:%M:%S.") + f"{momento.microsecond // 1000:03d}Z"


def vencimiento(pedido) -> Optional[datetime]:
    return pedido.creado_en + timedelta(minutes=RESERVA_MINUTOS) if pedido.creado_en else None


def expirar_vencidos(db: Session, request_id: str = "") -> int:
    """Anula los pedidos sin pagar que superaron el plazo y devuelve su stock."""
    limite = ahora() - timedelta(minutes=RESERVA_MINUTOS)
    vencidos = db.query(models.PedidoDB).filter(
        models.PedidoDB.estado == "pendiente_pago", models.PedidoDB.creado_en < limite).all()
    anulados = 0
    for pedido in vencidos:
        try:
            llamar_inventory(f"/reservas/{pedido.id}/liberar", request_id=request_id)
        except HTTPException:
            continue  # Inventory caído: el pedido sigue pendiente y se reintenta en el próximo barrido
        pedido.estado = "anulado"
        db.merge(models.AnulacionDB(pedido_id=pedido.id, motivo="Tiempo de pago expirado"))
        db.commit()
        anulados += 1
        print(f"[ORDERS-BACKEND][req_id={request_id}][EXPIRACION] Pedido {pedido.id} anulado por plazo de {RESERVA_MINUTOS} min; stock devuelto")
    return anulados


def barrer():
    db = SessionLocal()
    try:
        expirar_vencidos(db, request_id=f"cron-{uuid.uuid4().hex[:8]}")
    finally:
        db.close()


async def barrido_periodico():
    while True:
        await asyncio.sleep(30)
        try:
            await asyncio.to_thread(barrer)
        except Exception as error:
            print(f"[ORDERS-BACKEND][EXPIRACION] Error en el barrido: {error}")


def validar_origen_gateway(x_internal_secret: str = Header(None)):
    print("[ORDERS-BACKEND][SEGURIDAD] Verificando secreto interno del API Gateway...")
    if x_internal_secret != INTERNAL_SECRET:
        print("[ORDERS-BACKEND][BLOQUEADO] Secreto interno inválido o ausente. Acceso directo denegado.")
        raise HTTPException(status_code=403, detail="Acceso directo prohibido: Secreto interno inválido")
    print("[ORDERS-BACKEND][SEGURIDAD] Secreto interno verificado correctamente.")


def solo_staff(x_user_rol: str = Header(None)):
    # El Gateway fija este encabezado desde el token verificado; el cliente no puede enviarlo
    if x_user_rol != "staff":
        raise HTTPException(status_code=403, detail="Solo el personal autorizado puede ver esto")


def datos_entrega(p) -> dict:
    return {
        "tipo_entrega": p.tipo_entrega or "retiro",
        "direccion": p.direccion,
        "telefono": p.telefono,
        # Un pedido pagado de antes de este flujo (NULL) se considera en preparación
        "estado_entrega": (p.estado_entrega or "preparando") if p.estado == "pagado" else None,
    }


def json_reembolso(sol) -> dict:
    return {"estado": sol.estado, "motivo": sol.motivo, "nota": sol.nota_staff,
            "solicitado_en": iso(sol.solicitado_en), "resuelto_en": iso(sol.resuelto_en)}


def detalle_pedidos(db: Session, pedidos) -> list:
    """Arma pedidos con ítems, motivo de cierre y reseña, con una consulta por tabla."""
    ids = [p.id for p in pedidos]
    items, motivos, resenas, reembolsos = {}, {}, {}, {}
    if ids:
        for i in db.query(models.PedidoItemDB).filter(models.PedidoItemDB.pedido_id.in_(ids)):
            items.setdefault(i.pedido_id, []).append(
                {"nombre": i.nombre, "categoria": i.categoria, "precio": i.precio, "cantidad": i.cantidad})
        for a in db.query(models.AnulacionDB).filter(models.AnulacionDB.pedido_id.in_(ids)):
            motivos[a.pedido_id] = a.motivo
        for r in db.query(models.ResenaDB).filter(models.ResenaDB.pedido_id.in_(ids)):
            resenas[r.pedido_id] = {"calificacion": r.calificacion, "comentario": r.comentario}
        for sol in db.query(models.ReembolsoDB).filter(models.ReembolsoDB.pedido_id.in_(ids)):
            reembolsos[sol.pedido_id] = json_reembolso(sol)
    return [{
        "id": p.id,
        "cliente_correo": p.cliente_correo,
        "total": p.total,
        "estado": p.estado,
        "creado_en": iso(p.creado_en),
        "expira_en": iso(vencimiento(p)) if p.estado == "pendiente_pago" else None,
        "motivo": motivos.get(p.id),
        "resena": resenas.get(p.id),
        "reembolso": reembolsos.get(p.id),
        "items": items.get(p.id, []),
        **datos_entrega(p),
    } for p in pedidos]


def pedido_propio(db: Session, pedido_id: str, correo: str, permitir_staff: bool = False):
    if not correo:
        raise HTTPException(status_code=401, detail="Usuario no identificado")
    pedido = db.query(models.PedidoDB).filter(models.PedidoDB.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    if pedido.cliente_correo != correo and not permitir_staff:
        raise HTTPException(status_code=403, detail="No tienes permiso sobre este pedido")
    return pedido


@app.post("/api/orders/pedidos", dependencies=[Depends(validar_origen_gateway)])
def confirmar_compra(
    pedido: models.PedidoWeb,
    request: Request,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None)
):
    if not x_user_verified:
        raise HTTPException(status_code=401, detail="Usuario no identificado")

    req_id = getattr(request.state, "request_id", "")
    pedido_id = str(uuid.uuid4())
    # Inventory valida existencias, reserva y entrega los precios oficiales
    reserva = llamar_inventory("/reservas", {
        "pedido_id": pedido_id,
        "items": [i.model_dump() for i in pedido.items]
    }, request_id=req_id)
    total = sum(i["precio"] * i["cantidad"] for i in reserva["items"])

    try:
        for item in reserva["items"]:
            db.add(models.PedidoItemDB(pedido_id=pedido_id, **item))
        db.add(models.PedidoDB(id=pedido_id, cliente_correo=x_user_verified, total=total,
                               estado="pendiente_pago", creado_en=ahora(),
                               tipo_entrega=pedido.tipo_entrega, direccion=pedido.direccion,
                               telefono=pedido.telefono))
        db.commit()
    except Exception:
        db.rollback()
        llamar_inventory(f"/reservas/{pedido_id}/liberar", request_id=req_id)  # compensación
        raise
    print(f"[ORDERS-BACKEND][req_id={req_id}][PERSISTENCIA] Pedido {pedido_id} creado (Total: ${total})")
    return {"mensaje": "Pedido creado exitosamente", "pedido_id": pedido_id, "total": total,
            "expira_en": iso(ahora() + timedelta(minutes=RESERVA_MINUTOS)), "minutos_para_pagar": RESERVA_MINUTOS,
            "tipo_entrega": pedido.tipo_entrega, "direccion": pedido.direccion}


@app.get("/api/orders/pedidos/{pedido_id}", dependencies=[Depends(validar_origen_gateway)])
def obtener_pedido(
    pedido_id: str,
    request: Request,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None),
    x_user_rol: str = Header(None),
):
    req_id = getattr(request.state, "request_id", "")
    expirar_vencidos(db, request_id=req_id)
    pedido = pedido_propio(db, pedido_id, x_user_verified, permitir_staff=(x_user_rol == "staff"))
    items = db.query(models.PedidoItemDB).filter(models.PedidoItemDB.pedido_id == pedido_id).all()
    sol = db.query(models.ReembolsoDB).filter(models.ReembolsoDB.pedido_id == pedido_id).first()
    return {
        "id": pedido.id,
        "cliente_correo": pedido.cliente_correo,
        "total": pedido.total,
        "estado": pedido.estado,
        "expira_en": iso(vencimiento(pedido)) if pedido.estado == "pendiente_pago" else None,
        "items": [
            {"nombre": i.nombre, "categoria": i.categoria, "precio": i.precio, "cantidad": i.cantidad}
            for i in items
        ],
        "reembolso": json_reembolso(sol) if sol else None,
        **datos_entrega(pedido),
    }


@app.get("/api/orders/mis-pedidos", dependencies=[Depends(validar_origen_gateway)])
def obtener_mis_pedidos(
    request: Request,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None)
):
    if not x_user_verified:
        raise HTTPException(status_code=401, detail="Usuario no identificado")

    req_id = getattr(request.state, "request_id", "")
    expirar_vencidos(db, request_id=req_id)
    print(f"[ORDERS-BACKEND][req_id={req_id}][PERSISTENCIA] Consultando pedidos en BD para: {x_user_verified}")
    pedidos = db.query(models.PedidoDB).filter(
        models.PedidoDB.cliente_correo == x_user_verified
    ).order_by(models.PedidoDB.creado_en.desc()).all()
    detalle = detalle_pedidos(db, pedidos)
    for d in detalle:
        del d["cliente_correo"]  # el cliente ya sabe cuál es su correo
    return {"pedidos": detalle}


@app.put("/api/orders/pedidos/{pedido_id}/pagar", dependencies=[Depends(validar_origen_gateway)])
def marcar_pedido_pagado(
    pedido_id: str,
    pago: models.RegistroPago,
    request: Request,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None),
    x_payments_secret: str = Header(None)
):
    # Solo Payments conoce este secreto; el Gateway nunca lo reenvía
    if x_payments_secret != PAYMENTS_SECRET:
        raise HTTPException(status_code=403, detail="Operación reservada al servicio de pagos")
    req_id = getattr(request.state, "request_id", "")
    expirar_vencidos(db, request_id=req_id)
    pedido = pedido_propio(db, pedido_id, x_user_verified)
    if pago.monto != pedido.total:
        raise HTTPException(status_code=400, detail="El monto pagado no coincide con el total")

    usado = db.query(models.PagoDB).filter(models.PagoDB.payment_id == pago.payment_id).first()
    if usado:
        if usado.pedido_id != pedido_id:
            raise HTTPException(status_code=400, detail="Este pago ya fue usado en otro pedido")
    else:
        if pedido.estado != "pendiente_pago":
            raise HTTPException(status_code=400, detail=f"No se puede pagar un pedido en estado '{pedido.estado}'")
        db.add(models.PagoDB(payment_id=pago.payment_id, pedido_id=pedido_id, monto=pago.monto))
        pedido.estado = "pagado"
        pedido.estado_entrega = "preparando"  # al pagar entra a la cocina
        db.commit()
    return {"mensaje": "Pedido marcado como pagado", "pedido_id": pedido_id, "estado": pedido.estado}


@app.put("/api/orders/pedidos/{pedido_id}/anular", dependencies=[Depends(validar_origen_gateway)])
def anular_pedido(
    pedido_id: str,
    anulacion: models.Anulacion,
    request: Request,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None)
):
    req_id = getattr(request.state, "request_id", "")
    pedido = pedido_propio(db, pedido_id, x_user_verified)
    if pedido.estado != "pendiente_pago":
        raise HTTPException(status_code=400, detail=f"No se puede anular un pedido en estado '{pedido.estado}'")
    llamar_inventory(f"/reservas/{pedido_id}/liberar", request_id=req_id)  # devuelve el stock
    pedido.estado = "anulado"
    db.add(models.AnulacionDB(pedido_id=pedido_id, motivo=anulacion.motivo))
    db.commit()
    return {"mensaje": "Pedido anulado exitosamente", "pedido_id": pedido_id, "estado": "anulado"}


@app.post("/api/orders/pedidos/{pedido_id}/reembolso", dependencies=[Depends(validar_origen_gateway)])
def solicitar_reembolso(
    pedido_id: str,
    solicitud: models.Anulacion,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None)
):
    """El cliente pide el reembolso; no se devuelve nada hasta que el staff lo apruebe."""
    pedido = pedido_propio(db, pedido_id, x_user_verified)  # staff no pide reembolsos por otros
    if pedido.estado != "pagado":
        raise HTTPException(status_code=400, detail=f"Solo se reembolsan pedidos pagados (estado actual: '{pedido.estado}')")
    if pedido.estado_entrega == "entregado":
        raise HTTPException(status_code=400, detail="El pedido ya fue entregado; contacta al local para resolverlo")
    previa = db.query(models.ReembolsoDB).filter(models.ReembolsoDB.pedido_id == pedido_id).first()
    if previa and previa.estado == "pendiente":
        raise HTTPException(status_code=409, detail="Ya solicitaste el reembolso de este pedido; está en revisión")
    # Tras un rechazo se puede volver a solicitar: la nueva solicitud reemplaza a la anterior
    db.merge(models.ReembolsoDB(pedido_id=pedido_id, estado="pendiente", motivo=solicitud.motivo,
                                nota_staff=None, solicitado_en=ahora(), resuelto_en=None, resuelto_por=None))
    db.commit()
    return {"mensaje": "Solicitud de reembolso enviada. El local la revisará.", "pedido_id": pedido_id, "reembolso": "pendiente"}


@app.put("/api/orders/admin/pedidos/{pedido_id}/reembolso", dependencies=[Depends(validar_origen_gateway), Depends(solo_staff)])
def resolver_reembolso(
    pedido_id: str,
    resolucion: models.ResolucionReembolso,
    request: Request,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None)
):
    """El staff aprueba (anula el pedido, devuelve el dinero y el stock) o rechaza la solicitud."""
    req_id = getattr(request.state, "request_id", "")
    pedido = db.query(models.PedidoDB).filter(models.PedidoDB.id == pedido_id).first()
    sol = db.query(models.ReembolsoDB).filter(models.ReembolsoDB.pedido_id == pedido_id).first()
    if not pedido or not sol:
        raise HTTPException(status_code=404, detail="No hay una solicitud de reembolso para este pedido")
    if sol.estado != "pendiente":
        raise HTTPException(status_code=400, detail=f"La solicitud ya fue resuelta ({sol.estado})")

    if resolucion.accion == "rechazar":
        sol.estado, sol.nota_staff = "rechazado", resolucion.nota
        sol.resuelto_en, sol.resuelto_por = ahora(), x_user_verified
        db.commit()
        return {"mensaje": "Solicitud rechazada", "pedido_id": pedido_id, "reembolso": "rechazado", "estado": pedido.estado}

    if pedido.estado != "pagado":
        raise HTTPException(status_code=400, detail=f"Solo se reembolsan pedidos pagados (estado actual: '{pedido.estado}')")
    pago = db.query(models.PagoDB).filter(models.PagoDB.pedido_id == pedido_id).first()
    if not pago:
        raise HTTPException(status_code=409, detail="El pedido no tiene un pago registrado")

    # 1) El dinero primero: si Mercado Pago falla, el pedido sigue pagado y la solicitud pendiente
    llamar_payments("/reembolsos", {"payment_id": pago.payment_id, "monto": pago.monto}, request_id=req_id)
    pedido.estado = "reembolsado"  # el pedido queda anulado
    pedido.estado_entrega = None
    db.merge(models.AnulacionDB(pedido_id=pedido_id, motivo=sol.motivo))
    sol.estado, sol.nota_staff = "aprobado", resolucion.nota
    sol.resuelto_en, sol.resuelto_por = ahora(), x_user_verified
    db.commit()
    # 2) Devolución de stock (idempotente); si Inventory no responde se informa
    aviso = None
    try:
        llamar_inventory(f"/reservas/{pedido_id}/liberar", request_id=req_id)
    except HTTPException:
        aviso = "Reembolso hecho, pero el stock no pudo devolverse automáticamente"
        print(f"[ORDERS-BACKEND][req_id={req_id}][AVISO] {aviso} (pedido {pedido_id})")
    return {"mensaje": "Reembolso aprobado", "pedido_id": pedido_id, "reembolso": "aprobado", "estado": "reembolsado", "aviso": aviso}


@app.post("/api/orders/resenas", dependencies=[Depends(validar_origen_gateway)])
def crear_resena(
    resena: models.ResenaNueva,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None),
    x_user_nombre: str = Header(None)
):
    pedido = pedido_propio(db, resena.pedido_id, x_user_verified)
    if pedido.estado != "pagado":
        raise HTTPException(status_code=400, detail="Solo puedes reseñar pedidos pagados")
    if db.query(models.ResenaDB).filter(models.ResenaDB.pedido_id == pedido.id).first():
        raise HTTPException(status_code=409, detail="Ya reseñaste este pedido")
    autor = unquote(x_user_nombre or "").strip() or x_user_verified.split("@")[0]
    db.add(models.ResenaDB(
        pedido_id=pedido.id, cliente_correo=x_user_verified, autor=autor,
        calificacion=resena.calificacion, comentario=resena.comentario.strip(), creado_en=ahora()))
    db.commit()
    return {"mensaje": "Reseña publicada", "pedido_id": pedido.id}


@app.get("/api/orders/resenas", dependencies=[Depends(validar_origen_gateway)])
def listar_resenas(db: Session = Depends(get_db)):
    todas = db.query(models.ResenaDB).order_by(models.ResenaDB.creado_en.desc()).all()
    promedio = round(sum(r.calificacion for r in todas) / len(todas), 1) if todas else None
    return {
        "promedio": promedio,
        "total": len(todas),
        "resenas": [  # solo nombre, nunca el correo
            {"autor": r.autor, "calificacion": r.calificacion, "comentario": r.comentario, "fecha": iso(r.creado_en)}
            for r in todas[:30]
        ],
    }


@app.get("/api/orders/admin/pedidos", dependencies=[Depends(validar_origen_gateway), Depends(solo_staff)])
def listar_todos_los_pedidos(request: Request, estado: Optional[str] = None, db: Session = Depends(get_db)):
    req_id = getattr(request.state, "request_id", "")
    expirar_vencidos(db, request_id=req_id)
    consulta = db.query(models.PedidoDB)
    if estado:
        consulta = consulta.filter(models.PedidoDB.estado == estado)
    pedidos = consulta.order_by(models.PedidoDB.creado_en.desc()).all()
    return {"total": len(pedidos), "pedidos": detalle_pedidos(db, pedidos)}


@app.put("/api/orders/admin/pedidos/{pedido_id}/estado", dependencies=[Depends(validar_origen_gateway), Depends(solo_staff)])
def actualizar_estado_entrega(pedido_id: str, cambio: models.CambioEstadoEntrega, db: Session = Depends(get_db)):
    """El staff avanza la entrega de un pedido pagado: preparando -> en_camino -> entregado."""
    pedido = db.query(models.PedidoDB).filter(models.PedidoDB.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    if pedido.estado != "pagado":
        raise HTTPException(status_code=400, detail=f"Solo se gestiona la entrega de pedidos pagados (estado actual: '{pedido.estado}')")
    pendiente = db.query(models.ReembolsoDB).filter(
        models.ReembolsoDB.pedido_id == pedido_id, models.ReembolsoDB.estado == "pendiente").first()
    if pendiente:
        raise HTTPException(status_code=400, detail="El cliente pidió el reembolso: apruébalo o recházalo antes de seguir con la entrega")
    tipo = pedido.tipo_entrega or "retiro"
    actual = pedido.estado_entrega or "preparando"
    if cambio.estado not in models.TRANSICIONES_ENTREGA[tipo].get(actual, []):
        raise HTTPException(status_code=400, detail=f"No se puede pasar de '{actual}' a '{cambio.estado}' en un pedido de tipo '{tipo}'")
    pedido.estado_entrega = cambio.estado
    db.commit()
    return {"mensaje": "Estado de entrega actualizado", "pedido_id": pedido_id, "estado_entrega": cambio.estado}
