"""Pruebas de la libreta de domicilios: registro con dirección, agregar, duplicados, límite y aislamiento."""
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
os.environ["STAFF_EMAIL"] = "staff@test.cl"  # igual que test_staff_*: el servicio de clientes se importa una sola vez
os.environ["STAFF_PASSWORD"] = "clave-staff-de-prueba"

from fastapi.testclient import TestClient
from clients_service import app

clientes = TestClient(app)
INTERNO = {"x-internal-secret": os.environ["INTERNAL_API_SECRET"]}
CASA = {"direccion": "Av. Siempre Viva 742", "comuna": "Springfield", "telefono": "+56912345678"}


def como(correo):
    return {**INTERNO, "x-user-verified": correo}


def registrar(correo, **extra):
    r = clientes.post("/api/clients/register", headers=INTERNO,
                      json={"nombre": "Ana", "correo": correo, "password": "clave123", **extra})
    assert r.status_code == 200, r.text


def listar(correo):
    return clientes.get("/api/clients/direcciones", headers=como(correo)).json()["direcciones"]


def test_registro_con_direccion_crea_el_domicilio_principal():
    registrar("a1@test.cl", **CASA, provincia="Prov", region="Reg")
    d = listar("a1@test.cl")
    assert len(d) == 1 and d[0]["etiqueta"] == "Principal"
    assert d[0]["direccion"] == CASA["direccion"] and d[0]["comuna"] == "Springfield"
    assert d[0]["provincia"] == "Prov" and d[0]["telefono"] == CASA["telefono"]


def test_registro_sin_direccion_sigue_funcionando_y_no_deja_domicilios():
    registrar("a2@test.cl")
    assert listar("a2@test.cl") == []


def test_agregar_otro_domicilio():
    registrar("a3@test.cl", **CASA)
    r = clientes.post("/api/clients/direcciones", headers=como("a3@test.cl"),
                      json={"etiqueta": "Trabajo", "direccion": "Calle Falsa 123", "comuna": "Shelbyville", "telefono": "987654321"})
    assert r.status_code == 200
    assert [d["etiqueta"] for d in listar("a3@test.cl")] == ["Principal", "Trabajo"]


def test_domicilio_repetido_no_se_duplica():
    registrar("a4@test.cl", **CASA)
    r = clientes.post("/api/clients/direcciones", headers=como("a4@test.cl"),
                      json={"direccion": "av. siempre viva 742", "comuna": "SPRINGFIELD", "telefono": "11112222"})
    assert r.status_code == 200
    assert len(listar("a4@test.cl")) == 1


def test_validaciones_y_limite():
    registrar("a5@test.cl")
    h = como("a5@test.cl")
    assert clientes.post("/api/clients/direcciones", headers=h, json={"direccion": "x", "comuna": "Y", "telefono": "1"}).status_code == 422
    for i in range(5):
        assert clientes.post("/api/clients/direcciones", headers=h,
                             json={"direccion": f"Calle Larga {i}00", "comuna": "Maipú", "telefono": "12345678"}).status_code == 200
    assert clientes.post("/api/clients/direcciones", headers=h,
                         json={"direccion": "Una más 999", "comuna": "Maipú", "telefono": "12345678"}).status_code == 400


def test_cada_cliente_ve_y_borra_solo_lo_suyo():
    registrar("a6@test.cl", **CASA)
    registrar("a7@test.cl", **CASA)
    ajena = listar("a6@test.cl")[0]["id"]
    assert clientes.delete(f"/api/clients/direcciones/{ajena}", headers=como("a7@test.cl")).status_code == 404
    assert len(listar("a6@test.cl")) == 1
    assert clientes.delete(f"/api/clients/direcciones/{ajena}", headers=como("a6@test.cl")).status_code == 200
    assert listar("a6@test.cl") == []


def test_sin_secreto_interno_o_sin_usuario_no_hay_acceso():
    assert clientes.get("/api/clients/direcciones", headers={"x-user-verified": "a@a.cl"}).status_code == 403
    assert clientes.get("/api/clients/direcciones", headers=INTERNO).status_code == 401
