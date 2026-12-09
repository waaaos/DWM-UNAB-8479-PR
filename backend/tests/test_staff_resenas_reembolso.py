"""Pruebas de login/roles, expiración de pedidos, reembolso, reseñas y vista de staff.

Orders habla con Inventory y Payments en memoria (sin puertos abiertos).
Cada prueba usa datos propios: no depende del orden ni de las pruebas de test_orders.py.
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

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

import jwt
from fastapi import HTTPException
from fastapi.testclient import TestClient
import models_orders
import orders_service
from clients_service import app as clients_app
from inventory_service import app as inventory_app
from orders_service import app as orders_app
from seed import poblar_inventario

poblar_inventario()
clientes = TestClient(clients_app)
orders = TestClient(orders_app)
inventory = TestClient(inventory_app)
INTERNO = {"x-internal-secret": os.environ["INTERNAL_API_SECRET"]}
SECRETO_INV = {"x-inventory-secret": os.environ["INVENTORY_SECRET"]}
SECRETO_PAGOS = {"x-payments-secret": os.environ["PAYMENTS_SECRET"]}


def inventory_en_memoria(ruta, cuerpo=None, request_id=""):
    headers = dict(SECRETO_INV)
    if request_id:
        headers["X-Request-ID"] = request_id
    r = inventory.post(f"/api/inventory{ruta}", json=cuerpo, headers=headers)
    if r.status_code != 200:
        raise HTTPException(status_code=r.status_code, detail=r.json()["detail"])
    return r.json()


reembolsos_pedidos = []
falla_payments = {"activa": False}


def payments_en_memoria(ruta, cuerpo, request_id=""):
    if falla_payments["activa"]:
        raise HTTPException(status_code=502, detail="Mercado Pago no pudo reembolsar el pago (500)")
    reembolsos_pedidos.append((ruta, cuerpo))
    return {"reembolsado": True}


orders_service.llamar_inventory = inventory_en_memoria
orders_service.llamar_payments = payments_en_memoria

_contador = {"n": 0}


def stock(nombre):
    productos = inventory.get("/api/inventory/productos").json()["productos"]
    return next(p["stock"] for p in productos if p["nombre"] == nombre)


def usuario(correo, rol=None):
    cabeceras = {**INTERNO, "x-user-verified": correo, "x-user-nombre": "Ana%20P%C3%A9rez"}
    if rol:
        cabeceras["x-user-rol"] = rol
    return cabeceras


def crear_pedido(correo, producto="Aros de Cebolla", cantidad=1):
    r = orders.post("/api/orders/pedidos", headers=usuario(correo),
                    json={"items": [{"nombre": producto, "cantidad": cantidad}]})
    assert r.status_code == 200, r.text
    return r.json()


def pagar(pedido, correo):
    _contador["n"] += 1
    r = orders.put(f"/api/orders/pedidos/{pedido['pedido_id']}/pagar",
                   headers={**usuario(correo), **SECRETO_PAGOS},
                   json={"payment_id": f"9000{_contador['n']}", "monto": pedido["total"]})
    assert r.status_code == 200, r.text


def envejecer(pedido_id, minutos):
    db = models_orders.SessionLocal()
    p = db.get(models_orders.PedidoDB, pedido_id)
    p.creado_en = p.creado_en - timedelta(minutes=minutos)
    db.commit()
    db.close()


# ---------- Login, roles y token ----------

def test_login_valido_devuelve_token_y_rol_cliente():
    clientes.post("/api/clients/register", headers=INTERNO,
                  json={"nombre": "Ana", "correo": "ana-login@test.cl", "password": "clave123", "rol": "staff"})
    r = clientes.post("/api/clients/login", headers=INTERNO,
                      json={"correo": "ana-login@test.cl", "password": "clave123"})
    assert r.status_code == 200
    assert r.json()["rol"] == "cliente"  # el registro no permite elegir rol
    assert r.json()["token"]


def test_login_con_clave_incorrecta_da_401_sin_token():
    clientes.post("/api/clients/register", headers=INTERNO,
                  json={"nombre": "Luis", "correo": "luis@test.cl", "password": "clave123"})
    r = clientes.post("/api/clients/login", headers=INTERNO,
                      json={"correo": "luis@test.cl", "password": "otra-clave"})
    assert r.status_code == 401
    assert "token" not in r.json()


def test_cuenta_staff_entra_por_el_mismo_login_y_verify_informa_el_rol():
    r = clientes.post("/api/clients/login", headers=INTERNO,
                      json={"correo": "staff@test.cl", "password": "clave-staff-de-prueba"})
    assert r.status_code == 200
    assert r.json()["rol"] == "staff"
    verificado = clientes.get("/api/clients/verify", headers={"Authorization": f"Bearer {r.json()['token']}"})
    assert verificado.status_code == 200
    assert verificado.json()["rol"] == "staff"


def test_token_expirado_es_rechazado():
    vencido = jwt.encode(
        {"sub": "ana@test.cl", "rol": "cliente", "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
        os.environ["SECRET_KEY"], algorithm="HS256")
    r = clientes.get("/api/clients/verify", headers={"Authorization": f"Bearer {vencido}"})
    assert r.status_code == 401
    assert "expirado" in r.json()["detail"].lower()


# ---------- Vista de staff ----------

def test_staff_ve_pedidos_de_todos_y_otros_roles_reciben_403():
    pedido = crear_pedido("cliente-a@test.cl")
    ok = orders.get("/api/orders/admin/pedidos", headers=usuario("staff@test.cl", "staff"))
    assert ok.status_code == 200
    fila = next(p for p in ok.json()["pedidos"] if p["id"] == pedido["pedido_id"])
    assert fila["cliente_correo"] == "cliente-a@test.cl"
    assert fila["estado"] == "pendiente_pago"
    assert fila["items"][0]["nombre"] == "Aros de Cebolla"

    assert orders.get("/api/orders/admin/pedidos", headers=usuario("cliente-a@test.cl", "cliente")).status_code == 403
    assert orders.get("/api/orders/admin/pedidos", headers=usuario("cliente-a@test.cl")).status_code == 403


def test_staff_puede_filtrar_por_estado():
    pedido = crear_pedido("cliente-b@test.cl")
    pagar(pedido, "cliente-b@test.cl")
    r = orders.get("/api/orders/admin/pedidos?estado=pagado", headers=usuario("staff@test.cl", "staff"))
    assert r.status_code == 200
    assert all(p["estado"] == "pagado" for p in r.json()["pedidos"])
    assert any(p["id"] == pedido["pedido_id"] for p in r.json()["pedidos"])


# ---------- Mis pedidos con detalle ----------

def test_mis_pedidos_incluye_items_y_plazo_de_pago():
    pedido = crear_pedido("cliente-c@test.cl", cantidad=2)
    assert pedido["minutos_para_pagar"] == 5
    lista = orders.get("/api/orders/mis-pedidos", headers=usuario("cliente-c@test.cl")).json()["pedidos"]
    fila = next(p for p in lista if p["id"] == pedido["pedido_id"])
    assert fila["items"] == [{"nombre": "Aros de Cebolla", "categoria": "Acompañamientos", "precio": 5500, "cantidad": 2}]
    assert fila["expira_en"]
    assert "cliente_correo" not in fila


# ---------- Expiración de pedidos ----------

def test_pedido_vencido_se_anula_y_devuelve_el_stock():
    antes = stock("Salsa BBQ")
    pedido = crear_pedido("cliente-d@test.cl", "Salsa BBQ", 3)
    assert stock("Salsa BBQ") == antes - 3

    envejecer(pedido["pedido_id"], 6)  # pasa el plazo de 5 minutos
    lista = orders.get("/api/orders/mis-pedidos", headers=usuario("cliente-d@test.cl")).json()["pedidos"]
    fila = next(p for p in lista if p["id"] == pedido["pedido_id"])
    assert fila["estado"] == "anulado"
    assert fila["motivo"] == "Tiempo de pago expirado"
    assert stock("Salsa BBQ") == antes


def test_pedido_dentro_del_plazo_sigue_pendiente_y_con_su_stock_reservado():
    antes = stock("Queso Cheddar")
    pedido = crear_pedido("cliente-e@test.cl", "Queso Cheddar", 1)
    envejecer(pedido["pedido_id"], 3)
    fila = next(p for p in orders.get("/api/orders/mis-pedidos", headers=usuario("cliente-e@test.cl")).json()["pedidos"]
                if p["id"] == pedido["pedido_id"])
    assert fila["estado"] == "pendiente_pago"
    assert stock("Queso Cheddar") == antes - 1


def test_no_se_puede_pagar_un_pedido_vencido():
    pedido = crear_pedido("cliente-f@test.cl")
    envejecer(pedido["pedido_id"], 6)
    r = orders.put(f"/api/orders/pedidos/{pedido['pedido_id']}/pagar",
                   headers={**usuario("cliente-f@test.cl"), **SECRETO_PAGOS},
                   json={"payment_id": "777001", "monto": pedido["total"]})
    assert r.status_code == 400
    assert "anulado" in r.json()["detail"]


# ---------- Reembolso (el cliente solicita, el staff resuelve) ----------

STAFF = usuario("staff@test.cl", "staff")


def solicitar(pedido_id, correo, motivo="Me equivoqué de pedido"):
    return orders.post(f"/api/orders/pedidos/{pedido_id}/reembolso", headers=usuario(correo), json={"motivo": motivo})


def resolver(pedido_id, accion="aprobar", nota=None, headers=STAFF):
    return orders.put(f"/api/orders/admin/pedidos/{pedido_id}/reembolso", headers=headers,
                      json={"accion": accion, "nota": nota})


def test_reembolso_aprobado_por_staff_devuelve_dinero_y_stock():
    antes = stock("Lata Sprite 350cc")
    pedido = crear_pedido("cliente-g@test.cl", "Lata Sprite 350cc", 2)
    pagar(pedido, "cliente-g@test.cl")
    assert stock("Lata Sprite 350cc") == antes - 2
    pid = pedido["pedido_id"]

    # Solo es una solicitud: no se devuelve nada todavía
    cuantos = len(reembolsos_pedidos)
    assert solicitar(pid, "cliente-g@test.cl").status_code == 200
    assert len(reembolsos_pedidos) == cuantos and stock("Lata Sprite 350cc") == antes - 2
    assert orders.get(f"/api/orders/pedidos/{pid}", headers=usuario("cliente-g@test.cl")).json()["estado"] == "pagado"

    r = resolver(pid, "aprobar")
    assert r.status_code == 200
    assert r.json()["estado"] == "reembolsado"
    assert reembolsos_pedidos[-1][0] == "/reembolsos"
    assert reembolsos_pedidos[-1][1]["monto"] == pedido["total"]
    assert stock("Lata Sprite 350cc") == antes

    detalle = orders.get(f"/api/orders/pedidos/{pid}", headers=usuario("cliente-g@test.cl")).json()
    assert detalle["estado"] == "reembolsado"
    # No se puede aprobar ni solicitar de nuevo
    assert resolver(pid, "aprobar").status_code == 400
    assert solicitar(pid, "cliente-g@test.cl", "Otra vez").status_code == 400


def test_si_mercado_pago_falla_el_pedido_sigue_pagado_y_la_solicitud_pendiente():
    pedido = crear_pedido("cliente-h@test.cl")
    pagar(pedido, "cliente-h@test.cl")
    pid = pedido["pedido_id"]
    solicitar(pid, "cliente-h@test.cl", "Prueba de fallo")
    falla_payments["activa"] = True
    try:
        r = resolver(pid, "aprobar")
    finally:
        falla_payments["activa"] = False
    assert r.status_code == 502
    detalle = orders.get(f"/api/orders/pedidos/{pid}", headers=usuario("cliente-h@test.cl")).json()
    assert detalle["estado"] == "pagado" and detalle["reembolso"]["estado"] == "pendiente"
    assert resolver(pid, "aprobar").status_code == 200  # reintento una vez que Mercado Pago responde


def test_no_se_solicita_reembolso_de_un_pedido_pendiente_ni_ajeno():
    pedido = crear_pedido("cliente-i@test.cl")
    assert solicitar(pedido["pedido_id"], "cliente-i@test.cl", "No pagado").status_code == 400
    assert solicitar(pedido["pedido_id"], "intruso@test.cl", "Intento ajeno").status_code == 403


# ---------- Reseñas ----------

def test_resenas_solo_de_pedidos_pagados_propios_y_una_por_pedido():
    pedido = crear_pedido("cliente-j@test.cl")
    cuerpo = {"pedido_id": pedido["pedido_id"], "calificacion": 5, "comentario": "Excelente"}

    assert orders.post("/api/orders/resenas", headers=usuario("cliente-j@test.cl"), json=cuerpo).status_code == 400  # sin pagar
    pagar(pedido, "cliente-j@test.cl")
    assert orders.post("/api/orders/resenas", headers=usuario("intruso@test.cl"), json=cuerpo).status_code == 403
    assert orders.post("/api/orders/resenas", headers=usuario("cliente-j@test.cl"), json=cuerpo).status_code == 200
    assert orders.post("/api/orders/resenas", headers=usuario("cliente-j@test.cl"), json=cuerpo).status_code == 409


def test_calificacion_fuera_de_rango_se_rechaza():
    pedido = crear_pedido("cliente-k@test.cl")
    pagar(pedido, "cliente-k@test.cl")
    for mala in (0, 6):
        r = orders.post("/api/orders/resenas", headers=usuario("cliente-k@test.cl"),
                        json={"pedido_id": pedido["pedido_id"], "calificacion": mala})
        assert r.status_code == 422


def test_lista_publica_de_resenas_no_expone_correos():
    pedido = crear_pedido("cliente-l@test.cl")
    pagar(pedido, "cliente-l@test.cl")
    orders.post("/api/orders/resenas", headers=usuario("cliente-l@test.cl"),
                json={"pedido_id": pedido["pedido_id"], "calificacion": 4, "comentario": "Muy rico"})
    datos = orders.get("/api/orders/resenas", headers=INTERNO).json()
    assert datos["total"] >= 1
    assert 1 <= datos["promedio"] <= 5
    assert any(r["autor"] == "Ana Pérez" and r["comentario"] == "Muy rico" for r in datos["resenas"])
    assert "@" not in str(datos)


# ---------- Alcance del rol staff ----------

def test_staff_lee_pedido_ajeno_pero_no_opera_sobre_el():
    pedido = crear_pedido("cliente-m@test.cl")
    pid = pedido["pedido_id"]
    staff = usuario("staff@test.cl", "staff")

    lectura = orders.get(f"/api/orders/pedidos/{pid}", headers=staff)
    assert lectura.status_code == 200
    assert lectura.json()["cliente_correo"] == "cliente-m@test.cl"

    # No puede anular, pagar, reembolsar ni reseñar un pedido que no es suyo
    assert orders.put(f"/api/orders/pedidos/{pid}/anular", headers=staff,
                      json={"motivo": "intento de staff"}).status_code == 403
    assert orders.put(f"/api/orders/pedidos/{pid}/pagar", headers={**staff, **SECRETO_PAGOS},
                      json={"payment_id": "880001", "monto": pedido["total"]}).status_code == 403
    pagar(pedido, "cliente-m@test.cl")
    assert orders.post(f"/api/orders/pedidos/{pid}/reembolso", headers=staff,
                       json={"motivo": "intento de staff"}).status_code == 403
    assert orders.post("/api/orders/resenas", headers=staff,
                       json={"pedido_id": pid, "calificacion": 5}).status_code == 403

    # El pedido quedó exactamente como lo dejó su dueño
    final = orders.get(f"/api/orders/pedidos/{pid}", headers=usuario("cliente-m@test.cl")).json()
    assert final["estado"] == "pagado"


def test_cliente_no_lee_pedido_ajeno_ni_puede_fingir_ser_staff():
    pedido = crear_pedido("cliente-n@test.cl")
    ruta = f"/api/orders/pedidos/{pedido['pedido_id']}"
    assert orders.get(ruta, headers=usuario("otro@test.cl", "cliente")).status_code == 403
    # Sin el secreto interno (es decir, sin pasar por el Gateway) el encabezado de rol no sirve
    falso = {"x-user-verified": "otro@test.cl", "x-user-rol": "staff"}
    assert orders.get(ruta, headers=falso).status_code == 403


# ---------- Reintento de pago (idempotencia) ----------

def test_reintento_del_mismo_pago_no_duplica_efectos():
    pedido = crear_pedido("cliente-o@test.cl")
    pid = pedido["pedido_id"]
    cuerpo = {"payment_id": "880100", "monto": pedido["total"]}
    cabeceras = {**usuario("cliente-o@test.cl"), **SECRETO_PAGOS}

    assert orders.put(f"/api/orders/pedidos/{pid}/pagar", headers=cabeceras, json=cuerpo).status_code == 200
    assert orders.put(f"/api/orders/pedidos/{pid}/pagar", headers=cabeceras, json=cuerpo).status_code == 200

    db = models_orders.SessionLocal()
    try:
        assert db.query(models_orders.PagoDB).filter(models_orders.PagoDB.pedido_id == pid).count() == 1
    finally:
        db.close()

    # El mismo comprobante no sirve para pagar otro pedido
    otro = crear_pedido("cliente-o@test.cl")
    r = orders.put(f"/api/orders/pedidos/{otro['pedido_id']}/pagar", headers=cabeceras, json=cuerpo)
    assert r.status_code == 400
