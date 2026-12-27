"""Entradas hostiles a la API: archivos, nombres, parámetros y cuerpos. Con Ollama simulado (sin GPU).

Regla general: lo que manda el cliente nunca debe producir un error 500 ni filtrar detalles internos.
"""
import copy
import csv
import hashlib
import io
import struct
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pypdfium2
import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import ARCHIVOS_DIR
from app.services import comprobante_service, imagen, validacion
from tests.conftest import lectura

URL = "/api/comprobantes"


def subir(client, nombre: str, contenido: bytes):
    return client.post(URL, files={"archivo": (nombre, contenido)})


def codigo(r) -> str:
    return r.json()["type"].rsplit("#", 1)[-1]


def png(ancho: int = 20, alto: int = 20) -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", (ancho, alto), "white").save(salida, "PNG")
    return salida.getvalue()


def png_declarado(ancho: int, alto: int) -> bytes:
    """PNG de pocos bytes cuya cabecera declara ancho × alto píxeles (bomba de descompresión)."""
    def trozo(tipo: bytes, datos: bytes) -> bytes:
        return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))

    cabecera = struct.pack(">IIBBBBB", ancho, alto, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", cabecera) + trozo(b"IDAT", zlib.compress(b"\x00" * 1000))
            + trozo(b"IEND", b""))


def pdf(paginas: list[tuple[int, int]]) -> bytes:
    documento = pypdfium2.PdfDocument.new()
    for ancho, alto in paginas:
        documento.new_page(ancho, alto)
    salida = io.BytesIO()
    documento.save(salida)
    return salida.getvalue()


# PDF de una página cifrado (RC4, contraseña de usuario no vacía): sin la contraseña no se puede abrir.
def pdf_con_contrasena() -> bytes:
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>",
        b"<< /Filter /Standard /V 1 /R 2 /P -4 /O <" + b"11" * 32 + b"> /U <" + b"22" * 32 + b"> >>",
    ]
    cuerpo, posiciones = b"%PDF-1.4\n", []
    for i, obj in enumerate(objetos, 1):
        posiciones.append(len(cuerpo))
        cuerpo += b"%d 0 obj\n%s\nendobj\n" % (i, obj)
    xref = b"xref\n0 %d\n0000000000 65535 f \n" % (len(objetos) + 1)
    xref += b"".join(b"%010d 00000 n \n" % p for p in posiciones)
    cola = b"trailer\n<< /Size %d /Root 1 0 R /Encrypt 4 0 R /ID [<00> <00>] >>\nstartxref\n%d\n%%%%EOF" % (
        len(objetos) + 1, len(cuerpo))
    return cuerpo + xref + cola


# --- archivos ----------------------------------------------------------------------------------

@pytest.mark.parametrize("lado", [12_000, 30_000])  # la primera Pillow solo la avisa; la segunda la rechaza
def test_bomba_de_descompresion(client, ollama, lado):
    contenido = png_declarado(lado, lado)
    assert len(contenido) < 1000
    r = subir(client, "bomba.png", contenido)
    assert r.status_code == 422 and codigo(r) == "archivo-ilegible"
    assert "megapíxeles" in r.json()["detail"] and ollama.llamadas == []


def test_pdf_de_pagina_gigante_se_renderiza_al_tamano_del_modelo():
    img = imagen.abrir(pdf([(14_400, 14_400)]), "a.pdf")
    assert max(img.size) <= imagen.IMAGEN_MAX_LADO + 1


@pytest.mark.parametrize("contenido", [
    b"%PDF-1.7\nesto no es un pdf",
    b"",
    b"MZ\x90\x00\x03\x00\x00\x00" + b"\x00" * 200,  # cabecera de un ejecutable
    b"#!/bin/sh\nrm -rf /\n",
])
@pytest.mark.parametrize("nombre", ["a.pdf", "a.png", "a.jpg", "a.webp"])
def test_contenido_que_no_es_lo_que_dice(client, nombre, contenido):
    r = subir(client, nombre, contenido)
    assert r.status_code == 422 and codigo(r) == "archivo-ilegible"


def test_pdf_con_contrasena(client):
    r = subir(client, "a.pdf", pdf_con_contrasena())
    assert r.status_code == 422 and codigo(r) == "archivo-ilegible"


