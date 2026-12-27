"""Abre el archivo subido (imagen o PDF) y lo prepara para el modelo de visión."""
import base64
import io
import threading

import pypdfium2
from PIL import Image, ImageOps

from app.core.config import IMAGEN_MAX_LADO
from app.exceptions.comprobantes import ArchivoIlegibleException, TipoArchivoNoPermitidoException

EXTENSIONES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
               ".pdf": "application/pdf"}
# Solo se decodifican estos formatos, diga lo que diga el nombre: Pillow abre muchos más y cada uno es superficie de ataque.
FORMATOS = ("PNG", "JPEG", "WEBP")
# Un archivo de pocos bytes puede declarar miles de millones de píxeles (bomba de descompresión). 120 MP cubre
# las fotos de celular de 108 MP.
MAX_PIXELES = 120_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELES
_CANDADO_PDF = threading.Lock()  # PDFium no admite llamadas simultáneas y la API atiende con varios hilos


def extension(nombre: str) -> str:
    ext = "." + nombre.rsplit(".", 1)[-1].lower() if "." in nombre else ""
    if ext not in EXTENSIONES:
        raise TipoArchivoNoPermitidoException()
    return ext


def abrir(contenido: bytes, nombre: str) -> Image.Image:
    """Imagen RGB de la primera página (PDF) o de la foto, con la orientación EXIF aplicada."""
    ext = extension(nombre)
    if not contenido:
        raise ArchivoIlegibleException()
    try:
        return _abrir_pdf(contenido) if ext == ".pdf" else _abrir_imagen(contenido)
    except ArchivoIlegibleException:
        raise
    except Image.DecompressionBombError as e:
        raise _demasiados_pixeles() from e
    except Exception as e:  # los decodificadores fallan con muchos tipos (OSError, SyntaxError, ValueError...)
        raise ArchivoIlegibleException() from e


def _abrir_imagen(contenido: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(contenido), formats=FORMATOS)  # solo lee la cabecera
    if img.width * img.height > MAX_PIXELES:
        raise _demasiados_pixeles()
    img = ImageOps.exif_transpose(img)
    img.load()
    return img.convert("RGB")


def _abrir_pdf(contenido: bytes) -> Image.Image:
    with _CANDADO_PDF:
        pdf = pypdfium2.PdfDocument(contenido)
        try:
            if len(pdf) == 0:
                raise ArchivoIlegibleException()
            pagina = pdf[0]
            # Directo al tamaño que verá el modelo: una página enorme no se renderiza a su tamaño real.
            img = pagina.render(scale=IMAGEN_MAX_LADO / max(pagina.get_size())).to_pil().convert("RGB")
            img.info["paginas"] = len(pdf)  # solo se lee la primera: extraccion avisa si hay más
            return img
        finally:
            pdf.close()


def _demasiados_pixeles() -> ArchivoIlegibleException:
    return ArchivoIlegibleException(f"La imagen tiene demasiados píxeles (máximo {MAX_PIXELES // 1_000_000} megapíxeles).")


def para_modelo(img: Image.Image, max_lado: int | None = None) -> str:
    """Reduce al tamaño máximo (sin agrandar) y codifica en PNG base64."""
    max_lado = max_lado or IMAGEN_MAX_LADO
    img = img.copy()
    img.thumbnail((max_lado, max_lado), Image.LANCZOS)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG", optimize=True)
    return base64.b64encode(buffer.getvalue()).decode()
