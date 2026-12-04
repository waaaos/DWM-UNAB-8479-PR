import os
from dotenv import load_dotenv

load_dotenv()


def requerida(nombre: str) -> str:
    """Devuelve una variable de entorno obligatoria o detiene el servicio."""
    valor = os.getenv(nombre, "").strip()
    if not valor:
        raise RuntimeError(f"Falta la variable {nombre} en el archivo .env")
    return valor
