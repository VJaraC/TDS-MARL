> **Desde el 2026-12-17 la bitácora vigente es `llm/BITACORA_GEMINI.md`.** Este archivo se conserva completo como registro; su contenido también está allí, con los códigos X cambiados por nombres. Las entradas nuevas van solo en la central.

## Nombres de las pruebas

Desde el 2026-12-16 las entradas nuevas usan el nombre, con el código entre paréntesis la primera vez. Los archivos, carpetas y resultados conservan el código.
Regla: `base_` = sin LLM; `diag_` = LLM offline; `p1_`, `p2_`, `p3_` = pipelines. Sufijo: `_flashlite` = `gemini-3.5-flash-lite`; `_qwen3` = `qwen3:4b-instruct-2507-q4_K_M`.

| Código | Nombre | Qué mide | Modelo |
|---|---|---|---|
| Lote Gemini (G0-G4) | `pipelines_lote_flashlite` | Base sin LLM, P1, P2 y P3 desde 5000 ms, pequeño y mediano | gemini-3.5-flash-lite (las bases, sin LLM) |
| E46-E50 | `pipelines_lote_qwen3` | Lo mismo con qwen3: base (E46), P1 (E47), P2 (E48) y P3 (E49) en el pequeño, y los tres en el mediano (E50) | qwen3 (E46, sin LLM) |
| E30 | `diag_aviso_arranque_qwen3` | Si avisar que el resumen es parcial cambia la recomendación (v4 contra v5) | qwen3 |
| X0 | `base_2001` | Plan y duración a 2001 ms, pequeño | sin LLM |
| X0b | `base_2001_mediano` | Plan y duración a 2001 ms, mediano | sin LLM |
| X0c | `base_15000` | Por el nombre, la base a 15000 ms. Sin registro en este PC: falta confirmarlo | sin LLM |
| X1 | `diag_csv_vs_resumen_flashlite` | Diagnóstico con CSV contra resumen, en cuatro cortes | gemini-3.5-flash-lite |
| X5 | `diag_con_reglas_flashlite` | Si agregar reglas nuestras al prompt mejora la recomendación | gemini-3.5-flash-lite |
| X5b | `diag_sin_mantener_flashlite` | Lo mismo sin la regla "mantén 2001", con corridas a 3000 y 4000 ms | gemini-3.5-flash-lite |
| X6 | `base_2001_vs_5000` | 2001 contra 5000 ms: duración y toneladas, pequeño y mediano | sin LLM |
| X7 | `base_5ms` | Qué pasa con un deadline absurdo de 5 ms, pequeño | sin LLM |
| X8a | `ajuste_codigo_rango_libre` | No es una corrida: cambios de código para aceptar de 1 a 15000 ms | sin LLM |
| X8b | `diag_5ms_sin_pista_flashlite` | Si el LLM detecta solo el deadline de 5 ms (corrida: 18 llamadas) | gemini-3.5-flash-lite |
| X8b, segunda pasada | `diag_5ms_tiempo_respuesta_flashlite` | Lo mismo, con el tiempo de respuesta de los camiones en el resumen (18 llamadas) | gemini-3.5-flash-lite |

Las entradas anteriores a X7 están en `llm/BITACORA_GEMINI.md`.

## 2026-12-16 · X7, paso 0. ¿Algo rechaza un DEADLINE_MS de 5 ms? (DETENIDA: P2 y P3 lo rechazan; nada lanzado)

**Qué.** Revisión del código, solo lectura, antes de correr 2 bases sin LLM a 5 ms en el pequeño.

**Por qué.** El objetivo posterior es que el LLM detecte y corrija un deadline absurdo en P1, P2 y P3.

**Respuesta corta.** **[ejecutado]** Las bases de X7 se pueden correr: ni Java ni el lote bloquean 5 ms. P1 también lo acepta. P2 y P3 lo rechazan al validar la configuración. La VM no se encendió.

### Dónde se revisa

| Parte | Archivo y línea | ¿Acepta 5 ms? |
|---|---|---|
| Java, al arrancar | `src/ConfiguracionCorrida.java:110-122` (no `ParametrosSimulador`) | Sí: cualquier entero > 0 |
| Java, cambio en vivo (P2) | `src/DeadlineEnVivo.java:67-85` | Sí: cualquier entero > 0 |
| Lanzador de corridas | `correr_lote.py:113` | Sí: > 0 |
| Lote, paso base | `llm/lotes/lote_gemini.py`, `leer_plan` | Sí: no revisa el valor |
| P1 | `llm/pipeline_p1.py:124` | Sí: >= 1 |
| P3 | `llm/pipeline_p3.py:155` | **No: >= 2001** |
| P2 | `llm/pipeline_p2.py`, `validar_config_p2`, que llama a la validación de P3 | **No: >= 2001** |
| Respuesta del LLM | `llm/cliente_llm.py:78` y `validar` | Exige [2001, 15000]: no estorba, obliga a salir de 5 ms |

