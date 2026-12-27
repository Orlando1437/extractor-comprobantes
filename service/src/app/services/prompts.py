"""Instrucciones y esquema JSON para la extracción."""

_TEXTO = {"type": ["string", "null"]}
_NUMERO = {"type": ["number", "null"]}

ESQUEMA = {
    "type": "object",
    "properties": {
        "tipo": {"type": ["string", "null"], "enum": ["FACTURA", "BOLETA", None]},
        "serie": _TEXTO,
        "numero": _TEXTO,
        "fecha_emision": _TEXTO,
        "fecha_vencimiento": _TEXTO,
        "emisor_ruc": _TEXTO,
        "emisor_razon_social": _TEXTO,
        "cliente_documento": _TEXTO,
        "cliente_nombre": _TEXTO,
        "moneda": {"type": ["string", "null"], "enum": ["PEN", "USD", None]},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"descripcion": _TEXTO, "cantidad": _NUMERO, "valor_unitario": _NUMERO, "importe": _NUMERO},
                "required": ["descripcion", "cantidad", "valor_unitario", "importe"],
            },
        },
        "op_gravada": _NUMERO,
        "igv": _NUMERO,
        "total": _NUMERO,
    },
    "required": ["tipo", "serie", "numero", "fecha_emision", "fecha_vencimiento", "emisor_ruc", "emisor_razon_social",
                 "cliente_documento", "cliente_nombre", "moneda", "items", "op_gravada", "igv", "total"],
}

INSTRUCCIONES = """Extrae los datos de este comprobante de pago electrónico peruano (factura o boleta) y responde \
SOLO con el JSON pedido.

Reglas:
- Copia los valores EXACTAMENTE como están impresos, carácter por carácter. No corrijas ni recalcules nada: \
si un monto impreso parece mal calculado, cópialo igual.
- tipo: "FACTURA" o "BOLETA".
- serie: 4 caracteres, por ejemplo "F001" o "B003". numero: solo los dígitos después del guion, con sus ceros.
- Fechas en formato AAAA-MM-DD (el comprobante las muestra como DD/MM/AAAA).
- emisor_ruc: los 11 dígitos del RUC de quien emite (arriba, junto al nombre o en el recuadro).
- cliente_documento: RUC (11 dígitos) o DNI (8 dígitos) del cliente; null si no aparece.
- moneda: "PEN" si dice SOLES o S/, "USD" si dice DÓLARES o US$.
- items: una entrada por cada fila de la tabla, en orden. Montos como números sin separador de miles (1234.50).
- op_gravada, igv y total: los montos de OP. GRAVADA, I.G.V. e IMPORTE TOTAL.
- Si un dato no aparece, usa null."""
