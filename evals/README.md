# Evaluación del extractor

¿Qué tan bien lee los comprobantes y, sobre todo, **se puede confiar en lo que valida solo**?

`evaluar.py` pasa cada comprobante por el mismo pipeline de la API (imagen → modelo → normalización → reglas →
segunda lectura) contra el Ollama real, sin base de datos, y compara campo por campo con la respuesta correcta que
escribió el generador.

```bash
python scripts/generar_comprobantes.py --cantidad 60  --semilla 2026  --salida datos/comprobantes/ajuste
python scripts/generar_comprobantes.py --cantidad 150 --semilla 31337 --salida datos/comprobantes/reserva

service/.venv/Scripts/python evals/evaluar.py --conjunto ajuste --modelo qwen2.5vl:7b \
    --segunda-lectura qwen3-vl:8b-instruct --etiqueta "mi cambio"
service/.venv/Scripts/python evals/evaluar.py --conjunto ajuste --recalificar   # métricas nuevas sin llamar al modelo
```

Cada corrida queda en `resultados/<conjunto>/*.json` (con lo que leyó el modelo en cada comprobante) y
`resultados/reporte.html` muestra todas.

## Conjuntos

| Conjunto | Comprobantes | Limpio / escaneado / foto | Inconsistentes a propósito | Para qué |
|---|---|---|---|---|
| ajuste | 60 (semilla 2026) | 24 / 25 / 11 | 10 | Decidir cada cambio |
| reserva | 150 (semilla 31337) | 66 / 44 / 40 | 10 | Solo la medición final: nunca se miró para corregir |

## Métricas

| Métrica | Pregunta que responde |
|---|---|
| Campos | De todos los campos (13 de cabecera + 4 por ítem), ¿qué fracción se leyó bien? |
| Docs exactos | ¿Cuántos comprobantes salieron sin ningún campo mal? |
| Automatizados | ¿Cuántos se validaron solos? (el resto va a la bandeja de revisión) |
| **Silenciosos** | Validados solos **con algún campo mal**. Nadie los revisará: es el error que cuesta. |
| **Confiabilidad** | De lo validado solo, ¿qué fracción está perfecta? |
| Falsas alarmas | Leídos perfectos pero enviados a revisión (cuestan tiempo, no errores) |
| Inconsistentes | De los que traían IGV o total mal impresos, ¿cuántos fueron a revisión? |

Un comprobante inconsistente bien leído **no** es una falsa alarma: debe ir a revisión.

## Versiones (conjunto de ajuste, 60)

| Versión | Qué cambió | Campos | Docs exactos | Automatizados | Silenciosos | Confiabilidad | Falsas alarmas | Inconsistentes | p50 |
|---|---|---|---|---|---|---|---|---|---|
| v1 | Base: qwen2.5vl:7b, una lectura | 99.90 % | 95.0 % | 78.3 % | 2 | 95.7 % | 3 | 9/10 | 9.2 s |
| v2 | Regla del vencimiento corregida, reintento ante 5xx de Ollama | 99.90 % | 96.7 % | 83.3 % | 2 | 96.0 % | 0 | 10/10 | 9.0 s |
| v2 | Mismo pipeline con qwen3-vl:8b-instruct | 99.84 % | 95.0 % | 80.0 % | 1 | 97.9 % | 0 | 10/10 | 9.3 s |
| v3 | Segunda lectura: mismo modelo, imagen a 1200 px | 99.90 % | 96.7 % | 66.7 % | 1 | 97.5 % | 9 | 10/10 | 15.5 s |
| **v4** | **Segunda lectura con otro modelo (qwen3-vl confirma)** | 99.90 % | 96.7 % | **75.0 %** | **0** | **100 %** | 3 | 10/10 | 18.1 s |

## Medición final (reserva, 150 comprobantes nunca usados para ajustar)

Configuración final: qwen2.5vl:7b lee, qwen3-vl:8b-instruct confirma (v4). Para comparar, cada corrida guarda
también cómo habría salido **sin** la segunda lectura (mismas lecturas, sin la confirmación).

| | Campos | Docs exactos | Automatizados | Silenciosos | Confiabilidad | Falsas alarmas | Inconsistentes | p50 / p95 |
|---|---|---|---|---|---|---|---|---|
| Una lectura (qwen2.5vl) | 99.58 % | 87.3 % | 92.7 % | **18** | 87.1 % | 0 | 10/10 | ≈9 s |
| **Con segunda lectura** — corrida 1 | 99.58 % | 87.3 % | **77.3 %** | **0** | **100 %** (116 de 116) | 5 | 10/10 | 18.0 s / 31.0 s |
| **Con segunda lectura** — corrida 2 | 99.58 % | 87.3 % | 77.3 % | 0 | 100 % (116 de 116) | 5 | 10/10 | 17.1 s |