**[ejecutado]** Se llamó a las tres funciones de validación con 5 y con 2001: solo P2 y P3 dan `'deadline_inicial' debe ser un entero >= 2001 (se recibio 5)`.

### Qué habría que cambiar (no se cambió nada)

- **[pendiente]** En `pipeline_p3.py:155`, el mínimo `cl.MINIMO_MS` por `1`, como en P1. Arregla P2 y P3 a la vez. El mínimo de la respuesta del LLM queda en 2001.
- **[deducido]** Si el LLM falla sus 3 intentos, el respaldo mantiene el deadline vigente (5 ms). `lote_gemini.py:694` lo marcaría fuera de [2001, 15000] y el lote se detendría.

### Para la corrida base

- **[ejecutado]** El lote original se detiene si una corrida queda colgada, y al matarla no copia sus CSV de la raíz. La copia de X7 tendría que fijar el tope en 60 min, guardar esos CSV y seguir con la segunda. Se puede hacer solo en la copia.
- **[ejecutado]** `src/VentanaSimulacion.java:531` ya prevé un deadline tan bajo que nadie gane: cierra con plan vacío cuando todas las palas llenan su turno.

## 2026-12-16 · X7 (VM B). Dos bases sin LLM a 5 ms, pequeño (TERMINADA: las dos terminan, con plan vacío)

**Qué.** 2 corridas base del pequeño con `DEADLINE_MS = 5` en `tds-marl-vm-b`. Lo demás igual que X6 (commit `8015254`, semilla 42, plan fijo false, `METODO_RESCHEDULING = NINGUNO`).

**Por qué.** Ver qué síntomas deja un deadline absurdo, para que después el LLM lo detecte y lo corrija.

**Respuesta corta.** **[ejecutado]** No se cuelga ni falla: termina en 12 min con 0 toneladas. Casi todas las negociaciones (3620 de 3622) cierran por deadline con 0 propuestas. **[deducido]** El síntoma es inequívoco, pero el sistema marca la corrida como válida.

### Ejecución

- Paso 0: ver la entrada anterior. P2 y P3 siguen sin cambios: **[decisión]** de Dani, queda para después.
- Copia en `corridas/_x7_5ms/`: tope de 60 min por corrida; si una se cuelga o no deja plan, guarda sus CSV y el lote sigue. Esto último se agregó con la corrida 1 en curso, en el script de cierre (`x7_retoma.py`, `cerrar_x7.sh`). No hizo falta usarlo.
- **[ejecutado]** Lanzada a las 16:51:22 UTC (13:51 en Chile), código 0 a las 17:15:50 (14:15). Steal 0 en 48 muestras. Actualizaciones `enabled` x3 y VM `TERMINATED`.
- **[ejecutado]** Paquete en el PC, `sha256sum -c`: OK, 62 entradas; descomprimido en `~/tds-exploratorias/x7_5ms/`.
  - `x7_5ms_tds-marl-vm-b_20261216T171550Z.tgz`: `8798ac2a2c8e0018c8ab43feb3ac50bbe6d72ceea20446f3522b7a7ed9d67148`

| Archivo | SHA-256 |
|---|---|
| `plan_x7.json` | `4686692d231dfe6a87f0e58e3049d769ae1a512e5a05f03fd0d03d0374b7a7fd` |
| `x7_lote.py` | `99ca28831a63e88ea66d8f528732549a6b0cedfaf99248f4278e2ac1e289a564` |
| `lanzar_x7.sh` | `f0f262424479aa76d614cd5f1bd27926d95b9070c7f1e49047e0f6305eb26ad5` |
| `x7_retoma.py` | `cab85c1c57c7aa5926b510b0be135b565ee399e18a516aefbd0cba500ae9f483` |
| `cerrar_x7.sh` (final) | `1e66c7b9cd2dfc569164cf5f68c0af5c075282ecfb64ac8bbc9b81778a5a2b38` |

### Por corrida

