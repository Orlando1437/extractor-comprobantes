"""Comprobantes: cargar un archivo (extraer + validar + guardar), listar, corregir, aprobar y exportar."""
import csv
import hashlib
import io
import threading
from datetime import date
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.clients.ollama import OllamaClient
from app.core.config import ARCHIVOS_DIR, ARCHIVOS_MAX_MB
from app.exceptions.comprobantes import (
    ArchivoMuyGrandeException,
    ComprobanteAnuladoException,
    ComprobanteDuplicadoException,
    ComprobanteNotFoundException,
)
from app.models.comprobante import Comprobante
from app.models.correccion import Correccion
from app.schemas.comprobante import ComprobanteDetalle, ComprobanteOut, Datos
from app.services import extraccion, imagen, normalizacion, validacion

COLUMNAS_CSV = ["id", "estado", "tipo", "serie", "numero", "fecha_emision", "fecha_vencimiento", "emisor_ruc",
                "emisor_razon_social", "cliente_documento", "cliente_nombre", "moneda", "op_gravada", "igv", "total",
                "observaciones", "archivo"]


# Archivos que se están leyendo ahora (huella → evento). n8n revisa la carpeta cada minuto y un lote tarda más:
# la ejecución siguiente vuelve a mandar los mismos archivos. Sin esto, el modelo leía dos veces cada uno
# (el doble de GPU, cada lote más lento, más reenvíos). La API corre en un solo proceso: basta un candado.
_EN_PROCESO: dict[str, threading.Event] = {}
_CANDADO_PROCESO = threading.Lock()
ESPERA_MAX_SEGUNDOS = 300


def crear(db: Session, ollama: OllamaClient, contenido: bytes, nombre: str,
          verificador: OllamaClient | None = None) -> dict:
    nombre = normalizacion.limpiar(nombre)
    ext = imagen.extension(nombre)
    if len(contenido) > ARCHIVOS_MAX_MB * 1024 * 1024:
        raise ArchivoMuyGrandeException()
    huella = hashlib.sha256(contenido).hexdigest()
    _rechazar_duplicado(db, huella)
    db.commit()  # devuelve la conexión al pool: la lectura tarda segundos y las agotaría

    with _CANDADO_PROCESO:
        en_curso = _EN_PROCESO.get(huella)
        if en_curso is None:
            _EN_PROCESO[huella] = threading.Event()
    if en_curso is not None:
        # El mismo archivo ya se está leyendo: se espera y se responde como duplicado del que se guarde.
        en_curso.wait(ESPERA_MAX_SEGUNDOS)
        _rechazar_duplicado(db, huella)
        db.commit()
        return crear(db, ollama, contenido, nombre, verificador)  # la otra lectura falló: se intenta de nuevo
    try:
        return _leer_y_guardar(db, ollama, contenido, nombre, ext, huella, verificador)
    finally:
        with _CANDADO_PROCESO:
            _EN_PROCESO.pop(huella).set()


def _leer_y_guardar(db: Session, ollama: OllamaClient, contenido: bytes, nombre: str, ext: str, huella: str,
                    verificador: OllamaClient | None) -> dict:
    img = imagen.abrir(contenido, nombre)
    r = extraccion.extraer(img, ollama, verificador)  # lo lento (el modelo) va antes de tocar la base

    ARCHIVOS_DIR.mkdir(parents=True, exist_ok=True)
    (ARCHIVOS_DIR / f"{huella}{ext}").write_bytes(contenido)
    comprobante = Comprobante(
        archivo_nombre=nombre[:255], archivo_sha256=huella, archivo_extension=ext,
        datos_modelo=r["datos_modelo"], modelo=r["modelo"], segundos=r["segundos"],
    )
    _aplicar(comprobante, r["datos"], r["observaciones"])
    db.add(comprobante)
    try:
        db.commit()
    except IntegrityError:  # el mismo archivo llegó dos veces a la vez y la otra petición guardó primero
        db.rollback()
        _rechazar_duplicado(db, huella)
        raise
    return detalle(db, comprobante.id)


def listar(db: Session, estado: str | None, buscar: str | None, limit: int, offset: int) -> tuple[list[dict], int]:
    filtros = []
    if estado:
        filtros.append(Comprobante.estado == estado)
    else:
        filtros.append(Comprobante.estado != "ANULADO")
    if buscar:
        # "%" y "_" se buscan como texto, no como comodines.
        literal = normalizacion.limpiar(buscar).strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        columnas = (Comprobante.serie, Comprobante.numero, Comprobante.emisor_ruc,
                    Comprobante.emisor_razon_social, Comprobante.archivo_nombre)
        filtros.append(or_(*(c.ilike(f"%{literal}%", escape="\\") for c in columnas)))
    total = db.scalar(select(func.count(Comprobante.id)).where(*filtros))
    filas = db.scalars(
        select(Comprobante).where(*filtros).order_by(Comprobante.creado_en.desc(), Comprobante.id.desc())
        .limit(limit).offset(offset)
    ).all()
    return [_resumen(c) for c in filas], total


def obtener(db: Session, id_comprobante: int) -> Comprobante:
    comprobante = db.scalar(
        select(Comprobante).where(Comprobante.id == id_comprobante).options(selectinload(Comprobante.correcciones))
    )
    if comprobante is None:
        raise ComprobanteNotFoundException(id_comprobante)
    return comprobante


