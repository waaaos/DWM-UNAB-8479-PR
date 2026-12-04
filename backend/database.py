import os
from sqlalchemy import create_engine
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