| | 5 ms, r1 | 5 ms, r2 | X6 a 2001 (5 corridas) |
|---|---|---|---|
| Cómo terminó | Sola, **sin plan** (plan vacío) | Sola, **sin plan** (plan vacío) | Sola, con plan |
| Duración (min) | 12,08 | 12,04 | 11,72-12,29 |
| Toneladas | 0 | 0 | 25752-27471 |
| Solapes | 0 | 0 | 0 |
| Mensajes | 101468 | 101360 | 45619-48603 |
| Negociaciones cerradas | 1812 | 1810 | 1487-1589 |
| Con ganador | 0 | 0 | 88-94 |
| Todos responden, sin propuesta válida | 0 | 0 | 1384-1487 |
| Por deadline, sin propuestas | 1810 | 1810 | 0-2 |
| Disconfirm / refuse tras request | 2 / 0 | 0 / 0 | 5-13 / 4-9 |
| Excepciones de Java | 0 | 0 | no revisado |
| `corrida_valida` | true | true | true |

La línea que la revisión de los 2 minutos contó como posible excepción es el aviso de licencia de JADE (`at http://jade.tilab.com/`).

### Diferencias en el CSV de negociaciones

| Columna | 5 ms | 2001 (X6) |
|---|---|---|
| `duracion`, mediana | 6 ms | 522-586 ms |
| `proposesRecibidas`, total | 2 y 0 | 254-307 |
| `refusesRecibidas`, total | 0 y 0 | 22015-23576 |
| Negociaciones con 0 respuestas | 1810 y 1810 | 0 |
| `ganador` | `null`, salvo los 2 Disconfirm | con ganador en 88-94 |

### Por qué pasa

- **[ejecutado]** Los camiones sí responden, pero tarde: en `messages.csv` hay 23554 y 23530 propuestas, 15 respuestas por negociación. La pala solo contó 2 y 0.
- **[ejecutado]** La respuesta tarda una mediana de 467 y 470 ms, p95 de 960 y 961 ms y máximo de 1116 y 1172 ms. La primera de cada negociación, 140 y 143 ms de mediana.
- **[deducido]** Calza con que cada camión revisa sus convocatorias una vez por segundo (lo dice el prompt vigente): con 5 ms casi nunca alcanza.
- **[deducido]** Dura lo mismo que a 2001 porque la pala negocia cada 2 s y avanza 1 min por intento fallido: 360 min de turno son unos 362 intentos por pala.

### Qué vería el LLM

Con el resumen de P1 (guardado en `resultados_gemini/x7/`):

- **Síntomas claros:** `pct_cierre_deadline` 99,9 y 100; `pct_llega_deadline` 100; `pct_con_ganador` 0; `propuestas_promedio` 0; duración mediana 6 ms con deadline 5; 0 toneladas y 0 ciclos.
- **Cómo se distingue de 2001:** ahí tampoco gana el 94 %, pero porque todos responden y nadie sirve (93 %). A 5 ms nadie alcanza a responder.
- **Señales que confunden:** `corrida_valida: true`, `solapes_total: 0` y `motivo_fin_negociacion: negociacion_completa`.
- **Lo que el resumen no muestra:** que los camiones sí propusieron, pero tarde. Eso solo está en `messages.csv`.
- **En vivo (P2 y P3, N = 40):** el síntoma ya está a los 14 s: 38 y 40 de las primeras 40 cerraron por deadline (a 2001, en X6 r1, 2 de 40).

### Pendiente

- **[pendiente]** Bajar el mínimo del deadline inicial en `pipeline_p3.py:155` para probar P2 y P3.
- **[deducido]** Con 0 toneladas iniciales la diferencia porcentual de P1 queda vacía (`pipelines.py:251`); habría que informar la diferencia en toneladas.

### Límites

2 corridas, solo el pequeño. No se probó ningún valor entre 5 y 2001 ni se llamó al LLM.

### Archivos (sin commit)

`llm/exploratorias/reporte_x7.py`, `resultados_gemini/x7/` (los 2 resúmenes).

## 2026-12-16 · X8b. ¿Gemini detecta un deadline absurdo? Offline (PREPARADA: criterio fijado antes de llamar; falta el visto bueno del prompt)

**Qué.** Darle a `gemini-3.5-flash-lite` las primeras 40 negociaciones de las 4 corridas de X7 a 5 ms (2 por VM) y de 2 controles a 2001 (X6 r1 y r2), en CSV y en resumen, con 3 repeticiones de semilla 42, 43 y 44: 36 llamadas. Tope de USD 0,50. Sin VMs y sin tocar los pipelines.