def test_pdf_de_muchas_paginas_solo_lee_la_primera():
    img = imagen.abrir(pdf([(100, 200)] + [(500, 500)] * 300), "a.pdf")
    assert img.height == 2 * img.width


@pytest.mark.parametrize("formato", ["TIFF", "BMP", "GIF"])
def test_solo_se_decodifican_los_formatos_permitidos(client, formato):
    salida = io.BytesIO()
    Image.new("RGB", (10, 10)).save(salida, formato)
    r = subir(client, "a.png", salida.getvalue())
    assert r.status_code == 422 and codigo(r) == "archivo-ilegible"


@pytest.mark.parametrize("nombre,error", [("a.png", SyntaxError), ("a.png", ValueError), ("a.png", EOFError)])
def test_cualquier_fallo_del_decodificador_es_archivo_ilegible(client, monkeypatch, nombre, error):
    def falla(*a, **k):
        raise error("roto")

    monkeypatch.setattr(imagen.Image, "open", falla)
    r = subir(client, nombre, b"x")
    assert r.status_code == 422 and codigo(r) == "archivo-ilegible"


def test_pdf_en_paralelo(muestras):
    """PDFium no admite llamadas simultáneas: sin candado fallaban PDF correctos."""
    contenido = muestras["pdf"][0]
    with ThreadPoolExecutor(32) as hilos:
        tamanos = set(hilos.map(lambda _: imagen.abrir(contenido, "a.pdf").size, range(600)))
    assert len(tamanos) == 1


# --- nombres de archivo --------------------------------------------------------------------------

@pytest.mark.parametrize("nombre", [
    "../../etc/passwd.png",
    "..\\..\\windows\\win.png",
    "/etc/cron.d/x.png",
    "C:\\Windows\\x.png",
    "a" * 300 + ".png",
    "factura 🧾 ñandú.png",
    "<script>alert(1)</script>.png",
    "'; DROP TABLE comprobantes; --.png",
])
def test_el_nombre_nunca_se_usa_en_una_ruta(client, ollama, muestras, nombre):
    contenido = png(31, 37)
    ollama.respuesta = lectura(muestras["correcto"][2])
    antes = set(ARCHIVOS_DIR.rglob("*")) if ARCHIVOS_DIR.exists() else set()
    r = subir(client, nombre, contenido)
    assert r.status_code == 201, r.text
    huella = hashlib.sha256(contenido).hexdigest()
    assert set(ARCHIVOS_DIR.rglob("*")) - antes <= {ARCHIVOS_DIR / f"{huella}.png"}
    assert len(r.json()["data"]["archivo_nombre"]) <= 255
    assert client.get(f"{URL}/{r.json()['data']['id']}/imagen").content == contenido
    assert client.get(f"{URL}/exportar").status_code == 200


def test_nombre_con_byte_nulo(client, ollama, muestras):
    ollama.respuesta = lectura(muestras["correcto"][2])
    cuerpo = (b'--X\r\nContent-Disposition: form-data; name="archivo"; filename="a\x00b.png"\r\n\r\n'
              + png(33, 33) + b"\r\n--X--\r\n")
    r = client.post(URL, content=cuerpo, headers={"Content-Type": "multipart/form-data; boundary=X"})
    assert r.status_code == 201, r.text
    assert r.json()["data"]["archivo_nombre"] == "ab.png"


# --- lo que "lee" el modelo (el contenido del comprobante lo controla quien lo envía) --------------

