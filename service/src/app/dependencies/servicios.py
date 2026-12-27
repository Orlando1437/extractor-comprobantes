from functools import lru_cache

from app.clients.ollama import OllamaClient
from app.core.config import (
    OLLAMA_MODELO,
    OLLAMA_TEMPERATURA,
    OLLAMA_TIMEOUT_SEGUNDOS,
    OLLAMA_URL,
    SEGUNDA_LECTURA_MODELO,
)


@lru_cache(maxsize=1)
def get_ollama() -> OllamaClient:
    """Un solo cliente para toda la app. En las pruebas se reemplaza por uno simulado."""
    return OllamaClient(OLLAMA_URL, OLLAMA_MODELO, OLLAMA_TIMEOUT_SEGUNDOS, OLLAMA_TEMPERATURA)


@lru_cache(maxsize=1)
def get_verificador() -> OllamaClient | None:
    """Modelo de la segunda lectura (None si SEGUNDA_LECTURA_MODELO está vacío)."""
    if not SEGUNDA_LECTURA_MODELO:
        return None
    return OllamaClient(OLLAMA_URL, SEGUNDA_LECTURA_MODELO, OLLAMA_TIMEOUT_SEGUNDOS, OLLAMA_TEMPERATURA)
