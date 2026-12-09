import os
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv

load_dotenv()


def crear_bd(variable: str, archivo: str):
    """Crea una base de datos propia para un servicio."""
    url = os.getenv(variable, f"sqlite:///./{archivo}")
    engine = create_engine(url, connect_args={"check_same_thread": False})
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    return declarative_base(), engine, SessionLocal, get_db


def agregar_columna(engine, tabla: str, columna: str, tipo: str, valor_inicial: str = None):
    """Migración mínima: agrega una columna a una tabla existente si aún no está."""
    columnas = {c["name"] for c in inspect(engine).get_columns(tabla)}
    if columna in columnas:
        return
    with engine.begin() as conexion:
        conexion.execute(text(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}"))
        if valor_inicial is not None:
            conexion.execute(text(f"UPDATE {tabla} SET {columna} = {valor_inicial} WHERE {columna} IS NULL"))