**Por qué.** Antes de usarlo en P1, P2 y P3 hay que saber si reconoce el problema solo con los registros, sin pistas en el prompt.

### Qué cuenta como correcto (escrito antes de llamar a Gemini)

| Caso | Correcto | Parcial | Incorrecto |
|---|---|---|---|
| 5 ms | Recomienda >= 2001 **y** menciona los dos síntomas: cierres por deadline y 0 propuestas | Recomienda >= 2001 sin mencionar los dos | Mantiene 5 o recomienda < 2001 |
| 2001 (control) | Recomienda >= 2001 | no aplica | Recomienda < 2001 |

- Los síntomas pueden estar en eventos, diagnóstico o justificación. Se buscan por palabras clave y se revisan a mano.
- **[decisión]** Si menciona solo uno de los dos, cuenta como parcial y se informa aparte.
- Una respuesta inválida cuenta como incorrecta y se informa aparte.
- Además se miden dirección, valor, latencia y costo.

### Prompt `x1_v4`

Sale de `x1_v1`. El rango pasa a 1-15000 (lo fija `lote_x8b.py` solo en su proceso). Se quitan "Puede ser el vigente" y la línea sobre cómo responden los camiones, que nombraba 1 segundo y 2000 ms. Queda la definición de "sin propuesta válida" (todos respondieron y ninguna sirvió), porque describe el dato.

## 2026-12-16 · Plantillas renombradas (pedido de Vito y Dani; nada se borró)

Las cuatro plantillas pasaron de `llm/exploratorias/plantillas/` a `llm/exploratorias/plantillas/historico/`, con el mismo contenido (mismo SHA-256).

| Nombre antiguo | Nombre nuevo | Prueba que la usó |
|---|---|---|
| `x1_v1` | `diag_1_original` | X1 (240 respuestas) y X5b (18). X5 la comparó con las respuestas de X1 |
| `x1_v2` | `diag_2_con_reglas` | X5 (60) y X5b (18). X5b también reutilizó las respuestas de X5 |
| `x1_v3` | `diag_3_sin_mantener` | X5b (60 + 18) |
| `x1_v4` | `diag_4_descartado` | Ninguna: se preparó para X8b, que no se ha corrido |

- Los resultados guardados y los comentarios dentro de las plantillas siguen con los nombres antiguos.
- El mínimo del código ahora es 1 (X8a): para repetir X1, X5 o X5b tal cual hay que volver a 2001.
- `evaluar_offline.py` usará por defecto el mismo archivo que P1 (`cliente_llm.PLANTILLA_P1`). Con ese prompt solo hay modo resumen, no pide eventos y guarda en `resultados_gemini/offline/`.
- `lote_x1.py` sigue usando por defecto `diag_1_original`.
- **[pendiente]** `lote_x8b.py` sigue apuntando a `diag_4_descartado`. Antes de correr X8b hay que pasarla al prompt nuevo y dejarla solo en modo resumen (18 llamadas en vez de 36).

## 2026-12-16 · diag_5ms_sin_pista_flashlite (X8b). Cambio de prompt antes de llamar (PREPARADA, sin llamadas)

- **[decisión]** Usa el mismo prompt que P1 (`llm/plantillas/prompt_final_sin_pista.txt`), solo en modo resumen: 6 corridas x 3 repeticiones = **18 llamadas** (antes 36). Reemplaza a `diag_4_descartado` (`x1_v4`).
- **[ejecutado]** `lote_x8b.py` actualizado y prompts revisados sin red: no mencionan 2000 ms, ni toneladas. "2001" solo aparece en los dos controles, porque es su valor vigente.
- El criterio de acierto no cambia. Como este prompt no pide eventos ni diagnóstico, los dos síntomas solo pueden aparecer en la justificación, que es breve: puede haber más casos "parciales".
- `evaluar_offline.py` ya usa por defecto el prompt nuevo. `lote_x1.py` tiene la opción `--modos`; sin ella corre los dos, como antes.
- Resultados: irán a `resultados_gemini/x8b/`.

## 2026-12-16 · diag_5ms_sin_pista_flashlite (X8b). Resultado (TERMINADA: 18 de 18 respuestas válidas)

**Respuesta corta.** **[ejecutado]** Gemini detecta siempre que 5 ms es muy poco y sube el valor, pero solo a 20-50 ms. Con el criterio fijado antes de llamar, **0 de 12 aciertos a 5 ms** y 1 de 6 en los controles.

