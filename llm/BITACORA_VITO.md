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
| X0c | `base_15000` | Plan y duración a 15000 ms, el máximo del LLM, pequeño | sin LLM |
| X1 | `diag_csv_vs_resumen_flashlite` | Diagnóstico con CSV contra resumen, en cuatro cortes | gemini-3.5-flash-lite |
| X5 | `diag_con_reglas_flashlite` | Si agregar reglas nuestras al prompt mejora la recomendación | gemini-3.5-flash-lite |
| X5b | `diag_sin_mantener_flashlite` | Lo mismo sin la regla "mantén 2001", con corridas a 3000 y 4000 ms | gemini-3.5-flash-lite |
| X6 | `base_2001_vs_5000` | 2001 contra 5000 ms: duración y toneladas, pequeño y mediano | sin LLM |
| X7 | `base_5ms` | Qué pasa con un deadline absurdo de 5 ms, pequeño | sin LLM |
| X8a | `ajuste_codigo_rango_libre` | No es una corrida: cambios de código para aceptar de 1 a 15000 ms | sin LLM |
| X8b | `diag_5ms_sin_pista_flashlite` | Si el LLM detecta solo el deadline de 5 ms (corrida: 18 llamadas) | gemini-3.5-flash-lite |
| (sin código) | `base_1200`, `base_1500` | Si bajar de 2001 da el mismo plan: 1200 ms (VM A) y 1500 ms (VM B), pequeño, 1 corrida cada una | sin LLM |

Las entradas anteriores están en `llm/BITACORA_GEMINI.md`.

## 2026-12-16 · X7 (VM A). 5 ms sin LLM, pequeño, 2 corridas (TERMINADA: 2 de 2 terminaron, plan casi vacío)

**Qué.** 2 corridas base sin LLM con DEADLINE_MS = 5 ms en `tds-marl-vm`. Lo demás igual que X6: seed 42, plan fijo false, NINGUNO.

**Por qué.** El profesor guía pidió partir de un valor absurdo y que el LLM lo corrija. Este paso, sin LLM, muestra qué síntomas deja.

**Respuesta corta.** **[ejecutado]** No se cuelga ni lanza excepciones: termina en 12,1 min con 300 t y 0 t (X6 a 2001: 25752-27471 t). El sistema igual marca las dos corridas como válidas. El síntoma más claro es que más del 99,7 % de las negociaciones cierra por deadline, contra 0,13 % o menos a 2001.

### Resultado

| | X7 r1 (5 ms) | X7 r2 (5 ms) | X6 a 2001 (5 corridas) |
|---|---|---|---|
| Estado | terminó | terminó, plan vacío | terminaron |
| Duración de la negociación (min) | 12,08 | 12,08 | 11,72-12,29 |
| Toneladas descargadas en el turno | 300 | 0 | 25752-27471 |
| Solapes por pala | 0 en las 5 | 0 en las 5 | 0 en las 5 |
| `corrida_valida` | true | true | true |
| Mensajes (entregas) | 100757 | 101414 | 45619-48603 |
| Negociaciones cerradas | 1809 | 1811 | 1487-1589 |
| Con ganador que aceptó | 1 | 0 | 88-94 |
| Por deadline, sin propuestas | 1805 (99,8 %) | 1810 (99,9 %) | 0-2 |
| Respondieron todos, sin propuesta válida | 0 | 0 | 1384-1487 (93 %) |
| Disconfirm | 3 | 1 | 5-13 |
| Refuse después de request | 0 | 0 | 4-9 |
| Excepciones en el log | 0 | 0 | no revisado aquí |

### En qué cambia el CSV de negociaciones

- **[ejecutado]** Motivo de cierre: pasa de "No hubieron propuestas" a "deadline cumplido. No hubieron propuestas".
- **[ejecutado]** Duración mediana por negociación: 6-7 ms, contra 522-586 ms.
- **[ejecutado]** Respuestas contadas (propuestas más rechazos): 0 en 1794 de 1809 y en 1810 de 1811. A 2001 casi siempre son 15, una por camión.
- **[ejecutado]** Las 5 palas quedan iguales (358-363 negociaciones cada una). A 2001 siempre hay una con muchas menos (105-224, contra 320-366 en las otras).

### Por qué pasa

