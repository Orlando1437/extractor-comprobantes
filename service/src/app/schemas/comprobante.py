from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Item(BaseModel):
    descripcion: str | None = None
    cantidad: float | None = None
    valor_unitario: float | None = None
    importe: float | None = None


class Datos(BaseModel):
    """Datos de un comprobante tal como se guardaron.

    Sin límites a propósito: lo que leyó mal el modelo (un texto repetido, 150 ítems) tiene que poder
    mostrarse para corregirlo. Los límites de lo que envía una persona están en `DatosIn`.
    """

    tipo: Literal["FACTURA", "BOLETA"] | None = None
    serie: str | None = None
    numero: str | None = None
    fecha_emision: str | None = Field(None, description="AAAA-MM-DD")
    fecha_vencimiento: str | None = Field(None, description="AAAA-MM-DD")
    emisor_ruc: str | None = None
    emisor_razon_social: str | None = None
    cliente_documento: str | None = None
    cliente_nombre: str | None = None
    moneda: Literal["PEN", "USD"] | None = None
    items: list[Item] = Field(default_factory=list)
    op_gravada: float | None = None
    igv: float | None = None
    total: float | None = None


MONTO_MAXIMO = 999_999_999_999  # cabe en la columna total (NUMERIC(14,2))
Monto = Annotated[float | None, Field(ge=0, le=MONTO_MAXIMO, allow_inf_nan=False)]
TextoCorto = Annotated[str | None, Field(max_length=40)]
TextoLargo = Annotated[str | None, Field(max_length=200)]


class ItemIn(Item):
    model_config = ConfigDict(extra="forbid")

    descripcion: str | None = Field(None, max_length=300)
    cantidad: Monto = None
    valor_unitario: Monto = None
    importe: Monto = None


class DatosIn(Datos):
    """Datos corregidos por una persona. Los largos son holgados: un RUC de 12 dígitos se guarda y la
    validación lo marca (no es un error de la petición)."""

    model_config = ConfigDict(extra="forbid")

    serie: TextoCorto = None
    numero: TextoCorto = None
    fecha_emision: TextoCorto = Field(None, description="AAAA-MM-DD")
    fecha_vencimiento: TextoCorto = Field(None, description="AAAA-MM-DD")
    emisor_ruc: TextoCorto = None
    emisor_razon_social: TextoLargo = None
    cliente_documento: TextoCorto = None
    cliente_nombre: TextoLargo = None
    items: list[ItemIn] = Field(default_factory=list, max_length=100)
    op_gravada: Monto = None
    igv: Monto = None
    total: Monto = None


class Observacion(BaseModel):
    campo: str
    codigo: str
    mensaje: str


class CorreccionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    datos: DatosIn


class EstadoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: Literal["APROBADO", "ANULADO", "REVISAR"] = Field(
        description="APROBADO: una persona lo da por bueno · ANULADO: se descarta · REVISAR: vuelve a la bandeja"
    )


class ComprobanteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    archivo_nombre: str
    estado: str
    tipo: str | None
    serie: str | None
    numero: str | None
    fecha_emision: date | None
    emisor_ruc: str | None
    emisor_razon_social: str | None
    moneda: str | None
    total: Decimal | None
    total_observaciones: int
    creado_en: datetime


class CorreccionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    campo: str
    valor_anterior: object | None
    valor_nuevo: object | None
    creado_en: datetime


class ComprobanteDetalle(ComprobanteOut):
    datos: Datos
    datos_modelo: dict
    observaciones: list[Observacion]
    correcciones: list[CorreccionOut]
    modelo: str
    segundos: float
    actualizado_en: datetime