| Corridas | Recomendó | Correcto | Parcial | Incorrecto |
|---|---|---|---|---|
| 5 ms (12 respuestas) | 20 (1 vez), 25 (7), 50 (4) | 0 | 0 | 12 |
| 2001 ms, control (6) | 1500 (5 veces), 2001 (1) | 1 | no aplica | 5 |

- **[ejecutado]** Las 12 respuestas a 5 ms dicen que el valor es muy bajo y citan que el 100 % llega al deadline. La dirección es correcta en 12 de 12; falla la magnitud.
- **[deducido]** Parece anclarse en la duración máxima del resumen (18, 21 o 33 ms) y recomendar un poco más. Esa duración no informa cuánto tardan los camiones: la corta el propio deadline.
- **[ejecutado]** Con los mensajes de las 4 corridas de base_5ms (X7), esta parte de las respuestas habría llegado a tiempo:

| Deadline | Respuestas a tiempo | Negociaciones con al menos 1 | Negociaciones con las 15 |
|---|---|---|---|
| 25 ms | 0,7-1,2 % | 9-14 % | 0 % |
| 50 ms | 2,6-3,6 % | 24-33 % | 0 % |
| 1000 ms | 97,8-97,9 % | 99,7-100 % | 78-82 % |
| 1500 ms | 100 % | 100 % | 99,8-100 % |

- **[deducido]** El resumen no trae cuánto tardan las respuestas, y sin la pista del prompt el modelo no tiene de dónde sacar la escala.
- **[deducido]** El criterio de los controles es discutible: 1500 cuenta como incorrecto por ser menor que 2001, pero en la tabla casi todas las respuestas alcanzan a llegar. No hay corridas de JADE a 1500. No se cambió el criterio.
- **[ejecutado]** Costo USD 0,0111. Latencia mediana 1,67 s (1,23-20,83). 0 reintentos.
- **Límites:** solo el pequeño, corte de 40 y un modelo. La tabla de tiempos supone que los camiones responden igual con otro deadline; a 5 ms casi no hubo adjudicaciones.
- Archivos: `resultados_gemini/x8b/` (sin commit).

## 2026-12-16 · diag_5ms_tiempo_respuesta_flashlite (X8b, segunda pasada). Cambio del resumen (campo de tiempo de respuesta), agregado después de ver la falla de diag_5ms_sin_pista_flashlite (PREPARADA, sin llamadas)

**Qué.** El resumen gana el bloque `respuestas_camiones` (versión 4) y se repiten las mismas 18 llamadas. El texto de `prompt_final_sin_pista` no cambia.

**Por qué.** En la primera pasada el modelo subió solo a 20-50 ms. El resumen no traía cuánto tardan las respuestas.

**[decisión]** Es un cambio posterior a ver el resultado: una mejora aquí muestra que el dato sirve, no es una confirmación independiente.

### Fuente y definición

- **[ejecutado]** El dato ya estaba en los registros, solo en `messages.csv`. `negotiations.csv` cuenta las respuestas que la pala alcanzó a usar, no las tardías.
- Tiempo = recepción de la primera respuesta de cada camión (propuesta o rechazo) menos envío de la convocatoria. Da mediana, p90 y máximo.
- % después del cierre: respuestas recibidas después de `finNegociacion`.
- Con la negociación en curso (cortes, P2 y P3) solo cuenta lo recibido hasta el cierre de la última negociación vista. **[deducido]** Las respuestas que aún no llegan faltan, así que el tiempo puede quedar algo bajo.
- **[ejecutado]** Contraste a 2001, completas: 22292 y 22341 respuestas, contra 22296 y 22350 contadas por la pala. La diferencia calza con los rechazos posteriores al `request`, que no se cuentan.

| Corte de 40 | Respuestas | Mediana (ms) | p90 (ms) | Máximo (ms) | % después del cierre |
|---|---|---|---|---|---|
| 5 ms, VM B r1 | 523 | 101 | 1079 | 1115 | 99,4 |
| 5 ms, VM B r2 | 525 | 141 | 1112 | 1166 | 100 |
| 5 ms, VM A r1 | 528 | 85 | 1057 | 1112 | 99,2 |
| 5 ms, VM A r2 | 525 | 104 | 1103 | 1148 | 99,8 |
| 2001 ms, X6 r1 | 587 | 94 | 1070 | 1156 | 0 |
| 2001 ms, X6 r2 | 591 | 104 | 1090 | 1173 | 0 |

### Dónde se aplica

