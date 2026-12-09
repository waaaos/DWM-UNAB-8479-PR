"""Solicitud de reembolso: el cliente pide, el staff aprueba o rechaza.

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
os.environ["STAFF_EMAIL"] = "staff@test.cl"
os.environ["STAFF_PASSWORD"] = "clave-staff-de-prueba"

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
STAFF = {**INTERNO, "x-user-verified": "staff@test.cl", "x-user-rol": "staff"}
_contador = {"n": 0}
reembolsos = []


def inventory_en_memoria(ruta, cuerpo=None, request_id=""):
    r = inventory.post(f"/api/inventory{ruta}", json=cuerpo, headers=dict(SECRETO_INV))
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.json()["detail"])
    return r.json()


def payments_en_memoria(ruta, cuerpo, request_id=""):
    reembolsos.append(cuerpo)
    return {"reembolsado": True}


import pytest


@pytest.fixture(autouse=True)
def mocks_en_memoria(monkeypatch):
    monkeypatch.setattr(orders_service, "llamar_inventory", inventory_en_memoria)
    monkeypatch.setattr(orders_service, "llamar_payments", payments_en_memoria)


def cliente(correo):
    return {**INTERNO, "x-user-verified": correo, "x-user-rol": "cliente"}


def stock(nombre):
    productos = inventory.get("/api/inventory/productos").json()["productos"]
    return next(p["stock"] for p in productos if p["nombre"] == nombre)


def pagado(correo, producto="Aros de Cebolla", cantidad=1):
    r = orders.post("/api/orders/pedidos", headers=cliente(correo),
                    json={"items": [{"nombre": producto, "cantidad": cantidad}]})
    assert r.status_code == 200, r.text
    pedido = r.json()
    _contador["n"] += 1
    assert orders.put(f"/api/orders/pedidos/{pedido['pedido_id']}/pagar", headers={**cliente(correo), **SECRETO_PAGOS},
                      json={"payment_id": f"6000{_contador['n']}", "monto": pedido["total"]}).status_code == 200
    return pedido["pedido_id"]


def solicitar(pid, correo, motivo="Llegó frío"):
    return orders.post(f"/api/orders/pedidos/{pid}/reembolso", headers=cliente(correo), json={"motivo": motivo})


def resolver(pid, accion, nota=None, headers=STAFF):
    return orders.put(f"/api/orders/admin/pedidos/{pid}/reembolso", headers=headers, json={"accion": accion, "nota": nota})


def ver(pid, correo):
    return orders.get(f"/api/orders/pedidos/{pid}", headers=cliente(correo)).json()


def test_la_solicitud_queda_pendiente_y_se_ve_en_mis_pedidos_y_en_el_panel():
    pid = pagado("r1@test.cl")
    assert solicitar(pid, "r1@test.cl", "Llegó frío").status_code == 200
    mis = orders.get("/api/orders/mis-pedidos", headers=cliente("r1@test.cl")).json()["pedidos"]
    sol = next(p for p in mis if p["id"] == pid)["reembolso"]
    assert sol["estado"] == "pendiente" and sol["motivo"] == "Llegó frío"
    panel = orders.get("/api/orders/admin/pedidos?estado=pagado", headers=STAFF).json()["pedidos"]
    assert next(p for p in panel if p["id"] == pid)["reembolso"]["estado"] == "pendiente"


def test_no_se_puede_solicitar_dos_veces_mientras_esta_pendiente():
    pid = pagado("r2@test.cl")
    assert solicitar(pid, "r2@test.cl").status_code == 200
    assert solicitar(pid, "r2@test.cl").status_code == 409


def test_aprobar_anula_el_pedido_devuelve_dinero_y_stock():
    antes = stock("Aros de Cebolla")
    pid = pagado("r3@test.cl", cantidad=3)
    assert stock("Aros de Cebolla") == antes - 3
    solicitar(pid, "r3@test.cl")
    r = resolver(pid, "aprobar", "Aprobado, perdón por el inconveniente")
    assert r.status_code == 200 and r.json()["estado"] == "reembolsado" and r.json()["aviso"] is None
    assert reembolsos[-1]["monto"] == ver(pid, "r3@test.cl")["total"]
    assert stock("Aros de Cebolla") == antes
    p = ver(pid, "r3@test.cl")
    assert p["estado"] == "reembolsado" and p["reembolso"]["estado"] == "aprobado"
    assert p["reembolso"]["nota"] == "Aprobado, perdón por el inconveniente"


def test_rechazar_exige_motivo_y_no_toca_pedido_dinero_ni_stock():
    antes = stock("Aros de Cebolla")
    pid = pagado("r4@test.cl")
    solicitar(pid, "r4@test.cl")
    cuantos = len(reembolsos)
    assert resolver(pid, "rechazar").status_code == 422  # sin nota
    assert resolver(pid, "rechazar", "ok").status_code == 422  # nota demasiado corta
    r = resolver(pid, "rechazar", "El pedido salió bien preparado")
    assert r.status_code == 200 and r.json()["estado"] == "pagado"
    assert len(reembolsos) == cuantos and stock("Aros de Cebolla") == antes - 1
    p = ver(pid, "r4@test.cl")
    assert p["estado"] == "pagado" and p["reembolso"]["estado"] == "rechazado"
    assert p["reembolso"]["nota"] == "El pedido salió bien preparado"


def test_tras_un_rechazo_el_cliente_puede_volver_a_solicitar():
    pid = pagado("r5@test.cl")
    solicitar(pid, "r5@test.cl", "Primer intento")
    resolver(pid, "rechazar", "Falta información")
    assert solicitar(pid, "r5@test.cl", "Ahora con más detalle").status_code == 200
    sol = ver(pid, "r5@test.cl")["reembolso"]
    assert sol["estado"] == "pendiente" and sol["motivo"] == "Ahora con más detalle" and sol["nota"] is None
    assert resolver(pid, "aprobar").status_code == 200


def test_solo_el_staff_resuelve_y_el_cliente_no_puede_aprobarse_su_propio_reembolso():
    pid = pagado("r6@test.cl")
    solicitar(pid, "r6@test.cl")
    assert resolver(pid, "aprobar", headers=cliente("r6@test.cl")).status_code == 403
    assert resolver(pid, "aprobar", headers={"x-user-rol": "staff"}).status_code == 403  # sin secreto interno
    assert ver(pid, "r6@test.cl")["estado"] == "pagado"
    # La vía antigua de reembolso inmediato ya no existe
    assert orders.put(f"/api/orders/pedidos/{pid}/reembolsar", headers=cliente("r6@test.cl"), json={"motivo": "directo"}).status_code in (404, 405)


def test_resolver_sin_solicitud_o_pedido_inexistente_es_404():
    pid = pagado("r7@test.cl")
    assert resolver(pid, "aprobar").status_code == 404
    assert resolver("no-existe", "aprobar").status_code == 404


def test_con_solicitud_pendiente_el_staff_no_avanza_la_entrega():
    pid = pagado("r8@test.cl")
    solicitar(pid, "r8@test.cl")
    r = orders.put(f"/api/orders/admin/pedidos/{pid}/estado", headers=STAFF, json={"estado": "entregado"})
    assert r.status_code == 400 and "reembolso" in r.json()["detail"]
    resolver(pid, "rechazar", "Se entrega igual")
    assert orders.put(f"/api/orders/admin/pedidos/{pid}/estado", headers=STAFF, json={"estado": "entregado"}).status_code == 200