def detalle(db: Session, id_comprobante: int) -> dict:
    c = obtener(db, id_comprobante)
    return ComprobanteDetalle.model_validate(
        {**_resumen(c), "datos": c.datos, "datos_modelo": c.datos_modelo, "observaciones": c.observaciones,
         "correcciones": c.correcciones, "modelo": c.modelo, "segundos": c.segundos, "actualizado_en": c.actualizado_en}
    ).model_dump(mode="json")


def corregir(db: Session, id_comprobante: int, nuevos: Datos) -> dict:
    """Guarda lo que corrigió una persona, campo por campo, y vuelve a validar."""
    c = obtener(db, id_comprobante)
    if c.estado == "ANULADO":
        raise ComprobanteAnuladoException(id_comprobante)
    datos = normalizacion.normalizar(normalizacion.limpiar(nuevos.model_dump()))
    for campo, valor in datos.items():
        anterior = c.datos.get(campo)
        if valor != anterior:
            c.correcciones.append(Correccion(campo=campo, valor_anterior=anterior, valor_nuevo=valor))
    _aplicar(c, datos, validacion.validar(datos))
    db.commit()
    return detalle(db, id_comprobante)


def cambiar_estado(db: Session, id_comprobante: int, estado: str) -> dict:
    c = obtener(db, id_comprobante)
    if estado == "REVISAR":  # vuelve a la bandeja automática: VALIDADO si todo cuadra, REVISAR si no
        estado = "REVISAR" if c.observaciones else "VALIDADO"
    c.estado = estado
    db.commit()
    return detalle(db, id_comprobante)


def resumen(db: Session) -> dict:
    por_estado = dict(db.execute(select(Comprobante.estado, func.count()).group_by(Comprobante.estado)).all())
    totales = db.execute(
        select(Comprobante.moneda, func.sum(Comprobante.total))
        .where(Comprobante.estado.in_(("VALIDADO", "APROBADO")), Comprobante.moneda.is_not(None))
        .group_by(Comprobante.moneda)
    ).all()
    return {"por_estado": {e: por_estado.get(e, 0) for e in ("VALIDADO", "REVISAR", "APROBADO", "ANULADO")},
            "total_aceptado": {m: float(t or 0) for m, t in totales}}


def exportar_csv(db: Session, estado: str | None) -> str:
    # Solo las columnas que van al CSV: cargar los objetos completos (con `datos_modelo`) triplicaba el tiempo.
    consulta = select(Comprobante.id, Comprobante.estado, Comprobante.datos, Comprobante.observaciones,
                      Comprobante.archivo_nombre).order_by(Comprobante.id)
    consulta = consulta.where(Comprobante.estado == estado) if estado else consulta.where(Comprobante.estado != "ANULADO")
    salida = io.StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(COLUMNAS_CSV)
    for c in db.execute(consulta):
        d = c.datos
        fila = [c.id, c.estado, *(d.get(k) for k in COLUMNAS_CSV[2:15]),
                "; ".join(o["mensaje"] for o in c.observaciones), c.archivo_nombre]
        escritor.writerow([_celda(v) for v in fila])
    return salida.getvalue()


def ruta_archivo(c: Comprobante):
    return ARCHIVOS_DIR / f"{c.archivo_sha256}{c.archivo_extension}"


# --- internos ----------------------------------------------------------------------------------

def _rechazar_duplicado(db: Session, huella: str) -> None:
    existente = db.execute(select(Comprobante.id, Comprobante.estado).where(Comprobante.archivo_sha256 == huella)).first()
    if existente:
        raise ComprobanteDuplicadoException(existente.id, existente.estado)


def _celda(valor):
    """Excel ejecuta como fórmula un texto que empiece así; el apóstrofo lo deja como texto."""
    if isinstance(valor, str) and valor.startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        return "'" + valor
    return valor


def _aplicar(c: Comprobante, datos: dict, observaciones: list[dict]) -> None:
    c.datos = datos
    c.observaciones = observaciones
    if c.estado not in ("APROBADO",):  # una aprobación humana no la cambia una corrección posterior
        c.estado = "REVISAR" if observaciones else "VALIDADO"
    c.tipo = datos.get("tipo")
    c.serie = (datos.get("serie") or "")[:10] or None  # columnas para buscar: recortadas; `datos` guarda el valor completo
    c.numero = (datos.get("numero") or "")[:10] or None
    try:
        c.fecha_emision = date.fromisoformat(datos["fecha_emision"]) if datos.get("fecha_emision") else None
    except ValueError:
        c.fecha_emision = None
    c.emisor_ruc = (datos.get("emisor_ruc") or "")[:11] or None
    c.emisor_razon_social = (datos.get("emisor_razon_social") or "")[:200] or None
    c.moneda = datos.get("moneda")
    total = datos.get("total")
    # Un total leído que no cabe en la columna queda solo en `datos` (y las reglas lo mandan a revisión).
    c.total = Decimal(str(total)) if total is not None and abs(total) < 1e12 else None


def _resumen(c: Comprobante) -> dict:
    return ComprobanteOut.model_validate(
        {"id": c.id, "archivo_nombre": c.archivo_nombre, "estado": c.estado, "tipo": c.tipo, "serie": c.serie,
         "numero": c.numero, "fecha_emision": c.fecha_emision, "emisor_ruc": c.emisor_ruc,
         "emisor_razon_social": c.emisor_razon_social, "moneda": c.moneda, "total": c.total,
         "total_observaciones": len(c.observaciones or []), "creado_en": c.creado_en}
    ).model_dump(mode="json")
