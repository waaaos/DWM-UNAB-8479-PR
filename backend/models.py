from sqlalchemy import Column, Integer, String, Float, ForeignKey
from pydantic import BaseModel, Field
from typing import List, Optional
from database import Base

# --- MODELOS ORM (Base de Datos) ---
class ClienteDB(Base):
    __tablename__ = "clientes"
    correo = Column(String, primary_key=True, index=True)
    nombre = Column(String)
    password_hash = Column(String) # Solo se guarda el hash adaptativo

class ProductoDB(Base):
    __tablename__ = "productos"
    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String, index=True)
    precio = Column(Integer)
    categoria = Column(String)

class PedidoDB(Base):
    __tablename__ = "pedidos"
    id = Column(String, primary_key=True, index=True)
    cliente_correo = Column(String, ForeignKey("clientes.correo"))
    total = Column(Integer)
    estado = Column(String)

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

# --- ESQUEMAS PYDANTIC (Entrada/Salida) ---
class ClienteRegistro(BaseModel):
    nombre: str
    correo: str
    password: str
    # (Agrega los demás campos: direccion, comuna, telefono, etc.)

class ClienteLogin(BaseModel):
    correo: str
    password: str

class ItemCarrito(BaseModel):
    nombre: str
    cantidad: int = Field(gt=0, le=50)

class PedidoWeb(BaseModel):
    # El precio y el total NO se reciben: se calculan desde la tabla productos
    items: List[ItemCarrito] = Field(min_length=1)

class RegistroPago(BaseModel):
    payment_id: str
    monto: int

class Anulacion(BaseModel):
    motivo: str = Field(min_length=3, max_length=300)
