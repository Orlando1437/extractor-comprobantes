from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, DateTime, Float, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.correccion import Correccion

ESTADOS = ("VALIDADO", "REVISAR", "APROBADO", "ANULADO")


class Comprobante(Base):
    """Un archivo subido y lo extraído de él.

    `datos_modelo` es lo que respondió el modelo (no cambia nunca); `datos` es el valor vigente,
    que una persona puede corregir. Las columnas sueltas (serie, total...) copian `datos` para
    poder buscar y ordenar.
    """

    __tablename__ = "comprobantes"
    __table_args__ = (CheckConstraint(f"estado IN {ESTADOS}", name="estado"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    archivo_nombre: Mapped[str] = mapped_column(String(255))
    archivo_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    archivo_extension: Mapped[str] = mapped_column(String(5))
    estado: Mapped[str] = mapped_column(String(10), index=True)

    tipo: Mapped[str | None] = mapped_column(String(10))
    serie: Mapped[str | None] = mapped_column(String(10))
    numero: Mapped[str | None] = mapped_column(String(10))
    fecha_emision: Mapped[date | None] = mapped_column(Date)
    emisor_ruc: Mapped[str | None] = mapped_column(String(11), index=True)
    emisor_razon_social: Mapped[str | None] = mapped_column(String(200))
    moneda: Mapped[str | None] = mapped_column(String(3))
    total: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))

    datos: Mapped[dict] = mapped_column(JSONB)
    datos_modelo: Mapped[dict] = mapped_column(JSONB)
    observaciones: Mapped[list] = mapped_column(JSONB)
    modelo: Mapped[str] = mapped_column(String(60))
    segundos: Mapped[float] = mapped_column(Float)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    correcciones: Mapped[list["Correccion"]] = relationship(
        back_populates="comprobante", order_by="Correccion.id"
    )