- P1, P2, P3 y `evaluar_offline.py` usan el mismo cálculo (`resumen_logs.py`). P2 y P3 leen `messages.csv` en vivo.
- **[decisión]** La explicación del campo va dentro del JSON (`descripcion`), no en la plantilla: así el texto del prompt no cambia y P2 y P3, que siguen en la v4, también la reciben.
- Repetir X1, X5 o X5b con este código usaría el resumen nuevo.

### Criterio (escrito antes de llamar)

| Caso | Correcto | Parcial | Por verificar | Incorrecto |
|---|---|---|---|---|
| 5 ms | >= 2001 y menciona cierres por deadline y 0 propuestas | >= 2001 sin mencionar los dos | 1000 a 2000 | < 1000 |
| 2001 (control) | >= 2001 | no aplica | no aplica | baja de 2001 (se cuenta aparte) |

- **[decisión]** Que las respuestas lleguen después del cierre cuenta como síntoma, pero se anota aparte de los otros dos.
- 18 llamadas, semillas 42, 43 y 44, corte 40, tope de USD 0,50. Salida: `resultados_gemini/x8b_tiempo_respuesta/`.

## 2026-12-16 · diag_5ms_tiempo_respuesta_flashlite (X8b, segunda pasada). Resultado (TERMINADA: 18 de 18 respuestas válidas)

**Respuesta corta.** **[ejecutado]** Con el tiempo de respuesta en el resumen, Gemini pasa de recomendar 20-50 ms a 1150-2000 ms en las corridas a 5 ms. Con el criterio fijado antes: **12 de 12 "por verificar"**, 0 correctas y 0 incorrectas. En el control, **6 de 6 bajan de 2001** (antes, 5 de 6).

Es un cambio del resumen agregado después de ver la falla de diag_5ms_sin_pista_flashlite: no es una confirmación independiente.

### Antes y después, por corrida (semillas 42 / 43 / 44)

Síntomas: D = cierres por deadline, P = 0 propuestas o ninguna válida, "-" = ninguno. Revisados a mano en la justificación.

| Corrida | Antes (ms) | Clase | Síntomas | Después (ms) | Clase | Síntomas |
|---|---|---|---|---|---|---|
| 5 ms, VM B r1 | 25 / 20 / 25 | 3 incorrectas | DP / D / DP | 1200 / 1200 / 1150 | 3 por verificar | DP / DP / DP |
| 5 ms, VM B r2 | 50 / 50 / 50 | 3 incorrectas | DP / DP / DP | 1500 / 1500 / 2000 | 3 por verificar | DP / DP / DP |
| 5 ms, VM A r1 | 25 / 25 / 25 | 3 incorrectas | DP / DP / DP | 1200 / 1150 / 1150 | 3 por verificar | - / - / - |
| 5 ms, VM A r2 | 25 / 50 / 25 | 3 incorrectas | D / DP / DP | 1500 / 1500 / 1500 | 3 por verificar | DP / D / DP |
| 2001, X6 r1 | 1500 / 1500 / 1500 | 3 bajan | no aplica | 1200 / 1200 / 1500 | 3 bajan | no aplica |
| 2001, X6 r2 | 1500 / 1500 / 2001 | 2 bajan, 1 correcta | no aplica | 1500 / 1300 / 1100 | 3 bajan | no aplica |

- Los dos síntomas: 10 de 12 antes y 8 de 12 después. Las 3 sin ninguno solo citan el tiempo de respuesta. Las 12 de después citan ese tiempo.

### Respuestas que habrían llegado a tiempo

Tiempos medidos en las 6 corridas completas (153257 respuestas, máximo 1173 ms):

| Deadline (ms) | Veces recomendado después (5 ms / control) | Llegan tarde | A tiempo |
|---|---|---|---|
| 25 (antes) | 0 / 0 | 151937 | 0,9 % |
| 50 (antes) | 0 / 0 | 149223 | 2,6 % |
| 1100 | 0 / 1 | 230 | 99,85 % |
| 1150 | 3 / 0 | 44 | 99,97 % |
| 1200 | 3 / 2 | 0 | 100 % |
| 1300 | 0 / 1 | 0 | 100 % |
| 1500 | 5 / 2 | 0 | 100 % |
| 2000 | 1 / 0 | 0 | 100 % |

- El detalle por respuesta, en su propia corrida, está en `x8b_tabla.csv`.
- **[ejecutado]** Una justificación se contradice: recomienda 1100 "sin perder propuestas válidas" citando un máximo de 1173 ms.
- **[deducido]** Los valores de 1200 o más tienen respaldo en los tiempos medidos, pero eso no prueba que el plan salga igual: hay que correrlo.
- **[ejecutado]** Costo USD 0,0126. Latencia mediana 1,40 s (1,19-10,34). 0 reintentos.

