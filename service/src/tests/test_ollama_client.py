import json

import httpx
import pytest

from app.clients.ollama import OllamaClient
from app.exceptions.llm import ModeloNoDisponibleException, OllamaNoDisponibleException, RespuestaLlmInvalidaException


def cliente(manejador, modelo="qwen2.5vl:7b"):
    return OllamaClient("http://ollama", modelo, transport=httpx.MockTransport(manejador))


def test_envia_imagen_y_esquema_y_devuelve_el_json():
    recibido = {}

    def manejador(request):
        recibido.update(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": '{"total": 118.0}'}})

    r = cliente(manejador).extraer_json("lee", ["aW1n"], {"type": "object"})
    assert r == {"total": 118.0}
    assert recibido["messages"][-1]["images"] == ["aW1n"] and recibido["format"] == {"type": "object"}
    assert recibido["options"]["temperature"] == 0 and "think" not in recibido


def test_think_solo_para_qwen3():
    recibido = {}

    def manejador(request):
        recibido.update(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": "<think>x</think>{}"}})

    assert cliente(manejador, "qwen3-vl:8b").extraer_json("lee", [], {}) == {}
    assert recibido["think"] is False


@pytest.mark.parametrize("respuesta,error", [
    (httpx.Response(200, json={"message": {"content": "no es json"}}), RespuestaLlmInvalidaException),
    (httpx.Response(200, json={"message": {"content": "[1, 2]"}}), RespuestaLlmInvalidaException),
    (httpx.Response(404, json={"error": "model not found"}), ModeloNoDisponibleException),
    (httpx.Response(500, json={"error": "boom"}), OllamaNoDisponibleException),
])
def test_errores(respuesta, error):
    with pytest.raises(error):
        cliente(lambda request: respuesta).extraer_json("lee", [], {})


def test_sin_conexion():
    def manejador(request):
        raise httpx.ConnectError("sin conexión")

    with pytest.raises(OllamaNoDisponibleException):
        cliente(manejador).extraer_json("lee", [], {})


def test_reintenta_una_vez_si_ollama_falla():
    respuestas = [httpx.Response(500, json={"error": "unexpected EOF"}),
                  httpx.Response(200, json={"message": {"content": '{"total": 1}'}})]
    assert cliente(lambda request: respuestas.pop(0)).extraer_json("lee", [], {}) == {"total": 1}


@pytest.mark.parametrize("respuesta,estado", [
    (httpx.Response(200, json={"models": [{"name": "qwen2.5vl:7b"}]}), "ok"),
    (httpx.Response(200, json={"models": [{"name": "otro:latest"}]}), "falta el modelo"),
    (httpx.Response(500), "no disponible"),
    (httpx.Response(200, content=b"no es json"), "no disponible"),
])
def test_estado(respuesta, estado):
    assert cliente(lambda request: respuesta).estado()["status"] == estado


def test_estado_de_un_modelo_sin_etiqueta():
    r = httpx.Response(200, json={"models": [{"name": "llava:latest"}]})
    assert cliente(lambda request: r, "llava").estado() == {"status": "ok", "modelo": "llava"}


@pytest.mark.parametrize("respuesta,error", [
    (httpx.Response(400, content=b"error sin json"), OllamaNoDisponibleException),
    (httpx.Response(200, content=b"no es json"), RespuestaLlmInvalidaException),
])
def test_cuerpos_que_no_son_json(respuesta, error):
    with pytest.raises(error):
        cliente(lambda request: respuesta).extraer_json("lee", [], {})


def test_tiempo_agotado():
    def manejador(request):
        raise httpx.ReadTimeout("lento")

    with pytest.raises(OllamaNoDisponibleException, match="tardó demasiado"):
        cliente(manejador).extraer_json("lee", [], {})
