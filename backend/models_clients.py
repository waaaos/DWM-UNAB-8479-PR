from sqlalchemy import Column, String
from pydantic import BaseModel
from database import crear_bd

Base, engine, SessionLocal, get_db = crear_bd("CLIENTS_DATABASE_URL", "clients.db")


class ClienteDB(Base):
    __tablename__ = "clientes"
    correo = Column(String, primary_key=True, index=True)
    nombre = Column(String)
    password_hash = Column(String) # Solo se guarda el hash adaptativo
    rol = Column(String, default="cliente")  # cliente | staff


class ClienteRegistro(BaseModel):
    nombre: str
    correo: str
    password: str
    # (Agrega los demás campos: direccion, comuna, telefono, etc.)


class ClienteLogin(BaseModel):
    correo: str
    password: str