- **[ejecutado]** Los camiones sí responden, pero tarde: 23237 de 23242 propuestas (r1) y 23541 de 23542 (r2) llegaron con la negociación ya cerrada. El log repite "Mensaje recibido después del límite de tiempo" 23241 veces en r1 y 23542 en r2.
- **[ejecutado]** Con 5 ms, la última respuesta llega a los 777-916 ms (mediana) y a 1148 ms como máximo.
- **[deducido]** Calza con que cada camión revisa sus convocatorias una vez por segundo. Las pocas que alcanzan a llegar en 5 ms son casualidad.
- **[ejecutado]** La pala parte una negociación cada 2001 ms (mediana), igual en X6. **[deducido]** Por eso 5 ms no acorta la corrida.

### Qué vería el LLM

Se pasó `resumen_logs.py`, sin cambios, por las dos corridas.

| Señal | 5 ms | 2001 (r1 de X6) | ¿Delata? |
|---|---|---|---|
| `pct_cierre_deadline` | 99,8 y 99,9 | 0,1 | Sí |
| `pct_llega_deadline` | 100 y 100 | 0,8 | Sí |
| `pct_todos_responden_sin_propuesta_valida` | 0 y 0 | 93,1 | Sí |
| `propuestas_promedio` | 0,0 y 0,0 | 0,19 | Sí, junto con las anteriores |
| `pct_con_ganador` | 0,1 y 0,0 | 5,9 | Sí, pero también es bajo en una corrida sana |
| `plan.toneladas_descargadas_en_turno` | 300 y 0 | 25752 | Sí, solo en P1 |
| `corrida_valida`, `solapes_total` | true, 0 | true, 0 | **No** |
| Duración total | 12,1 min | 12,1 min | **No** |

- **[ejecutado]** En las primeras 40 negociaciones (donde disparan P2 y P3 en el pequeño), 39 y 40 de 40 cerraron por deadline. A 2001 son 0-2. Se llega a la 40 a los 0,23 min.
- **[ejecutado]** El resumen no dice que las propuestas llegaron tarde: `propuestas_promedio` da 0 y `mensajes` va en null. Eso solo se ve en `messages.csv` y en el log.

### Límites

- **[deducido]** El LLM solo puede responder entre 2001 y 15000, así que cualquier respuesta válida lo saca de 5 ms. Que suba el valor no prueba que detectó el problema: hay que mirar la justificación.
- `corrida_valida` y solapes = 0 no bastan como control: un plan vacío los cumple.
- Son 2 corridas, solo en el pequeño.
- `git_sucio: true` por la bitácora sin commit de esa VM, igual que en X6 del mediano. El commit es `8015254`.

### Cómo se hizo

- Copias de X6 en `corridas/_x7_5ms/` de la VM: tope de 60 min por corrida, y si una se cuelga o se cae se guardan sus CSV y sigue la otra. También corta si quedan menos de 6 GB de disco. Se probó antes con un Java falso; en las corridas reales no hizo falta.
- Integridad: los 974 archivos previos revisados siguen sin cambios. Actualizaciones reactivadas y VM apagada.
- Paquete: `x7_vm_a/x7_5ms_tds-marl-vm_20261216T171927Z.tgz`, SHA-256 `768c65ad36afd1053a8596d8c73a81ac6525ec13bd61150622399d6f9e78d319` (verificado en este PC).
- Comparación: `x7_vm_a/comparar_x7_x6.py`.

## 2026-12-16 · X8a. Pipelines preparados para el deadline absurdo (código y pruebas; falta decidir el prompt)

Rama `llm-gemini` (8015254) del clon: la rama de la fase 2 no está en este PC. Sin commits, sin tocar Java, sin VMs. El LLM real no se usó.