@pytest.mark.parametrize("cambios", [
    {"emisor_razon_social": "R" * 500},
    {"cliente_nombre": "C" * 500},
    {"serie": "F" * 100, "numero": "1" * 100, "emisor_ruc": "2" * 100, "cliente_documento": "1" * 100},
    {"fecha_emision": "ayer " * 50},
    {"items": [{"descripcion": "d" * 1000, "cantidad": 1, "valor_unitario": 1, "importe": 1}]},
    {"items": [{"descripcion": "x", "cantidad": 1, "valor_unitario": 1, "importe": 1}] * 150},
    {"items": 5},
    {"total": 1e20, "op_gravada": -1e20, "igv": 1e300},
    {"total": float("inf"), "igv": float("nan"), "op_gravada": 10 ** 400},
    {"total": "9" * 400},
    {"emisor_razon_social": "ACME\x00 SAC", "cliente_nombre": "a\ud800b"},
])
def test_lectura_hostil_se_guarda_y_se_puede_abrir(cargar, muestras, client, cambios):
    leido = {**lectura(muestras["correcto"][2]), **cambios}
    r = cargar(muestras["correcto"], leido)
    assert r.status_code == 201, r.text
    assert r.json()["data"]["estado"] == "REVISAR" or "emisor_razon_social" in cambios or "cliente_nombre" in cambios
    assert client.get(f"{URL}/{r.json()['data']['id']}").status_code == 200
    assert client.get(URL).status_code == 200
    assert client.get(f"{URL}/resumen").status_code == 200
    assert client.get(f"{URL}/exportar").status_code == 200


def test_vencimiento_el_29_de_febrero():
    observaciones = validacion.validar({"fecha_emision": None, "fecha_vencimiento": "2028-03-01"}, hoy=date(2028, 2, 29))
    assert "fecha_vencimiento" not in {o["campo"] for o in observaciones}


# --- búsqueda, filtros y paginación --------------------------------------------------------------

INYECCIONES = ["' OR 1=1 --", "'; DROP TABLE comprobantes; --", "1' UNION SELECT NULL--", "\\", "%' --", "a\x00b"]


@pytest.mark.parametrize("texto", INYECCIONES + ["%", "_", "%%%"])
def test_inyeccion_en_buscar(cargar, muestras, client, texto):
    cargar(muestras["correcto"])
    r = client.get(URL, params={"buscar": texto})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["total"] == 0
    assert client.get(URL).json()["data"]["total"] == 1


@pytest.mark.parametrize("ruta", [URL, f"{URL}/exportar"])
@pytest.mark.parametrize("texto", INYECCIONES)
def test_inyeccion_en_estado(client, ruta, texto):
    r = client.get(ruta, params={"estado": texto})
    assert r.status_code == 422 and codigo(r) == "datos-invalidos"


@pytest.mark.parametrize("parametros", [
    {"limit": 0}, {"limit": -1}, {"limit": 201}, {"limit": "x"}, {"offset": -1}, {"offset": 10 ** 30},
    {"buscar": "a" * 101},
])
def test_parametros_fuera_de_rango(client, parametros):
    r = client.get(URL, params=parametros)
    assert r.status_code == 422 and codigo(r) == "datos-invalidos"


@pytest.mark.parametrize("id_", [-1, 0, 2 ** 31, 10 ** 30])
@pytest.mark.parametrize("metodo,sufijo,cuerpo", [
    ("GET", "", None), ("GET", "/imagen", None), ("PATCH", "", {"datos": {}}),
    ("PATCH", "/estado", {"estado": "ANULADO"}),
])
def test_ids_fuera_de_rango(client, id_, metodo, sufijo, cuerpo):
    r = client.request(metodo, f"{URL}/{id_}{sufijo}", json=cuerpo)
    assert r.status_code == 422 and codigo(r) == "datos-invalidos"


# --- correcciones --------------------------------------------------------------------------------

@pytest.fixture
def cargado(cargar, muestras) -> dict:
    return cargar(muestras["correcto"]).json()["data"]


ITEM = {"descripcion": "x", "cantidad": 1, "valor_unitario": 1, "importe": 1}


@pytest.mark.parametrize("cambios", [
    {"total": -1}, {"igv": -0.01}, {"op_gravada": 1e20}, {"total": "Infinity"}, {"total": "NaN"},
    {"items": [ITEM] * 101},
    {"items": [{**ITEM, "cantidad": -1}]},
    {"items": [{**ITEM, "importe": 1e300}]},
    {"items": [{**ITEM, "descripcion": "d" * 301}]},
    {"items": [{**ITEM, "extra": 1}]},
    {"emisor_razon_social": "R" * 100_000},
    {"fecha_emision": "1" * 100_000},
    {"estado": "APROBADO"},
    {"tipo": "OTRO"},
])
def test_correccion_con_datos_no_permitidos(client, cargado, cambios):
    datos = {**copy.deepcopy(cargado["datos"]), **cambios}
    r = client.patch(f"{URL}/{cargado['id']}", json={"datos": datos})
    assert r.status_code == 422 and codigo(r) == "datos-invalidos", r.text[:300]
    assert len(r.content) < 5_000  # el error no devuelve de vuelta los textos gigantes
    assert client.get(f"{URL}/{cargado['id']}").json()["data"]["correcciones"] == []


