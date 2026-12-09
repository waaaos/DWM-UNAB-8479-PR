from typing import List, Literal, Optional
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from pydantic import BaseModel, Field, model_validator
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
    tipo_entrega = Column(String, default="retiro")  # retiro | domicilio
    direccion = Column(String, nullable=True)  # solo si es domicilio
    telefono = Column(String, nullable=True)  # contacto del repartidor (solo domicilio)
    estado_entrega = Column(String, nullable=True)  # preparando | en_camino | entregado (NULL hasta pagar)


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


# Flujo de la entrega: cada estado solo puede avanzar a los de su lista
TRANSICIONES_ENTREGA = {
    "domicilio": {"preparando": ["en_camino"], "en_camino": ["entregado"], "entregado": []},
    "retiro": {"preparando": ["entregado"], "entregado": []},  # sin reparto no hay 'en camino'
}


class ReembolsoDB(Base):
    """Solicitud de reembolso del cliente; el staff la aprueba (se devuelve el dinero) o la rechaza."""
    __tablename__ = "reembolsos"
    pedido_id = Column(String, ForeignKey("pedidos.id"), primary_key=True)  # una solicitud vigente por pedido
    estado = Column(String)  # pendiente | aprobado | rechazado
    motivo = Column(String)  # lo que escribe el cliente
    nota_staff = Column(String, nullable=True)  # respuesta del staff (obligatoria al rechazar)
    solicitado_en = Column(DateTime)
    resuelto_en = Column(DateTime, nullable=True)
    resuelto_por = Column(String, nullable=True)


class PedidoWeb(BaseModel):
    # El precio y el total NO se reciben: se calculan desde la tabla productos
    items: List[ItemCarrito] = Field(min_length=1)
    tipo_entrega: Literal["retiro", "domicilio"] = "retiro"
    direccion: Optional[str] = Field(default=None, max_length=200)
    telefono: Optional[str] = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def validar_domicilio(self):
        if self.tipo_entrega == "domicilio":
            self.direccion = (self.direccion or "").strip()
            self.telefono = (self.telefono or "").strip()
            if len(self.direccion) < 5:
                raise ValueError("Indica la dirección de entrega")
            if len(self.telefono) < 8:
                raise ValueError("Indica un teléfono de contacto")
        else:  # retiro en local: no se guarda dirección
            self.direccion = self.telefono = None
        return self


class CambioEstadoEntrega(BaseModel):
    estado: Literal["en_camino", "entregado"]


class ResolucionReembolso(BaseModel):
    accion: Literal["aprobar", "rechazar"]
    nota: Optional[str] = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def exigir_nota_al_rechazar(self):
        self.nota = (self.nota or "").strip() or None
        if self.accion == "rechazar" and (not self.nota or len(self.nota) < 3):
            raise ValueError("Indica el motivo del rechazo para que el cliente lo vea")
        return self


class RegistroPago(BaseModel):
    payment_id: str
    monto: int


class Anulacion(BaseModel):
    motivo: str = Field(min_length=3, max_length=300)


class ResenaNueva(BaseModel):
    pedido_id: str
    calificacion: int = Field(ge=1, le=5)
    comentario: str = Field(default="", max_length=300)
