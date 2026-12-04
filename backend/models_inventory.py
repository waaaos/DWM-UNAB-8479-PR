from typing import List
from sqlalchemy import Column, Integer, String
from pydantic import BaseModel, Field
from database import crear_bd
from schemas import ItemCarrito

Base, engine, SessionLocal, get_db = crear_bd("INVENTORY_DATABASE_URL", "inventory.db")


class ProductoDB(Base):
    __tablename__ = "productos"
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, index=True)
    precio = Column(Integer)
    categoria = Column(String)


class StockDB(Base):
    __tablename__ = "stock"
    nombre = Column(String, primary_key=True)
    cantidad = Column(Integer, nullable=False)


class ReservaDB(Base):
    __tablename__ = "reservas"
    id = Column(Integer, primary_key=True)
    pedido_id = Column(String, index=True)
    nombre = Column(String)
    categoria = Column(String)
    precio = Column(Integer)
    cantidad = Column(Integer)
    estado = Column(String)  # activa | liberada


class SolicitudReserva(BaseModel):
    pedido_id: str
    items: List[ItemCarrito] = Field(min_length=1)