- **[ejecutado]** Rango del LLM: [1, 15000] en P1, P2 y P3 (antes [2001, 15000]). Fuera de rango: 3 intentos y respaldo, como antes.
- **[ejecutado]** P2 y P3 aceptan un deadline inicial de 1 o más (P1 ya lo aceptaba).
- **[ejecutado]** Respaldo: si el vigente es menor que 2001 se aplica 5000; si no, se mantiene el vigente. Columna nueva `llm_origen_deadline` ("LLM" o "respaldo, no LLM"). Categorías nuevas para no contarlo como acierto: `respaldo_no_llm` (P1, fuera de la comparación principal), `cambio_respaldo` (P2) y `reinicio_respaldo` (P3).
- **[ejecutado]** Plan válido = `corrida_valida`, 0 solapes por pala y toneladas > 0, en los pipelines y en `lote_gemini.py`. Con 0 t: "no valida: plan vacio"; el lote lo anota y sigue.
- **[ejecutado]** Con las corridas reales de X7: r2 (0 t) ahora queda no válida; r1 (300 t) sigue válida.
- **[ejecutado]** Pruebas sin red: 279, todas pasan (7 saltadas); antes eran 264. `verificar_codigo_original.py`: OK.
- **[ejecutado]** Una prueba de P2 fallaba a veces en Windows, también en el código original (1 de 30): el Java falso se caía si leía el archivo del deadline justo al reemplazarlo. El Java real ya captura ese error. Corregido en el falso: 30 de 30 bien.
- **[deducido]** En P1, si la corrida inicial a 5 ms da 0 t, el caso queda `inicial_no_valida` y fuera de la comparación principal, aunque el LLM corrija bien. Con 300 t entra.
- **[pendiente]** Textos del prompt: ningún archivo de plantilla se cambió. El intervalo ya sale "entre 1 y 15000" porque se arma con el mínimo del código.
- **[pendiente]** `lotes/lote_p3.py:342` y `lotes/noche.py:267` (lotes viejos de qwen3) siguen exigiendo 2001: con este código no parten.

## 2026-12-16 · Prompt final sin pista y plantillas renombradas (preparado; falta activarlo)

- **[ejecutado]** Nuevo `llm/plantillas/prompt_final_sin_pista.txt`: la v4 sin la línea "Cada camion revisa sus convocatorias una vez por segundo y responde una convocatoria cuando faltan 2000 ms o menos para su hora limite.". El resto del texto que recibe el modelo es idéntico. En los registros aparece como `final_sin_pista`.
- **[ejecutado]** El intervalo dice "entre 1 y 15000": sale de las variables de la v4 y del mínimo de X8a, no de un texto fijo.
- **[ejecutado]** P1 y `evaluar_offline.py` leen la misma constante, `PLANTILLA_P1` (`cliente_llm.py:96`). P1 acepta además `plantilla` en su configuración y la guarda, para que al retomar no cambie de prompt.
- **[pendiente]** `PLANTILLA_P1` todavía apunta a la v4, hasta que se apruebe el diff. P2 y P3 siguen en la v4: se integran en `llm-fase2`.
- **[ejecutado]** Plantillas `x1_v1` a `x1_v4` movidas a `historico/` con nombres nuevos (tabla en `BITACORA_DANI.md`). Los archivos de `resultados_gemini/` no cambiaron (SHA-256 antes y después).
- **[ejecutado]** Pruebas sin red: 286, todas pasan, con la constante en la v4 (7 saltadas) y, en una copia aparte, con el prompt nuevo activado (11 saltadas). `verificar_codigo_original.py`: OK.

## 2026-12-16 · Prompt final vigente y v5 a historico (continúa ajuste_codigo_rango_libre, X8a)

- **[ejecutado]** `prompt_final_sin_pista.txt` queda vigente en P1 y en `evaluar_offline.py` (`PLANTILLA_P1`, `cliente_llm.py:96`). P2 y P3 siguen en la v4 hasta integrarlo en `llm-fase2`.
- **[ejecutado]** `lote_gemini.py` informa las dos versiones: "v4 (P2 y P3) y final_sin_pista (P1)".
- **[ejecutado]** v5 movida a historico: solo se usó en E30 (offline, qwen3, 90 llamadas), nunca en corridas de JADE; creada en bb4d03b. Está en `llm/plantillas/historico/prompt_deadline_v5.txt`, con el mismo contenido.
- **[ejecutado]** Tabla de nombres de las pruebas al inicio de esta bitácora y de `BITACORA_DANI.md`. Los modelos se contrastaron con las bitácoras y los resultados guardados: todos coinciden.
- **[pendiente]** `base_15000` (X0c) no tiene registro en este PC.
- **[pendiente]** Si un lote mezcla P1 con P2 y P3, usarán prompts distintos hasta la integración: no son comparables entre sí.
- **[ejecutado]** Pruebas sin red: 287, todas pasan (7 saltadas). `verificar_codigo_original.py`: OK. Los archivos de `resultados_gemini/` y `resultados_llm/` no cambiaron (SHA-256 antes y después).

