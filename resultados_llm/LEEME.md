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
envía al modelo. Tokens estimados = caracteres / 3,5. Es una estimación que
**se queda corta en ~25–30 %**: con los modelos reales, el prompt midió
~1.230–1.410 tokens (`llm/BITACORA.md`, E16).

**Versión 3 del resumen (2026-12-07, E24).** Se regeneró porque
`pct_sin_propuestas` pasó a llamarse `pct_todos_responden_sin_propuesta_valida`
(mismo cálculo). La versión 2 había agregado el bloque `plan`, que copia de
`resumen_plan.json` cuatro cifras del plan terminado. Solo está en la corrida
completa (P1); en los cortes vale `null`.

| Corrida | Corte | Caracteres | Tokens estimados | Prompt v4 completo: caracteres / tokens estimados |
|---|---|---|---|---|
| base_pequeno_r01 | completo | 2.406 | 688 | 4.327 / 1.237 |
| base_pequeno_r01 | 25 % | 2.279 | 652 | 4.200 / 1.200 |
| base_mediano_r01 | completo | 2.787 | 797 | 4.708 / 1.346 |
| base_mediano_r01 | 25 % | 2.670 | 763 | 4.591 / 1.312 |
| base_grande_r01 | completo | 3.193 | 913 | 5.114 / 1.462 |
| base_grande_r01 | 25 % | 3.071 | 878 | 4.992 / 1.427 |

"Prompt v4 completo" es el texto de `llm/plantillas/prompt_deadline.txt`
(BORRADOR v4) con el resumen, sin contar los reintentos. Respecto de la v3
con el resumen versión 2 suma 202 caracteres en todos los casos: 88 del nombre
más largo (aparece 4 veces en el resumen) y 114 de la plantilla (nombre nuevo y
la frase "No indica falta de tiempo…"). Con la v3, el prompt de la corrida
completa del mediano tenía 4.506 caracteres.

**Tamaño real medido (E19):** con la v2, el prompt de la corrida completa del
mediano midió 1.522 tokens en `qwen3`, contra 1.230 estimados. La v3 no se
ha medido; no se hicieron llamadas a Ollama.

La comparación de modelos de `comparacion_modelos/` se hizo con la v1 de la
plantilla y la versión 1 del resumen.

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

## `comparacion_modelos_v3/` y `comparacion_modelos_v3_sonda/`: ronda corta (E21)

**Qué se corrió:** los dos finalistas (`qwen3:4b-instruct-2507-q4_K_M` y
`phi4-mini:3.8b`) con la **plantilla v3** y el **resumen v2**, sobre las
mismas 45 entradas de E17 (15 corridas × cortes 100 %, 25 % y 5 %) × 3
repeticiones = 270 llamadas. La configuración es la de E17.

**La sonda va aparte (54 llamadas).** Es la corrida `r01` de cada escenario × 3
cortes, con el deadline vigente cambiado a 3000, 5000 u 8000 y una
repetición. Sirve solo para ver anclaje: los datos del resumen siguen siendo
los de la corrida de 5000.

**Comandos:**

```
python3 -m llm.comparar_modelos --corridas "<carpeta con base_*>" --salida resultados_llm/comparacion_modelos_v3 --registros resultados_llm/registros_locales/comparacion_modelos_v3 --modelos qwen3:4b-instruct-2507-q4_K_M,phi4-mini:3.8b
python3 -m llm.comparar_modelos --corridas "<carpeta con base_*>" --salida resultados_llm/comparacion_modelos_v3_sonda --registros resultados_llm/registros_locales/comparacion_modelos_v3_sonda --modelos qwen3:4b-instruct-2507-q4_K_M,phi4-mini:3.8b --patron "base_*_r01" --repeticiones 1 --sonda-deadlines 3000,5000,8000
```

| Archivo | Contenido |
|---|---|
| `comparacion_modelos_v3/comparacion_e17_e21.md` | **Tabla comparativa con E17**: robustez, repetición, valores, uso del resumen, lectura de las definiciones, costo y resumen de la sonda. |
| `comparacion_modelos_v3/revision_manual.csv` | Revisión manual de 26 justificaciones (14 de qwen3 y 12 de phi4-mini), con la rúbrica de `llm/BITACORA.md` (E21). 5 filas por modelo marcadas en `revisar_usuario`. En E24 el usuario confirmó y ajustó las de qwen3 (`confirmacion_usuario`), se agregó la columna `error_causa` y se recalculó la línea base de qwen3 con su criterio. |
| `comparacion_modelos_v3/{comparacion_tabla.md, resumen_modelos.csv, respuestas.csv, costo.csv, parametros.json}` | Igual que en `comparacion_modelos/`. `respuestas.csv` agrega las columnas `deadline_vigente` y `sonda`. |
| `comparacion_modelos_v3_sonda/sonda_tabla.md` | Valor propuesto con cada deadline vigente y su clase (fija, relativa u otra). |
| `comparacion_modelos_v3_sonda/{…}` | Los mismos archivos de la ronda, solo para la sonda. |

**Registros completos:** ~3,6 MB de la ronda y ~0,7 MB de la sonda. Están en
`resultados_llm/registros_locales/`, que **git ignora** (`.gitignore`): solo
existen en el PC donde se corrió.

**El modelo no se elige aquí:** lo elige el usuario con la tabla
comparativa. **[E23] El usuario eligió qwen3.**

**Corrección (E24):** el conteo "menciona toneladas o validez" de qwen3 en el
corte al 100 % (27 de 45) se hizo sobre `respuestas.csv`, que corta las
justificaciones a 300 caracteres. Con los registros completos son 34 de 45.

