"""Pruebas de entrega a domicilio y del flujo de estados que gestiona el staff.

Orders habla con Inventory y Payments en memoria (sin puertos abiertos).
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
carpeta = tempfile.mkdtemp()
for servicio in ("CLIENTS", "INVENTORY", "ORDERS"):
    os.environ.setdefault(f"{servicio}_DATABASE_URL", f"sqlite:///{carpeta}/{servicio.lower()}.db")
os.environ.setdefault("INTERNAL_API_SECRET", "interno")
os.environ.setdefault("PAYMENTS_SECRET", "pagos")
os.environ.setdefault("INVENTORY_SECRET", "inventario")
os.environ.setdefault("SECRET_KEY", "clave-de-prueba-suficientemente-larga-123")

from fastapi import HTTPException
from fastapi.testclient import TestClient
import orders_service
from inventory_service import app as inventory_app
from orders_service import app as orders_app
from seed import poblar_inventario

poblar_inventario()
orders = TestClient(orders_app)
inventory = TestClient(inventory_app)
INTERNO = {"x-internal-secret": os.environ["INTERNAL_API_SECRET"]}
SECRETO_INV = {"x-inventory-secret": os.environ["INVENTORY_SECRET"]}
SECRETO_PAGOS = {"x-payments-secret": os.environ["PAYMENTS_SECRET"]}
_contador = {"n": 0}


def inventory_en_memoria(ruta, cuerpo=None, request_id=""):
    r = inventory.post(f"/api/inventory{ruta}", json=cuerpo, headers=dict(SECRETO_INV))
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.json()["detail"])
    return r.json()


def payments_en_memoria(ruta, cuerpo, request_id=""):
    return {"reembolsado": True}


orders_service.llamar_inventory = inventory_en_memoria
orders_service.llamar_payments = payments_en_memoria

STAFF = {**INTERNO, "x-user-verified": "staff@test.cl", "x-user-rol": "staff"}
DOMICILIO = {"tipo_entrega": "domicilio", "direccion": "Av. Siempre Viva 742", "telefono": "+56912345678"}


def cliente(correo):
    return {**INTERNO, "x-user-verified": correo, "x-user-rol": "cliente"}


def crear(correo, **extra):
    r = orders.post("/api/orders/pedidos", headers=cliente(correo),
                    json={"items": [{"nombre": "Aros de Cebolla", "cantidad": 1}], **extra})
    return r


def crear_pagado(correo, **extra):
    r = crear(correo, **extra)
    assert r.status_code == 200, r.text
    pedido = r.json()
    _contador["n"] += 1
    pago = orders.put(f"/api/orders/pedidos/{pedido['pedido_id']}/pagar",
                      headers={**cliente(correo), **SECRETO_PAGOS},
                      json={"payment_id": f"7000{_contador['n']}", "monto": pedido["total"]})
    assert pago.status_code == 200, pago.text
    return pedido["pedido_id"]


def cambiar(pid, estado, headers=STAFF):
    return orders.put(f"/api/orders/admin/pedidos/{pid}/estado", headers=headers, json={"estado": estado})


def ver(pid, correo="ana-e@test.cl"):
    return orders.get(f"/api/orders/pedidos/{pid}", headers=cliente(correo)).json()


# ---------- Creación ----------

def test_pedido_sin_tipo_es_retiro_y_no_guarda_direccion():
    pid = crear("ana-e@test.cl", direccion="ignorada").json()["pedido_id"]
    p = ver(pid)
    assert p["tipo_entrega"] == "retiro" and p["direccion"] is None and p["estado_entrega"] is None


def test_domicilio_guarda_direccion_y_telefono():
    pid = crear("ana-e@test.cl", **DOMICILIO).json()["pedido_id"]
    p = ver(pid)
    assert p["tipo_entrega"] == "domicilio"
    assert p["direccion"] == "Av. Siempre Viva 742" and p["telefono"] == "+56912345678"


def test_domicilio_exige_direccion_y_telefono():
    assert crear("ana-e@test.cl", tipo_entrega="domicilio").status_code == 422
    assert crear("ana-e@test.cl", tipo_entrega="domicilio", direccion="Calle 123").status_code == 422
    assert crear("ana-e@test.cl", tipo_entrega="domicilio", direccion="  ", telefono="12345678").status_code == 422


def test_tipo_de_entrega_invalido_se_rechaza():
    assert crear("ana-e@test.cl", tipo_entrega="drone").status_code == 422


# ---------- Flujo de estados ----------

def test_al_pagar_el_pedido_queda_preparando():
    pid = crear_pagado("ana-e@test.cl", **DOMICILIO)
    assert ver(pid)["estado_entrega"] == "preparando"


def test_domicilio_avanza_preparando_en_camino_entregado():
    pid = crear_pagado("ana-e@test.cl", **DOMICILIO)
    assert cambiar(pid, "en_camino").status_code == 200
    assert ver(pid)["estado_entrega"] == "en_camino"
    assert cambiar(pid, "entregado").status_code == 200
    assert ver(pid)["estado_entrega"] == "entregado"
    assert ver(pid)["estado"] == "pagado"  # el estado de pago no cambia


def test_no_se_puede_saltar_ni_retroceder():
    pid = crear_pagado("ana-e@test.cl", **DOMICILIO)
    assert cambiar(pid, "entregado").status_code == 400  # preparando -> entregado en domicilio
    cambiar(pid, "en_camino")
    assert cambiar(pid, "en_camino").status_code == 400  # repetir
    cambiar(pid, "entregado")
    assert cambiar(pid, "en_camino").status_code == 400  # retroceder


def test_retiro_pasa_directo_a_entregado():
    pid = crear_pagado("ana-e@test.cl")
    assert cambiar(pid, "en_camino").status_code == 400
    assert cambiar(pid, "entregado").status_code == 200


def test_estado_desconocido_es_422():
    pid = crear_pagado("ana-e@test.cl", **DOMICILIO)
    assert cambiar(pid, "preparando").status_code == 422


def test_pedido_sin_pagar_no_tiene_flujo_de_entrega():
    pid = crear("ana-e@test.cl", **DOMICILIO).json()["pedido_id"]
    assert cambiar(pid, "en_camino").status_code == 400


def test_pedido_inexistente_es_404():
    assert cambiar("no-existe", "en_camino").status_code == 404


# ---------- Permisos ----------

def test_solo_staff_cambia_el_estado_y_el_dueno_tampoco():
    pid = crear_pagado("ana-e@test.cl", **DOMICILIO)
    assert cambiar(pid, "en_camino", headers=cliente("ana-e@test.cl")).status_code == 403
    assert cambiar(pid, "en_camino", headers={**INTERNO, "x-user-verified": "ana-e@test.cl"}).status_code == 403
    assert cambiar(pid, "en_camino", headers={"x-user-rol": "staff"}).status_code == 403  # sin secreto interno
    assert ver(pid)["estado_entrega"] == "preparando"


def test_staff_ve_tipo_direccion_y_estado_en_el_listado():
    pid = crear_pagado("ana-e@test.cl", **DOMICILIO)
    lista = orders.get("/api/orders/admin/pedidos?estado=pagado", headers=STAFF).json()["pedidos"]
    fila = next(p for p in lista if p["id"] == pid)
    assert fila["tipo_entrega"] == "domicilio" and fila["direccion"] == "Av. Siempre Viva 742"
    assert fila["estado_entrega"] == "preparando"


# ---------- Reembolso ----------

def solicitar(pid, correo="ana-e@test.cl"):
    return orders.post(f"/api/orders/pedidos/{pid}/reembolso", headers=cliente(correo), json={"motivo": "ya no lo quiero"})


def test_reembolso_se_puede_pedir_en_camino_pero_no_entregado():
    pid = crear_pagado("ana-e@test.cl", **DOMICILIO)
    cambiar(pid, "en_camino")
    assert solicitar(pid).status_code == 200  # el staff decide si lo aprueba
    assert orders.put(f"/api/orders/admin/pedidos/{pid}/reembolso", headers=STAFF,
                      json={"accion": "rechazar", "nota": "Ya va en camino"}).status_code == 200
    cambiar(pid, "entregado")
    assert solicitar(pid).status_code == 400
    assert ver(pid)["estado"] == "pagado"


def test_reembolso_aprobado_limpia_el_estado_de_entrega():
    pid = crear_pagado("ana-e@test.cl", **DOMICILIO)
    assert solicitar(pid).status_code == 200
    r = orders.put(f"/api/orders/admin/pedidos/{pid}/reembolso", headers=STAFF, json={"accion": "aprobar"})
    assert r.status_code == 200
    p = ver(pid)
    assert p["estado"] == "reembolsado" and p["estado_entrega"] is None
    assert cambiar(pid, "en_camino").status_code == 400