## 2026-12-15 · base_15000 (X0c). 15000 ms sin LLM, pequeño, 2 corridas (TERMINADA: 2 de 2 válidas)

**Qué.** 2 corridas base sin LLM con DEADLINE_MS = 15000 en `tds-marl-vm`. Lo demás igual que en `pipelines_lote_flashlite`: seed 42, plan fijo false, NINGUNO, sin tope de negociación.

**Por qué.** 15000 ms es el máximo que puede recomendar el LLM y no había corridas completas sobre 8000 ms.

**Respuesta corta.** **[ejecutado]** La negociación dura unas 3,5 veces lo que dura a 5000 ms y no hay más toneladas: 25752 t en las dos, igual a la más baja de las tres bases a 5000.

| | 15000 r1 | 15000 r2 | 5000 (rondas 1-3 de `pipelines_lote_flashlite`) | `base_2001` (X0) |
|---|---|---|---|---|
| Válida (completa, 0 solapes, t > 0) | sí | sí | sí, las 3 | sí, las 2 |
| Toneladas | 25752 | 25752 | 25752, 26052, 26352 | 26952, 26725 |
| Duración de la negociación (min) | 83,7 | 83,7 | 24,0, 23,5, 24,3 | 12,1, 11,7 |
| Mensajes | 45415 | 45365 | 48933, 48666, 46306 | 46869, 45911 |
| Negociaciones | 1480 | 1479 | 1599, 1588, 1509 | 1522, 1495 |
| Llegan al deadline (%) | 1,1 | 0,8 | 1,0, 1,1, 1,2 | 0,9, 0,7 |
| Todos responden, sin propuesta válida (%) | 92,9 | 93,1 | 93,4, 93,4, 92,8 | 92,2, 92,5 |
| Reintentos de pala | 1388 | 1387 | 1507, 1498, 1415 | 1426, 1400 |
| Espera mediana por negociación (ms) | 13628 | 13650 | 3559, 3611, 3544 | 516,5, 532 |

- *Reintento de pala:* negociación que sigue a otra de la misma pala que terminó sin ganador aceptado.
- **[deducido]** Lo que cambia es la espera: cada camión responde unos 2000 ms antes del deadline (`TruckAgent.java:231`).
- **[ejecutado]** La reserva provisoria de descarga dura 8 s fijos, menos que este deadline. No hubo solapes por pala.
- **Límites:** n = 2, no corresponde afirmar una diferencia de toneladas. X0 se corrió en otro equipo. Las rondas 4 y 5 a 5000 están en la VM B y no se usaron aquí.
- `git_sucio: true` por la bitácora sin commit de esa VM. Commit `8015254`.
- Cómo: copias de los scripts del lote en `corridas/_x0_15000/` de la VM (seguro de 360 min por corrida, sin consultar Gemini), respaldo de los CSV de la raíz y prueba en seco. Los 741 archivos previos revisados no cambiaron. Actualizaciones reactivadas y VM apagada.
- Paquete: `x0c_15000_tds-marl-vm_20261216T023618Z.tgz`, SHA-256 `7aae3475a650677ac62f28e604ef9a9af4b9ffa2d20c68b433ffdffa5a06ce5e`, verificado en el PC de Vito (`Documents/resultados_x0c/`).
- Con esto se cierra el pendiente "`base_15000` no tiene registro".

## 2026-12-16 · base_2001_vs_5000 (X6), mediano: lanzamiento

- **[ejecutado]** Las 10 corridas intercaladas (2001, 5000, …; 5 de cada una, seguro de 120 min) se lanzaron el 15-12 a las 23:44, hora de Chile, en `tds-marl-vm`, con copias de los scripts de `base_15000` en `corridas/_x6_mediano/`. A los 2 minutos corría bien.
- Los resultados están en `llm/BITACORA_GEMINI.md`, entrada "X6 del mediano".

## 2026-12-16 · Merge de llm-x8 en llm-fase2

