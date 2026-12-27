import os
from pathlib import Path

from dotenv import load_dotenv

# En local se lee src/.env; en Docker las variables vienen de docker-compose.yml.
# No pisa variables que ya existan (así las pruebas pueden usar otra base).
load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _con_driver(url: str) -> str:
    """Acepta el enlace "postgresql://..." y le pone el driver psycopg."""
    for prefijo in ("postgres://", "postgresql://"):
        if url.startswith(prefijo):
            return "postgresql+psycopg://" + url.removeprefix(prefijo)
    return url


# Vacío solo es válido para las evals, que no usan la base (la app falla al conectarse).
DATABASE_URL: str = _con_driver(os.getenv("DATABASE_URL", ""))

APP_NAME: str = os.getenv("APP_NAME", "extractor-comprobantes")
CORS_ORIGINS: list[str] = [
    o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5176").split(",") if o.strip()
]

# --- Ollama (modelo de visión local) ------------------------------------------------------------
OLLAMA_URL: str = os.getenv("OLLAMA_URL", "http://localhost:11435").rstrip("/")
OLLAMA_MODELO: str = os.getenv("OLLAMA_MODELO", "qwen2.5vl:7b")
OLLAMA_TIMEOUT_SEGUNDOS: float = float(os.getenv("OLLAMA_TIMEOUT_SEGUNDOS", "180"))
OLLAMA_TEMPERATURA: float = float(os.getenv("OLLAMA_TEMPERATURA", "0"))

# --- Archivos ----------------------------------------------------------------------------------
ARCHIVOS_DIR: Path = Path(os.getenv("ARCHIVOS_DIR", str(Path(__file__).resolve().parents[3] / "archivos")))
ARCHIVOS_MAX_MB: float = float(os.getenv("ARCHIVOS_MAX_MB", "10"))
IMAGEN_MAX_LADO: int = int(os.getenv("IMAGEN_MAX_LADO", "1600"))  # px del lado mayor que ve el modelo
# Segunda lectura: si la primera pasó todas las reglas, OTRO modelo vuelve a leer la imagen y se comparan.
# Si no coinciden, va a REVISAR. Dos modelos distintos rara vez se equivocan igual. Vacío = desactivada.
SEGUNDA_LECTURA_MODELO: str = os.getenv("SEGUNDA_LECTURA_MODELO", "").strip()

# --- Validación --------------------------------------------------------------------------------
TOLERANCIA_SOLES: float = float(os.getenv("TOLERANCIA_SOLES", "0.02"))  # diferencias por redondeo

DEFAULT_PAGE_LIMIT: int = int(os.getenv("DEFAULT_PAGE_LIMIT", "50"))
MAX_PAGE_LIMIT: int = int(os.getenv("MAX_PAGE_LIMIT", "200"))

# Base del campo "type" de los errores RFC 9457 (cada error tiene su sección en ese documento).
ERRORES_URL_BASE: str = os.getenv(
    "ERRORES_URL_BASE", "https://github.com/Orlando1437/extractor-comprobantes/blob/main/docs/errores.md"
)
