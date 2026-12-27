"""Segunda lectura: otro modelo confirma lo que se validaría solo."""
import json

from app.services import extraccion, imagen
from tests.conftest import OllamaSimulado, lectura


def _preparar(muestra, primera: dict, segunda: dict | None = None):
    contenido, nombre, _ = muestra
    ollama, verificador = OllamaSimulado(), OllamaSimulado()
    ollama.respuesta = primera
    verificador.modelo = "verificador-simulado"
    if segunda is not None:
        verificador.respuesta = segunda
    return ollama, verificador, imagen.abrir(contenido, nombre)


def _copia(d: dict) -> dict:
    return json.loads(json.dumps(d))


def test_sin_verificador_lee_una_vez(muestras):
    ollama, _, img = _preparar(muestras["correcto"], lectura(muestras["correcto"][2]))
    r = extraccion.extraer(img, ollama)
    assert r["observaciones"] == [] and r["lecturas"] == 1 and r["modelo"] == "modelo-simulado"


def test_segunda_lectura_igual_confirma(muestras):
    leido = lectura(muestras["correcto"][2])
    otra = _copia(leido)
    otra["emisor_razon_social"] = otra["emisor_razon_social"].replace(".", "")  # "S.A.C." = "SAC"
    otra["numero"] = otra["numero"].lstrip("0") or "0"  # "00062809" = "62809"
    otra["total"] = float(otra["total"])
    ollama, verificador, img = _preparar(muestras["correcto"], leido, otra)
    r = extraccion.extraer(img, ollama, verificador)
    assert r["observaciones"] == [] and r["lecturas"] == 2
    assert r["modelo"] == "modelo-simulado + verificador-simulado"
    assert ollama.llamadas[0]["imagenes"] == verificador.llamadas[0]["imagenes"]  # la misma imagen


def test_segunda_lectura_distinta_manda_a_revisar(muestras):
    leido = lectura(muestras["correcto"][2])
    otra = _copia(leido)
    otra["items"][0]["descripcion"] += " X"
    ollama, verificador, img = _preparar(muestras["correcto"], leido, otra)
    r = extraccion.extraer(img, ollama, verificador)
    assert [o["codigo"] for o in r["observaciones"]] == ["lecturas-distintas"]
    assert r["observaciones"][0]["campo"] == "items.1"  # desde 1, como las reglas
    assert "ítem 1 (descripción)" in r["observaciones"][0]["mensaje"]
    assert r["datos"]["items"][0]["descripcion"] == leido["items"][0]["descripcion"]  # se queda la primera


def test_lo_que_ya_va_a_revisar_no_se_lee_dos_veces(muestras):
    m = muestras["inconsistente"]
    ollama, verificador, img = _preparar(m, lectura(m[2]))
    r = extraccion.extraer(img, ollama, verificador)
    assert r["observaciones"] and r["lecturas"] == 1 and verificador.llamadas == []


def test_diferencias_compara_numeros_y_montos_sin_formato():
    a = {"numero": "00012345", "total": 118.0, "items": [{"descripcion": "Tóner", "importe": 100.0}]}
    b = {"numero": "12345", "total": 118.004, "items": [{"descripcion": "TONER", "importe": 100}]}
    assert extraccion.diferencias(a, b) == []
    assert extraccion.diferencias(a, {**b, "numero": "12346"}) == ["numero"]
    assert extraccion.diferencias(a, {**b, "items": []}) == ["items"]
    otro_item = {**b, "items": [{"descripcion": "Papel", "importe": 100}]}
    assert extraccion.diferencias(a, otro_item) == ["items.1.descripcion"]


def test_nombres_legibles():
    assert extraccion.legible("items.3.descripcion") == "ítem 3 (descripción)"
    assert extraccion.legible("emisor_ruc") == "RUC del emisor"
    assert extraccion.legible("items") == "cantidad de ítems"


def test_imagen_apaisada_va_a_revisar_sin_segunda_lectura(muestras):
    from PIL import Image
    contenido, nombre, esperado = muestras["correcto"]
    pagina = imagen.abrir(contenido, nombre)
    doble = Image.new("RGB", (pagina.width * 2, pagina.height), "white")
    doble.paste(pagina, (0, 0))
    ollama, verificador, _ = _preparar(muestras["correcto"], lectura(esperado))
    r = extraccion.extraer(doble, ollama, verificador)
    assert [o["codigo"] for o in r["observaciones"]] == ["imagen-apaisada"] and verificador.llamadas == []


def test_pdf_de_varias_paginas_va_a_revisar(muestras):
    import io
    import pypdfium2
    contenido, nombre, esperado = muestras["pdf"]
    doc = pypdfium2.PdfDocument(contenido)
    doc.import_pages(pypdfium2.PdfDocument(contenido))  # segunda página
    salida = io.BytesIO()
    doc.save(salida)
    img = imagen.abrir(salida.getvalue(), "dos.pdf")
    assert img.info["paginas"] == 2
    ollama, _, _ = _preparar(muestras["pdf"], lectura(esperado))
    r = extraccion.extraer(img, ollama)
    assert [o["codigo"] for o in r["observaciones"]] == ["varias-paginas"]


def test_pdf_de_una_pagina_no_avisa(muestras):
    contenido, nombre, esperado = muestras["pdf"]
    img = imagen.abrir(contenido, nombre)
    ollama, _, _ = _preparar(muestras["pdf"], lectura(esperado))
    assert extraccion.extraer(img, ollama)["observaciones"] == []
