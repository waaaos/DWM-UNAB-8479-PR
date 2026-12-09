import os
import uuid
import httpx
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from typing import Optional
from config import requerida

app = FastAPI(title="Payments Service - Big Bite")

INTERNAL_SECRET = requerida("INTERNAL_API_SECRET")
PAYMENTS_SECRET = requerida("PAYMENTS_SECRET")
MP_ACCESS_TOKEN = os.getenv("MP_ACCESS_TOKEN", "").strip().strip('"').strip("'")
ORDERS_URL = os.getenv("ORDERS_URL", "http://localhost:8003/api/orders")
MP_API_BASE = "https://api.mercadopago.com"
# Modo pruebas: la sandbox de Mercado Pago rechaza las devoluciones (401 "live credentials").
# Con REEMBOLSO_SIMULADO=true no se llama a Mercado Pago y el reembolso se da por hecho.
REEMBOLSO_SIMULADO = os.getenv("REEMBOLSO_SIMULADO", "").strip().lower() in ("1", "true", "si", "sí")


@app.middleware("http")
async def middleware_correlacion(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = req_id
    print(f"[PAYMENTS-BACKEND][req_id={req_id}] {request.method} {request.url.path}")
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    return response


def validar_origen_gateway(x_internal_secret: str = Header(None)):
    print("[PAYMENTS-BACKEND][SEGURIDAD] Verificando secreto interno del API Gateway...")
    if x_internal_secret != INTERNAL_SECRET:
        print("[PAYMENTS-BACKEND][BLOQUEADO] Secreto interno inválido o ausente. Acceso directo denegado.")
        raise HTTPException(status_code=403, detail="Acceso directo prohibido: Secreto interno inválido")
    print("[PAYMENTS-BACKEND][SEGURIDAD] Secreto interno verificado correctamente.")


class SolicitudReembolso(BaseModel):
    payment_id: str
    monto: int


async def reembolsar_en_mp(payment_id: str):
    """Devuelve el pago completo en Mercado Pago (la clave de idempotencia evita doble reembolso)."""
    if REEMBOLSO_SIMULADO:
        print(f"[PAYMENTS-BACKEND][SIMULADO] Reembolso del pago {payment_id} simulado: no se llamó a Mercado Pago")
        return
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            f"{MP_API_BASE}/v1/payments/{payment_id}/refunds",
            headers={
                "Authorization": f"Bearer {MP_ACCESS_TOKEN}",
                "Content-Type": "application/json",
                "X-Idempotency-Key": f"bigbite-refund-{payment_id}"
            },
            json={}
        )
    if resp.status_code not in (200, 201):
        print(f"[PAYMENTS-BACKEND][ERROR-MP] Reembolso del pago {payment_id}: {resp.status_code} {resp.text}")
        raise HTTPException(status_code=502, detail=f"Mercado Pago no pudo reembolsar el pago ({resp.status_code})")
    print(f"[PAYMENTS-BACKEND][MERCADOPAGO] Pago {payment_id} reembolsado")


class SolicitudPreferencia(BaseModel):
    pedido_id: str
    back_url: str


class ConfirmacionPagoMP(BaseModel):
    pedido_id: str
    payment_id: str
    status: Optional[str] = None


async def leer_pedido(pedido_id: str, usuario: str, request_id: str = "") -> dict:
    """Pide el pedido a Orders, que valida que pertenezca al usuario."""
    headers = {"x-internal-secret": INTERNAL_SECRET, "x-user-verified": usuario or ""}
    if request_id:
        headers["X-Request-ID"] = request_id
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{ORDERS_URL}/pedidos/{pedido_id}",
            headers=headers
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail", "Error en Orders"))
    return resp.json()


