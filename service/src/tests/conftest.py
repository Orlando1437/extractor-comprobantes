"""Las pruebas usan la base extractor_test (nunca la de trabajo) y deshacen todo al terminar cada una.

Ollama se reemplaza por un simulado que devuelve el JSON que cada prueba le indica. Los archivos
son comprobantes reales del generador (imagen y PDF), así también se prueba su lectura.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

from dotenv import dotenv_values

_SRC = Path(__file__).resolve().parents[1]
_RAIZ = _SRC.parents[1]

# Antes de importar la app: base de pruebas y carpeta de archivos temporal.
_url = os.environ.get("TEST_DATABASE_URL") or dotenv_values(_SRC / ".env").get("TEST_DATABASE_URL")
if not _url or not _url.rsplit("/", 1)[-1].endswith("_test"):
    raise RuntimeError("Define TEST_DATABASE_URL (una base cuyo nombre termine en _test), ver src/.env.example")
os.environ["DATABASE_URL"] = _url
os.environ["ARCHIVOS_DIR"] = tempfile.mkdtemp(prefix="extractor-archivos-")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import engine  # noqa: E402
from app.dependencies.database import get_db  # noqa: E402
from app.dependencies.servicios import get_ollama, get_verificador  # noqa: E402
from app.exceptions.llm import OllamaNoDisponibleException  # noqa: E402
from app.main import app  # noqa: E402

sys.path.insert(0, str(_RAIZ / "scripts"))
import generar_comprobantes  # noqa: E402


class OllamaSimulado:
    """Devuelve `respuesta` (lo que "leyó" el modelo) y guarda lo que recibió."""

    modelo = "modelo-simulado"

    def __init__(self):
        self.respuesta: dict = {}
        self.respuestas: list[dict] = []  # si hay, se usan en orden (una por llamada) antes que `respuesta`
        self.caido = False
        self.llamadas: list[dict] = []

    def extraer_json(self, instrucciones, imagenes_b64, esquema, sistema=None):
        if self.caido:
            raise OllamaNoDisponibleException()
        self.llamadas.append({"instrucciones": instrucciones, "imagenes": imagenes_b64, "esquema": esquema})
        return json.loads(json.dumps(self.respuestas.pop(0) if self.respuestas else self.respuesta))

    def estado(self):
        return {"status": "no disponible" if self.caido else "ok", "modelo": self.modelo}


@pytest.fixture(scope="session")
def muestras(tmp_path_factory) -> dict:
    """Comprobantes generados: {"correcto": (bytes, nombre, esperado), "inconsistente": ..., "pdf": ...}."""
    carpeta = tmp_path_factory.mktemp("comprobantes")
    generar_comprobantes.generar(40, 5, carpeta)
    manifiesto = json.loads((carpeta / "manifiesto.json").read_text(encoding="utf-8"))

    def cargar(m):
        return ((carpeta / m["archivo"]).read_bytes(), m["archivo"],
                json.loads((carpeta / f"{m['id']}.json").read_text(encoding="utf-8")))

    return {
        "correcto": cargar(next(m for m in manifiesto if not m["inconsistente"] and not m["archivo"].endswith(".pdf"))),
        "inconsistente": cargar(next(m for m in manifiesto if m["inconsistente"])),
        "pdf": cargar(next(m for m in manifiesto if m["archivo"].endswith(".pdf") and not m["inconsistente"])),
    }


def lectura(esperado: dict) -> dict:
    """Lo que respondería un modelo que leyó todo bien (con fechas como en el papel, DD/MM/AAAA)."""
    d = {k: esperado[k] for k in ("tipo", "serie", "numero", "fecha_emision", "fecha_vencimiento", "emisor_ruc",
                                  "emisor_razon_social", "cliente_documento", "cliente_nombre", "moneda",
                                  "op_gravada", "igv", "total")}
    d["fecha_emision"] = "/".join(reversed(esperado["fecha_emision"].split("-")))
    d["items"] = [{k: i[k] for k in ("descripcion", "cantidad", "valor_unitario", "importe")} for i in esperado["items"]]
    return d


@pytest.fixture(scope="session", autouse=True)
def _base_de_pruebas():
    """Recrea las tablas con las migraciones (así también se prueban)."""
    cfg = Config(str(_SRC / "alembic.ini"))
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


@pytest.fixture
def db():
    conexion = engine.connect()
    transaccion = conexion.begin()
    sesion = Session(bind=conexion, join_transaction_mode="create_savepoint",
                     autoflush=False, expire_on_commit=False)
    yield sesion
    sesion.close()
    transaccion.rollback()
    conexion.close()


@pytest.fixture
def ollama():
    return OllamaSimulado()


@pytest.fixture
def verificador():
    """Segunda lectura: desactivada salvo que la prueba le ponga `activo = True`."""
    v = OllamaSimulado()
    v.modelo = "verificador-simulado"
    v.activo = False
    return v


@pytest.fixture
def client(db, ollama, verificador):
    def _get_db():
        yield db

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_ollama] = lambda: ollama
    app.dependency_overrides[get_verificador] = lambda: verificador if verificador.activo else None
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def cargar(client, ollama):
    """Sube una muestra con la lectura que se indique (por defecto, la correcta)."""

    def _cargar(muestra, respuesta: dict | None = None):
        contenido, nombre, esperado = muestra
        ollama.respuesta = respuesta if respuesta is not None else lectura(esperado)
        return client.post("/api/comprobantes", files={"archivo": (nombre, contenido)})

    return _cargar
