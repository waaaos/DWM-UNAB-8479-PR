import os
import httpx
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel
from typing import Optional
from config import requerida

app = FastAPI(title="Payments Service - Big Bite")

INTERNAL_SECRET = requerida("INTERNAL_API_SECRET")
PAYMENTS_SECRET = requerida("PAYMENTS_SECRET")
MP_ACCESS_TOKEN = os.getenv("MP_ACCESS_TOKEN", "").strip().strip('"').strip("'")
ORDERS_URL = os.getenv("ORDERS_URL", "http://localhost:8003/api/orders")
MP_API_BASE = "https://api.mercadopago.com"


def validar_origen_gateway(x_internal_secret: str = Header(None)):
    print("[PAYMENTS-BACKEND][SEGURIDAD] Verificando secreto interno del API Gateway...")
    if x_internal_secret != INTERNAL_SECRET:
        print("[PAYMENTS-BACKEND][BLOQUEADO] Secreto interno inválido o ausente. Acceso directo denegado.")
        raise HTTPException(status_code=403, detail="Acceso directo prohibido: Secreto interno inválido")
    print("[PAYMENTS-BACKEND][SEGURIDAD] Secreto interno verificado correctamente.")


class SolicitudPreferencia(BaseModel):
    pedido_id: str
    back_url: str


class ConfirmacionPagoMP(BaseModel):
    pedido_id: str
    payment_id: str
    status: Optional[str] = None


async def leer_pedido(pedido_id: str, usuario: str) -> dict:
    """Pide el pedido a Orders, que valida que pertenezca al usuario."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{ORDERS_URL}/pedidos/{pedido_id}",
            headers={"x-internal-secret": INTERNAL_SECRET, "x-user-verified": usuario or ""}
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.json().get("detail", "Error en Orders"))
    return resp.json()


@app.post("/api/payments/crear-preferencia", dependencies=[Depends(validar_origen_gateway)])
async def crear_preferencia_mp(
    datos: SolicitudPreferencia,
    x_user_verified: str = Header(None)
):
    if not MP_ACCESS_TOKEN:
        print("[PAYMENTS-BACKEND][ERROR] MP_ACCESS_TOKEN no configurado en .env")
        raise HTTPException(status_code=500, detail="Token de Mercado Pago no configurado en el servidor")

    pedido = await leer_pedido(datos.pedido_id, x_user_verified)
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

    print(f"[PAYMENTS-BACKEND][MERCADOPAGO] Creando preferencia Checkout Pro para orden {datos.pedido_id} (cliente: {x_user_verified})...")
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp_mp = await client.post(
            f"{MP_API_BASE}/checkout/preferences",
            headers={
                "Authorization": f"Bearer {MP_ACCESS_TOKEN}",
                "Content-Type": "application/json"
            },
            json=payload_mp
        )

    if resp_mp.status_code not in (200, 201):
        print(f"[PAYMENTS-BACKEND][ERROR-MP] Respuesta {resp_mp.status_code}: {resp_mp.text}")
        try:
            err_data = resp_mp.json()
            mp_msg = err_data.get("message") or err_data.get("error") or resp_mp.text
        except Exception:
            mp_msg = resp_mp.text
        raise HTTPException(status_code=502, detail=f"Mercado Pago ({resp_mp.status_code}): {mp_msg}")

    data_mp = resp_mp.json()
    print(f"[PAYMENTS-BACKEND][MERCADOPAGO] Preferencia creada exitosamente: {data_mp.get('id')}")
    return {
        "preference_id": data_mp.get("id"),
        "init_point": data_mp.get("init_point"),
        "sandbox_init_point": data_mp.get("sandbox_init_point")
    }


@app.post("/api/payments/confirmar", dependencies=[Depends(validar_origen_gateway)])
async def confirmar_pago_mp(
    confirmacion: ConfirmacionPagoMP,
    x_user_verified: str = Header(None)
):
    if not MP_ACCESS_TOKEN:
        raise HTTPException(status_code=500, detail="Token de Mercado Pago no configurado en el servidor")

    payment_id_limpio = confirmacion.payment_id.strip()
    if not payment_id_limpio.isdigit():
        raise HTTPException(status_code=400, detail="Identificador de pago inválido")
    pedido = await leer_pedido(confirmacion.pedido_id, x_user_verified)
    print(f"[PAYMENTS-BACKEND][MERCADOPAGO] Verificando pago ID {payment_id_limpio} contra API oficial...")

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp_pago = await client.get(
            f"{MP_API_BASE}/v1/payments/{payment_id_limpio}",
            headers={"Authorization": f"Bearer {MP_ACCESS_TOKEN}"}
        )

        if resp_pago.status_code != 200:
            print(f"[PAYMENTS-BACKEND][DENEGADO] Pago {payment_id_limpio} no válido en Mercado Pago ({resp_pago.status_code}): {resp_pago.text}")
            raise HTTPException(status_code=400, detail="No se pudo verificar el pago en Mercado Pago")

        datos_pago = resp_pago.json()
        estado_mp = datos_pago.get("status")
        ref_externa = datos_pago.get("external_reference")

        print(f"[PAYMENTS-BACKEND][MERCADOPAGO] Estado real: {estado_mp} | Referencia: {ref_externa}")

        if estado_mp != "approved":
            raise HTTPException(status_code=400, detail=f"El pago no está aprobado (estado actual: {estado_mp})")

        if ref_externa != confirmacion.pedido_id:
            raise HTTPException(status_code=400, detail="El comprobante de pago no corresponde a esta orden")

        monto = datos_pago.get("transaction_amount")
        if datos_pago.get("currency_id") != "CLP" or monto != pedido["total"]:
            raise HTTPException(status_code=400, detail="El monto pagado no coincide con el pedido")

        # Comunicación inter-microservicio: Payments -> Orders
        print(f"[PAYMENTS-BACKEND][INTER-SERVICIO] Notificando pago aprobado a Orders Service ({confirmacion.pedido_id})...")
        resp_orders = await client.put(
            f"{ORDERS_URL}/pedidos/{confirmacion.pedido_id}/pagar",
            headers={
                "x-internal-secret": INTERNAL_SECRET,
                "x-payments-secret": PAYMENTS_SECRET,
                "x-user-verified": x_user_verified or ""
            },
            json={"payment_id": payment_id_limpio, "monto": pedido["total"]}
        )

        if resp_orders.status_code != 200:
            print(f"[PAYMENTS-BACKEND][ERROR] Orders Service rechazó la actualización: {resp_orders.text}")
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
async def sincronizar_pago(datos: Sincronizacion, x_user_verified: str = Header(None)):
    await leer_pedido(datos.pedido_id, x_user_verified)  # valida el dueño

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
            return await confirmar_pago_mp(confirmacion, x_user_verified)

    return {"estado": "pendiente_pago"}
