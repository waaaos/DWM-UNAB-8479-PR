from typing import Optional
from sqlalchemy import Column, Integer, String
from pydantic import BaseModel, ConfigDict, Field
from database import crear_bd

Base, engine, SessionLocal, get_db = crear_bd("CLIENTS_DATABASE_URL", "clients.db")


class ClienteDB(Base):
    __tablename__ = "clientes"
    correo = Column(String, primary_key=True, index=True)
    nombre = Column(String)
    password_hash = Column(String) # Solo se guarda el hash adaptativo
    rol = Column(String, default="cliente")  # cliente | staff


class DireccionDB(Base):
    """Libreta de domicilios de un cliente (la primera sale del registro)."""
    __tablename__ = "direcciones"
    id = Column(Integer, primary_key=True)
    cliente_correo = Column(String, index=True)
    etiqueta = Column(String)  # "Principal", "Casa", "Trabajo"...
    direccion = Column(String)
    comuna = Column(String)
    provincia = Column(String, nullable=True)
    region = Column(String, nullable=True)
    telefono = Column(String)


class ClienteRegistro(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    nombre: str
    correo: str
    password: str
    # Datos de contacto del registro: opcionales para no romper clientes antiguos del API
    direccion: Optional[str] = Field(default=None, max_length=200)
    comuna: Optional[str] = Field(default=None, max_length=80)
    provincia: Optional[str] = Field(default=None, max_length=80)
    region: Optional[str] = Field(default=None, max_length=80)
    telefono: Optional[str] = Field(default=None, max_length=20)


class DireccionNueva(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    etiqueta: str = Field(default="", max_length=40)
    direccion: str = Field(min_length=5, max_length=200)
    comuna: str = Field(min_length=2, max_length=80)
    provincia: Optional[str] = Field(default=None, max_length=80)
    region: Optional[str] = Field(default=None, max_length=80)
    telefono: str = Field(min_length=8, max_length=20)


class ClienteLogin(BaseModel):
    correo: str
    password: str