@pytest.mark.parametrize("sufijo,cuerpo", [
    ("", {"datos": {}, "id": 99}),
    ("", {}),
    ("/estado", {"estado": "APROBADO", "archivo_sha256": "x"}),
    ("/estado", ["APROBADO"]),
])
def test_cuerpo_con_campos_de_mas_o_de_menos(client, cargado, sufijo, cuerpo):
    r = client.patch(f"{URL}/{cargado['id']}{sufijo}", json=cuerpo)
    assert r.status_code == 422 and codigo(r) == "datos-invalidos"


@pytest.mark.parametrize("cuerpo", [
    b'{"datos": {"total": ', b'{"datos": {"total": Infinity}}', b"\xff\xfe", b'{"datos": {"serie": "\\ud800"}}',
    b'{"datos": {"cliente_nombre": "a\\u0000b"}}',
])
def test_json_raro_no_rompe(client, cargado, cuerpo):
    r = client.patch(f"{URL}/{cargado['id']}", content=cuerpo, headers={"Content-Type": "application/json"})
    assert r.status_code < 500, r.text


# --- CSV -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("texto", ['=HYPERLINK("http://x","ver")', "+cmd|' /C calc'!A0", "-2+3", "@SUM(1)"])
def test_csv_no_ejecuta_formulas(cargar, muestras, client, texto):
    leido = {**lectura(muestras["correcto"][2]), "emisor_razon_social": texto, "cliente_nombre": texto}
    contenido, _, esperado = muestras["correcto"]
    cargar((contenido, f"{texto[0]}archivo.png", esperado), leido)
    exportado = client.get(f"{URL}/exportar").content.decode("utf-8-sig")
    fila = next(csv.DictReader(io.StringIO(exportado)))
    assert fila["emisor_razon_social"] == "'" + texto and fila["cliente_nombre"] == "'" + texto
    assert fila["archivo"].startswith("'")
    assert not any(v.startswith(("=", "+", "-", "@", "\t", "\r")) for v in fila.values())


# --- CORS y errores ------------------------------------------------------------------------------

def test_cors_solo_para_el_front(client):
    ajeno = {"Origin": "http://malo.example"}
    assert "access-control-allow-origin" not in client.get(URL, headers=ajeno).headers
    r = client.options(URL, headers={**ajeno, "Access-Control-Request-Method": "PATCH"})
    assert r.status_code == 400 and "access-control-allow-origin" not in r.headers
    propio = client.get(URL, headers={"Origin": "http://localhost:5176"})
    assert propio.headers["access-control-allow-origin"] == "http://localhost:5176"


def test_error_500_no_filtra_detalles(client, monkeypatch):
    def falla(*a, **k):
        raise RuntimeError("clave=secreta en C:\\ruta\\interna")

    monkeypatch.setattr(comprobante_service, "resumen", falla)
    r = client.get(f"{URL}/resumen")
    assert r.status_code == 500 and r.json()["detail"] == "Error interno del servidor."
    assert "secreta" not in r.text and "Traceback" not in r.text and "ruta" not in r.json()["detail"]


# --- rutas de error ------------------------------------------------------------------------------

def test_imagen_borrada_del_disco(client, cargado):
    for archivo in ARCHIVOS_DIR.iterdir():
        archivo.unlink()
    r = client.get(f"{URL}/{cargado['id']}/imagen")
    assert r.status_code == 404 and codigo(r) == "imagen-no-disponible"


def test_la_lectura_no_retiene_una_conexion(client, ollama, muestras, db):
    contenido, nombre, esperado = muestras["correcto"]
    en_transaccion = []
    ollama.respuesta = lectura(esperado)
    original = ollama.extraer_json

    def leer(*a, **k):
        en_transaccion.append(db.in_transaction())
        return original(*a, **k)

    ollama.extraer_json = leer
    assert subir(client, nombre, contenido).status_code == 201
    assert en_transaccion == [False]