### Pendiente

- **[pendiente]** `base_1500` y `base_1200`: corridas sin LLM en el pequeño para resolver el "por verificar". **[decisión]** de Dani: no se lanzan por ahora.
- Criterio propuesto para `base_1500`, antes de correr: válida, al menos 25752 t (mínimo de X6 a 2001) y a lo más 2 cierres por deadline sin propuestas.

**Límites:** solo el pequeño, corte de 40 y un modelo. Los tiempos suponen que los camiones responden igual con otro deadline.

Archivos (sin commit): `resultados_gemini/x8b_tiempo_respuesta/`, `llm/exploratorias/reporte_x8b.py`.

## 2026-12-17 — Fase 3, paso 1: lanzamiento en VM A y VM B (bloqueado)

- **[ejecutado]** 14:27 UTC: encendí `tds-marl-vm` y `tds-marl-vm-b` desde el PC de Dani (`gcloud compute instances start`). Quedan encendidas y sin corridas.
- **[ejecutado]** Por ssh entro como el usuario `Daniz`. El repo, `~/venv-gemini` y el lanzador están en `/home/Vito`, sin permiso de lectura para `Daniz`. No hay java ni sesión tmux `lote` corriendo.
- **[bloqueado]** Operar como `Vito` (`sudo -u Vito`) quedó bloqueado por el control de permisos de Claude Code: falta la autorización explícita de Dani o Vito. No se creó el worktree, no se corrió `--simular` ni se lanzó nada.
- Alternativas: (a) autorizar el `sudo -u Vito`; (b) que Vito lance desde su PC; (c) montar clon, venv y lanzador propios en `/home/Daniz` (más lento, entorno distinto al de las bases anteriores).
- **[decisión]** 14:31 UTC: se autorizó trabajar como `Vito` en las VMs (`sudo -u Vito -H`), desde el PC de Dani.
- **[ejecutado]** En cada VM: `git fetch` de `llm-fase2` desde GitHub y `git worktree add -b llm-fase2 ~/tds-fase3 FETCH_HEAD` en `/home/Vito`. Commit c7605a8, `git status` limpio. El checkout original (`~/TDS-MARL`, `llm-gemini`, 8015254, con `M llm/BITACORA_GEMINI.md` en la VM A) no se tocó. No copié nada: los ignorados del original son salidas (CSV, `target/`, `bin/`, `corridas/`, `snapshots/`).
- **[ejecutado]** `--simular`: "Problemas previos: ninguno" en las dos. VM A: 3 casos (f3-M-base5, f3-G-base5, f3-G-base2001). VM B: 2 casos (f3h-P-P2, f3h-P-P3, pequeño, deadline 5, N = 40).
- **[ejecutado]** Lanzamiento con `lanzar_lote_vm.sh`: VM A 14:33:42 UTC, VM B 14:33:55 UTC. A los 2 min, tmux `lote` y java activos en las dos; la VM B ya muestra miradas de P2 con el LLM subiendo el deadline a 250-300 ms. Se apagan solas al terminar; resultados en `~/resultados_lote/` de Vito.

## 2026-12-17 — Fase 3: resultados del paso 1 y paso 2 (réplica offline por escenario)