Une `963d8f1` (llm-fase2) y `8a5ef70` (llm-x8). Sin corridas, sin tocar Java ni las VMs.

- **[ejecutado]** Chocaron 4 archivos: `BITACORA_GEMINI.md`, `cliente_llm.py`, `pipeline_p2.py` y `pipeline_p3.py`. La resolución se ensayó antes en un clon desechable y quedó en `llm/herramientas/resolver.py`. El merge es idéntico al ensayo, más ese archivo.
- **[decisión] El respaldo a 5000 vale solo en las miradas.** La primera consulta no decide el deadline: si falla, se conserva el vigente y se usa la primera mirada de respaldo. Su `llm_origen_deadline` queda vacío.
- **[decisión, Vito]** En P2, si el respaldo cambió el deadline y después lo cambió el LLM, el caso es `cambio_respaldo`: no cuenta como acierto del LLM.
- **[ejecutado]** Ese cambio posterior se registra aparte: columna `cambios_llm_tras_respaldo` en `p2_casos.csv` (`5000>8000@35` = de 5000 a 8000 con 35 negociaciones cerradas), detalle en `caso.json` (`cambio_resumen.llm_tras_respaldo`) y lista en `p2_tabla.md`. En P3 no hace falta: tras el reinicio no hay más consultas.
- **[ejecutado]** `llm_origen_deadline` agregado a los CSV de casos y de miradas de P2 y P3.
- **[ejecutado]** Arreglos que git no marcó: las dos ramas corregían la misma línea del Java falso y juntas lo rompían; una prueba esperaba que 2000 ms se rechazara; dos pruebas del lote suponían una sola consulta al LLM.

## 2026-12-16 · P2 y P3 pasan al prompt final sin pista

- **[ejecutado]** `prompt_deadline_fase2.txt` (`final_sin_pista_miradas`, antes v7) es el texto de P1 (`prompt_final_sin_pista.txt`), idéntico, más lo de cuándo volver a mirar: el párrafo que lo explica, las consultas restantes, la regla del reinicio (solo P3) y el campo `volver_a_mirar_en`. Una prueba falla si el resto deja de ser idéntico.
- **[ejecutado]** La pista de los 2000 ms también se quitó de la primera consulta (`final_sin_pista_primera`) y de la plantilla CSV provisoria (`final_sin_pista_miradas_csv`).
- **[ejecutado]** `lote_gemini.py` comprueba las tres versiones nuevas en vez de "v4".
- **[ejecutado]** Prompt de P2 armado para un caso a 5 ms, con 40 negociaciones sintéticas parecidas a `base_5ms` (X7): dice "El valor vigente es 5 ms" y "entre 1 y 15000", y no trae "2000 ms", "una vez por segundo" ni "2001".
- **[ejecutado]** Pruebas sin red: 319, todas pasan (8 saltadas). `verificar_codigo_original.py`: OK.
- **[ejecutado] Ojo con `pct_llega_deadline` bajo 10 ms.** Se calcula como duración ≥ deadline − 10 ms. Con 5 ms el umbral es −5, así que da 100 % siempre, aunque nadie llegue al deadline. El 100 % de `base_5ms` no prueba nada; `pct_cierre_deadline` (99,8 y 99,9) sí, porque sale del motivo de cierre. No se cambió: afecta también a P1 y a `diag_5ms_sin_pista_flashlite` (X8b).
- **[decisión, Vito]** Se dejan en el prompt las consultas restantes (P2 y P3) y la regla del reinicio (P3).
- **[pendiente] Corregir `pct_llega_deadline` con deadlines de 10 ms o menos** (detalle arriba: da siempre 100 %). Falta decidir con Dani cómo, porque cambia el resumen de P1, P2 y P3. Mientras tanto, a esos deadlines usar `pct_cierre_deadline`.
- **[pendiente]** Las plantillas nuevas no se han probado con Gemini real.
- **[pendiente]** `lote_gemini.py` todavía exige la rama `llm-gemini`: no parte desde `llm-fase2`.

## 2026-12-16 · llm-x8 reescrita y tiempo de respuesta de los camiones en P2 y P3

Sin corridas, sin tocar Java ni las VMs.

