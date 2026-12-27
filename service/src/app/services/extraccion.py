"""De la imagen al comprobante: modelo de visión → normalización → validación.

No usa la base de datos: lo usan la API (comprobante_service) y las evals (evals/evaluar.py).
"""
import time

from PIL import Image

from app.clients.ollama import OllamaClient
from app.core.config import IMAGEN_MAX_LADO
from app.services import imagen, normalizacion, prompts, validacion

CAMPOS = ["tipo", "serie", "numero", "fecha_emision", "fecha_vencimiento", "emisor_ruc", "emisor_razon_social",
          "cliente_documento", "cliente_nombre", "moneda", "op_gravada", "igv", "total"]
CAMPOS_ITEM = ["descripcion", "cantidad", "valor_unitario", "importe"]
NOMBRES = {"tipo": "tipo", "serie": "serie", "numero": "número", "fecha_emision": "fecha de emisión",
           "fecha_vencimiento": "fecha de vencimiento", "emisor_ruc": "RUC del emisor",
           "emisor_razon_social": "razón social del emisor", "cliente_documento": "documento del cliente",
           "cliente_nombre": "nombre del cliente", "moneda": "moneda", "op_gravada": "op. gravada", "igv": "IGV",
           "total": "total", "items": "cantidad de ítems", "descripcion": "descripción", "cantidad": "cantidad",
           "valor_unitario": "valor unitario", "importe": "importe"}
# Una imagen más ancha que alta (1.25×) o un PDF de varias páginas puede traer más de un comprobante: solo se lee uno.
PROPORCION_APAISADA = 1.25


def legible(campo: str) -> str:
    """"items.3.descripcion" → "ítem 3 (descripción)"; "emisor_ruc" → "RUC del emisor".

    Los ítems se numeran desde 1, igual que en las reglas de `validacion` y en la pantalla.
    """
    partes = campo.split(".")
    if len(partes) == 3 and partes[0] == "items" and partes[1].isdigit():
        return f"ítem {int(partes[1])} ({NOMBRES.get(partes[2], partes[2])})"
    return NOMBRES.get(campo, campo)


def _avisos_de_formato(img: Image.Image) -> list[dict]:
    avisos = []
    paginas = img.info.get("paginas", 1)
    if paginas > 1:
        avisos.append({"campo": "archivo", "codigo": "varias-paginas",
                       "mensaje": f"El PDF tiene {paginas} páginas y solo se leyó la primera. Revisa si hay otro "
                                  "comprobante o una continuación."})
    if img.width > img.height * PROPORCION_APAISADA:
        avisos.append({"campo": "archivo", "codigo": "imagen-apaisada",
                       "mensaje": "La imagen es más ancha que alta: puede estar girada o traer más de un comprobante. "
                                  "Revísala."})
    return avisos


def _leer(ollama: OllamaClient, img_b64: str) -> tuple[dict, dict]:
    crudo = normalizacion.limpiar(ollama.extraer_json(prompts.INSTRUCCIONES, [img_b64], prompts.ESQUEMA))
    return crudo, normalizacion.normalizar(crudo)


def _igual(campo: str, a, b) -> bool:
    if campo == "numero":  # "00062809" y "62809" son el mismo correlativo
        return str(a or "").lstrip("0") == str(b or "").lstrip("0")
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 0.005
    if isinstance(a, str) or isinstance(b, str):
        return normalizacion.comparable(str(a or "")) == normalizacion.comparable(str(b or ""))
    return a == b


def diferencias(a: dict, b: dict) -> list[str]:
    """Campos en que dos lecturas del mismo comprobante no coinciden (los textos se comparan sin tildes ni puntos)."""
    distintos = [c for c in CAMPOS if not _igual(c, a.get(c), b.get(c))]
    items_a, items_b = a.get("items") or [], b.get("items") or []
    if len(items_a) != len(items_b):
        return distintos + ["items"]
    for i, (x, y) in enumerate(zip(items_a, items_b), 1):  # desde 1, como validacion y la pantalla
        distintos += [f"items.{i}.{c}" for c in CAMPOS_ITEM if not _igual(c, x.get(c), y.get(c))]
    return distintos


def extraer(img: Image.Image, ollama: OllamaClient, verificador: OllamaClient | None = None) -> dict:
    """Devuelve {"datos", "datos_modelo", "observaciones", "segundos", "modelo", "lecturas"}.

    `verificador`: otro modelo para la segunda lectura (ver COMO-FUNCIONA.md, "Segunda lectura").
    """
    inicio = time.monotonic()
    img_b64 = imagen.para_modelo(img, IMAGEN_MAX_LADO)
    crudo, datos = _leer(ollama, img_b64)
    observaciones = _avisos_de_formato(img) + validacion.validar(datos)
    lecturas = 1
    # Solo vale la pena confirmar lo que se validaría solo: lo que ya va a REVISAR lo verá una persona.
    if verificador is not None and not observaciones:
        _, otra = _leer(verificador, img_b64)
        lecturas = 2
        distintos = diferencias(datos, otra)
        if distintos:
            campo = ".".join(distintos[0].split(".")[:2])  # "items.3", como las reglas de ítems
            observaciones.append({
                "campo": campo,
                "codigo": "lecturas-distintas",
                "mensaje": "Dos lecturas de la imagen no coinciden en: " + ", ".join(legible(c) for c in distintos[:5])
                           + ". Revísalo con la imagen.",
            })
    return {
        "datos": datos,
        "datos_modelo": crudo,
        "observaciones": observaciones,
        "segundos": round(time.monotonic() - inicio, 2),
        "modelo": ollama.modelo if lecturas == 1 else f"{ollama.modelo} + {verificador.modelo}"[:60],
        "lecturas": lecturas,
    }
