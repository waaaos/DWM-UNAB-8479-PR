import os
import uuid
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import FastAPI, HTTPException, Depends, Header, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from config import requerida
import models_clients as models
from models_clients import Base, engine, get_db, SessionLocal
from database import agregar_columna

Base.metadata.create_all(bind=engine)
agregar_columna(engine, "clientes", "rol", "VARCHAR", "'cliente'")  # bases creadas antes del rol staff

app = FastAPI(title="Auth & Clients Service - Big Bite")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
SECRET_KEY = requerida("SECRET_KEY")
INTERNAL_SECRET = requerida("INTERNAL_API_SECRET")


@app.middleware("http")
async def middleware_correlacion(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = req_id
    print(f"[AUTH-SERVICE][req_id={req_id}] {request.method} {request.url.path}")
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    return response


def crear_cuenta_staff():
    """Crea la cuenta de staff desde variables de entorno (nunca desde el registro público)."""
    correo = os.getenv("STAFF_EMAIL", "").strip()
    clave = os.getenv("STAFF_PASSWORD", "").strip()
    if not correo or not clave:
        print("[AUTH-SERVICE] STAFF_EMAIL/STAFF_PASSWORD no definidos: no se crea cuenta de staff.")
        return
    db = SessionLocal()
    try:
        cuenta = db.query(models.ClienteDB).filter(models.ClienteDB.correo == correo).first()
        if cuenta:
            cuenta.rol = "staff"  # la clave existente no se pisa
        else:
            db.add(models.ClienteDB(
                correo=correo,
                nombre="Staff Big Bite",
                password_hash=pwd_context.hash(clave),
                rol="staff"
            ))
        db.commit()
        print(f"[AUTH-SERVICE][PERSISTENCIA] Cuenta de staff lista: {correo}")
    finally:
        db.close()


crear_cuenta_staff()


def validar_origen_gateway(x_internal_secret: str = Header(None)):
    print("[AUTH-SERVICE][SEGURIDAD] Verificando secreto interno del API Gateway...")
    if x_internal_secret != INTERNAL_SECRET:
        print("[AUTH-SERVICE][BLOQUEADO] Secreto interno inválido o ausente. Acceso directo denegado.")
        raise HTTPException(status_code=403, detail="Acceso directo prohibido: Secreto interno inválido")
    print("[AUTH-SERVICE][SEGURIDAD] Secreto interno verificado correctamente.")


@app.post("/api/clients/register", dependencies=[Depends(validar_origen_gateway)])
def registrar_cliente(cliente: models.ClienteRegistro, db: Session = Depends(get_db)):
    print(f"[AUTH-SERVICE][PERSISTENCIA] Consultando disponibilidad de correo en BD: {cliente.correo}")
    if db.query(models.ClienteDB).filter(models.ClienteDB.correo == cliente.correo).first():
        raise HTTPException(status_code=400, detail="El correo ya está registrado")

    hashed_password = pwd_context.hash(cliente.password)
    nuevo_cliente = models.ClienteDB(
        correo=cliente.correo,
        nombre=cliente.nombre,
        password_hash=hashed_password,
        rol="cliente"  # el rol nunca viene del cliente
    )
    db.add(nuevo_cliente)
    # La dirección del registro pasa a ser el primer domicilio de entrega
    try:
        principal = models.DireccionNueva(
            etiqueta="Principal", direccion=cliente.direccion or "", comuna=cliente.comuna or "",
            provincia=cliente.provincia, region=cliente.region, telefono=cliente.telefono or "")
        db.add(models.DireccionDB(cliente_correo=cliente.correo, **principal.model_dump()))
    except ValidationError:
        pass  # registro sin datos de contacto completos: se agregan después desde el carrito
    db.commit()
    print(f"[AUTH-SERVICE][PERSISTENCIA] Nuevo usuario INSERTADO en tabla 'clientes': {cliente.correo}")
    return {"mensaje": "Registro exitoso", "status": "ok"}


@app.post("/api/clients/login", dependencies=[Depends(validar_origen_gateway)])
def login_cliente(credenciales: models.ClienteLogin, db: Session = Depends(get_db)):
    print(f"[AUTH-SERVICE] Solicitud de autenticación recibida para: {credenciales.correo}")
    print("[AUTH-SERVICE][PERSISTENCIA] Consultando credenciales en tabla 'clientes'...")
    cliente = db.query(models.ClienteDB).filter(models.ClienteDB.correo == credenciales.correo).first()

    if not cliente or not pwd_context.verify(credenciales.password, cliente.password_hash):
        print(f"[AUTH-SERVICE][DENEGADO] Credenciales inválidas para: {credenciales.correo}")
        raise HTTPException(status_code=401, detail="Credenciales inválidas")

    payload = {
        "sub": cliente.correo,
        "nombre": cliente.nombre,
        "rol": cliente.rol or "cliente",
        "exp": datetime.now(timezone.utc) + timedelta(hours=2)
    }
    token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")
    print(f"[AUTH-SERVICE][AUTORIZADO] Token JWT emitido exitosamente para: {cliente.correo}")
    return {"mensaje": "Login exitoso", "usuario": cliente.nombre, "rol": cliente.rol or "cliente", "token": token}


@app.get("/api/clients/me", dependencies=[Depends(validar_origen_gateway)])
def mi_perfil(x_user_verified: str = Header(None), db: Session = Depends(get_db)):
    cliente = db.query(models.ClienteDB).filter(models.ClienteDB.correo == x_user_verified).first()
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return {"nombre": cliente.nombre, "correo": cliente.correo, "rol": cliente.rol or "cliente"}  # nunca el hash


@app.get("/api/clients/verify")
def verificar_token(authorization: str = Header(None)):
    print("[AUTH-SERVICE] Petición de validación de token recibida desde API Gateway...")
    if not authorization or not authorization.startswith("Bearer "):
        print("[AUTH-SERVICE][DENEGADO] Token ausente o formato inválido.")
        raise HTTPException(status_code=401, detail="Token no proporcionado")

    token = authorization.split(" ")[1]
    try:
        datos = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        print(f"[AUTH-SERVICE][OK] Token válido. Usuario autenticado: {datos['sub']} (Rol: {datos['rol']})")
        return {"valid": True, "correo": datos["sub"], "rol": datos["rol"], "nombre": datos.get("nombre", "")}
    except jwt.ExpiredSignatureError:
        print("[AUTH-SERVICE][DENEGADO] Token expirado.")
        raise HTTPException(status_code=401, detail="Token expirado")
    except jwt.InvalidTokenError:
        print("[AUTH-SERVICE][DENEGADO] Firma de token inválida.")
        raise HTTPException(status_code=401, detail="Token inválido")


MAX_DIRECCIONES = 5


def direccion_json(d) -> dict:
    return {"id": d.id, "etiqueta": d.etiqueta or "", "direccion": d.direccion, "comuna": d.comuna,
            "provincia": d.provincia, "region": d.region, "telefono": d.telefono}


def exigir_usuario(x_user_verified: str):
    if not x_user_verified:
        raise HTTPException(status_code=401, detail="Usuario no identificado")


@app.get("/api/clients/direcciones", dependencies=[Depends(validar_origen_gateway)])
def listar_direcciones(x_user_verified: str = Header(None), db: Session = Depends(get_db)):
    exigir_usuario(x_user_verified)
    filas = db.query(models.DireccionDB).filter(
        models.DireccionDB.cliente_correo == x_user_verified).order_by(models.DireccionDB.id).all()
    return {"direcciones": [direccion_json(d) for d in filas]}


@app.post("/api/clients/direcciones", dependencies=[Depends(validar_origen_gateway)])
def agregar_direccion(nueva: models.DireccionNueva, x_user_verified: str = Header(None), db: Session = Depends(get_db)):
    exigir_usuario(x_user_verified)
    propias = db.query(models.DireccionDB).filter(models.DireccionDB.cliente_correo == x_user_verified).all()
    for d in propias:  # misma dirección y comuna: no se duplica
        if d.direccion.lower() == nueva.direccion.lower() and d.comuna.lower() == nueva.comuna.lower():
            return direccion_json(d)
    if len(propias) >= MAX_DIRECCIONES:
        raise HTTPException(status_code=400, detail=f"Puedes guardar hasta {MAX_DIRECCIONES} domicilios; elimina uno para agregar otro")
    d = models.DireccionDB(cliente_correo=x_user_verified, **nueva.model_dump())
    d.etiqueta = d.etiqueta or f"Domicilio {len(propias) + 1}"
    db.add(d)
    db.commit()
    db.refresh(d)
    return direccion_json(d)


@app.delete("/api/clients/direcciones/{direccion_id}", dependencies=[Depends(validar_origen_gateway)])
def eliminar_direccion(direccion_id: int, x_user_verified: str = Header(None), db: Session = Depends(get_db)):
    exigir_usuario(x_user_verified)
    d = db.query(models.DireccionDB).filter(
        models.DireccionDB.id == direccion_id, models.DireccionDB.cliente_correo == x_user_verified).first()
    if not d:  # inexistente o de otro cliente: misma respuesta
        raise HTTPException(status_code=404, detail="Domicilio no encontrado")
    db.delete(d)
    db.commit()
    return {"mensaje": "Domicilio eliminado", "id": direccion_id}