- **[ejecutado]** Dani reescribió `llm-x8` para quitar la línea de coautor: `de5a79e` pasó a ser `8a5ef70`, con el mismo contenido. El merge anterior se rehízo sobre `8a5ef70`, sin cambiar ningún archivo, antes de subirlo.
- **[ejecutado]** Merge de `bdd8a5d`: el resumen pasa a la versión 4, con el bloque `respuestas_camiones` (ver `BITACORA_DANI.md`). Chocaron `pipeline_p2.py`, `pipeline_p3.py`, `pipelines.py` y `resumen_logs.py`. Resolución: `llm/herramientas/resolver_respuestas.py`.
- **[ejecutado]** En la Fase 2 el resumen de P2 y P3 se arma en `miradas.py`, así que el bloque se agregó ahí: va en cada mirada, no solo en la primera.
- **[ejecutado]** La prueba de regresión exige que, sin ese bloque y sin el número de versión, el resumen siga idéntico byte por byte al de la fase 1.
- **[ejecutado]** Pruebas sin red: 320, todas pasan (8 saltadas). `verificar_codigo_original.py`: OK.
- **[pendiente]** Con `entrada_miradas` = `csv` (provisoria) el LLM no recibe `respuestas_camiones`: el CSV de negociaciones no trae ese dato.

## 2026-12-16 · base_1200 (VM A) y base_1500 (VM B), sin LLM, pequeño, 1 corrida cada una (EN CURSO)

**Qué.** 1 corrida base sin LLM del pequeño con `DEADLINE_MS = 1200` en `tds-marl-vm` y 1 con `DEADLINE_MS = 1500` en `tds-marl-vm-b`. Lo demás igual que X6 y X7: semilla 42, plan fijo false, `METODO_RESCHEDULING = NINGUNO`, demás `-Dtds.*` sin tocar.

**Por qué.** Respaldar el "por verificar" de X8b 2ª pasada: Gemini recomendó entre 1150 y 2000 ms, y la respuesta más lenta medida de un camión fue 1173 ms. Se quiere saber si bajar de 2001 da el mismo plan.

**Criterio para `base_1500`, fijado antes de correr.** Plan válido (0 solapes por pala y toneladas > 0), al menos 25 752 t (mínimo de X6 a 2001) y a lo más 2 cierres por deadline sin propuestas (`pct_cierre_deadline`, no `pct_llega_deadline`, que tiene un bug). Referencia: `base_2001` del pequeño, 26 052 t en 12,1 min. Para `base_1200` no se fijó criterio: se lee contra el mismo.

### Ejecución

- **[ejecutado]** Lanzadas el 16-12 a las 21:47 (VM A) y 21:50 (VM B), hora de Chile (00:47 y 00:50 UTC del 17-12), con confirmación de Vito. Las dos pasaron la comprobación previa (`--simular`).
- Copias de los scripts de X7 de cada VM en `corridas/_x9_base_1200/` y `corridas/_x9_base_1500/`. Solo cambian la carpeta, el plan (`plan_x9.json`, 1 paso, `deadline_ms` 1200 o 1500), el nombre de la sesión tmux y del prefijo de las corridas en la VM A (`x7` → `x9`) y la carpeta de destino del paquete en la VM A (`~/resultados_x9`). Lanzador: `bash corridas/_x9_base_XXXX/lanzar_x9.sh corridas/_x9_base_XXXX/plan_x9.json`.
- Manifiesto SHA-256 de `corridas/` antes de lanzar (1034 archivos en la A, 862 en la B), para revisar en el cierre que nada previo cambió.
- Commit en las VMs: `8015254` (rama `llm-gemini`), no `c3c43b9`. **[ejecutado]** `git diff 8015254 c3c43b9` fuera de `llm/` y `pruebas/` sale vacío: el Java es el mismo. Cambia `resumen_logs.py`, así que el resumen se recalcula en el PC con `c3c43b9`. No se usó bundle, para no tocar el checkout de la VM A (G4 sin commit).
- `git_sucio: true` en la VM A por `BITACORA_GEMINI.md` sin commit, igual que en X7.
- El encabezado del log de la VM A dice "LOTE X7 (pequeno, base a 5 ms)": es texto fijo de la copia; el caso y la corrida sí muestran deadline 1200.

### Resultados

- **[pendiente]**
