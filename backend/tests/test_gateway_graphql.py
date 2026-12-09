"""Pruebas de integración sobre API Gateway (correlación/bloqueo) y GraphQL (:4000)."""
import uuid
import httpx
import pytest

GATEWAY_URL = "http://localhost:8000/api"
GRAPHQL_URL = "http://localhost:4000/graphql"


def _stack_arriba() -> bool:
    try:
        return httpx.get(f"{GATEWAY_URL}/inventory/productos", timeout=2.0).status_code == 200
    except httpx.HTTPError:
        return False


# Estas pruebas necesitan los servicios corriendo (docker compose up). Sin ellos quedan
# "no ejecutadas" (skipped) y deben informarse así, no como aprobadas.
pytestmark = pytest.mark.skipif(not _stack_arriba(), reason="Requiere el stack de Docker levantado")


def _cliente_nuevo(client: httpx.Client) -> tuple[str, str]:
    correo = f"ev3_{uuid.uuid4().hex[:6]}@bigbite.cl"
    clave = "ClavePrueba123!"
    client.post(f"{GATEWAY_URL}/clients/register", json={"nombre": "Tester EV3", "correo": correo, "password": clave})
    resp = client.post(f"{GATEWAY_URL}/clients/login", json={"correo": correo, "password": clave})
    assert resp.status_code == 200, resp.text
    return correo, resp.json()["token"]


def test_gateway_propaga_x_request_id_y_bloquea_rutas_internas():
    with httpx.Client(timeout=10.0) as client:
        req_id = f"ev3-{uuid.uuid4().hex[:8]}"
        r_cat = client.get(f"{GATEWAY_URL}/inventory/productos", headers={"X-Request-ID": req_id})
        assert r_cat.status_code == 200
        assert r_cat.headers.get("X-Request-ID") == req_id

        _, token = _cliente_nuevo(client)
        r_priv = client.post(
            f"{GATEWAY_URL}/payments/reembolsos",
            headers={"Authorization": f"Bearer {token}"},
            json={"payment_id": "12345", "monto": 5000},
        )
        assert r_priv.status_code in (403, 404)


def test_graphql_agregacion_y_limite_de_alias():
    with httpx.Client(timeout=10.0) as client:
        correo, token = _cliente_nuevo(client)
        crear = client.post(
            f"{GATEWAY_URL}/orders/pedidos",
            headers={"Authorization": f"Bearer {token}"},
            json={"items": [{"nombre": "Combo Clásico", "cantidad": 1}]},
        )
        assert crear.status_code == 200, crear.text
        pedido_id = crear.json()["pedido_id"]

        # Agregación válida de Orders + Clients + Inventory
        q_ok = {
            "query": """
                query($id: String!) {
                    resumen_pedido(pedido_id: $id) {
                        pedido_id
                        estado
                        cliente { correo }
                        productos_detalle { nombre stock_actual }
                        avisos
                    }
                }
            """,
            "variables": {"id": pedido_id},
        }
        r_ok = client.post(GRAPHQL_URL, json=q_ok, headers={"Authorization": f"Bearer {token}"})
        assert r_ok.status_code == 200
        resumen = r_ok.json()["data"]["resumen_pedido"]
        assert resumen["cliente"]["correo"] == correo
        assert resumen["avisos"] == []

        # Más de 3 consultas resumen_pedido en la misma petición deben rechazarse
        q_limite = {
            "query": f"""
                query {{
                    a: resumen_pedido(pedido_id: "{pedido_id}") {{ pedido_id }}
                    b: resumen_pedido(pedido_id: "{pedido_id}") {{ pedido_id }}
                    c: resumen_pedido(pedido_id: "{pedido_id}") {{ pedido_id }}
                    d: resumen_pedido(pedido_id: "{pedido_id}") {{ pedido_id }}
                }}
            """
        }
        r_lim = client.post(GRAPHQL_URL, json=q_limite, headers={"Authorization": f"Bearer {token}"})
        assert "Máximo 3 pedidos por consulta" in str(r_lim.json())