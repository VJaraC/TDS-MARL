# Resultados derivados de las piezas LLM

Archivos pequeños **derivados** de las 15 corridas base (5 por escenario,
`DEADLINE_MS` = 5000). Las corridas crudas **no** están en el repositorio y no
deben copiarse aquí. Cómo se hizo cada cosa y por qué: `llm/BITACORA.md`
(entrada E12). Manual de uso de las piezas: `llm/LEEME.md`.

## `calibracion/`: calibración del disparador

Generado con (en Windows, `python` en vez de `python3`):

```
python3 -m llm.calibrar_disparador --corridas "<carpeta con base_*>" --salida resultados_llm/calibracion
```

| Archivo | Contenido |
|---|---|
| `grilla.json` | Las 379 combinaciones probadas (89 pequeño, 145 mediano, 145 grande), cada una con su clave `"escenarios"`. |
| `calibracion.csv` | Una fila por combinación × escenario: corridas con disparo, momento del primer disparo (mediana, mínimo y máximo en negociaciones y en minutos) y fracción de la negociación vista. |
| `calibracion_detalle.csv` | Una fila por combinación × corrida. |
| `fase_inicial.csv` | Por corrida: total de DISCONFIRM y de negociaciones que llegan al deadline, negociación en que ya ocurrió el 90 % de cada uno y negociación del último. |
| `calibracion_tabla.md` | Lo mismo en tablas legibles, una sección por escenario, con las notas (incluida la de los DISCONFIRM espurios, H19). |

Estos resultados son descriptivos: **no eligen el criterio del disparador**.

## `ejemplos_resumen/`: ejemplos del resumen de logs

Resumen de `base_<escenario>_r01`, completo y cortado al 25 % de las
negociaciones (como se vería en P2/P3), generado con:

```
python3 -m llm.resumen_logs "<carpeta>/base_pequeno_r01" --tamano > resultados_llm/ejemplos_resumen/base_pequeno_r01_completo.json
python3 -m llm.resumen_logs "<carpeta>/base_pequeno_r01" --fraccion 0.25 --tamano > resultados_llm/ejemplos_resumen/base_pequeno_r01_25.json
```

(lo mismo para `mediano` y `grande`). Los JSON están con sangría para leerlos;
el tamaño de `tamanos.csv` se mide sobre el JSON compacto, que es el que se
envía al modelo. Tokens estimados = caracteres / 3,5 (estimación; la cifra
real la dará Ollama con `prompt_eval_count`).

| Corrida | Corte | Caracteres | Tokens estimados | Prompt completo: caracteres / tokens estimados |
|---|---|---|---|---|
| base_pequeno_r01 | completo | 2.196 | 628 | 3.434 / 982 |
| base_pequeno_r01 | 25 % | 2.179 | 623 | 3.417 / 977 |
| base_mediano_r01 | completo | 2.576 | 736 | 3.814 / 1.090 |
| base_mediano_r01 | 25 % | 2.570 | 735 | 3.808 / 1.088 |
| base_grande_r01 | completo | 2.981 | 852 | 4.219 / 1.206 |
| base_grande_r01 | 25 % | 2.971 | 849 | 4.209 / 1.203 |

"Prompt completo" es el texto de `llm/plantillas/prompt_deadline.txt` (borrador)
con el resumen, sin contar los reintentos.

## `comparacion_modelos/`: comparación de modelos LLM

Generado con:

```
python3 -m llm.comparar_modelos --corridas "<carpeta con base_*>" --salida resultados_llm/comparacion_modelos
```

**Qué se corrió:** 4 modelos (`qwen2.5:3b`, `llama3.2:3b`,
`qwen3:4b-instruct-2507-q4_K_M`, `phi4-mini:3.8b`) × 45 resúmenes (15 corridas
× corrida completa, 25 % y 5 %) × 3 repeticiones = 540 llamadas, con Ollama
0.40.21, temperatura 0, semilla 42 y `num_ctx` 4096. El prompt es el borrador,
**sin objetivo de "buen plan"**. Duró 82 minutos.

| Archivo | Contenido |
|---|---|
| `comparacion_tabla.md` | Tablas de robustez, determinismo, sensibilidad y costo. |
| `resumen_modelos.csv` | Una fila por modelo. |
| `respuestas.csv` | Una fila por llamada, con el valor propuesto y la justificación. |
| `costo.csv` | Media, mediana, p95 y máximo de cada métrica de costo. |
| `parametros.json` | Los parámetros del ensayo. |
| `registros/` | El registro completo de cada llamada (prompt, respuesta cruda, tiempos, costo). Son ~6,6 MB: está por decidir si se versiona. |

**Resultado en una línea:** los cuatro son viables (100 % de respuestas
válidas). Solo `qwen3:4b-instruct-2507` es 100 % determinista y basa su
respuesta en los datos del resumen, y por eso queda primero. `phi4-mini:3.8b`
queda segundo: es el más rápido y barato. Esto **no** dice qué modelo mejora
el plan. El análisis completo y cómo leerlo están en `llm/BITACORA.md`
(entrada E17).
