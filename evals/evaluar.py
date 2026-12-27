"""Evalúa la extracción sobre los comprobantes generados (datos/comprobantes/<conjunto>).

Usa directamente el pipeline del servicio (imagen → Ollama → normalización → validación), sin la
base de datos, contra el Ollama real.

    service/.venv/Scripts/python evals/evaluar.py --conjunto ajuste --modelo qwen2.5vl:7b \
        --segunda-lectura qwen3-vl:8b-instruct
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "service" / "src"))
sys.path.insert(0, str(Path(__file__).parent))

from app.clients.ollama import OllamaClient  # noqa: E402
from app.core.config import OLLAMA_TIMEOUT_SEGUNDOS, OLLAMA_URL  # noqa: E402
from app.exceptions.base import AppException  # noqa: E402
from app.services import extraccion, imagen, validacion  # noqa: E402

import metricas  # noqa: E402
import reporte  # noqa: E402

RESULTADOS = Path(__file__).parent / "resultados"


def correr(args) -> dict:
    carpeta = RAIZ / "datos" / "comprobantes" / args.conjunto
    manifiesto = json.loads((carpeta / "manifiesto.json").read_text(encoding="utf-8"))
    if args.limite:
        manifiesto = manifiesto[: args.limite]
    ollama = OllamaClient(args.ollama, args.modelo, OLLAMA_TIMEOUT_SEGUNDOS, 0)
    verificador = OllamaClient(args.ollama, args.segunda_lectura, OLLAMA_TIMEOUT_SEGUNDOS, 0) if args.segunda_lectura else None
    filas, filas_una_lectura = [], []  # la segunda: cómo habría salido sin la segunda lectura
    for k, m in enumerate(manifiesto, 1):
        esperado = json.loads((carpeta / f"{m['id']}.json").read_text(encoding="utf-8"))
        try:
            img = imagen.abrir((carpeta / m["archivo"]).read_bytes(), m["archivo"])
            r = extraccion.extraer(img, ollama, verificador)
            fila = metricas.calificar(esperado, r["datos"], r["observaciones"])
            fila.update(segundos=r["segundos"], observaciones=[o["codigo"] for o in r["observaciones"]],
                        obtenido=r["datos"], lecturas=r["lecturas"])
            primera = [o for o in r["observaciones"] if o["codigo"] != "lecturas-distintas"]
            una = metricas.calificar(esperado, r["datos"], primera)
        except AppException as e:
            fila = metricas.calificar(esperado, None, None, f"{e.codigo}: {e.message}")
            fila["segundos"] = None
            una = dict(fila)
        fila.update(id=m["id"], nivel=m["nivel"], tipo=m["tipo"])
        una.update(id=m["id"], nivel=m["nivel"], tipo=m["tipo"], segundos=fila["segundos"])
        filas.append(fila)
        filas_una_lectura.append(una)
        marca = "OK " if fila["exacto"] else ("SIL" if fila["silencioso"] else "rev")
        detalle = "; ".join(f"{e['campo']}: {e.get('esperado')!r}→{e.get('obtenido')!r}" for e in fila["errores"][:3])
        print(f"  [{k:3}/{len(manifiesto)}] {m['id']} {m['nivel']:9} {marca} {fila['estado']:8} "
              f"{fila.get('segundos') or 0:5.1f}s {detalle}", flush=True)
    return {"fecha": datetime.now().isoformat(timespec="seconds"), "modelo": args.modelo, "conjunto": args.conjunto,
            "etiqueta": args.etiqueta or "", "segunda_lectura": args.segunda_lectura, "variables": {k: v for k, v in os.environ.items() if k.startswith("EXTRACCION_")},
            "resumen": metricas.resumir(filas), "filas": filas,
            **({"resumen_una_lectura": metricas.resumir(filas_una_lectura)} if args.segunda_lectura else {})}


def recalificar(conjunto: str) -> None:
    """Vuelve a calificar las corridas guardadas (si cambian las métricas) sin llamar al modelo."""
    carpeta = RAIZ / "datos" / "comprobantes" / conjunto
    for ruta in sorted((RESULTADOS / conjunto).glob("*.json")):
        corrida = json.loads(ruta.read_text(encoding="utf-8"))
        filas = []
        for f in corrida["filas"]:
            esperado = json.loads((carpeta / f"{f['id']}.json").read_text(encoding="utf-8"))
            if "obtenido" not in f:
                filas.append(f)
                continue
            observaciones = validacion.validar(f["obtenido"])  # con las reglas actuales
            if not observaciones and "lecturas-distintas" in f.get("observaciones", []):
                observaciones = [{"campo": "", "codigo": "lecturas-distintas", "mensaje": ""}]  # no se recalcula sin el modelo
            nueva = metricas.calificar(esperado, f["obtenido"], observaciones)
            nueva.update({k: f[k] for k in ("id", "nivel", "tipo", "segundos", "obtenido") if k in f})
            nueva["observaciones"] = [o["codigo"] for o in observaciones]
            filas.append(nueva)
        corrida["filas"], corrida["resumen"] = filas, metricas.resumir(filas)
        ruta.write_text(json.dumps(corrida, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        print(ruta.name, corrida["resumen"]["docs_exactos"], corrida["resumen"]["errores_silenciosos"])


def main() -> None:
    p = argparse.ArgumentParser(description="Evaluación del extractor de comprobantes")
    p.add_argument("--conjunto", default="ajuste")
    p.add_argument("--modelo", default="qwen2.5vl:7b")
    p.add_argument("--ollama", default=OLLAMA_URL)
    p.add_argument("--etiqueta")
    p.add_argument("--limite", type=int)
    p.add_argument("--repeticiones", type=int, default=1)
    p.add_argument("--segunda-lectura", default="", metavar="MODELO",
                   help="Modelo que confirma lo que se validaría solo (vacío = sin segunda lectura)")
    p.add_argument("--recalificar", action="store_true", help="Recalcula las métricas de las corridas guardadas")
    args = p.parse_args()
    if args.recalificar:
        recalificar(args.conjunto)
        print("Reporte:", reporte.generar(RESULTADOS))
        return

    destino = RESULTADOS / args.conjunto
    destino.mkdir(parents=True, exist_ok=True)
    for n in range(args.repeticiones):
        corrida = correr(args)
        r = corrida["resumen"]
        print(f"\n{args.modelo} {args.etiqueta or ''} #{n + 1}: campos {r['precision_campos']:.2%} · docs exactos "
              f"{r['docs_exactos']:.1%} · automatizados {r['automatizados']:.1%} · silenciosos {r['errores_silenciosos']} "
              f"(confiabilidad {r['confiabilidad_validados']}) · falsas alarmas {r['falsas_alarmas']} · inconsistentes "
              f"{r['inconsistentes_detectados']} · p50 {r['segundos_p50']} s\n   por nivel {r['por_nivel']}\n"
              f"   campos con más errores {r['campos_con_mas_errores']}\n", flush=True)
        if "resumen_una_lectura" in corrida:
            u = corrida["resumen_una_lectura"]
            print(f"   sin segunda lectura habría sido: automatizados {u['automatizados']:.1%} · silenciosos "
                  f"{u['errores_silenciosos']} (confiabilidad {u['confiabilidad_validados']}) · falsas alarmas "
                  f"{u['falsas_alarmas']}\n", flush=True)
        nombre = f"{datetime.now():%Y%m%d-%H%M%S}_{args.modelo.replace(':', '-')}.json"
        (destino / nombre).write_text(json.dumps(corrida, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    print("Reporte:", reporte.generar(RESULTADOS))


if __name__ == "__main__":
    main()
