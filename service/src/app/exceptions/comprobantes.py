from app.core.config import ARCHIVOS_MAX_MB
from app.exceptions.base import AppException


class ComprobanteNotFoundException(AppException):
    http_status = 404
    codigo = "comprobante-no-encontrado"
    titulo = "Comprobante no encontrado"

    def __init__(self, id_comprobante: int):
        super().__init__(f"El comprobante {id_comprobante} no existe.")


class TipoArchivoNoPermitidoException(AppException):
    http_status = 415
    codigo = "tipo-de-archivo-no-permitido"
    titulo = "Tipo de archivo no permitido"
    mensaje = "Solo se aceptan imágenes (.png, .jpg, .jpeg, .webp) y PDF."


class ArchivoMuyGrandeException(AppException):
    http_status = 413
    codigo = "archivo-muy-grande"
    titulo = "Archivo muy grande"
    mensaje = f"El archivo supera el máximo de {ARCHIVOS_MAX_MB:g} MB."


class ArchivoIlegibleException(AppException):
    http_status = 422
    codigo = "archivo-ilegible"
    titulo = "Archivo ilegible"
    mensaje = "No se pudo abrir el archivo: está vacío, dañado o protegido con contraseña."


class ImagenNoDisponibleException(AppException):
    http_status = 404
    codigo = "imagen-no-disponible"
    titulo = "Imagen no disponible"

    def __init__(self, id_comprobante: int):
        super().__init__(f"El archivo del comprobante {id_comprobante} ya no está guardado en el servidor.")


class ComprobanteDuplicadoException(AppException):
    http_status = 409
    codigo = "comprobante-duplicado"
    titulo = "Comprobante duplicado"

    def __init__(self, id_comprobante: int, estado: str):
        super().__init__(f"Este archivo ya se cargó como el comprobante {id_comprobante}.",
                         {"id_comprobante": id_comprobante, "estado": estado})


class ComprobanteAnuladoException(AppException):
    http_status = 409
    codigo = "comprobante-anulado"
    titulo = "Comprobante anulado"

    def __init__(self, id_comprobante: int):
        super().__init__(f"El comprobante {id_comprobante} está anulado: reactívalo para corregirlo.")