def test_mismo_archivo_a_la_vez(client, ollama, muestras, monkeypatch):
    """Dos cargas simultáneas: la segunda pasa la primera consulta y choca al guardar."""
    contenido, nombre, esperado = muestras["correcto"]
    ollama.respuesta = lectura(esperado)
    primero = subir(client, nombre, contenido).json()["data"]["id"]
    original, llamadas = comprobante_service._rechazar_duplicado, []

    def aun_no_estaba(db, huella):
        llamadas.append(huella)
        if len(llamadas) > 1:
            original(db, huella)

    monkeypatch.setattr(comprobante_service, "_rechazar_duplicado", aun_no_estaba)
    r = subir(client, nombre, contenido)
    assert r.status_code == 409 and codigo(r) == "comprobante-duplicado"
    assert r.json()["data"]["id_comprobante"] == primero


@pytest.mark.parametrize("restriccion,texto", [
    ("uq_x", "Ya existe"), ("fk_x", "relacionado"), ("ck_x", "reglas"), ("pk_x", "No se pudo guardar"), (None, "No se pudo"),
])
def test_error_de_integridad(client, monkeypatch, restriccion, texto):
    class Diag:
        constraint_name = restriccion

    class Original(Exception):
        diag = Diag()

    def falla(*a, **k):
        raise IntegrityError("INSERT secreto", {}, Original())

    monkeypatch.setattr(comprobante_service, "resumen", falla)
    r = client.get(f"{URL}/resumen")
    assert r.status_code == 409 and texto in r.json()["detail"] and "secreto" not in r.text


def test_ruta_y_metodo_inexistentes(client):
    assert client.get("/no-existe").json()["detail"] == "La ruta solicitada no existe."
    r = client.delete(f"{URL}/1")
    assert r.status_code == 405 and r.json()["type"] == "about:blank"
    assert client.get("/").status_code == 200


def test_dependencias_reales(monkeypatch):
    from app.dependencies import database, servicios

    sesiones = database.get_db()
    assert next(sesiones).scalar(select(1)) == 1
    sesiones.close()

    servicios.get_ollama.cache_clear()
    assert servicios.get_ollama() is servicios.get_ollama()
    for modelo, hay in (("", False), ("qwen3-vl:8b-instruct", True)):
        monkeypatch.setattr(servicios, "SEGUNDA_LECTURA_MODELO", modelo)
        servicios.get_verificador.cache_clear()
        assert (servicios.get_verificador() is not None) is hay
    servicios.get_verificador.cache_clear()
    servicios.get_ollama.cache_clear()


def test_mismo_archivo_en_paralelo_se_lee_una_sola_vez(monkeypatch):
    """n8n reenvía los archivos que aún están en la carpeta: las copias esperan a la primera y no gastan GPU.

    Se prueba el candado sin base de datos: en las pruebas todas las peticiones comparten una conexión,
    que no admite hilos. De punta a punta se comprobó con n8n (las copias responden 409 sin llamar al modelo).
    """
    import threading
    import time

    from app.exceptions.comprobantes import ComprobanteDuplicadoException

    lecturas, guardado = [], threading.Event()

    def leer_y_guardar(*a, **k):
        lecturas.append(1)
        time.sleep(0.3)
        guardado.set()
        return {"id": 1}

    def rechazar(db, huella):
        if guardado.is_set():
            raise ComprobanteDuplicadoException(1, "VALIDADO")

    class SinBase:
        def commit(self):
            pass

    monkeypatch.setattr(comprobante_service, "_leer_y_guardar", leer_y_guardar)
    monkeypatch.setattr(comprobante_service, "_rechazar_duplicado", rechazar)

    def cargar(_):
        try:
            return comprobante_service.crear(SinBase(), None, b"mismo contenido", "x.png")["id"]
        except ComprobanteDuplicadoException:
            return "duplicado"

    with ThreadPoolExecutor(4) as hilos:
        resultados = sorted(map(str, hilos.map(cargar, range(4))))
    assert resultados == ["1", "duplicado", "duplicado", "duplicado"]
    assert len(lecturas) == 1
    assert comprobante_service._EN_PROCESO == {}
