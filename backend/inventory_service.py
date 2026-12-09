import uuid
from fastapi import FastAPI, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session
from config import requerida
import models_inventory as models
from models_inventory import Base, engine, get_db

Base.metadata.create_all(bind=engine)
app = FastAPI(title="Inventory Service - Big Bite")

INVENTORY_SECRET = requerida("INVENTORY_SECRET")


@app.middleware("http")
async def middleware_correlacion(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = req_id
    print(f"[INVENTORY][req_id={req_id}] {request.method} {request.url.path}")
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    return response


def solo_orders(x_inventory_secret: str = Header(None)):
    # Secreto que solo conocen Orders e Inventory; el Gateway no lo reenvía
    if x_inventory_secret != INVENTORY_SECRET:
        raise HTTPException(status_code=403, detail="Operación reservada al servicio de pedidos")


def detalle(reservas):
    return {"items": [
        {"nombre": r.nombre, "categoria": r.categoria, "precio": r.precio, "cantidad": r.cantidad}
        for r in reservas
    ]}


@app.get("/api/inventory/productos")
def consultar_catalogo(db: Session = Depends(get_db)):
    stock = {s.nombre: s.cantidad for s in db.query(models.StockDB).all()}
    return {"productos": [
        {"id": p.id, "nombre": p.nombre, "precio": p.precio, "stock": stock.get(p.nombre, 0)}
        for p in db.query(models.ProductoDB).all()
    ]}


@app.post("/api/inventory/reservas", dependencies=[Depends(solo_orders)])
def reservar(solicitud: models.SolicitudReserva, request: Request, db: Session = Depends(get_db)):
    req_id = getattr(request.state, "request_id", "")
    previas = db.query(models.ReservaDB).filter(models.ReservaDB.pedido_id == solicitud.pedido_id).all()
    if previas:  # idempotencia: repetir la solicitud no descuenta dos veces
        return detalle(previas)

    nuevas = []
    for item in solicitud.items:
        producto = db.query(models.ProductoDB).filter(models.ProductoDB.nombre == item.nombre).first()
        if not producto:
            db.rollback()
            raise HTTPException(status_code=400, detail=f"Producto no existe: {item.nombre}")

        # Descuento condicional en una sola sentencia: evita vender más de lo disponible
        descontadas = db.query(models.StockDB).filter(
            models.StockDB.nombre == item.nombre,
            models.StockDB.cantidad >= item.cantidad
        ).update({models.StockDB.cantidad: models.StockDB.cantidad - item.cantidad},
                 synchronize_session=False)
        if not descontadas:
            db.rollback()  # no queda ninguna reserva parcial
            raise HTTPException(status_code=409, detail=f"Sin stock suficiente de {item.nombre}")

        reserva = models.ReservaDB(
            pedido_id=solicitud.pedido_id, nombre=producto.nombre, categoria=producto.categoria,
            precio=producto.precio, cantidad=item.cantidad, estado="activa")
        db.add(reserva)
        nuevas.append(reserva)

    respuesta = detalle(nuevas)
    db.commit()
    print(f"[INVENTORY][req_id={req_id}] Stock reservado para pedido {solicitud.pedido_id}")
    return respuesta


@app.post("/api/inventory/reservas/{pedido_id}/liberar", dependencies=[Depends(solo_orders)])
def liberar(pedido_id: str, request: Request, db: Session = Depends(get_db)):
    req_id = getattr(request.state, "request_id", "")
    ids = [r.id for r in db.query(models.ReservaDB).filter(models.ReservaDB.pedido_id == pedido_id)]
    liberadas = 0
    for reserva_id in ids:
        # Solo la transición activa -> liberada devuelve stock (una única vez)
        cambio = db.query(models.ReservaDB).filter(
            models.ReservaDB.id == reserva_id, models.ReservaDB.estado == "activa"
        ).update({models.ReservaDB.estado: "liberada"}, synchronize_session=False)
        if cambio:
            r = db.get(models.ReservaDB, reserva_id)
            db.query(models.StockDB).filter(models.StockDB.nombre == r.nombre).update(
                {models.StockDB.cantidad: models.StockDB.cantidad + r.cantidad},
                synchronize_session=False)
            liberadas += 1
    db.commit()
    print(f"[INVENTORY][req_id={req_id}] Reservas liberadas para pedido {pedido_id}: {liberadas}")
    return {"liberadas": liberadas}
