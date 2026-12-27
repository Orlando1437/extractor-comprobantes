"""Genera evals/resultados/reporte.html con todas las corridas (HTML sin dependencias)."""
import json
from html import escape
from pathlib import Path

ESTILO = """
:root { color-scheme: light dark; --borde: #d0d7de; --suave: #656d76; }
@media (prefers-color-scheme: dark) { :root { --borde: #3d444d; --suave: #9198a1; } }
body { font-family: system-ui, sans-serif; max-width: 1200px; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }
table { border-collapse: collapse; width: 100%; margin: 1rem 0 2rem; font-size: .85rem; }
th, td { border: 1px solid var(--borde); padding: .35rem .55rem; text-align: left; vertical-align: top; }
td.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.suave { color: var(--suave); font-size: .8rem; }
"""
COLUMNAS = [("docs", "Docs"), ("precision_campos", "Campos bien"), ("docs_exactos", "Docs exactos"),
            ("automatizados", "Validados solos"), ("errores_silenciosos", "Errores silenciosos"),
            ("confiabilidad_validados", "Confiabilidad de lo validado"), ("falsas_alarmas", "Falsas alarmas"),
            ("inconsistentes_detectados", "Montos mal impresos detectados"), ("segundos_p50", "p50 s"), ("segundos_p95", "p95 s")]
PORCENTAJES = {"precision_campos", "docs_exactos", "automatizados", "confiabilidad_validados"}


def _celda(clave, valor):
    if valor is None:
        return "–"
    return f"{valor * 100:.2f}%" if clave in PORCENTAJES else escape(str(valor))


def generar(carpeta: Path) -> Path:
    partes = [f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Evaluación del extractor</title>"
              f"<style>{ESTILO}</style></head><body><h1>Evaluación del extractor de comprobantes</h1>"]
    for sub in sorted(p for p in carpeta.iterdir() if p.is_dir()):
        corridas = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(sub.glob("*.json"))]
        if not corridas:
            continue
        cab = "".join(f"<th>{n}</th>" for _, n in COLUMNAS)
        filas = "".join(
            f"<tr><td>{escape(c['modelo'])} <span class='suave'>{escape(c['etiqueta'])} "
            f"{escape(c['fecha'][:16].replace('T', ' '))}</span></td>"
            + "".join(f"<td class='num'>{_celda(k, c['resumen'].get(k))}</td>" for k, _ in COLUMNAS) + "</tr>"
            for c in corridas)
        partes.append(f"<h2>Conjunto: {escape(sub.name)}</h2><table><tr><th>Corrida</th>{cab}</tr>{filas}</table>")
    partes.append("</body></html>")
    destino = carpeta / "reporte.html"
    destino.write_text("".join(partes), encoding="utf-8", newline="\n")
    return destino
