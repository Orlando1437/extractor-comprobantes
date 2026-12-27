from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.comprobante import Comprobante


class Correccion(Base):
    """Un campo que una persona cambió: sirve de historial y para medir qué lee mal el modelo."""

    __tablename__ = "correcciones"

    id: Mapped[int] = mapped_column(primary_key=True)
    id_comprobante: Mapped[int] = mapped_column(ForeignKey("comprobantes.id"), index=True)
    campo: Mapped[str] = mapped_column(String(60))
    valor_anterior: Mapped[object | None] = mapped_column(JSONB)
    valor_nuevo: Mapped[object | None] = mapped_column(JSONB)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    comprobante: Mapped["Comprobante"] = relationship(back_populates="correcciones")