## `comparacion_modelos_v4/`: qwen3 con la plantilla v4 (E24)

Solo `qwen3:4b-instruct-2507-q4_K_M`, con la **plantilla v4** y el **resumen
versión 3**: `pct_sin_propuestas` pasa a llamarse
`pct_todos_responden_sin_propuesta_valida`, y la definición suma "No indica
falta de tiempo: en esas negociaciones todos los camiones alcanzaron a
responder." Usa las mismas 45 entradas × 3 repeticiones (135 llamadas) y la
configuración de E21, sin sonda. **Nombre y definición cambian juntos: una
mejora no se puede atribuir a uno solo.**

**Comando:**

```
python3 -m llm.comparar_modelos --corridas "<carpeta con base_*>" --salida resultados_llm/comparacion_modelos_v4 --registros resultados_llm/registros_locales/comparacion_modelos_v4 --modelos qwen3:4b-instruct-2507-q4_K_M
```

| Archivo | Contenido |
|---|---|
| `comparacion_e21_e24.md` | **Tabla E21 → E24** (conteos automáticos sobre los textos completos), valores por escenario y corte, no deterministas y la revisión manual. |
| `revision_manual_e24.csv` | Las mismas 14 entradas de qwen3 revisadas en E21, con las etiquetas de E21 (confirmadas por el usuario) y las de E24 con el mismo criterio. 5 filas marcadas para que el usuario confirme. |
| `{comparacion_tabla.md, resumen_modelos.csv, respuestas.csv, costo.csv, parametros.json}` | Igual que en las rondas anteriores. `respuestas.csv` corta la justificación a 300 caracteres; el texto completo está en el registro. |

**Registro completo:** ~1,9 MB en
`resultados_llm/registros_locales/comparacion_modelos_v4/`, que git ignora.

## `n_disparador/`: N del disparador, opción A (E28)

Análisis para fijar N en la opción A del disparador (disparar al cerrar N
negociaciones). Solo análisis: no hay P3 ni disparador nuevo. Sobre las 15
corridas base, en el orden del archivo:
- para cada N, `resumen_logs.resumir(negs[:N])` arma el resumen cortado en N
  (la función que usaría P3);
- se busca desde qué N cada tasa queda a ±1, ±2 o ±5 puntos de su valor final
  sin volver a salirse;
- se compara con el fin de la fase inicial y con los N de la grilla `cada_n`.

**Comando** (~75 s):

```
python3 -m llm.analisis_n_disparador --corridas "<carpeta con base_*>" --salida resultados_llm/n_disparador
```

| Archivo | Contenido |
|---|---|
| `tabla.md` | **Conclusión en lenguaje simple** (forma a: esperar a que el resumen se parezca al final; forma b: disparar al terminar la fase inicial; recomendación) y una tabla corta por escenario. La conclusión la escribe el script con los números de los datos. |
| `n_cerca.csv` | Una fila por corrida × tasa × tolerancia: N, % de la corrida, minutos hasta N y valor final. |
| `fase_y_candidatos.csv` | Una fila por corrida × N candidato (`cada_n` de la grilla, fin de la fase inicial, recomendado, "cerca" con ±2 pp): tasas en N y finales. |
| `curvas.csv` | Las tasas según N, ~200 puntos por corrida (espaciados en escala logarítmica). |
| `graficos/<escenario>_<tasa>.svg` | Cada tasa según N, una línea por corrida, con la banda del valor final ±2 pp y el fin de la fase inicial. |

## `aviso_arranque/`: aviso de "arranque" en la plantilla, v4 contra v5 (E30)

Prueba si la plantilla v5 (`llm/plantillas/prompt_deadline_v5.txt`: la v4 más
un aviso de que, con `motivo_fin_negociacion` "en_curso", `pct_llega_deadline`
y `pct_disconfirm` suelen ser mayores que al final) cambia lo que recomienda
qwen3 cuando ve solo las primeras N negociaciones (N = 40 / 150 / 400, E29).
Las 15 corridas base, cortadas en N y al 100 %, con las dos plantillas y 3
repeticiones: 180 llamadas (~32 min). Al 100 % el aviso no aplica, así que
v4 y v5 deberían dar lo mismo (control).

**Comando:**

```
python3 -m llm.prueba_aviso_arranque --corridas "<carpeta con base_*>" --salida resultados_llm/aviso_arranque --registros resultados_llm/registros_locales/aviso_arranque
python3 -m llm.prueba_aviso_arranque --analizar resultados_llm/aviso_arranque   # rehace tabla.md sin Ollama
```

| Archivo | Contenido |
|---|---|
| `tabla.md` | **Conclusión en lenguaje simple** (copiada de `conclusion.md`), tabla por escenario, control al 100 %, tabla por corrida y 4 justificaciones de la v5 en N. |
| `conclusion.md` | La conclusión, escrita a mano después de leer las justificaciones; `--analizar` la pone al comienzo de `tabla.md`. |
| `respuestas.csv` | Una fila por llamada, con la justificación completa (sin cortar a 300 caracteres). |
| `por_corrida.csv` | Una fila por corrida y plantilla: recomendado en N y al 100 % (mediana de las repeticiones), diferencia, si sube en N, estabilidad y menciones del arranque. |
| `parametros.json` | Modelo, cortes, repeticiones, versiones de las plantillas y de Ollama, duración. |

Los registros completos (prompt, respuesta cruda y costo de cada llamada,
2,6 MB) están en `registros_locales/aviso_arranque/`, ignorada por git.