Las dos corridas dieron el mismo veredicto en los 150 comprobantes (temperatura 0).

Por nivel (corrida 1): limpio 86.4 % docs exactos · escaneado 79.5 % · foto 97.5 %.

**Cómo leer el 100 %.** Ninguno de los 116 comprobantes que se validaron solos tenía un error. Eso no demuestra un
99.9 %: con 116 casos y 0 errores, la cota superior del error real al 95 % es ≈3/116 ≈ 2.6 % (regla del tres).
Sumando ajuste y reserva, 0 errores en 161 validados → menos de ≈1.9 %. Para afirmar 99.9 % harían falta ≈3000
comprobantes validados sin error. Lo que sí muestran los datos: sin la segunda lectura, 18 de 139 validados tenían un
error; con ella, 0.

**Qué se escapaba sin la segunda lectura.** 15 de los 18 eran la misma palabra: qwen2.5vl lee "(millar)" como
"milar", "miliar", "miller" o "millard". Los otros: "i5" leído "15" o "iS" y "85A" leído "BSA". Todos en
descripciones, ninguno en montos, RUC o fechas: esos los atrapan las reglas (por ejemplo, un RUC de cliente con un
1 leído como 8 falló el dígito verificador y fue a revisión).

**Las 5 falsas alarmas** son comprobantes leídos perfectos por qwen2.5vl en los que qwen3-vl leyó algo distinto:
cuestan una revisión de pocos segundos (la pantalla muestra en qué campo difieren), no un error.

## Qué aprendí

1. **La precisión por campo engaña.** 99.9 % de campos suena perfecto, pero con ≈30 campos por comprobante deja
   alrededor de 1 de cada 30 comprobantes con algún error. La métrica que importa es la confiabilidad de lo que se valida solo.
2. **Las reglas atrapan casi todo lo numérico.** En 210 comprobantes, ningún monto, RUC o fecha mal leído pasó como
   validado: el dígito verificador y las sumas los detectan. Todos los errores silenciosos fueron **textos**
   (descripciones), que ninguna suma puede verificar.
3. **El conjunto de ajuste se quedó corto.** En ajuste (60) había 2 errores silenciosos; en la reserva (150), 18.
   La palabra "millar" sale en más comprobantes de la reserva por azar. Por eso la decisión final se mide en un
   conjunto que no se usó para ajustar, y más grande.
4. **Las 3 falsas alarmas de v1 eran un bug mío, no del modelo**: la regla marcaba como inválido un vencimiento
   futuro. Antes de culpar al modelo, revisar las reglas con los casos que fallan.
5. **Leer dos veces con el mismo modelo no sirve.** Con temperatura 0 repite su error; con la imagen más chica
   lee peor y genera falsas alarmas (v3: 9).
6. **Dos modelos distintos se equivocan en sitios distintos.** qwen2.5vl leyó "milar" por "millar"; qwen3-vl,
   "balanza" por "palanca". Ninguno repitió el error del otro. Usar uno para confirmar al otro dejó en 0 los errores
   silenciosos (2 → 0 en ajuste, 18 → 0 en reserva) a cambio de 8 a 15 puntos de automatización y el doble de
   tiempo en lo validado.
7. **Simular antes de gastar GPU.** Como cada corrida guarda lo que leyó el modelo, la combinación de dos modelos se
   simuló primero con las lecturas ya guardadas (0 silenciosos, 3 falsas alarmas) y la corrida real dio lo mismo.
8. **Comparar como compara el negocio.** La primera versión de la comparación entre modelos marcaba como distintos
   "00062809" y "62809" (el mismo correlativo): 7 falsas alarmas extra que desaparecieron al comparar números sin ceros
   a la izquierda.
9. **qwen3-vl:8b "pensante" no sirve aquí**: gasta ≈4500 tokens razonando antes de responder (≈70 s por comprobante)
   aunque se le pida no pensar. La variante `-instruct` responde en ≈9 s.

## Límites

- Los comprobantes son sintéticos: dos diseños, fuentes del sistema y degradaciones simuladas. Facturas reales tienen
  más variedad (logos, sellos, tablas partidas en dos páginas); estos números no se trasladan tal cual.
- Solo se lee la primera página de un PDF.
- Con temperatura 0 las repeticiones dan casi lo mismo, así que 3 corridas no son 3 muestras independientes:
  la incertidumbre real viene del tamaño del conjunto.
