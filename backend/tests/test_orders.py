import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["INTERNAL_API_SECRET"] = "interno"
os.environ["PAYMENTS_SECRET"] = "pagos"

from fastapi.testclient import TestClient
from orders_service import app
from seed import poblar_inventario

poblar_inventario()
client = TestClient(app)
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
