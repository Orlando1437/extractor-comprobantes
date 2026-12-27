"""Reglas que deben cumplirse en un comprobante. Si alguna falla, va a REVISAR.

El modelo puede leer mal un dígito; las reglas (dígito verificador del RUC, sumas, IGV) detectan
la mayoría de esos errores sin saber cuál es el valor correcto. Por eso las sumas no las hace el
modelo: las hace este código.
"""
import re
from datetime import date

from app.core.config import TOLERANCIA_SOLES

IGV = 0.18
OBLIGATORIOS = ["tipo", "serie", "numero", "fecha_emision", "emisor_ruc", "emisor_razon_social", "moneda", "total"]
_SERIE = re.compile(r"^[FB][A-Z0-9]{3}$")


def ruc_valido(ruc: str | None) -> bool:
    if not ruc or not re.fullmatch(r"\d{11}", ruc) or ruc[:2] not in ("10", "15", "16", "17", "20"):
        return False
    factores = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    resto = 11 - sum(int(d) * f for d, f in zip(ruc[:10], factores)) % 11
    return int(ruc[10]) == {10: 0, 11: 1}.get(resto, resto)


def _obs(campo: str, codigo: str, mensaje: str) -> dict:
    return {"campo": campo, "codigo": codigo, "mensaje": mensaje}


def _cerca(a: float, b: float, tolerancia: float = TOLERANCIA_SOLES) -> bool:
    return abs(a - b) <= tolerancia + 1e-9


def _un_ano_despues(dia: date) -> date:
    if (dia.month, dia.day) == (2, 29):  # el año siguiente no tiene 29 de febrero
        dia = dia.replace(day=28)
    return dia.replace(year=dia.year + 1)


def validar(d: dict, hoy: date | None = None) -> list[dict]:
    hoy = hoy or date.today()
    obs = [_obs(c, "campo-faltante", f"No se encontró {c.replace('_', ' ')}.") for c in OBLIGATORIOS if d.get(c) in (None, "")]

    if d.get("emisor_ruc") and not ruc_valido(d["emisor_ruc"]):
        obs.append(_obs("emisor_ruc", "ruc-invalido", f"El RUC {d['emisor_ruc']} no es válido (dígito verificador)."))

    tipo, doc = d.get("tipo"), d.get("cliente_documento")
    if tipo == "FACTURA" and not ruc_valido(doc):
        obs.append(_obs("cliente_documento", "documento-cliente-invalido",
                        "Una factura debe tener el RUC válido del cliente."))
    if tipo == "BOLETA" and doc and not (re.fullmatch(r"\d{8}", doc) or ruc_valido(doc)):
        obs.append(_obs("cliente_documento", "documento-cliente-invalido", f"El documento {doc} no es un DNI ni un RUC."))

    s = d.get("serie")
    if s and (not _SERIE.match(s) or (tipo and s[0] != tipo[0])):
        obs.append(_obs("serie", "serie-invalida", f"La serie {s} no corresponde a una {(tipo or 'comprobante').lower()}."))
    n = d.get("numero")
    if n and not re.fullmatch(r"\d{1,8}", n):
        obs.append(_obs("numero", "numero-invalido", f"El número {n} debe tener de 1 a 8 dígitos."))

    for campo in ("fecha_emision", "fecha_vencimiento"):
        valor = d.get(campo)
        if not valor:
            continue
        try:
            f = date.fromisoformat(valor)
        except ValueError:
            obs.append(_obs(campo, "fecha-invalida", f"La fecha '{valor}' no es válida."))
            continue
        # La emisión no puede ser futura; el vencimiento sí (hasta un año después de hoy).
        limite = hoy if campo == "fecha_emision" else _un_ano_despues(hoy)
        if f > limite or f.year < 2000:
            obs.append(_obs(campo, "fecha-invalida", f"La fecha {valor} está fuera de rango."))
    try:
        if d.get("fecha_vencimiento") and date.fromisoformat(d["fecha_vencimiento"]) < date.fromisoformat(d["fecha_emision"]):
            obs.append(_obs("fecha_vencimiento", "vencimiento-anterior", "El vencimiento es anterior a la emisión."))
    except (TypeError, ValueError):
        pass

    items = d.get("items") or []
    if not items:
        obs.append(_obs("items", "sin-items", "No se encontraron ítems."))
    for k, i in enumerate(items, 1):
        if None in (i.get("cantidad"), i.get("valor_unitario"), i.get("importe")):
            obs.append(_obs(f"items.{k}", "item-incompleto", f"Al ítem {k} le falta cantidad, valor unitario o importe."))
        elif not _cerca(i["cantidad"] * i["valor_unitario"], i["importe"]):
            obs.append(_obs(f"items.{k}", "importe-item",
                            f"Ítem {k}: {i['cantidad']:g} × {i['valor_unitario']:.2f} no da {i['importe']:.2f}."))

    gravada, igv, total = d.get("op_gravada"), d.get("igv"), d.get("total")
    importes = [i["importe"] for i in items if i.get("importe") is not None]
    if gravada is not None and importes and len(importes) == len(items) and not _cerca(sum(importes), gravada):
        obs.append(_obs("op_gravada", "suma-items",
                        f"La suma de los ítems ({sum(importes):.2f}) no coincide con la op. gravada ({gravada:.2f})."))
    if gravada is not None and igv is not None and not _cerca(round(gravada * IGV, 2), igv):
        obs.append(_obs("igv", "igv-no-cuadra", f"El IGV debería ser {gravada * IGV:.2f} (18 % de {gravada:.2f})."))
    if None not in (gravada, igv, total) and not _cerca(gravada + igv, total):
        obs.append(_obs("total", "total-no-cuadra", f"Op. gravada + IGV = {gravada + igv:.2f}, pero el total dice {total:.2f}."))
    return obs
