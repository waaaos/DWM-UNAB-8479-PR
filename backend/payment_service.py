import os
import httpx
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Payments Service - Big Bite")

INTERNAL_SECRET = os.getenv("INTERNAL_API_SECRET", "secreto_interno_gateway_2026")
MP_ACCESS_TOKEN = os.getenv("MP_ACCESS_TOKEN", "").strip().strip('"').strip("'")
ORDERS_URL = os.getenv("ORDERS_URL", "http://localhost:8003/api/orders")
MP_API_BASE = "https://api.mercadopago.com"

if MP_ACCESS_TOKEN:
    prefijo = MP_ACCESS_TOKEN[:8]
    print(f"[PAYMENTS-BACKEND][CONFIG] MP_ACCESS_TOKEN cargado ({prefijo}... | longitud: {len(MP_ACCESS_TOKEN)})")
else:
    print("[PAYMENTS-BACKEND][ADVERTENCIA] MP_ACCESS_TOKEN no encontrado en .env")


def validar_origen_gateway(x_internal_secret: str = Header(None)):
    print("[PAYMENTS-BACKEND][SEGURIDAD] Verificando secreto interno del API Gateway...")
    if x_internal_secret != INTERNAL_SECRET:
        print("[PAYMENTS-BACKEND][BLOQUEADO] Secreto interno inválido o ausente. Acceso directo denegado.")
        raise HTTPException(status_code=403, detail="Acceso directo prohibido: Secreto interno inválido")
    print("[PAYMENTS-BACKEND][SEGURIDAD] Secreto interno verificado correctamente.")


class ItemPago(BaseModel):
    nombre: str
    precio: int
    cantidad: int


class SolicitudPreferencia(BaseModel):
    pedido_id: str
    items: Optional[List[ItemPago]] = None
    total: int
    back_url: str


class ConfirmacionPagoMP(BaseModel):
    pedido_id: str
    payment_id: str
    status: Optional[str] = None


@app.post("/api/payments/crear-preferencia", dependencies=[Depends(validar_origen_gateway)])
async def crear_preferencia_mp(
    datos: SolicitudPreferencia,
    x_user_verified: str = Header(None)
):
    if not MP_ACCESS_TOKEN:
        print("[PAYMENTS-BACKEND][ERROR] MP_ACCESS_TOKEN no configurado en .env")
        raise HTTPException(status_code=500, detail="Token de Mercado Pago no configurado en el servidor")

    if datos.total <= 0:
        raise HTTPException(status_code=400, detail="El monto total del pedido debe ser mayor a $0")

    items_validos = [
        item for item in (datos.items or [])
        if item.cantidad > 0 and item.precio > 0
    ]

    if items_validos:
        mp_items = [
            {
                "title": item.nombre,
                "quantity": int(item.cantidad),
                "unit_price": int(round(item.precio)),
                "currency_id": "CLP"
            }
            for item in items_validos
        ]
    else:
        mp_items = [
            {
                "title": f"Pedido Big Bite #{datos.pedido_id[:8]}",
                "quantity": 1,
                "unit_price": int(round(datos.total)),
                "currency_id": "CLP"
            }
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

        if ref_externa and ref_externa != confirmacion.pedido_id:
            raise HTTPException(status_code=400, detail="El comprobante de pago no corresponde a esta orden")

        # Comunicación inter-microservicio: Payments -> Orders
        print(f"[PAYMENTS-BACKEND][INTER-SERVICIO] Notificando pago aprobado a Orders Service ({confirmacion.pedido_id})...")
        resp_orders = await client.put(
            f"{ORDERS_URL}/pedidos/{confirmacion.pedido_id}/pagar",
            headers={
                "x-internal-secret": INTERNAL_SECRET,
                "x-user-verified": x_user_verified or ""
            }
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