@app.post("/api/payments/crear-preferencia", dependencies=[Depends(validar_origen_gateway)])
async def crear_preferencia_mp(
    datos: SolicitudPreferencia,
    request: Request,
    x_user_verified: str = Header(None)
):
    if not MP_ACCESS_TOKEN:
        print("[PAYMENTS-BACKEND][ERROR] MP_ACCESS_TOKEN no configurado en .env")
        raise HTTPException(status_code=500, detail="Token de Mercado Pago no configurado en el servidor")

    req_id = getattr(request.state, "request_id", "")
    pedido = await leer_pedido(datos.pedido_id, x_user_verified, request_id=req_id)
    if pedido["estado"] != "pendiente_pago":
        raise HTTPException(status_code=400, detail=f"El pedido está en estado '{pedido['estado']}'")
    if not pedido["items"]:
        raise HTTPException(status_code=400, detail="Pedido antiguo sin detalle: anúlalo y crea uno nuevo")

    mp_items = [
        {"title": i["nombre"], "quantity": i["cantidad"], "unit_price": i["precio"], "currency_id": "CLP"}
        for i in pedido["items"]
    ]

    url_retorno = (datos.back_url or "http://localhost/index.php").strip()

    payload_mp = {
        "items": mp_items,
        "payer": {
            "email": "comprador.prueba@bigbite.cl"
        },
        "external_reference": datos.pedido_id,
        "back_urls": {
            "success": url_retorno,
            "failure": url_retorno,
            "pending": url_retorno
        }
    }

    print(f"[PAYMENTS-BACKEND][req_id={req_id}][MERCADOPAGO] Creando preferencia Checkout Pro para orden {datos.pedido_id} (cliente: {x_user_verified})...")
    cabeceras_mp = {"Authorization": f"Bearer {MP_ACCESS_TOKEN}", "Content-Type": "application/json"}
    # El checkout deja de aceptar pagos cuando vence el plazo del pedido
    con_expiracion = dict(payload_mp)
    if pedido.get("expira_en"):
        con_expiracion["expires"] = True
        con_expiracion["expiration_date_to"] = pedido["expira_en"].replace("Z", "+00:00")
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp_mp = await client.post(f"{MP_API_BASE}/checkout/preferences", headers=cabeceras_mp, json=con_expiracion)
        if resp_mp.status_code == 400 and "expires" in con_expiracion:
            print(f"[PAYMENTS-BACKEND][req_id={req_id}][MERCADOPAGO] Preferencia con expiración rechazada; se reintenta sin ella")
            resp_mp = await client.post(f"{MP_API_BASE}/checkout/preferences", headers=cabeceras_mp, json=payload_mp)

    if resp_mp.status_code not in (200, 201):
        print(f"[PAYMENTS-BACKEND][req_id={req_id}][ERROR-MP] Respuesta {resp_mp.status_code}: {resp_mp.text}")
        try:
            err_data = resp_mp.json()
            mp_msg = err_data.get("message") or err_data.get("error") or resp_mp.text
        except Exception:
            mp_msg = resp_mp.text
        raise HTTPException(status_code=502, detail=f"Mercado Pago ({resp_mp.status_code}): {mp_msg}")

    data_mp = resp_mp.json()
    print(f"[PAYMENTS-BACKEND][req_id={req_id}][MERCADOPAGO] Preferencia creada exitosamente: {data_mp.get('id')}")
    return {
        "preference_id": data_mp.get("id"),
        "init_point": data_mp.get("init_point"),
        "sandbox_init_point": data_mp.get("sandbox_init_point")
    }


