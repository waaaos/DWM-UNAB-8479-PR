"""Pruebas del API Gateway que no necesitan servicios corriendo: el bloqueo ocurre antes de enrutar."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("INTERNAL_API_SECRET", "interno")

from fastapi.testclient import TestClient
from api_gateway import app

gateway = TestClient(app)


def test_rutas_internas_estan_bloqueadas_en_el_gateway():
    casos = [
        ("PUT", "/api/orders/pedidos/x/pagar"),
        ("PUT", "/api/orders/pedidos/x%3F/pagar"),  # intento de ocultar la ruta con un ? codificado
        ("POST", "/api/payments/reembolsos"),
        ("POST", "/api/inventory/reservas"),
        ("POST", "/api/inventory/reservas/x/liberar"),
        ("GET", "/api/servicio-inexistente/algo"),
    ]
    for metodo, ruta in casos:
        r = gateway.request(metodo, ruta, headers={"Authorization": "Bearer cualquiera"})
        assert r.status_code == 404, f"{metodo} {ruta} devolvió {r.status_code}"


def preflight(origen):
    return gateway.options("/api/orders/mis-pedidos", headers={
        "Origin": origen,
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    })


def test_cors_acepta_localhost_con_o_sin_puerto_y_rechaza_otros_origenes():
    assert preflight("http://localhost").status_code == 200
    assert preflight("http://localhost:8080").status_code == 200
    assert preflight("http://127.0.0.1").status_code == 200
    assert preflight("https://sitio-ajeno.com").status_code == 400
    assert preflight("http://localhost.evil.com").status_code == 400
