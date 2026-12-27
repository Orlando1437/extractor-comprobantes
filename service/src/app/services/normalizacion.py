"""Limpia lo que devolvió el modelo: fechas a AAAA-MM-DD, montos a número, documentos solo dígitos.

No corrige datos (eso sería esconder errores del modelo): solo unifica formatos.
"""
import math
import re
import unicodedata
from datetime import date

CAMPOS_TEXTO = ["emisor_razon_social", "cliente_nombre"]
_FECHA_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_FECHA_DMA = re.compile(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})$")
_NO_GUARDABLES = re.compile("[\x00\ud800-\udfff]")  # PostgreSQL rechaza el byte nulo y los sustitutos sueltos


def limpiar(valor):
    """Quita de un JSON ajeno (modelo o cliente) lo que la base no puede guardar: nulos, sustitutos,
    infinitos, NaN y enteros descomunales."""
    if isinstance(valor, str):
        return _NO_GUARDABLES.sub("", valor)
    if isinstance(valor, float):
        return valor if math.isfinite(valor) else None
    if isinstance(valor, int):
        return valor if abs(valor) < 10**300 else None
    if isinstance(valor, dict):
        return {limpiar(k): limpiar(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [limpiar(v) for v in valor]
    return valor


def texto(valor) -> str | None:
    if valor is None:
        return None
    limpio = " ".join(str(valor).split())
    return limpio or None


def digitos(valor) -> str | None:
    if valor is None:
        return None
    solo = re.sub(r"\D", "", str(valor))
    return solo or None


def monto(valor) -> float | None:
    """Acepta 1234.5, "1,234.50", "S/ 1 234.50", "1.234,50"."""
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return _finito(valor)
    s = re.sub(r"[^\d,.\-]", "", str(valor))
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(",", "") if s.rfind(".") > s.rfind(",") else s.replace(".", "").replace(",", ".")
    elif "," in s:
        partes = s.split(",")
        s = s.replace(",", "") if len(partes[-1]) == 3 else s.replace(",", ".")
    return _finito(s)


def _finito(valor) -> float | None:
    try:
        numero_ = float(valor)
    except (ValueError, OverflowError):
        return None
    return round(numero_, 2) if math.isfinite(numero_) else None


def fecha(valor) -> str | None:
    s = texto(valor)
    if not s:
        return None
    m = _FECHA_ISO.match(s)
    partes = (m.group(1), m.group(2), m.group(3)) if m else None
    if not partes:
        m = _FECHA_DMA.match(s)
        partes = (m.group(3), m.group(2), m.group(1)) if m else None
    if not partes:
        return s  # se deja tal cual: la validación lo marcará como fecha inválida
    try:
        return date(int(partes[0]), int(partes[1]), int(partes[2])).isoformat()
    except ValueError:
        return s


def serie(valor) -> str | None:
    s = texto(valor)
    if not s:
        return None
    s = s.upper().replace(" ", "")
    return s.split("-")[0] if "-" in s else s


def numero(valor) -> str | None:
    s = texto(valor)
    if not s:
        return None
    if "-" in s:  # el modelo a veces copia "F001-00012345"
        s = s.rsplit("-", 1)[-1]
    return digitos(s)


def normalizar(crudo: dict) -> dict:
    items = []
    filas = crudo.get("items")
    for i in filas if isinstance(filas, list) else []:
        if not isinstance(i, dict):
            continue
        items.append({"descripcion": texto(i.get("descripcion")), "cantidad": monto(i.get("cantidad")),
                      "valor_unitario": monto(i.get("valor_unitario")), "importe": monto(i.get("importe"))})
    tipo = (texto(crudo.get("tipo")) or "").upper() or None
    moneda = (texto(crudo.get("moneda")) or "").upper() or None
    return {
        "tipo": tipo if tipo in ("FACTURA", "BOLETA") else None,
        "serie": serie(crudo.get("serie")),
        "numero": numero(crudo.get("numero")),
        "fecha_emision": fecha(crudo.get("fecha_emision")),
        "fecha_vencimiento": fecha(crudo.get("fecha_vencimiento")),
        "emisor_ruc": digitos(crudo.get("emisor_ruc")),
        "emisor_razon_social": texto(crudo.get("emisor_razon_social")),
        "cliente_documento": digitos(crudo.get("cliente_documento")),
        "cliente_nombre": texto(crudo.get("cliente_nombre")),
        "moneda": moneda if moneda in ("PEN", "USD") else None,
        "items": items,
        "op_gravada": monto(crudo.get("op_gravada")),
        "igv": monto(crudo.get("igv")),
        "total": monto(crudo.get("total")),
    }


def comparable(valor: str | None) -> str:
    """Para comparar textos: mayúsculas, sin tildes, sin puntuación ni espacios repetidos."""
    if not valor:
        return ""
    s = unicodedata.normalize("NFD", valor.upper())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.replace(".", "")  # "S.A.C." = "SAC"
    return " ".join(re.sub(r"[^\w\s]", " ", s).split())
