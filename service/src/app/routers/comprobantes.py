import io
from typing import Annotated

from fastapi import APIRouter, Depends, File, Path, Query, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.clients.ollama import OllamaClient
from app.core.config import ARCHIVOS_MAX_MB
from app.core.responses import ApiResponse, ok
from app.dependencies.database import get_db
from app.dependencies.servicios import get_ollama, get_verificador
from app.exceptions.comprobantes import ImagenNoDisponibleException
from app.models.comprobante import ESTADOS
from app.schemas.comprobante import CorreccionIn, EstadoUpdate
from app.services import comprobante_service, imagen
from app.utils.pagination import PaginationParams, paginated_result

router = APIRouter(prefix="/api/comprobantes", tags=["Comprobantes"])
IdComprobante = Annotated[int, Path(ge=1, le=2_147_483_647)]  # rango de la columna id
FiltroEstado = Query(None, pattern="^(" + "|".join(ESTADOS) + ")$", description="Sin filtro: todos menos los anulados")


@router.post("", response_model=ApiResponse, status_code=201, summary="Cargar un comprobante",
             description="Imagen (.png, .jpg, .webp) o PDF. Extrae los datos con el modelo de visión, los valida "
                         "y los guarda: VALIDADO si todo cuadra, REVISAR si alguna regla falla. Tarda unos segundos.")
def crear(
    archivo: UploadFile = File(...),
    db: Session = Depends(get_db),
    ollama: OllamaClient = Depends(get_ollama),
    verificador: OllamaClient | None = Depends(get_verificador),
):
    # Un byte más del máximo basta para rechazarlo sin cargar en memoria un archivo enorme.
    contenido = archivo.file.read(int(ARCHIVOS_MAX_MB * 1024 * 1024) + 1)
    datos = comprobante_service.crear(db, ollama, contenido, archivo.filename or "archivo", verificador)
    mensaje = "Comprobante validado" if datos["estado"] == "VALIDADO" else "Comprobante cargado: requiere revisión"
    return ok(datos, mensaje)


@router.get("", response_model=ApiResponse, summary="Listar comprobantes")
def listar(estado: str | None = FiltroEstado, buscar: str | None = Query(None, max_length=100),
           pag: PaginationParams = Depends(), db: Session = Depends(get_db)):
    items, total = comprobante_service.listar(db, estado, buscar, pag.limit, pag.offset)
    return ok(paginated_result(items, total, pag.limit, pag.offset))


@router.get("/resumen", response_model=ApiResponse, summary="Cantidad por estado y total aceptado por moneda")
def resumen(db: Session = Depends(get_db)):
    return ok(comprobante_service.resumen(db))


@router.get("/exportar", summary="Exportar a CSV", response_class=Response,
            responses={200: {"content": {"text/csv": {}}}})
def exportar(estado: str | None = FiltroEstado, db: Session = Depends(get_db)):
    contenido = comprobante_service.exportar_csv(db, estado)
    # De una sola vez: StreamingResponse sobre BytesIO enviaba el CSV línea por línea (varias veces más lento).
    return Response(("\ufeff" + contenido).encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="comprobantes.csv"'})


@router.get("/{id_comprobante}", response_model=ApiResponse, summary="Ver comprobante",
            description="Datos vigentes, lo que respondió el modelo, observaciones y correcciones.")
def obtener(id_comprobante: IdComprobante, db: Session = Depends(get_db)):
    return ok(comprobante_service.detalle(db, id_comprobante))


@router.get("/{id_comprobante}/imagen", summary="Imagen del comprobante",
            description="El archivo original si es imagen; la primera página en PNG si es PDF.",
            responses={200: {"content": {"image/png": {}, "image/jpeg": {}}}})
def ver_imagen(id_comprobante: IdComprobante, db: Session = Depends(get_db)):
    c = comprobante_service.obtener(db, id_comprobante)
    ruta = comprobante_service.ruta_archivo(c)
    if not ruta.is_file():
        raise ImagenNoDisponibleException(c.id)
    cabeceras = {"X-Content-Type-Options": "nosniff"}
    if c.archivo_extension != ".pdf":
        return FileResponse(ruta, media_type=imagen.EXTENSIONES[c.archivo_extension], headers=cabeceras)
    buffer = io.BytesIO()
    imagen.abrir(ruta.read_bytes(), ruta.name).save(buffer, format="PNG")
    return Response(buffer.getvalue(), media_type="image/png", headers=cabeceras)


@router.patch("/{id_comprobante}", response_model=ApiResponse, summary="Corregir datos",
              description="Reemplaza los datos, guarda cada campo cambiado como corrección y vuelve a validar.")
def corregir(id_comprobante: IdComprobante, cuerpo: CorreccionIn, db: Session = Depends(get_db)):
    return ok(comprobante_service.corregir(db, id_comprobante, cuerpo.datos), "Comprobante corregido")


@router.patch("/{id_comprobante}/estado", response_model=ApiResponse, summary="Aprobar, anular o devolver a revisión",
              description="No hay DELETE: un comprobante descartado se anula.")
def cambiar_estado(id_comprobante: IdComprobante, cuerpo: EstadoUpdate, db: Session = Depends(get_db)):
    mensajes = {"APROBADO": "Comprobante aprobado", "ANULADO": "Comprobante anulado", "REVISAR": "Comprobante reactivado"}
    return ok(comprobante_service.cambiar_estado(db, id_comprobante, cuerpo.estado), mensajes[cuerpo.estado])
