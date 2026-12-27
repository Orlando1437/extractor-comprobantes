"""Cliente HTTP de Ollama para modelos de visión con salida estructurada.

POST /api/chat con la imagen en base64 dentro del mensaje (`images`) y `format` = JSON Schema:
Ollama restringe la salida del modelo a un JSON que cumple ese esquema.
"""
import json
import re

import httpx

from app.exceptions.llm import (
    ModeloNoDisponibleException,
    OllamaNoDisponibleException,
    RespuestaLlmInvalidaException,
)

_RAZONAMIENTO = re.compile(r"<think>.*?</think>", re.DOTALL)


class OllamaClient:
    def __init__(
        self,
        url: str,
        modelo: str,
        timeout_segundos: float = 180,
        temperatura: float = 0,
        transport: httpx.BaseTransport | None = None,  # solo para pruebas (httpx.MockTransport)
    ):
        self.url = url
        self.modelo = modelo
        self.temperatura = temperatura
        self._http = httpx.Client(
            base_url=url, timeout=httpx.Timeout(timeout_segundos, connect=5), transport=transport
        )

    def extraer_json(self, instrucciones: str, imagenes_b64: list[str], esquema: dict,
                     sistema: str | None = None) -> dict:
        """Manda imágenes + instrucciones y devuelve el JSON (dict) que respondió el modelo."""
        mensajes = [{"role": "system", "content": sistema}] if sistema else []
        mensajes.append({"role": "user", "content": instrucciones, "images": imagenes_b64})
        cuerpo = {
            "model": self.modelo,
            "messages": mensajes,
            "stream": False,
            "format": esquema,
            "options": {"temperature": self.temperatura, "num_ctx": 8192},
        }
        if self.modelo.startswith("qwen3"):
            cuerpo["think"] = False  # respuesta directa, sin el modo "razonamiento"
        datos = self._post("/api/chat", cuerpo)
        try:
            texto = _RAZONAMIENTO.sub("", datos["message"].get("content") or "").strip()
            resultado = json.loads(texto)
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            raise RespuestaLlmInvalidaException() from e
        if not isinstance(resultado, dict):
            raise RespuestaLlmInvalidaException()
        return resultado

    def estado(self) -> dict:
        """Para /health: si Ollama responde y si el modelo está descargado."""
        try:
            r = self._http.get("/api/tags", timeout=5)
            r.raise_for_status()
            instalados = {m.get("name", "") for m in r.json().get("models", [])}
        except (httpx.HTTPError, ValueError):
            return {"status": "no disponible", "modelo": self.modelo}
        nombre = self.modelo if ":" in self.modelo else f"{self.modelo}:latest"
        return {"status": "ok" if nombre in instalados else "falta el modelo", "modelo": self.modelo}

    def _post(self, ruta: str, cuerpo: dict, intentos: int = 2) -> dict:
        try:
            r = self._http.post(ruta, json=cuerpo)
        except httpx.TimeoutException as e:
            raise OllamaNoDisponibleException(
                "Ollama tardó demasiado en responder. Revisa que use la GPU o usa un modelo más pequeño."
            ) from e
        except httpx.HTTPError as e:
            raise OllamaNoDisponibleException() from e
        if r.status_code == 404:  # Ollama responde 404 cuando el modelo no está descargado
            raise ModeloNoDisponibleException(cuerpo["model"])
        if r.status_code >= 500 and intentos > 1:
            # Ollama a veces corta una respuesta ("unexpected EOF"): un reintento lo resuelve (medido en evals/).
            return self._post(ruta, cuerpo, intentos - 1)
        if r.status_code >= 400:
            raise OllamaNoDisponibleException(f"Ollama respondió con error {r.status_code}: {_error(r)}")
        try:
            return r.json()
        except ValueError as e:
            raise RespuestaLlmInvalidaException() from e


def _error(r: httpx.Response) -> str:
    try:
        return str(r.json().get("error", r.text))[:300]
    except ValueError:
        return r.text[:300]
