import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
carpeta = tempfile.mkdtemp()
for servicio in ("CLIENTS", "INVENTORY", "ORDERS"):
    os.environ[f"{servicio}_DATABASE_URL"] = f"sqlite:///{carpeta}/{servicio.lower()}.db"
os.environ["INTERNAL_API_SECRET"] = "interno"
os.environ["PAYMENTS_SECRET"] = "pagos"
os.environ["INVENTORY_SECRET"] = "inventario"
os.environ["SECRET_KEY"] = "clave-de-prueba-suficientemente-larga-123"

from fastapi.testclient import TestClient
from fastapi import HTTPException
import orders_service
from orders_service import app
from inventory_service import app as inventory_app
from seed import poblar_inventario

poblar_inventario()
client = TestClient(app)
inventory = TestClient(inventory_app)
SECRETO = {"x-inventory-secret": "inventario"}


def inventory_en_memoria(ruta, cuerpo=None, request_id=""):
    headers = dict(SECRETO)
    if request_id:
        headers["X-Request-ID"] = request_id
    r = inventory.post(f"/api/inventory{ruta}", json=cuerpo, headers=headers)
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.json()["detail"])
    return r.json()

# Las pruebas no necesitan puertos abiertos: Orders habla con Inventory en memoria
orders_service.llamar_inventory = inventory_en_memoria


def stock(nombre):
    productos = inventory.get("/api/inventory/productos").json()["productos"]
    return next(p["stock"] for p in productos if p["nombre"] == nombre)
ANA = {"x-internal-secret": "interno", "x-user-verified": "ana@test.cl"}


def crear():
    r = client.post("/api/orders/pedidos", headers=ANA,
                    json={"items": [{"nombre": "Combo Clásico", "cantidad": 2, "precio": 1}], "total": 1})
    assert r.status_code == 200
    return r.json()


def test_total_se_calcula_en_el_servidor():
    assert crear()["total"] == 17800


def test_otro_usuario_no_ve_el_pedido():
    pedido = crear()["pedido_id"]
    otro = {**ANA, "x-user-verified": "otro@test.cl"}
    assert client.get(f"/api/orders/pedidos/{pedido}", headers=otro).status_code == 403


def test_no_se_paga_sin_secreto_de_pagos():
    pedido = crear()["pedido_id"]
    r = client.put(f"/api/orders/pedidos/{pedido}/pagar", headers=ANA,
                   json={"payment_id": "1", "monto": 17800})
    assert r.status_code == 403


def test_monto_incorrecto_se_rechaza():
    pedido = crear()["pedido_id"]
    r = client.put(f"/api/orders/pedidos/{pedido}/pagar", headers={**ANA, "x-payments-secret": "pagos"},
                   json={"payment_id": "2", "monto": 1})
    assert r.status_code == 400


def pedir(items):
    return client.post("/api/orders/pedidos", headers=ANA, json={"items": items})


def test_sin_stock_se_rechaza_sin_descontar_nada():
    antes = stock("Combo Clásico")
    r = pedir([{"nombre": "Combo Clásico", "cantidad": 1}, {"nombre": "Mayo Ajo Casera", "cantidad": 3}])
    assert r.status_code == 409
    assert stock("Combo Clásico") == antes
    assert stock("Mayo Ajo Casera") == 2


def test_anular_devuelve_el_stock_una_sola_vez():
    antes = stock("Salsa BBQ")
    pedido = pedir([{"nombre": "Salsa BBQ", "cantidad": 4}]).json()["pedido_id"]
    assert stock("Salsa BBQ") == antes - 4
    ruta = f"/api/orders/pedidos/{pedido}/anular"
    assert client.put(ruta, headers=ANA, json={"motivo": "prueba"}).status_code == 200
    assert client.put(ruta, headers=ANA, json={"motivo": "prueba"}).status_code == 400
    assert stock("Salsa BBQ") == antes


def test_no_se_reserva_sin_secreto_de_orders():
    r = inventory.post("/api/inventory/reservas",
                       json={"pedido_id": "x", "items": [{"nombre": "Salsa BBQ", "cantidad": 1}]})
    assert r.status_code == 403


def test_cada_servicio_tiene_su_propia_base():
    from sqlalchemy import inspect
    import models_clients, models_inventory, models_orders
    models_clients.Base.metadata.create_all(models_clients.engine)
    tablas = lambda m: set(inspect(m.engine).get_table_names())
    assert tablas(models_clients) == {"clientes", "direcciones"}
    assert tablas(models_inventory) == {"productos", "stock", "reservas"}
    assert tablas(models_orders) == {"pedidos", "pedido_items", "pagos", "anulaciones", "resenas", "reembolsos"}


def test_perfil_no_expone_el_hash():
    from clients_service import app as clients_app
    clients = TestClient(clients_app)
    interno = {"x-internal-secret": "interno"}
    clients.post("/api/clients/register", headers=interno,
                 json={"nombre": "Ana", "correo": "ana@test.cl", "password": "clave-segura"})
    r = clients.get("/api/clients/me", headers={**interno, "x-user-verified": "ana@test.cl"})
    assert r.json() == {"nombre": "Ana", "correo": "ana@test.cl", "rol": "cliente"}
    assert clients.get("/api/clients/me").status_code == 403
