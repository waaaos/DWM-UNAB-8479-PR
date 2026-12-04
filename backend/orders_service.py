import uuid
from fastapi import FastAPI, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from config import requerida
from database import engine, Base, get_db
import models

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Orders Service - Big Bite")
INTERNAL_SECRET = requerida("INTERNAL_API_SECRET")
PAYMENTS_SECRET = requerida("PAYMENTS_SECRET")


def validar_origen_gateway(x_internal_secret: str = Header(None)):
    print("[ORDERS-BACKEND][SEGURIDAD] Verificando secreto interno del API Gateway...")
    if x_internal_secret != INTERNAL_SECRET:
        print("[ORDERS-BACKEND][BLOQUEADO] Secreto interno inválido o ausente. Acceso directo denegado.")
        raise HTTPException(status_code=403, detail="Acceso directo prohibido: Secreto interno inválido")
    print("[ORDERS-BACKEND][SEGURIDAD] Secreto interno verificado correctamente.")


def pedido_propio(db: Session, pedido_id: str, correo: str):
    if not correo:
        raise HTTPException(status_code=401, detail="Usuario no identificado")
    pedido = db.query(models.PedidoDB).filter(models.PedidoDB.id == pedido_id).first()
    if not pedido:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    if pedido.cliente_correo != correo:
        raise HTTPException(status_code=403, detail="No tienes permiso sobre este pedido")
    return pedido


@app.post("/api/orders/pedidos", dependencies=[Depends(validar_origen_gateway)])
def confirmar_compra(
    pedido: models.PedidoWeb,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None)
):
    if not x_user_verified:
        raise HTTPException(status_code=401, detail="Usuario no identificado")

    pedido_id = str(uuid.uuid4())
    total = 0
    for item in pedido.items:
        producto = db.query(models.ProductoDB).filter(models.ProductoDB.nombre == item.nombre).first()
        if not producto:
            raise HTTPException(status_code=400, detail=f"Producto no existe: {item.nombre}")
        total += producto.precio * item.cantidad
        db.add(models.PedidoItemDB(
            pedido_id=pedido_id,
            nombre=producto.nombre,
            categoria=producto.categoria,
            precio=producto.precio,
            cantidad=item.cantidad
        ))

    db.add(models.PedidoDB(id=pedido_id, cliente_correo=x_user_verified, total=total, estado="pendiente_pago"))
    db.commit()
    print(f"[ORDERS-BACKEND][PERSISTENCIA] Pedido {pedido_id} creado (Total: ${total})")
    return {"mensaje": "Pedido creado exitosamente", "pedido_id": pedido_id, "total": total}


@app.get("/api/orders/pedidos/{pedido_id}", dependencies=[Depends(validar_origen_gateway)])
def obtener_pedido(pedido_id: str, db: Session = Depends(get_db), x_user_verified: str = Header(None)):
    pedido = pedido_propio(db, pedido_id, x_user_verified)
    items = db.query(models.PedidoItemDB).filter(models.PedidoItemDB.pedido_id == pedido_id).all()
    return {
        "id": pedido.id,
        "total": pedido.total,
        "estado": pedido.estado,
        "items": [
            {"nombre": i.nombre, "categoria": i.categoria, "precio": i.precio, "cantidad": i.cantidad}
            for i in items
        ]
    }


@app.get("/api/orders/mis-pedidos", dependencies=[Depends(validar_origen_gateway)])
def obtener_mis_pedidos(
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None)
):
    if not x_user_verified:
        raise HTTPException(status_code=401, detail="Usuario no identificado")
    
    print(f"[ORDERS-BACKEND][PERSISTENCIA] Consultando pedidos en BD para: {x_user_verified}")
    pedidos = db.query(models.PedidoDB).filter(models.PedidoDB.cliente_correo == x_user_verified).all()
    return {
        "pedidos": [
            {
                "id": p.id,
                "total": p.total,
                "estado": p.estado
            }
            for p in pedidos
        ]
    }


@app.put("/api/orders/pedidos/{pedido_id}/pagar", dependencies=[Depends(validar_origen_gateway)])
def marcar_pedido_pagado(
    pedido_id: str,
    pago: models.RegistroPago,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None),
    x_payments_secret: str = Header(None)
):
    # Solo Payments conoce este secreto; el Gateway nunca lo reenvía
    if x_payments_secret != PAYMENTS_SECRET:
        raise HTTPException(status_code=403, detail="Operación reservada al servicio de pagos")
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
        db.commit()
    return {"mensaje": "Pedido marcado como pagado", "pedido_id": pedido_id, "estado": pedido.estado}


@app.put("/api/orders/pedidos/{pedido_id}/anular", dependencies=[Depends(validar_origen_gateway)])
def anular_pedido(
    pedido_id: str,
    anulacion: models.Anulacion,
    db: Session = Depends(get_db),
    x_user_verified: str = Header(None)
):
    pedido = pedido_propio(db, pedido_id, x_user_verified)
    if pedido.estado != "pendiente_pago":
        raise HTTPException(status_code=400, detail=f"No se puede anular un pedido en estado '{pedido.estado}'")
    pedido.estado = "anulado"
    db.add(models.AnulacionDB(pedido_id=pedido_id, motivo=anulacion.motivo))
    db.commit()
    return {"mensaje": "Pedido anulado exitosamente", "pedido_id": pedido_id, "estado": "anulado"}