@app.post("/api/payments/confirmar", dependencies=[Depends(validar_origen_gateway)])
async def confirmar_pago_mp(
    confirmacion: ConfirmacionPagoMP,
    request: Request,
    x_user_verified: str = Header(None)
):
    if not MP_ACCESS_TOKEN:
        raise HTTPException(status_code=500, detail="Token de Mercado Pago no configurado en el servidor")

    req_id = getattr(request.state, "request_id", "")
    payment_id_limpio = confirmacion.payment_id.strip()
    if not payment_id_limpio.isdigit():
        raise HTTPException(status_code=400, detail="Identificador de pago inválido")
    pedido = await leer_pedido(confirmacion.pedido_id, x_user_verified, request_id=req_id)
    print(f"[PAYMENTS-BACKEND][req_id={req_id}][MERCADOPAGO] Verificando pago ID {payment_id_limpio} contra API oficial...")

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp_pago = await client.get(
            f"{MP_API_BASE}/v1/payments/{payment_id_limpio}",
            headers={"Authorization": f"Bearer {MP_ACCESS_TOKEN}"}
        )

        if resp_pago.status_code != 200:
            print(f"[PAYMENTS-BACKEND][req_id={req_id}][DENEGADO] Pago {payment_id_limpio} no válido en Mercado Pago ({resp_pago.status_code}): {resp_pago.text}")
            raise HTTPException(status_code=400, detail="No se pudo verificar el pago en Mercado Pago")

        datos_pago = resp_pago.json()
        estado_mp = datos_pago.get("status")
        ref_externa = datos_pago.get("external_reference")

        print(f"[PAYMENTS-BACKEND][req_id={req_id}][MERCADOPAGO] Estado real: {estado_mp} | Referencia: {ref_externa}")

        if estado_mp != "approved":
            raise HTTPException(status_code=400, detail=f"El pago no está aprobado (estado actual: {estado_mp})")

        if ref_externa != confirmacion.pedido_id:
            raise HTTPException(status_code=400, detail="El comprobante de pago no corresponde a esta orden")

        monto = datos_pago.get("transaction_amount")
        if datos_pago.get("currency_id") != "CLP" or monto != pedido["total"]:
            raise HTTPException(status_code=400, detail="El monto pagado no coincide con el pedido")

        if pedido["estado"] in ("anulado", "reembolsado"):
            # Pagó cuando el pedido ya estaba cerrado (por ejemplo, venció el plazo): se devuelve el dinero
            if pedido["estado"] == "anulado":
                await reembolsar_en_mp(payment_id_limpio)
                raise HTTPException(status_code=409, detail="El pedido ya estaba anulado (plazo vencido). Tu pago fue reembolsado.")
            raise HTTPException(status_code=409, detail="Este pedido ya fue reembolsado")

        # Comunicación inter-microservicio: Payments -> Orders
        print(f"[PAYMENTS-BACKEND][req_id={req_id}][INTER-SERVICIO] Notificando pago aprobado a Orders Service ({confirmacion.pedido_id})...")
        resp_orders = await client.put(
            f"{ORDERS_URL}/pedidos/{confirmacion.pedido_id}/pagar",
            headers={
                "x-internal-secret": INTERNAL_SECRET,
                "x-payments-secret": PAYMENTS_SECRET,
                "x-user-verified": x_user_verified or "",
                "X-Request-ID": req_id
            },
            json={"payment_id": payment_id_limpio, "monto": pedido["total"]}
        )

        if resp_orders.status_code != 200:
            print(f"[PAYMENTS-BACKEND][req_id={req_id}][ERROR] Orders Service rechazó la actualización: {resp_orders.text}")
            raise HTTPException(status_code=resp_orders.status_code, detail="Pago verificado, pero falló la actualización del pedido")

    return {
        "mensaje": "Pago verificado con Mercado Pago y pedido actualizado",
        "pedido_id": confirmacion.pedido_id,
        "payment_id": payment_id_limpio,
        "estado": "pagado"
    }


class Sincronizacion(BaseModel):
    pedido_id: str


@app.post("/api/payments/sincronizar", dependencies=[Depends(validar_origen_gateway)])
async def sincronizar_pago(datos: Sincronizacion, request: Request, x_user_verified: str = Header(None)):
    req_id = getattr(request.state, "request_id", "")
    await leer_pedido(datos.pedido_id, x_user_verified, request_id=req_id)  # valida el dueño

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(
            f"{MP_API_BASE}/v1/payments/search",
            headers={"Authorization": f"Bearer {MP_ACCESS_TOKEN}"},
            params={"external_reference": datos.pedido_id}
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=502, detail="No se pudo consultar Mercado Pago")

    for pago in resp.json().get("results", []):
        if pago.get("status") == "approved":
            confirmacion = ConfirmacionPagoMP(pedido_id=datos.pedido_id, payment_id=str(pago["id"]))
            return await confirmar_pago_mp(confirmacion, request, x_user_verified)

    return {"estado": "pendiente_pago"}


@app.post("/api/payments/reembolsos")
async def reembolsar_pago(datos: SolicitudReembolso, x_payments_secret: str = Header(None)):
    # Solo Orders conoce este secreto; el Gateway no expone esta ruta
    if x_payments_secret != PAYMENTS_SECRET:
        raise HTTPException(status_code=403, detail="Operación reservada al servicio de pedidos")
    if not REEMBOLSO_SIMULADO and not MP_ACCESS_TOKEN:
        raise HTTPException(status_code=500, detail="Token de Mercado Pago no configurado en el servidor")
    if not datos.payment_id.strip().isdigit():
        raise HTTPException(status_code=400, detail="Identificador de pago inválido")
    await reembolsar_en_mp(datos.payment_id.strip())
    return {"reembolsado": True, "payment_id": datos.payment_id.strip(), "monto": datos.monto}
