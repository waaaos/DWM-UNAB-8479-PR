from typing import List
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from pydantic import BaseModel, Field
from database import crear_bd
from schemas import ItemCarrito

Base, engine, SessionLocal, get_db = crear_bd("ORDERS_DATABASE_URL", "orders.db")


class PedidoDB(Base):
    __tablename__ = "pedidos"
    id = Column(String, primary_key=True, index=True)
    cliente_correo = Column(String, index=True)  # identidad verificada por Auth
    total = Column(Integer)
    estado = Column(String)  # pendiente_pago | pagado | anulado | reembolsado
    creado_en = Column(DateTime)  # UTC; de aquí sale el plazo de pago


class PedidoItemDB(Base):
    __tablename__ = "pedido_items"
    id = Column(Integer, primary_key=True)
    pedido_id = Column(String, ForeignKey("pedidos.id"), index=True)
    nombre = Column(String)
    categoria = Column(String)
    precio = Column(Integer)
    cantidad = Column(Integer)


class PagoDB(Base):
    __tablename__ = "pagos"
    payment_id = Column(String, primary_key=True)
    pedido_id = Column(String, ForeignKey("pedidos.id"), index=True)
    monto = Column(Integer)


class AnulacionDB(Base):
    __tablename__ = "anulaciones"
    pedido_id = Column(String, ForeignKey("pedidos.id"), primary_key=True)
    motivo = Column(String)


class ResenaDB(Base):
    __tablename__ = "resenas"
    pedido_id = Column(String, ForeignKey("pedidos.id"), primary_key=True)  # una reseña por pedido
    cliente_correo = Column(String, index=True)
    autor = Column(String)
    calificacion = Column(Integer)
    comentario = Column(String)
    creado_en = Column(DateTime)


class PedidoWeb(BaseModel):
    # El precio y el total NO se reciben: se calculan desde la tabla productos
    items: List[ItemCarrito] = Field(min_length=1)


class RegistroPago(BaseModel):
    payment_id: str
    monto: int


class Anulacion(BaseModel):
    motivo: str = Field(min_length=3, max_length=300)


class ResenaNueva(BaseModel):
    pedido_id: str
    calificacion: int = Field(ge=1, le=5)
    comentario: str = Field(default="", max_length=300)