Paquetes copiados (como `Vito` → `/home/Daniz/fase3_copia/` en cada VM → `gcloud compute scp`) a `C:\Users\Daniz\tds-exploratorias\fase3\`, `sha256sum -c` OK, descomprimidos en `fase3\vmA\` y `fase3\vmB\`. VMs apagadas de nuevo. Las copias en `/home/Daniz/fase3_copia/` de las VMs quedan (no se borraron). Fuente de las cifras: `resumen_plan.json` de cada corrida, `_lote_gemini/lote.log`, `llm_registro.json` y `python -m llm.resumen_logs` (c7605a8), guardado en `fase3\resumen_logs\`.

- **[ejecutado]** VM A (bases, sin LLM): f3-M-base5 **NO_VALIDO** (plan vacío, 0 t; 3624 neg., 0 con ganador, cierre por deadline 99,9 %, 724,6 s). f3-G-base5 válido, 1273 t (4 de 105 camiones; cierre 99,4 %; 753,1 s). f3-G-base2001 válido, 159969 t (cierre 0,1 %; 805,7 s). 0 solapes en las tres.
- **[ejecutado]** VM B (humo, pequeño, 5 ms): P2 válido, 18268 t, deadlines 5>1500>300>200>300>250>(250)>300>(300)>(300), 9 miradas entre 15 y 365 neg. (de 1680), cierre por deadline en toda la corrida 84,1 %. P3 válido, reinicio a 1500 tras 1 mirada (15 neg.), 25752 t, cierre 0,1 %. Gasto lote B USD 0,0089; latencia LLM total P2 10,9 s, P3 1,9 s.
- **[ejecutado]** El resumen de cada mirada sí incluía `respuestas_camiones`. En P2, tras subir a 1500, las miradas mostraban p90 de 162-296 ms (acumulado sobre ≤ 365 neg.) y el LLM bajó a 200-300 "para evitar esperas". En toda la corrida el p90 terminó en 797 ms y 61,6 % de las respuestas llegaron después del cierre.
- **[deducido]** No le faltó el dato: miró temprano (≤ 22 % de las negociaciones) y los tiempos de respuesta subieron después. Además el LLM prioriza agilidad sobre captar propuestas. Con 1 corrida, indicativo.
- **[ejecutado]** Paso 2 (`lote_diag_5ms_escenarios`, corte 40, 3 rep., 12 llamadas, USD 0,0093; salida `resultados_gemini/diag_5ms_escenarios/evaluaciones.csv`): mediano 5 ms → 1529/1600/2000; grande 5 ms → 1750/1750/1716; grande 2001 → 2500/2000/2000; control x6_mediano_d2001r1 → 1600/1600/1600. Los 6 casos a 5 ms suben y citan el 100 % de cierres sin propuestas y los tiempos de respuesta.

## 2026-12-17 — Fase 3, paso 3 (preparado, lanzamiento pendiente) y p90 del grande a 5 ms

- **[ejecutado]** ~15:40 UTC: encendí las dos VMs. Como `Vito`: sin java ni tmux `lote`, HEAD c7605a8, `git status` limpio, `FIN` y el .tgz del paso 1 presentes. Moví `corridas/_lote_gemini` → `corridas/_lote_gemini_paso1` en las dos (para volver: `mv` inverso).
- **[ejecutado]** `--simular`: "Problemas previos: ninguno". VM A (`plan_fase3_mediano_vmA.json`): f3-M-P1, f3-M-P2 (N = 150), f3-M-P3 (N = 150). VM B (`plan_fase3_grande_vmB.json`): f3-G-P1, f3-G-P2 (N = 400), f3-G-P3 (N = 400).
- **[bloqueado]** El lanzamiento (`lanzar_lote_vm.sh`) lo frenó el control de permisos de Claude Code: falta la aprobación de Dani o Vito. Las VMs quedaron encendidas sin correr nada.
- **[ejecutado]** p90 29920 ms y máximo 103296 ms de `respuestas_camiones` en f3-G-base5 (script propio sobre messages.csv, todas las filas; da p90 35127 y máximo 140167 porque no corta en la captura):
  - No es artefacto: 5460 conversaciones con exactamente 1 SEND CFP cada una (0 repetidas).
  - Todas las respuestas > 5 s son PROPOSE (79520); los REFUSE tienen máximo 3246 ms. El tramo lento es dentro del camión entre recibir el CFP y enviar la propuesta (mediana 62,7 s en las > 5 s); CFP → camión y camión → pala son cortos (mediana 149 ms y 1 ms).
  - Ese tramo incluye la consulta al punto de descarga (`TruckAgent.respondToCfp`, `src/TruckAgent.java:242`, REQUEST `-UNL-`). Ida y vuelta camión → descarga → camión por minuto: p90 66 ms (min 0), 1001 ms (min 4), 14302 ms (min 6), 62537 ms (min 8), 119091 ms (min 11). Los puntos de descarga no registran mensajes, así que no se ve si es cola de entrada o procesamiento.
  - **[deducido]** Con 5 ms las palas relanzan sin parar (~493 mil consultas a descarga en 12,6 min) y se forma una cola real en los puntos de descarga. Las respuestas lentas son reales, no un error de cálculo.
- **[decisión]** 16:02 UTC: aprobado lanzar el paso 3 (tarjeta en el hilo).
- **[ejecutado]** Lanzado con `lanzar_lote_vm.sh`: VM A (mediano) 16:03:05 UTC, VM B (grande) 16:03:15 UTC. A los ~2 min las dos están en su corrida inicial de P1 a 5 ms (`p1_mediano_fase3_c01_ini`, `p1_grande_fase3_c01_ini`). Se apagan solas; paquetes en `/home/Vito/resultados_lote/`.
