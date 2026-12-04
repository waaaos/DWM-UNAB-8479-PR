"""Contratos JSON compartidos entre servicios (no contienen persistencia)."""
from pydantic import BaseModel, Field


class ItemCarrito(BaseModel):
    nombre: str
    cantidad: int = Field(gt=0, le=50)
