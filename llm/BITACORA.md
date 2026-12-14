# Bitácora del componente LLM (ramas `llm-piezas-comunes`, `llm-p1`, `llm-p3` y `llm-p2`)

Registro cronológico de lo que se hizo, por qué, qué alternativas se descartaron y de dónde sale cada afirmación. El manual de uso está en `llm/LEEME.md`. Este documento no lo reemplaza. El trabajo anterior, del 17 al 30 de noviembre (rama `cierre-schedule-inicial`, en la que la corrida termina al generar el plan inicial, se corren lotes y hay 9 parámetros configurables), está en `HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md`.

**Cómo leer las marcas.** Cada afirmación lleva una de estas etiquetas:

- **[leído]**: se leyó en el código o en un documento (se cita el archivo y la línea).
- **[ejecutado]**: se corrió un comando o un script y se da el resultado obtenido.
- **[deducido]**: es una inferencia o un supuesto que no se comprobó.
- **[decisión]**: la tomó el responsable del proyecto (el usuario) en la conversación de trabajo, con el número de la duda cuando corresponde.
- **[relatado]**: el usuario lo contó de una conversación con el profesor guía. No hay acta escrita.

**Contexto general.** El componente LLM recomienda `DEADLINE_MS` para la negociación inicial que arma el plan, en tres pipelines: P1 (post-hoc), P2 (ajuste en curso) y P3 (reinicio). No interviene en renegociaciones, en la reprogramación ni en la ejecución del plan (ver "Antecedentes"). Las entradas se organizan así:

- E0 a E24, rama `llm-piezas-comunes`: resumen de los logs, disparador, cliente LLM, LLM falso, elección del modelo y prompt.
- E25 a E27, rama `llm-p1`.
- E28 a E35, rama `llm-p3`.
- Desde E36, rama `llm-p2`.

Cada rama nace de la anterior, así que la bitácora de `llm-p2` es la más completa. Restricciones de las piezas comunes (E0 a E24): no se toca ningún `.java` (el punto de comparación es `41eedc7`), solo se usa la biblioteca estándar de Python (`psutil` es opcional) y no se modifican `correr_lote.py` ni `interfaz_lotes.py`. En P2 se autorizó un cambio mínimo de Java (E36).

---

## Antecedentes (antes de E0): alcance, pipelines y condiciones fijas

Esta sección resume decisiones anteriores al 2026-12-01 o tomadas fuera de esta bitácora, para que el informe pueda contar el proceso completo. Se escribió el 2026-12-12 a partir de las fuentes que se citan.

### Cambio de alcance: de la reprogramación a la negociación inicial

Cronología. Las fuentes de los puntos 2 y 3 son la memoria del proyecto y la conversación con Claude del 2026-11-17 ("Parámetro usarPlanInicialFijo en simulador"). No hay un documento formal.

1. **Tesis anterior y primera etapa del proyecto [leído].** El código de la tesis anterior compara métodos de reprogramación. Para eso, todas las corridas parten del mismo plan inicial, cargado desde un archivo y no negociado: `USAR_PLAN_INICIAL_FIJO = true`, acordado en la "reunion con el profesor, 14-oct-2026" (`src/PlanInicialFijo.java:15-21`). La primera etapa de este proyecto ponía al LLM en los episodios de reprogramación. Esos documentos (`FLUJO_EPISODIOS_LLM.md`, `DUDAS_PROFESOR.md` y `preprocesar_registros.py`) quedaron obsoletos (`HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md:161-163` y `:1468`).
2. **Corrección del enfoque, 2026-11-17 [decisión].** El usuario se dio cuenta de que el parámetro del plan fijo estaba en `true` y de que el enfoque se había entendido mal. El LLM debe ajustar los parámetros de la **negociación inicial**, antes de que se genere el plan, y no tocar la reprogramación. Ese día se fijó lo siguiente:
   - el LLM no interviene durante la simulación;
   - solo se consideran los parámetros de la negociación inicial;
   - todavía con la idea de que el LLM **no lee corridas anteriores**, idea que reemplazó el 2026-12-01 (ver más abajo).
   - Ver también `HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md:165-170`.
3. **Plan fijo en `false` [relatado], 2026-11-17.** El usuario informó que el profesor guía está de acuerdo con usar `USAR_PLAN_INICIAL_FIJO = false` en todas las corridas, con y sin LLM. Esto deja sin efecto, para esta tesis, el acuerdo del 14 de octubre, que servía a la tesis anterior.
4. **Consecuencia en el código [leído]:** `USAR_PLAN_INICIAL_FIJO = false` (`src/ParametrosSimulador.java:137` en `main`), `METODO_RESCHEDULING = NINGUNO` y la corrida termina al generar el plan (`TERMINAR_TRAS_PLAN_INICIAL = true`). Ver `HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md:270` y `:1714`. Solo se evalúa el plan; no se ejecuta en la simulación.
5. **Aclaración de diciembre de 2026 [decisión]:** el LLM recomienda el deadline de la negociación inicial que arma el plan (antes de ella, en P1, o durante ella, en P2 y P3) y nunca interviene en renegociaciones.
6. **Valores extremos del deadline.** El 2026-11-17 el usuario consideraba parte de la tesis estudiar cómo cambia el plan con deadlines altos y bajos. El 2026-12-12 decidió no hacer ese barrido (E45).

### Origen de los tres pipelines y de "un solo LLM"

- **[relatado]** (2026-12-01, `knowledge/claude/decision_tres_pipelines_llm.md` en los archivos del proyecto). El profesor guía indicó usar **un solo LLM**, en lugar de comparar varios, y construir y comparar tres pipelines en cada escenario:
  - **P1, post-hoc:** termina la negociación, el LLM lee los logs y sugiere un deadline, y se negocia de nuevo desde cero.
  - **P2, ajuste en curso:** el LLM sugiere un deadline durante la negociación y esta sigue con el valor nuevo.
  - **P3, reinicio:** el LLM sugiere un deadline durante la negociación, se descarta lo hecho y se empieza de nuevo.
- **Qué reemplazó [relatado]:** el diseño anterior, en el que el LLM actuaba antes de la negociación inicial, sin leer corridas anteriores.
- **[decisión]** El disparador de P2 y P3 lo define el equipo, porque el profesor no lo fijó (ver E7, E28 y E29). El modelo debe caber entero en la GPU (GTX 1660 Ti, 6 GB) para no competir por la CPU con JADE.
- **Por qué igual se compararon modelos (E14 a E17) [deducido]:** la comparación sirvió para elegir *cuál* es ese único LLM (viable, estable, barato y apoyado en el resumen), no para llevar varios modelos a los experimentos (E14, "Límite del método"). Los experimentos usan solo qwen3 (E23).

### Rango del deadline: por qué el mínimo es 2001 ms

- **[leído]** El camión revisa sus CFP cada 1 s y responde cuando faltan 2000 ms o menos para la hora límite (`TruckAgent.java:231`; ver E9).
- **[deducido]** (análisis del código, no medido; `knowledge/claude/hallazgos_cierre_schedule_inicial.md`, sección "Comportamiento según DEADLINE_MS"):
  - con D > 2000 ms, el camión espera y puede comparar los CFP de varias palas;
  - con D ≤ 2000 ms, responde de inmediato, sin comparar.
  - Por eso el efecto de D no sería monótono. El mínimo de 2001 mantiene el mismo comportamiento del camión que con el valor por defecto (5000). El techo de 15000 es configurable (E9).

### Variabilidad de la negociación inicial (dato previo)

- **[ejecutado]** (2026-11-17, `knowledge/claude/hallazgos_cierre_schedule_inicial.md`). Cuatro corridas del escenario pequeño con la misma configuración dieron entre 82 y 95 cargas. Dos corridas con 87 cargas compartían solo 40 de 522 tareas. Cualquier efecto del LLM tiene que superar ese ruido: hacen falta varias repeticiones y una comparación estadística.

---

## 2026-12-01 · E0. Comprobaciones iniciales

- **[ejecutado]** La carpeta del repositorio es
  `C:\Users\Vito\Documents\TDS-MARL` (no `TDS-MARL-main`, como decía el
  pedido); `origin` = `https://github.com/VJaraC/TDS-MARL`. El usuario
  confirmó que esa es la carpeta de trabajo **[decisión]**.
- **[ejecutado]** En la primera revisión el repositorio estaba en `main` y la
  rama `llm-piezas-comunes` no existía. Se detuvo el trabajo, como pedía el
  procedimiento; el usuario creó la rama desde `41eedc7`. Después:
  `git branch --show-current` → `llm-piezas-comunes`;
  `git merge-base --is-ancestor 41eedc7 HEAD` → sin error; árbol limpio.
- **[ejecutado]** `git cat-file -t cc87b39` → no existe; `git cat-file -t f5a5309` → `commit`.
- **[ejecutado]** En este PC `python3` es el acceso directo de Microsoft Store:
  `python3 ...` sale con código 49 ("Python was not found"). Todo se corrió con
  `python` (3.12.10). La documentación dirá "python3 (en Windows: python)"
  **[decisión, duda 1]**.
- **[ejecutado]** Entorno: Java 21.0.12.1, Maven 3.10.1, `psutil` 7.2.2
  instalado, `nvidia-smi` presente (GTX 1660 Ti). Como ambas herramientas
  existen, las pruebas que exigen su ausencia la simulan.
- **[ejecutado]** Estado inicial de las pruebas (sin cambiar nada):
  - `python pruebas/correr_pruebas.py` se detiene en la verificación:
    `ERROR: no se encontro el commit original cc87b39`.
  - Por separado: `test_estadisticas` 30 pruebas, **1 falla**
    (`test_codigo_actual_equivale_al_original`, que usa la misma constante,
    `pruebas/test_estadisticas.py:535-542`); `test_correr_lote` 38 OK (1 se
    salta); `test_interfaz` 19 OK. Total 87, como indicaba el pedido.
  - Ensayo en memoria (sin tocar el archivo) con `ORIGINAL = "f5a5309"`: el
    verificador pasa (37 archivos intactos, 9 modificados autorizados) y la
    prueba que fallaba también.

## 2026-12-01 · E1. Corridas base (datos de prueba)

- **[decisión]** Se usan las corridas de `C:\Users\Vito\Desktop\Corridas TDS-MARL\`,
  ya extraídas (no había archivo `.rar`), solo para leer. Nunca se copian al
  repositorio. Las pruebas que las usan se activan con la variable de entorno
  `TDS_CORRIDAS`.
- **[leído]** 15 corridas, `base_{pequeno,mediano,grande}_r01..r05`, deadline
  5000 ms. Todas traen `git_commit` = `a545b69…`, que **[ejecutado]** no
  existe en el repositorio local. Su `configuracion.json` sí trae los nueve
  parámetros, todos con origen `"codigo"` (valor por defecto). Los pesos están
  anidados en `pesos_seleccion_pala.w_*` y en `origen_parametros` se llaman
  `peso_*`. Basta con anotarlo **[decisión, duda 2]**.
- **[leído]** Las 15 corridas se hicieron **sin tope**
  (`tope_negociacion_min: null`, origen `"propiedad"`), aunque el defecto del
  código es 90 min (`ParametrosSimulador.java:212`). Los experimentos también
  serán sin tope; no se repiten las corridas base; se mantiene el aviso del
  techo/tope por si alguien lo activa **[decisión, duda 3]**.
- **[ejecutado]** Script de exploración (en el scratchpad de la sesión, no en
  el repo) sobre las 15 corridas:
  - en todas, `negociacion_inicial.csv` coincide fila a fila con el
    `negotiations.csv` crudo filtrado (`t_sim_ms = -1` y fin ≤ captura); el
    filtro **no descarta ninguna fila** en estas corridas, así que solo las
    pruebas sintéticas lo ejercitan;
  - el total, las negociaciones con ganador y los conteos por motivo
    coinciden con `resumen_plan.json`;
  - convertir las horas de texto de `negociacion_inicial.csv` a epoch con la
    zona horaria de este PC da los mismos ms que el crudo (zona CLST);
  - la columna `timestamp` del crudo es monótona en las 15 corridas, pero
    `finNegociacion` tiene inversiones de **hasta 3 ms** respecto del orden
    del archivo (0 a 8 inversiones por corrida);
  - no hay filas con `conversationId` "sin conversationID" en
    `negotiations.csv`: **[leído]** esa traza (`ShovelAgent.java:218-224`) se
    escribe en `messages.csv`.
- **[ejecutado]** Tasas observadas (tolerancia de 10 ms para "llega al deadline"):

  | | Pequeño | Mediano | Grande |
  |---|---|---|---|
  | Negociaciones | 1.479–1.593 | 2.886–3.022 | 4.296–4.699 |
  | Sin ganador | ≈94 % | ≈90 % | ≈87 % |
  | Llegan al deadline | 0,8–1,1 % | 3,0–3,3 % | 5,0–5,5 % |
  | DISCONFIRM | 0,5–0,8 % | 2,0–2,2 % | 2,9–3,1 % |
  | Cerradas por deadline | 0,1–0,2 % | 0,1–0,2 % | 0,1–0,3 % |

- **[ejecutado]** Leer entero `messages.csv` del grande r03 (252 MB, 1.672.759
  filas) y contar por performative: 1,2 s partiendo cada línea con `split` y
  2,9 s con el módulo `csv`.

## 2026-12-01 · E2. API de Ollama (verificada en la documentación oficial)

- **[leído]** en docs.ollama.com (páginas `api/chat`, `api/usage`, `api/tags`,
  `api/ps`, `api-reference/get-version`, `api-reference/show-model-details`,
  `api/errors`, `capabilities/structured-outputs`), consultadas el 2026-12-01
  mediante un agente de lectura web:
  - `POST /api/chat`: `model`, `messages`, `format` (acepta `"json"` o un
    **esquema JSON**), `stream` (por defecto `true`), `options` (con
    `temperature` y `seed`), `keep_alive` (texto como `"5m"` o número; la
    unidad del número no está documentada), `think`.
  - Respuesta no streaming: `message.content`, `done`, `done_reason`,
    `total_duration`, `load_duration`, `prompt_eval_duration`, `eval_duration`
    (**en nanosegundos**), `prompt_eval_count`, `eval_count`,
    `prompt_eval_cached_count` (en el esquema, pero no en el ejemplo).
  - Versión: `GET /api/version` → `version`.
  - `POST /api/show` **no devuelve el digest**. El digest está en
    `GET /api/tags` (`models[].digest`) y en `GET /api/ps`, que además informa
    `size_vram` y `context_length`.
  - Errores: JSON con campo `error`; 404 si el modelo no existe.
- **[deducido]** Nada de esto se ha podido ejecutar: Ollama no está instalado
  en el PC de desarrollo. El cliente se prueba con un servidor HTTP falso.

## 2026-12-01 · E3. Plan aprobado y dudas resueltas

El plan (módulos, formato del resumen, interfaz del disparador, formato del
registro, pruebas y etapas) fue aprobado con dos ajustes **[decisión]**:
tokens estimados = `ceil(caracteres / 3.5)` (no `/4`), y la fuente de datos
de los tres pipelines es el CSV crudo de negociaciones (epoch ms, en vivo o su
copia en `registros_negociacion/`) con el filtro de la fase inicial;
`negociacion_inicial.csv` solo se usa para validar en las pruebas.

Dudas resueltas **[decisión]** (el número es el de la lista de dudas del plan):

| # | Tema | Resolución |
|---|---|---|
| 1 | `python3` en Windows | Documentar "python3 (en Windows: python)". |
| 2 | Commit `a545b69` de las corridas | Solo anotarlo. |
| 3 | Tope | Experimentos sin tope; mantener el aviso techo/tope. |
| 4 | Zona horaria de `negociacion_inicial.csv` | Fuente = crudo (epoch); `negociacion_inicial.csv` solo para la prueba de equivalencia, documentando que asume la zona del PC. |
| 5 | Orden | `fin_ultima_ms` = fin de la última fila del archivo; minutos = máximo fin − mínimo inicio; documentar las inversiones de hasta 3 ms. |
| 6 | "% sin propuestas" | Motivo exacto, más una prueba: sin propuestas + cerradas por deadline (conteos) = `negociaciones_sin_propuestas` de `resumen_plan.json`, que usa `contains` (`EstadisticasPlanInicial.java:357`). |
| 7 | "% cerradas por deadline" | Solo el motivo `deadline cumplido. No hubieron propuestas` (`ShovelAgent.java:492`). |
| 8 | Tramos y unidades | Siete indicadores por tramo; porcentajes con 1 decimal en el resumen; umbrales como fracción en el disparador. |
| 9 | Nota de H19 | Fuera del JSON; en `LEEME.md`, en el docstring y en la tabla de calibración. |
| 10 | Corte al 25 % | Por cantidad de filas. |
| 11 | Estimación de tokens | `caracteres / 3.5`; la cifra real con `prompt_eval_count`. |
| 12 | Mensajes | Filas SEND por performative (= `envios_por_tipo`); en un corte parcial, mensajes con timestamp ≤ el de la última negociación vista; opcional y apagado por defecto. |
| 13 | Ventana del disparador | Se evalúa solo con la ventana llena. |
| 14 | Qué entrega el monitor | Las negociaciones hasta la fila que disparó, más la cifra de filas leídas hasta ese momento. |
| 15 | Umbral | `> U` estricto. |
| 16 | Reintentos | 3 intentos en total. |
| 17 | JSON inválido o fuera de rango | Reintentar agregando al prompt el motivo del rechazo; registrar el prompt de cada intento; si los 3 fallan, respaldo. |
| 18 | Respaldo y `llm_recomendacion` | Respaldo = mantener el deadline actual. `llm_recomendacion` = lo que propuso el modelo (null si no hubo valor válido); lo aplicado va en `llm_deadline_aplicado_ms`. |
| 19 | Valores por defecto | `timeout_s` 120, `keep_alive` "5m", semilla 42, modelo obligatorio; todo configurable. |
| 20 | Energía de la GPU | Línea base en reposo 1 s antes de la llamada, fuera de la latencia; registrar energía bruta y de reposo por separado, sin restar en el valor principal. |
| 21 | Procesos de Ollama | Sumar los procesos cuyo nombre empieza por `ollama`. |
| 22 | Regla simple (línea base) | Solo el mecanismo (`funcion=`), sin regla por defecto. |
| 23 | Salidas derivadas | En `resultados_llm/` dentro del repo, con commit; solo archivos pequeños; nunca las corridas crudas. La etapa 2 no lleva commit. |
| 24 | Documentación | `llm/LEEME.md` y una sola línea con el enlace en `COMO_CORRER.md`. |
| 25 | Campos `llm_*` de `configuracion.json` | Quedan para los pipelines, sin tocar Java. |

## 2026-12-01 · E4. Etapa 1: el verificador compara contra `f5a5309` (commit `0193466`)

- **Qué se hizo.** Se cambió solo la línea 22 de
  `pruebas/verificar_codigo_original.py`: `ORIGINAL = "cc87b39"` →
  `ORIGINAL = "f5a5309"`, con su comentario.
- **Por qué.** **[ejecutado]** `cc87b39` no existe en la copia local, así que
  la verificación fallaba y `correr_pruebas.py` no corría las demás pruebas.
  `f5a5309` es el mismo commit "Agrega preprocesador de registros…" en el
  historial de GitHub (dato del pedido; **[ejecutado]** `git cat-file -t f5a5309` → `commit`).
- **Alternativa descartada.** Poner `41eedc7`: el script compara contra el
  código original de Piero para comprobar que solo cambiaron los archivos
  autorizados; con `41eedc7`, que ya incluye esos cambios, pasaría siempre
  (indicación del pedido).
- **Resultado [ejecutado].** `python pruebas/correr_pruebas.py`: verificación
  OK y 87 pruebas, todas pasan (1 se salta en `test_correr_lote`). El mismo
  cambio arregla `test_estadisticas.VerificadorCodigoOriginal`.
  `git diff --exit-code 41eedc7 -- '*.java'` vacío.

## 2026-12-01 · E5. Etapa 3: resumen de logs (commit `de617eb`)

Archivos: `llm/__init__.py`, `llm/resumen_logs.py`, `pruebas/test_llm.py` y
el paso 5 en `pruebas/correr_pruebas.py`.

### Lectura

- **Fuente = CSV crudo** (`<prefijo>negotiations.csv`), con horas en epoch ms
  **[decisión, ajuste del plan y duda 4]**. Alternativa descartada: usar
  `negociacion_inicial.csv` en P1, porque **[leído]** escribe las horas como
  texto en la zona del JVM, sin zona (`EstadisticasPlanInicial.java:656-657`),
  y leerlas obliga a suponer la zona del PC que lee. Se sigue leyendo, pero
  solo para validar.
- **Un solo lector para los dos formatos.** El formato se detecta por el
  encabezado, recortando los espacios de los nombres de columna (**[leído]**
  `CsvNegotiationsLogger.java:17`; hallazgo H28). Ambos se normalizan a la
  misma tupla `Negociacion`; en el crudo `ganador` vale `"null"` y en el
  inicial `""`: los dos pasan a `None`.
- **El motivo de cierre se toma del medio de la fila**: columnas fijas desde
  la izquierda y desde la derecha. **[deducido]** Ningún motivo conocido
  tiene comas (**[leído]** `ShovelAgent.java:236, 492, 575, 595, 608, 992`),
  pero así una coma futura no corre las columnas. Hay una prueba con un motivo
  con coma.
- **Filtro de fase inicial** igual al de `EstadisticasPlanInicial`
  (**[leído]** `:325` `t_sim_ms = -1` y `:330` `fin > captura` se descarta).
- **Lectura incremental por bytes.** Guarda el byte hasta el último salto de
  línea leído; una última línea sin `\n` se deja para la próxima lectura;
  tolera que el archivo no exista; si el archivo se achica, vuelve al byte 0 y
  lo anota en `avisos`. **[leído]** en un comentario de
  `CierrePlanInicial.java:86-89`: la corrida siguiente borra
  los CSV crudos al iniciar (`InicializadorSimulador.limpiarArchivosPrevios`).
  Alternativa descartada: leer por líneas con `readline` y `tell`, que en modo
  texto no da posiciones de byte fiables.

### Resumen

- **Una sola función, `resumir()`**, para P1 y P2/P3; `resumir_corrida()` es
  un atajo para una corrida terminada (con `fraccion` simula una corrida en
  curso: `motivo_fin_negociacion = "en_curso"`).
- **Definiciones** (todas sobre el motivo exacto o sobre columnas existentes):
  ver el docstring de `llm/resumen_logs.py`. "% sin propuestas" usa el motivo
  exacto **[decisión, duda 6]**; "% cerradas por deadline" usa solo
  `deadline cumplido. No hubieron propuestas` **[decisión, duda 7]**.
- **Tramos**: tramo i = filas `[⌊i·n/T⌋, ⌊(i+1)·n/T⌋)` en el orden del
  archivo; un tramo vacío lleva sus indicadores en `null`. Siete indicadores
  por tramo **[decisión, duda 8]**.
- **Minutos** = (máximo fin − mínimo inicio) / 60000, como
  `duracion_negociacion_inicial_ms` (**[leído]** `EstadisticasPlanInicial.java:363-364`).
  `fin_ultima_ms()` = fin de la última fila **[decisión, duda 5]**.
- **Nota de DISCONFIRM espurios (H19)**: en el docstring del módulo, no en el
  JSON **[decisión, duda 9]**.
- **Mensajes (opcional)**: filas SEND por performative, mismo criterio que
  `envios_por_tipo` (**[leído]** `EstadisticasPlanInicial.java:435` al menos 9
  columnas, `:437` `t_sim_ms = -1`, `:439` hasta la captura, `:449-451` SEND
  por performative) **[decisión, duda 12]**. El corte se hace comparando los
  textos de fecha (mismo formato y mismo reloj del JVM): **[deducido]** no
  depende de la zona horaria.
- **`ultimas_filas`**: se incluyen los campos normalizados (pala, inicio, fin,
  duración, motivo, ganador, propuestas, rechazos), sin `conversationId`.
  **[deducido]** El identificador no aporta información al LLM y gasta tokens.
- **Tamaño**: JSON compacto; tokens = `ceil(caracteres / 3.5)`
  **[decisión, duda 11]**. Es solo una estimación.
- **Formato aprobado** **[decisión]** después de ver un ejemplo real
  (`base_mediano_r01` completa y cortada al 25 %). El bloque `origen` de
  `parametros_negociacion` se deja como está, sin reducir.

### Agregados fuera del plan

1. **Captura del plan sin depender de la zona horaria**
   (`captura_ms_desde_resumen`). Problema **[leído]**: `resumen_plan.json`
   guarda `captura_plan` como texto local sin zona. Solución: el desfase de la
   zona = `inicio_primera_negociacion` (texto, leído como si fuera UTC) − el
   menor `inicio_ms` del crudo con `t_sim_ms = -1`; captura =
   `captura_plan` (como UTC) − desfase. Supuestos **[deducido]**: la primera
   negociación termina antes de la captura (cierto en cualquier corrida con
   plan) y no hay cambio de horario durante la corrida. Alternativas
   descartadas: suponer la zona del PC (justo lo que se quería evitar) y
   filtrar por la columna `timestamp` del crudo (es la hora de escritura, no
   `finNegociacion`; no es el mismo criterio de `EstadisticasPlanInicial`).
   **[ejecutado]** Prueba con cuatro desfases (−3, 0, +9 y +5,5 h).
2. **`correr_pruebas.py` omite el paso 5 en el release.** **[leído]**
   `empaquetar_release.py:54` copia una lista fija de pruebas que no incluye
   `test_llm.py` (ni `llm/`). Sin el cambio, "Correr pruebas.bat" del release
   fallaría al no encontrar el módulo. Se omite el paso si falta el archivo,
   igual que ya se omitía la verificación cuando no hay git. **[ejecutado]**
   Simulación del release en el scratchpad (sin `.git` ni `test_llm.py`):
   "Omitida", código 0. Alternativa descartada: modificar
   `empaquetar_release.py`, que no estaba autorizado en esta tarea.
3. **Medición de la lectura de mensajes** **[ejecutado]**:
   `resumir_corrida` sin mensajes tarda 0,01–0,03 s; con mensajes, 0,08 s
   (pequeño, 11 MB), 0,44 s (mediano, 73 MB) y 1,35–1,46 s (grande,
   231–252 MB, las cinco corridas).

### Pruebas y resultados

- **[ejecutado]** `pruebas/test_llm.py`, 22 pruebas: formatos, ganador nulo,
  motivo con coma, filtro de fase inicial, lectura incremental con línea
  cortada (incluso el encabezado a medias), archivo que se achica, totales,
  tolerancia, tramos (y tramos vacíos), por pala, cobertura con inversión de
  3 ms, `ultimas_k`, formato y tamaño, mensajes con corte, corrida sintética
  (crudo igual a inicial, captura, corte al 25 %, línea de comandos) y 2
  pruebas con corridas reales.
- **[ejecutado]** Con `TDS_CORRIDAS` apuntando a las corridas base: en las 15
  corridas el resumen del crudo filtrado es idéntico al de
  `negociacion_inicial.csv`; el total, con ganador y por motivo coinciden con
  `resumen_plan.json`; sin propuestas + cerradas por deadline =
  `negociaciones_sin_propuestas`; los mensajes coinciden con `envios_por_tipo`
  y `envios_total` (11,3 s las dos pruebas).
- **[ejecutado]** `python pruebas/correr_pruebas.py`: 109 pruebas (87 + 22),
  todas pasan (1 se salta); sin `TDS_CORRIDAS` se saltan las 2 de corridas
  reales. `git diff --exit-code 41eedc7 -- '*.java'` vacío.
- **[ejecutado]** Tamaño del resumen (r01, JSON compacto, sin mensajes):
  pequeño 2.196 caracteres (~628 tokens), mediano 2.576 (~736), grande 2.981
  (~852). Cortado al 25 % el tamaño es casi el mismo (−5 a −17 caracteres).
  Con mensajes, +160 a +175 caracteres.
- **[ejecutado]** Observación en `base_mediano_r01`: los 62 DISCONFIRM y los 41
  "refuse tras request" ocurren dentro del primer 25 % de las negociaciones;
  el último tercio de la corrida completa es 100 % barrido.

## 2026-12-01 · E6. Bitácora (commit `530793c`)

- **[decisión]** Se pidió documentar todo en `llm/BITACORA.md`: una entrada
  por etapa y por decisión importante, con fecha, qué se hizo, por qué,
  alternativas descartadas y fuente, distinguiendo lo leído, lo ejecutado y lo
  deducido. Se actualiza al cerrar cada etapa. `llm/LEEME.md` queda solo como
  manual de uso.
- Las entradas E0 a E5 se reconstruyeron a partir de la conversación de
  trabajo y de los commits `0193466` y `de617eb`.

## 2026-12-01 · E7. Etapa 4: disparador, monitor y simulador de calibración

Archivos: `llm/disparador.py`, `llm/calibrar_disparador.py`, pruebas nuevas
en `pruebas/test_llm.py` y un cambio menor en `llm/resumen_logs.py`.

### Diseño del disparador

- **La regla se evalúa después de cada negociación, no en cada lectura.**
  Por qué: así el momento del disparo (en negociaciones) no depende del
  intervalo de lectura del monitor, y la calibración sobre corridas hechas da
  exactamente lo mismo que el monitor en vivo. **[ejecutado]** Dos pruebas lo
  comprueban: una sintética que escribe el archivo en trozos que cortan líneas
  y una con la corrida real `base_pequeno_r01` copiada en trozos de 4.093
  bytes. En las dos, el monitor dispara en las mismas negociaciones que la
  reproducción. Alternativa descartada: evaluar una vez por lectura, que
  haría depender el resultado de la frecuencia de lectura.
- **Interfaz común** (`Regla`): `actualizar(nuevas)` observa las
  negociaciones una por una y devuelve los disparos; cada regla define solo
  `_observar(neg)` y `condicion()`. La base aplica los parámetros comunes. Las
  reglas de ventana guardan contadores incrementales (deque más un contador),
  para que la calibración no recorra la ventana completa en cada paso.
- **Parámetros comunes** (definiciones elegidas aquí **[deducido]**, el pedido
  no las fijaba con este detalle):
  - `calentamiento` K: se evalúa desde la negociación número `max(K, 1)`, es
    decir, después de haber visto K;
  - `max_disparos`: por defecto 1; `None` = sin límite;
  - `espera`: tras un disparo en la negociación n, el siguiente puede ocurrir
    desde la n + espera.
- **Reglas** y sus eventos: llega al deadline (`duracion >= deadline − tolerancia`,
  como en el resumen), cierre por deadline (motivo exacto), sin ganador
  (motivo distinto de `recibi inform. ganador acepto`, el complemento de
  `pct_con_ganador`), DISCONFIRM (motivo exacto, con la nota de H19) y
  `cada_n`. Umbral como fracción **[decisión, duda 8]**, `> U` estricto
  **[decisión, duda 15]**, solo con la ventana llena **[decisión, duda 13]**.
- **Combinación**: las reglas internas solo aportan su condición; el
  calentamiento, el máximo y la espera van en la combinación, y ponerlos en
  una regla interna es un error de configuración. **[deducido]** Así no hay
  dos calentamientos que se contradigan.
- **Configuración** desde un dict o texto JSON (`crear_regla`). `deadline_ms`
  se inyecta en `tasa_llega_deadline` si la configuración no lo trae (el
  monitor y el calibrador conocen el deadline de la corrida). Errores de
  configuración → `ValueError` con un mensaje claro. Reglas nuevas:
  `registrar_regla(nombre, Clase)` (hay una prueba que lo hace).
- **Monitor en vivo** (`MonitorEnVivo`): usa `LectorIncremental` de la pieza
  1. Cada disparo trae `negociaciones` (hasta la fila que disparó) y
  `negociaciones_leidas` y `filas_leidas` (lo leído al detectarlo)
  **[decisión, duda 14]**, más `fin_ultima_ms` (fin de la fila que disparó) y
  `hora_deteccion_ms` (reloj del PC, solo informativo). Si el archivo se
  achica (otra corrida), descarta lo visto y reinicia la regla. Un error en el
  aviso (`al_disparar`) o al leer se anota en `avisos` y el monitor sigue. No
  detiene ni modifica la corrida (eso es de P2 y P3). Tiene una línea de
  comandos para probarlo durante una corrida real (`python -m llm.disparador`).

### Simulador de calibración

- Lee cada corrida del CSV crudo con el filtro de fase inicial
  (`rl.leer_corrida`, la función que se extrajo de `resumir_corrida` para no
  duplicar la lectura; el resumen no cambió: las pruebas de la etapa 3 siguen
  pasando) y entrega las negociaciones una por una.
- Por combinación y escenario reporta corridas con disparo, momento del primer
  disparo (mediana, mínimo y máximo en negociaciones; en minutos solo como
  información, con las horas del registro: fin de la negociación que disparó −
  inicio de la primera) y fracción vista. Salidas: `calibracion.csv`,
  `calibracion_detalle.csv`, `calibracion_tabla.md` (con la nota de H19,
  **[decisión, duda 9]**) y `grilla.json`.
- Se deja de leer una corrida cuando la regla ya alcanzó `max_disparos`; eso
  no cambia ningún disparo.
- **Grilla propuesta** (`grilla_por_defecto`, 91 combinaciones): `cada_n` con
  n = 100, 250, 500 y 1000; cada regla de tasa con ventanas de 25, 50 y 100 y
  calentamientos de 30 y 100; umbrales alrededor de las tasas totales
  observadas (E1); tres combinaciones de llega al deadline con DISCONFIRM.
  **[ejecutado]** 91 combinaciones × 15 corridas en 1,3 s.

### Hallazgo al probar el calibrador con las corridas reales

- **[ejecutado]** Con la grilla propuesta, casi todas las reglas de tasa se
  disparan en el primer momento en que se pueden evaluar (al terminar el
  calentamiento o al llenarse la ventana), o nunca si el calentamiento supera
  la fase inicial (por ejemplo, 0/5 en el pequeño con calentamiento 100 y
  umbral ≥ 0,05).
- **[ejecutado]** Análisis con ventana de 50 en r01 y r03 de cada escenario:
  los DISCONFIRM y las negociaciones que llegan al deadline se concentran al
  **comienzo** de la negociación. En las primeras 30 negociaciones hay de 8 a
  11 DISCONFIRM y de 4 a 14 que llegan al deadline. La última negociación con
  tasa de DISCONFIRM > 0,05 en la ventana es la 66–68 en el pequeño, la
  179–190 en el mediano y la 756–1.021 en el grande; para "llega al deadline"
  > 0,05, la 71–76, la 200–201 y la 781–1.044. Después, las tasas por ventana
  quedan casi en 0. La tasa sin ganador llega a 1,0 en todas las corridas.
- **[deducido] HIPÓTESIS NO VERIFICADA sobre la causa.** Al comenzar, todas
  las palas negocian a la vez con todos los camiones; los camiones tienen
  muchos CFP superpuestos, lo que favorecería los DISCONFIRM (incluidos los
  espurios de H19b, con CFP de horas en 0 al inicio), y después de un
  DISCONFIRM la pala espera el deadline completo (H21). Eso explicaría que las
  dos tasas suban juntas al comienzo. No se comprobó con instrumentación ni
  con un análisis de los mensajes; es solo una explicación posible, coherente
  con H19 y H21. Lo verificado es la concentración al comienzo, no su causa.
- **Qué se hizo con esto:** nada en el código. La grilla y la elección del
  criterio son decisiones del usuario (ver E8).

### Pruebas y resultados

- **[ejecutado]** 20 pruebas nuevas en `pruebas/test_llm.py` (42 en total):
  - cada regla se dispara exactamente en la negociación esperada (secuencia
    de eventos conocida con ventana 4: umbral 0,24 → 4; 0,25 → 8; 0,5 → 16;
    0,75 → nunca);
  - calentamiento, máximo de disparos y espera;
  - ventana llena, tolerancia, combinaciones Y/O;
  - configuración desde dict o JSON, errores, registrar una regla nueva;
  - monitor: en vivo igual a la reproducción, filas leídas y filtro, archivo
    nuevo, error en el aviso, en un hilo, línea de comandos;
  - calibrador con corridas sintéticas (conteos, mediana, fracción, minutos,
    archivos de salida, tabla) y validez de la grilla por defecto.
- **[ejecutado]** `python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`:
  129 pruebas (87 + 42), todas pasan (1 se salta en `test_correr_lote`).
  `git diff --exit-code 41eedc7 -- '*.java'` vacío.
- Un cálculo a mano mío en una prueba estaba mal (esperaba el disparo en la
  negociación 15 con calentamiento 10; la ventana ya tenía 2 de 4 en la 10).
  Se corrigió la prueba, no el código, después de verificar la secuencia a mano.

## 2026-12-01 · E8. Etapa 4 aprobada; decisiones para la grilla de la etapa 6

- **[decisión]** Etapa 4 aprobada. El criterio del disparador sigue sin
  decidirse: no se toma ninguna decisión sobre qué regla usar.
- **[decisión]** No subir el calentamiento a 250, 500 o 1000 (lo había
  sugerido en el informe de la etapa 4). Razón dada por el usuario: si la
  actividad (DISCONFIRM y llega al deadline) está en las primeras ~70 / ~200 /
  ~1000 negociaciones según el escenario, un calentamiento alto hace que las
  reglas se evalúen cuando esa fase ya terminó. Alternativa descartada, por
  lo tanto: la ampliación que yo propuse.
- **[decisión]** En la etapa 6 se propondrá una grilla que explore **dentro**
  de esa fase: calentamientos y ventanas chicos (10, 20, 30, 50), umbrales
  altos (0,1; 0,2; 0,3; 0,5) y `cada_n` bajos (25, 50, 100), con valores
  ajustados por escenario. Antes de correrla se muestra la grilla con lo que
  se espera aprender de ella.
- **[decisión]** La tabla de calibración debe indicar, por escenario y para
  cada corrida (no solo r01 y r03), en qué negociación termina la fase de
  DISCONFIRM / llega al deadline.
- **[decisión]** Registrar que la causa propuesta para esa fase es una
  hipótesis no verificada (hecho en E7).

## 2026-12-01 · E9. Etapa 5: cliente LLM, LLM falso y medición del costo

Archivos: `llm/cliente_llm.py`, `llm/medicion_costo.py`,
`llm/plantillas/prompt_deadline.txt`, `llm/plantillas/reintento_deadline.txt`
y 22 pruebas nuevas en `pruebas/test_llm.py`.

### Cliente y validación

- **Interfaz común** `recomendar(resumen, deadline_actual, contexto=None) ->
  resultado`. La clase base hace todo lo común (prompt, intentos, validación,
  respaldo, costo y registro); `ClienteOllama` y `LLMFalso` solo implementan
  la llamada y la información del modelo. Así el LLM falso produce
  exactamente el mismo resultado y registro que el real **[ejecutado]**
  (prueba `test_mismo_formato_que_el_llm_falso`: mismas claves, en el mismo
  orden).
- **`ClienteOllama`**: `POST /api/chat` con `stream: false`, `format` = esquema
  JSON `{deadline_ms: integer, justificacion: string}`, `options.temperature`
  (0), `options.seed` (42), `keep_alive` ("5m"), `timeout_s` 120, modelo
  obligatorio **[decisión, duda 19]**. Nombres de campos según la
  documentación oficial (E2). El digest se toma de `/api/tags` y la VRAM del
  modelo de `/api/ps`, después de la llamada y fuera de la latencia. `think`
  no se envía salvo que se configure: **[deducido]** así se usa el
  comportamiento por defecto del modelo, sin decidirlo por el usuario.
- **Validación**: JSON bien formado; `deadline_ms` entero en [2001, techo];
  techo por defecto 15000. Decisiones mías **[deducido]**: `true`/`false` y
  `6500.0` no cuentan como enteros (el esquema pide `integer`); una respuesta
  válida sin `justificacion` se acepta con un aviso (la justificación no
  cambia el valor aplicado).
- **Avisos sin rechazar**: valor sobre 8000 ms (**[leído]**
  `ReservasDescarga.java:29`, `DURACION_RESERVA_REAL_MS = 8_000L`); techo ≥
  17000 con el tope activo (H6). **[ejecutado]** Con el techo de 15000 el
  segundo aviso no se activa.
- **Tope por defecto del cliente = 90 min**, el defecto del código Java
  (**[leído]** `ParametrosSimulador.java:212`). Decisión mía **[deducido]**:
  ante la duda, el aviso se activa. Los pipelines deben pasar el valor de
  `configuracion.json` (en los experimentos, `null` **[decisión, duda 3]**);
  la línea de comandos `probar` ya lo hace.
- **Reintentos**: 3 intentos en total **[decisión, duda 16]**. Cuando el
  modelo respondió algo inválido (JSON inválido o fuera de rango), el
  siguiente prompt agrega el motivo del rechazo **[decisión, duda 17]**, con
  la plantilla `reintento_deadline.txt`, que también incluye la respuesta
  rechazada (recortada a 500 caracteres). Los rechazos se acumulan: el tercer
  intento ve los dos anteriores. Decisión mía **[deducido]**: cuando no hubo
  respuesta (tiempo agotado, error HTTP o de conexión), se reenvía el mismo
  prompt, porque no hay nada que explicarle al modelo. Se registra el prompt
  de cada intento.
- **Respaldo**: si los 3 intentos fallan se mantiene el deadline actual.
  `llm_recomendacion` es el valor del modelo solo si fue válido; lo aplicado va
  en `llm_deadline_aplicado_ms` **[decisión, duda 18]**.

### Prompt (borrador)

- **[leído]** Los hechos del código que el prompt menciona se verificaron:
  - hora límite del CFP = inicio + `DEADLINE_MS` (`ShovelAgent.java:412` y `:430`);
  - la pala decide al vencer el plazo (`:461`) o apenas recibe respuesta de
    todos los camiones (`:216`);
  - el camión revisa sus CFP cada 1 s (`TruckAgent.java:132`) y responde
    cuando faltan ≤ 2000 ms (`:231`).
- Además de lo acordado (qué es el deadline, el resumen, el intervalo y el
  formato), agregué una frase con la definición de `pct_llega_deadline`
  (duración ≥ deadline − 10 ms) y de `tramos`. Es una definición, no una
  hipótesis ni una sugerencia de valor, pero **queda para revisión del
  usuario**.
- Las líneas que empiezan con `#` son comentarios y no se envían.

### Medición del costo

- **GPU**: un solo proceso `nvidia-smi ... -lms 200 -i 0` durante la llamada,
  leído en un hilo. **[ejecutado]** En este PC (GTX 1660 Ti) entrega una
  muestra cada ~210 ms y la primera a los ~58 ms; lanzar una consulta suelta
  cuesta ~59 ms. Por eso se descartó lanzar un `nvidia-smi` por muestra.
- **Energía**: integral de la potencia por la regla del trapecio entre la
  primera y la última muestra. Es una **estimación** y mide la GPU completa
  (escritorio incluido), no solo Ollama.
- **Línea base en reposo**: 1 s antes de la llamada, fuera de la latencia; se
  registra aparte (`gpu_reposo.energia_reposo_j`) y no se resta del valor
  principal **[decisión, duda 20]**. **[ejecutado]** En este PC: 12,07 W de
  promedio, ~1.559 MiB de VRAM y 3,4 % de uso, con 5 muestras.
- **[ejecutado]** En una llamada de menos de un milisegundo (el LLM falso),
  `nvidia-smi` no alcanza a entregar muestras: la GPU queda en `null` con el
  aviso correspondiente. Con Ollama, las llamadas durarán segundos.
- **CPU y RAM** (`psutil`): suma de los procesos cuyo nombre empieza por
  `ollama` **[decisión, duda 21]** y el proceso Java si se entrega su PID.
  `cpu_pct` puede pasar de 100 (100 = un núcleo).
- **Sin `nvidia-smi` o sin `psutil`**: la parte correspondiente queda en
  `null`, con un aviso. **[ejecutado]** Probado simulando la ausencia de ambos.
- **`LLMFalso` no mide costo por defecto** (`medir_costo=False`). Decisión mía
  **[deducido]**: su costo es casi nulo y la línea base agregaría 1 s por
  llamada. Se puede activar; el registro tiene los mismos campos (en `null`).
  **Queda para confirmación del usuario.**

### Registro y agregación

- Registro: un JSON `{"version": 1, "llamadas": [...]}` que se reescribe
  completo después de cada llamada (archivo temporal + `os.replace`), para que
  nunca quede a medias. La ruta la entrega quien llama (por ejemplo,
  `corridas/<etiqueta>/llm_registro.json`).
- Marcas de tiempo (epoch ms): inicio de la llamada, inicio y fin de la
  latencia y fin de la llamada, para combinarlas después con el tiempo de cada
  pipeline.
- `agregar_registros()`: n, media, mediana, p95 (interpolación lineal,
  método "inclusive") y máximo por modelo de latencia, tiempo de los intentos,
  reintentos, tiempos de Ollama, tokens, tokens por segundo, VRAM máxima y
  energía (bruta y de reposo). Salida CSV.

### Lo que NO se pudo comprobar

- **Nada se probó contra un Ollama real**: no está instalado. El cliente se
  probó con un servidor HTTP local que imita las respuestas documentadas. Si
  el servidor real difiere de la documentación (por ejemplo, si no informa
  `prompt_eval_cached_count`), los campos quedan en `null`.

### Problemas encontrados y resueltos

- **[ejecutado]** En Windows, conectarse a un puerto cerrado tarda ~2 s en ser
  rechazado; la prueba "sin servidor" agotaba el tiempo de espera antes del
  rechazo. Se cambió la prueba por un servidor que acepta la conexión y la
  corta enseguida.
- **[ejecutado]** El proceso de `nvidia-smi` dejaba su salida abierta
  (`ResourceWarning`); se cierra al detener el muestreo. Las pruebas corren sin
  avisos con `-W error::ResourceWarning`.

### Pruebas y resultados

- **[ejecutado]** 22 pruebas nuevas (64 en `test_llm`):
  - validación (12 casos) y plantilla;
  - `LLMFalso`: valor fijo y función, JSON inválido con reintento, fuera de
    rango → respaldo, tiempo agotado, avisos, registro, línea de comandos;
  - `ClienteOllama` con el servidor falso: cuerpo del pedido, conversión de
    ns a ms y tokens por segundo, reintento, respaldo, tiempo agotado, HTTP
    500, sin servidor, modelo desconocido, mismo formato que el falso;
  - costo: en `null` sin `nvidia-smi` ni `psutil`, GPU con un `nvidia-smi`
    falso (potencia constante de 100 W → energía = 100 W × tiempo), CPU/RAM
    con `psutil`, integral del trapecio;
  - agregación (media 250, mediana 250, p95 385, máximo 400 para 100, 200,
    300 y 400 ms).
- **[ejecutado]** `python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`:
  151 pruebas (87 + 64), todas pasan (1 se salta en `test_correr_lote`).
  `git diff --exit-code 41eedc7 -- '*.java'` vacío.

## 2026-12-01 · E10. Etapa 5 aprobada; fase inicial medida en las 15 corridas; grilla de la etapa 6

### Fin de la fase de DISCONFIRM / llega al deadline (corrección de E7)

- **[ejecutado]** En E7 se informó que la fase termina hacia la negociación
  ~70 / ~200 / ~1.000 (pequeño / mediano / grande). Esas cifras eran **la
  última negociación con tasa > 5 % en una ventana de 50**, una medida que
  arrastra hasta 50 negociaciones de retraso, y solo de r01 y r03. Contando
  los eventos directamente, en las 15 corridas:

  | Escenario | 90 % de los DISCONFIRM en la negociación | Último DISCONFIRM | 90 % de "llega" | Último "llega" |
  |---|---|---|---|---|
  | Pequeño | 17–22 | 22–31 (r03: 153) | 23–30 | 29–39 (r03: 159) |
  | Mediano | 121–131 | 329–1.037 | 132–145 | 345–1.047 |
  | Grande | 304–371 | 514–1.547 | 319–398 | 533–1.567 |

- **[ejecutado]** Tasa en la ventana cuando se llena por primera vez y tasa
  máxima en toda la corrida (rango entre las 5 corridas de cada escenario):

  | Escenario | Ventana | DISCONFIRM al llenarse | DISCONFIRM máx. | "Llega" al llenarse | "Llega" máx. |
  |---|---|---|---|---|---|
  | Pequeño | 10 | 0,20–0,30 | 0,40–0,70 | 0,10–0,20 | 0,50–0,90 |
  | Pequeño | 20 | 0,30–0,50 | 0,30–0,50 | 0,35–0,45 | 0,50–0,70 |
  | Pequeño | 30 | 0,23–0,37 | 0,23–0,37 | 0,37–0,47 | 0,37–0,53 |
  | Mediano | 25 | 0,20–0,36 | 0,64–0,76 | 0,28–0,36 | 0,80–1,00 |
  | Mediano | 50 | 0,26–0,38 | 0,56–0,68 | 0,28–0,62 | 0,74–0,90 |
  | Mediano | 100 | 0,39–0,46 | 0,45–0,54 | 0,49–0,68 | 0,67–0,78 |
  | Mediano | 150 | 0,38–0,43 | 0,38–0,43 | 0,57–0,64 | 0,59–0,64 |
  | Grande | 50 | 0,30–0,40 | 0,46–0,64 | 0,24–0,48 | 0,80–0,96 |
  | Grande | 100 | 0,29–0,34 | 0,39–0,54 | 0,45–0,60 | 0,73–0,87 |
  | Grande | 200 | 0,32–0,38 | 0,34–0,47 | 0,48–0,61 | 0,56–0,82 |
  | Grande | 300 | 0,32–0,41 | 0,32–0,41 | 0,50–0,65 | 0,54–0,76 |

  **[deducido]** Con umbrales de 0,1 a 0,3, casi todas las reglas de tasa se
  dispararán en su primera evaluación; 0,5 queda cerca de la tasa al llenarse
  la ventana en mediano y grande. Esto lo comprobará la calibración.

### Decisiones

- **[decisión]** Etapa 5 aprobada.
- **[decisión]** Se aprueban el enfoque de la grilla (explorar dentro de la
  fase, con valores por escenario) y la clave opcional `"escenarios"` en la
  configuración de la grilla, para aplicar cada combinación solo a su
  escenario.
- **[decisión]** Ajuste del usuario: en mi primera propuesta, mediano y
  grande usaban ventanas, calentamientos y `cada_n` calibrados con el pequeño
  (hasta 50), aunque según la tabla anterior su fase llega hasta ~121–145 y
  ~304–398. Se ajustan para cubrir esa fase (mediano hasta ~100–150, grande
  hasta ~300–400, `cada_n` proporcionales); el pequeño queda como estaba.
  Alternativa descartada: la misma grilla chica para los tres escenarios.
- **[decisión pendiente]** El usuario revisará el texto de
  `llm/plantillas/prompt_deadline.txt` para decidir si se queda la frase que
  define `pct_llega_deadline` y `tramos`.
- La grilla ajustada se muestra antes de correrla; la etapa 6 no ha empezado.

## 2026-12-01 · E11. Cierre del día (trabajo en pausa)

**[decisión]** Se pausa el trabajo. Desde ahora no hago commits, push ni PR:
el commit y el push los hace el usuario. Esta entrada es el único cambio
hecho después del commit `1a5eca3` y **queda sin commit**.

### Estado del repositorio al cerrar (**[ejecutado]**)

- Rama `llm-piezas-comunes`, sin upstream (todavía no se ha subido a
  `origin`). Antes de escribir esta entrada, `git status` estaba limpio.
- Commits desde `41eedc7`, del más antiguo al más nuevo:

  | Commit | Contenido |
  |---|---|
  | `0193466` | Etapa 1: el verificador compara contra `f5a5309` |
  | `de617eb` | Etapa 3: resumen de logs (`llm/resumen_logs.py`) y sus pruebas |
  | `530793c` | Bitácora: E0–E6 |
  | `dce95c5` | Etapa 4: disparador, monitor y simulador de calibración |
  | `30d8567` | Etapa 5: cliente LLM, LLM falso y medición del costo |
  | `1a5eca3` | Bitácora: E10 (fase inicial medida, grilla ajustada) |

- `git diff --exit-code 41eedc7 -- '*.java'` sale vacío (código 0).
- La última corrida completa de las pruebas fue sobre `30d8567`: 151
  pruebas, todas pasan (1 se salta en `test_correr_lote`), con
  `TDS_CORRIDAS` apuntando a las corridas base. Después de `30d8567` solo
  cambió `llm/BITACORA.md` (verificado con `git diff --stat 30d8567 HEAD`), así
  que **[deducido]** el resultado sigue siendo el mismo; no se volvieron a
  correr las pruebas.

### Qué quedó hecho

- **Etapas 1 a 5 terminadas y aprobadas**, cada una con su commit (tabla de
  arriba): verificador corregido; resumen de logs; disparador, monitor en
  vivo y calibrador; cliente Ollama, LLM falso, medición de costo, registro y
  agregación; 64 pruebas nuevas en `pruebas/test_llm.py`.
- **Etapa 6, hecho hasta ahora (solo análisis y propuesta, sin código):**
  - **[ejecutado]** Fin de la fase de DISCONFIRM / llega al deadline medido
    en las 15 corridas y tasas por ventana (tablas en E10). Los datos están
    en la bitácora, pero esa tabla todavía no la genera el calibrador.
  - Grilla ajustada propuesta y aceptada (ver abajo).
  - **[ejecutado]** Antes del ajuste, la grilla anterior (91 combinaciones)
    se corrió una vez de prueba sobre las 15 corridas, con la salida en el
    scratchpad de la sesión, no en el repo. Esa salida queda obsoleta.

### Estado exacto de la etapa 6: NO empezada en código

Falta todo esto:

1. Implementar en `llm/calibrar_disparador.py` la clave opcional
   `"escenarios"` (aprobada en E10), con su prueba.
2. Reemplazar `grilla_por_defecto()`, que hoy es la de 91 combinaciones de
   E7, por la grilla ajustada.
3. Agregar al calibrador, por corrida, la negociación en que se acumula el 90 %
   de los DISCONFIRM y de "llega al deadline" y la del último evento, en la
   tabla y en un CSV.
4. Correr la calibración y guardar en `resultados_llm/` el CSV, el detalle,
   la tabla y la grilla.
5. Guardar en `resultados_llm/` un ejemplo del resumen por escenario
   (completo y cortado al 25 %), con su tamaño en tokens estimado.
6. Escribir `llm/LEEME.md` (manual de uso) y una línea con el enlace en
   `COMO_CORRER.md`.
7. Volver a correr todas las pruebas y `git diff --exit-code 41eedc7 -- '*.java'`.

### Acordado pero todavía no hecho

Estas tres cosas se acordaron en el mensaje de cierre del usuario
**[decisión]**. No están implementadas:

- **Grilla ajustada con el umbral 0,7.** Valores de ventana y calentamiento:
  pequeño 10, 20 y 30; mediano 25, 50, 100 y 150; grande 50, 100, 200 y 300.
  Solo pares con calentamiento ≥ ventana: 6 en el pequeño y 10 en mediano y
  grande. En cada par:
  - "llega al deadline" y DISCONFIRM con umbrales 0,1, 0,2, 0,3, 0,5 y **0,7**;
  - "sin ganador" con 0,5 y 0,9;
  - "cierre por deadline" con 0,1 y 0,2.

  Además:
  - `cada_n`: pequeño 10, 20 y 30; mediano 50, 100 y 150; grande 100, 200 y 300;
  - dos combinaciones (O con umbral 0,3; Y con umbral 0,2) en el par
    (20,20) / (50,50) / (100,100);
  - `max_disparos` = 1 y `espera` = 0.

  **[deducido]** Total: 89 combinaciones en el pequeño y 145 en el mediano y
  en el grande.
- **La tolerancia como variable de la plantilla del prompt.** Hoy la frase
  que define `pct_llega_deadline` dice "10 ms" escrito a mano. Hay que
  cambiarlo por una variable (por ejemplo `$tolerancia_ms`) que tome el mismo
  valor que se usó al hacer el resumen, y agregar una prueba. **[deducido]**
  Por esto entiendo que la frase con las definiciones se mantiene en el
  prompt; queda por confirmar.
- **Nota sobre el prompt.** El prompt no le dice al LLM qué es un buen plan:
  no define el objetivo (toneladas, ciclos, uso de palas, duración de la
  negociación u otro). Hay que dejarlo anotado en la plantilla y en
  `LEEME.md`. Definir ese objetivo es decisión del usuario (ver abajo).

## 2026-12-07 · E12. Etapa 6: calibración, ejemplos y documentación

### Contexto y decisiones previas

- **[ejecutado]** Al retomar: el usuario ya había hecho el commit de cierre
  (`a377270`) y el push de la rama a `origin`. Había una carpeta sin
  seguimiento, `.ua/` (4,6 MB, creada el 2-dic por el plugin
  Understand-Anything, no por este trabajo); **[decisión]** el usuario pidió
  borrarla y se borró. Nunca estuvo en un commit.
- **[decisión]** Ante la pregunta de por qué el resumen tiene esos
  indicadores y no otros, se explicó la razón de cada uno (casi todos vienen
  de la especificación original) y las alternativas: rechazos promedio, más
  indicadores por pala, avance desde `schedules.csv`, métricas del plan solo
  en P1. **No se cambió el resumen.**
- **[decisión]** El usuario aceptó la recomendación de terminar la etapa 6
  antes de elegir el modelo. Mientras tanto puede instalar Ollama, y conviene
  definir el objetivo del prompt antes de comparar modelos.
- **[decisión]** El usuario pidió hacer la etapa 6 completa. La grilla ya
  estaba aprobada (E11, con el umbral 0,7), así que se corrió sin una pausa
  intermedia.
- **Sigue vigente la regla de E11: no hago commits.** Todo lo de esta etapa
  queda **sin commit** para que el usuario lo haga.

### Qué se hizo

1. **Clave `"escenarios"`** en `llm/calibrar_disparador.py`
   (`separar_escenarios()`): una combinación con esa clave solo se aplica a
   las corridas de esos escenarios. La clave se quita antes de crear la
   regla. Una lista vacía o que no sea de textos da `ValueError`.
2. **Grilla ajustada** en `grilla_por_defecto()`; reemplaza la de 91
   combinaciones de E7, cuya definición queda documentada allí. Valores como
   en E11: 379 combinaciones (89 pequeño, 145 mediano, 145 grande), umbral
   0,7 incluido en "llega al deadline" y DISCONFIRM, y solo pares con
   calentamiento ≥ ventana (`pares_ventana_calentamiento()`).
3. **Fase inicial por corrida** (`fase_inicial()`, `fases()`): total de
   eventos, negociación en que ya ocurrió al menos el 90 % (el evento número
   ⌈0,9 × total⌉) y negociación del último. Se escribe en `fase_inicial.csv`
   y en la tabla.
   - **Diferencia con E10 [ejecutado]:** la tabla de E10 tomaba el evento
     número ⌊0,9 × total⌋, que con pocos eventos queda antes. Con la nueva
     definición, el 90 % de los DISCONFIRM del pequeño queda en 22–27 (no
     17–22), y en el pequeño r03 cae en la 153: tiene solo 9 DISCONFIRM y el
     noveno es tardío.
4. **La tabla de calibración** ahora tiene una sección por escenario, con la
   fase inicial de cada corrida y una fila por combinación. Las notas dicen
   que la causa de la concentración al comienzo **no está verificada**.
5. **Prompt:**
   - La tolerancia es la variable `$tolerancia_ms`. El valor viene de
     `ClienteLLM(tolerancia_ms=...)`, por defecto 10, y se registra en
     `llm_limites.tolerancia_ms`.
   - Se agregó, como comentario (no se envía), la **nota de que el prompt no
     le dice al modelo qué es un buen plan**.
   - **[deducido]** La frase con definiciones se mantuvo; falta tu
     confirmación.
6. **`resultados_llm/`** (401 KB):
   - `calibracion/` con los 5 archivos de salida;
   - `ejemplos_resumen/` con el resumen de r01 de cada escenario, completo y
     al 25 %, más `tamanos.csv`;
   - un `LEEME.md` que dice cómo se generó cada archivo.

   Los ejemplos se generaron con la misma línea de comandos que documenta el
   manual.
7. **`llm/LEEME.md`** (manual de uso) y **una línea en `COMO_CORRER.md`** con
   el enlace **[decisión, duda 24]**.

### Resultados de la calibración (**[ejecutado]**, descriptivos)

379 combinaciones × 15 corridas en 5,2 s. **No se elige ningún criterio**: lo
que sigue es lo que muestran los datos.

**Fase inicial** (`fase_inicial.csv`): negociación en que ya ocurrió el 90 %
y la del último evento:

| Escenario | DISCONFIRM 90 % | DISCONFIRM último | "Llega" 90 % | "Llega" último |
|---|---|---|---|---|
| Pequeño | 22–27 (r03: 153) | 22–31 (r03: 153) | 26–35 | 29–39 (r03: 159) |
| Mediano | 124–133 | 329–1.037 | 133–146 | 345–1.047 |
| Grande | 306–384 | 514–1.547 | 320–400 | 533–1.567 |

**Umbrales bajos (0,1 a 0,3) en "llega" y DISCONFIRM.** Hay 147
combinaciones que se disparan en las 5 corridas de su escenario. En 129 de
ellas, las 5 corridas se disparan **exactamente en la primera evaluación**,
la negociación `max(calentamiento, ventana)`. Con esos umbrales, el momento
del disparo lo fijan la ventana y el calentamiento, no el umbral (lo que se
esperaba en E10).

**Umbrales 0,5 y 0,7** (cuántos pares se disparan en 5 de 5 / en algunas /
en ninguna corrida):

| | Pequeño (6 pares) | Mediano (10 pares) | Grande (10 pares) |
|---|---|---|---|
| "Llega" 0,5 | 0 / 6 / 0 | 8 / 2 / 0 | 10 / 0 / 0 |
| "Llega" 0,7 | 0 / 2 / 4 | 5 / 4 / 1 | 4 / 6 / 0 |
| DISCONFIRM 0,5 | 0 / 2 / 4 | 5 / 1 / 4 | 0 / 6 / 4 |
| DISCONFIRM 0,7 | 0 / 0 / 6 | 0 / 2 / 8 | 0 / 0 / 10 |

**Momento del disparo.** En las reglas de "llega" y DISCONFIRM, la mediana
de la fracción vista al dispararse queda entre 0,7 % y 7,5 % de la
negociación según el escenario y el par: todas se disparan muy al comienzo.

**Sin ganador.**
- Con 0,5 se dispara en las 5 corridas, en la primera evaluación.
- Con 0,9 también en las 5, pero más tarde (mediana de la negociación del
  disparo): 37–56 en el pequeño, 168–302 en el mediano y 2.104–2.375 en el
  grande (47–54 % de la corrida).

**Cierre por deadline.** Nunca se dispara en las 5 corridas de un escenario;
con 0,2 no se dispara en ninguna corrida del mediano.

**Combinaciones.** Las dos de cada escenario se disparan en las 5 corridas,
en su primera evaluación (negociación 20 / 50 / 100). Hay una excepción: la
combinación "O" del mediano (R233) se dispara en la 54 en una corrida.
**[deducido]** Con esos valores no aportan información distinta de sus
reglas por separado.

**[deducido]** Si se quiere un disparo que no esté fijado por la ventana y
el calentamiento, los datos apuntan a umbrales de 0,5 o más en "llega al
deadline" (mediano y grande) o a "sin ganador" con 0,9. Es una lectura de los
datos, **no una recomendación de criterio**: el criterio lo decide el
usuario.

### Ejemplos del resumen (**[ejecutado]**)

| Corrida | Completo: caracteres / tokens est. | Al 25 % | Prompt completo (con el resumen) |
|---|---|---|---|
| base_pequeno_r01 | 2.196 / 628 | 2.179 / 623 | ~980 tokens est. |
| base_mediano_r01 | 2.576 / 736 | 2.570 / 735 | ~1.090 tokens est. |
| base_grande_r01 | 2.981 / 852 | 2.971 / 849 | ~1.200 tokens est. |

Tokens = caracteres / 3,5, solo una estimación.

### Pruebas y resultados (**[ejecutado]**)

- `pruebas/test_llm.py`: 68 pruebas (4 más que en la etapa 5). Son nuevas:
  - la clave `"escenarios"`;
  - `fase_inicial()` con resultado conocido;
  - la tolerancia en el prompt y la nota del objetivo;
  - con corridas reales, que la fase inicial cuadre con `resumen_plan.json`
    (total de DISCONFIRM y negociaciones) y con `pct_llega_deadline` del
    resumen.

  También se reescribieron la prueba de la grilla (379; por escenario 89,
  145 y 145; calentamiento ≥ ventana; primera evaluación dentro de 30, 150 y
  300) y la de las salidas del calibrador (agrega `fase_inicial.csv` y la
  nueva tabla).
- `python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`: **155 pruebas (87 +
  68), todas pasan** (1 se salta en `test_correr_lote`). Además, `test_llm`
  corrió sin avisos con `-W error::ResourceWarning` cuando tenía 67 pruebas,
  sin `TDS_CORRIDAS` (antes de agregar la prueba de la fase inicial con
  corridas reales).
- `git diff --exit-code 41eedc7 -- '*.java'` vacío.

### Archivos de la etapa (sin commit)

- Modificados: `llm/calibrar_disparador.py`, `llm/cliente_llm.py`,
  `llm/plantillas/prompt_deadline.txt`, `pruebas/test_llm.py`,
  `COMO_CORRER.md` y `llm/BITACORA.md`.
- Nuevos: `llm/LEEME.md` y `resultados_llm/` (`LEEME.md`, `calibracion/`,
  `ejemplos_resumen/`).

## 2026-12-07 · E13. Material de estudio fuera del repositorio

- **[decisión]** El usuario pidió material para entender el sistema
  completo y eligió una página explicativa; después pidió una versión en
  pizarra para poder rayarla.
- **Página "Mapa de TDS-MARL"** (artifact privado de claude.ai, no está en el
  repo): https://claude.ai/artifact/U19CWdMRRUcqf2cR8XGk6e. Contiene:
  - el plano del sistema (experimentos → JADE → registros → piezas LLM →
    pipelines);
  - una negociación en una línea de tiempo de 0 a 5000 ms;
  - qué deja cada corrida;
  - las cuatro piezas;
  - los tres pipelines;
  - la fase inicial a escala;
  - el estado por etapa, un glosario y el orden de lectura.

  **[ejecutado]** Las cifras salen de las 15 corridas base y de
  `resultados_llm/`. Al revisar el texto se corrigió una afirmación:
  "código original sin cambios" pasó a "esta rama no lo toca", porque ramas
  anteriores sí modificaron archivos Java autorizados. El archivo fuente
  quedó en el scratchpad de la sesión.
- **Pizarra "Pizarra TDS-MARL"** (artifact de tipo Whiteboard, privado):
  https://claude.ai/artifact/MUb89rUwGAvWRuYDGxS8cf. Tiene el mismo plano en
  bloques movibles, los pipelines con contorno rojo, las cuatro decisiones
  pendientes en amarillo y un enlace a la página.
- Se explicó qué es un DISCONFIRM (respuesta en el chat, sin cambios en el
  repo): **[leído]** `TruckAgent.java:477` y hallazgos H19, H20 y H21.

## 2026-12-07 · E14. Elección del modelo LLM: método, `num_ctx` y script de comparación

### Datos del equipo (**[ejecutado]**)

- `nvidia-smi`: GTX 1660 Ti con **6.144 MiB** de VRAM total y 1.679 MiB
  ocupados en reposo, así que quedan **~4,4 GB libres**. Con esto se confirma
  el supuesto de 6 GB de E12.
- La captura de llmfit que mandó el usuario muestra Ryzen 5 5500 (12 hilos),
  15,9 GB de RAM y "Ollama ✓ (0 installed)". Pero desde la terminal de esta
  sesión `ollama --version` no se reconoce. **[deducido]** Puede estar
  instalado fuera del PATH de esta terminal; el usuario lo va a confirmar.

### Lo que dice la documentación de Ollama (**[leído]**, docs.ollama.com y ollama.com, 2026-12-07)

- Tamaños de descarga (Q4_K_M):
  - `qwen2.5:3b` 1,9 GB; `qwen2.5:7b` 4,7 GB;
  - `llama3.2:3b` 2,0 GB;
  - `qwen3:4b-instruct-2507-q4_K_M` 2,5 GB (variante sin "thinking");
  - `phi4-mini:3.8b` 2,5 GB;
  - `gemma3:4b` 3,4 GB (multimodal);
  - `granite4:micro` 2,1 GB.
- Contexto por defecto: el FAQ dice 4.096 tokens, y la página de contexto
  dice que con menos de 24 GiB de VRAM es 4k. Se fija por pedido con
  `options.num_ctx`.
- La página de importación solo cubre GGUF y Safetensors. AWQ y GPTQ no
  aparecen.

### Método propuesto para elegir el modelo (aceptado por el usuario)

- **Fase A, condiciones obligatorias.** Descartan la mayoría de la lista de
  llmfit, cuyo "Score" no sirve para esto.
  - Que sea GGUF de la biblioteca oficial de Ollama: reproducible por digest.
  - Que quepa entero en ~4 GB de VRAM junto con el contexto: así no se
    reparte con la CPU y no compite con JADE.
  - Que sea instruct general, sin fine-tunes de terceros.
  - Sin "thinking", o con forma de desactivarlo.
  - Contexto de 4.096 tokens o más.
- **Lista corta:** `qwen2.5:3b`, `llama3.2:3b`,
  `qwen3:4b-instruct-2507-q4_K_M` y `phi4-mini:3.8b`; opcional,
  `granite4:micro`. Descartados: `qwen2.5:7b` (no cabe entero) y
  `gemma3:4b` (multimodal y más grande).
- **Fase B, medición** con las herramientas propias: robustez,
  determinismo, sensibilidad y costo, sobre los resúmenes de las 15
  corridas (completas y al 25 %) con 3 repeticiones.
- **Límite del método [deducido]:** esta comparación decide qué modelo es
  viable, estable y barato, no cuál mejora el plan. Para eso hacen falta el
  objetivo del prompt y los pipelines. Llevar dos modelos a los experimentos
  queda como opción del usuario.
- **[decisión]** El usuario descarga los modelos (`ollama pull`) mientras yo
  preparo el script. Las descargas las hace él.

### Cambio en el cliente: `num_ctx` explícito

- `ClienteOllama(num_ctx=4096)` envía `options.num_ctx` y lo registra en
  `llm_num_ctx`; `num_ctx=None` no lo envía. `LLMFalso` registra `null`. La
  línea de comandos `probar` acepta `--num-ctx`.
- Por qué: el valor por defecto del servidor depende de la versión y de la
  VRAM. Sin fijarlo, los experimentos no serían reproducibles y un prompt
  largo podría cortarse sin aviso.
- Alternativa descartada: confiar en el defecto del servidor.
- **[ejecutado]** Se actualizó la prueba del cuerpo del pedido y se agregó
  `test_num_ctx` (valor propio, `None`, valores inválidos y `null` en el
  falso).

### Script de comparación: `llm/comparar_modelos.py`

- Por cada modelo, corrida, corte y repetición, pide una recomendación con
  el cliente de siempre y guarda el registro completo.
- Las repeticiones van por fuera (todas las corridas, luego otra vuelta), para
  no repetir el mismo prompt seguido.
- Antes de cada modelo descarga de memoria los modelos cargados
  (`POST /api/generate` con `keep_alive` 0), para que la VRAM medida sea solo
  la de ese modelo y la primera llamada mida la carga en frío. **[deducido]**
  Esa forma de descargar un modelo es la del FAQ de Ollama; no se ha probado
  contra un servidor real.
- Comprueba antes de empezar que Ollama responde y que los modelos están
  descargados; si falta alguno, dice qué `ollama pull` correr.
- **Métricas por modelo** (`resumen_modelos.csv` y `comparacion_tabla.md`):
  - % válido al primer intento, reintentos y % de respaldo;
  - % determinista: (corrida, corte) con todas las repeticiones iguales;
  - valores distintos, mínimo, mediana y máximo; mediana por escenario;
    cambio entre la corrida completa y la cortada;
  - latencia p50 y p95 sin la primera llamada, carga en frío, tokens del
    prompt, tokens/s, VRAM del modelo y de la GPU, energía.
- Se niega a escribir en una carpeta de salida que no esté vacía, para no
  mezclar ensayos. Con `--falso VALOR` funciona sin Ollama.

### Pruebas y ensayo (**[ejecutado]**)

- **Pruebas nuevas en `pruebas/test_llm.py`:**
  - `test_num_ctx`;
  - la clase `ComparacionModelos`, con 5 pruebas: preparar y comparar con dos
    LLM falsos, determinismo y respaldo, verificar y descargar modelos con el
    servidor falso, y la línea de comandos con el falso y con el servidor
    falso;
  - con corridas reales, que salgan 30 resúmenes de menos de 1.000 tokens
    estimados cada uno.
- **Ajustes al servidor falso de Ollama:** ahora responde a
  `POST /api/generate` (la descarga de un modelo) y lo anota aparte.
- **Corrección durante las pruebas:** las medianas enteras salían como
  `6500.0`; ahora quedan como enteros, igual que en el resumen de logs.
- **Corrección después del ensayo:** la tabla mostraba "None" en la carga en
  frío y en la versión de Ollama cuando se usa el LLM falso.
- **Ensayo sobre las 15 corridas reales** con el LLM falso, un modelo, una
  repetición y la medición de costo activada, con la salida en el scratchpad
  (no en el repo):
  - 30 llamadas en 31 s, casi todo por la línea base de 1 s por llamada;
  - la GPU quedó en `null` en cada llamada, con aviso, porque la llamada falsa
    dura menos de 1 ms.
- **Duración estimada de la comparación real [deducido]:** 4 modelos × 30
  resúmenes × 3 repeticiones = 360 llamadas, de al menos 1 s cada una más la
  latencia del modelo. Unos 15 a 40 minutos, según el modelo.
- **Suite completa** (`python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`):
  **162 pruebas (87 + 75), todas pasan** (1 se salta en `test_correr_lote`).
  `git diff --exit-code 41eedc7 -- '*.java'` vacío.
- **Documentación:** `llm/LEEME.md` tiene una sección "Comparar modelos" y
  la fila de `options.num_ctx` en la tabla del pedido a Ollama.

### Preguntas del usuario durante esta etapa

- **¿Puede usar la capturadora y jugar mientras tanto?** Sí, mientras solo
  se escribe código y se corren pruebas con el LLM falso. **No** durante la
  comparación real: la captura usa GPU, VRAM y CPU y contaminaría la VRAM
  libre, la energía (se mide la GPU completa) y la latencia. El manual lo
  anota en "Antes de correrlo".
- **¿Hay que definir el disparador para comparar modelos?** No. La
  comparación usa resúmenes en puntos fijos (corrida completa y cortada al
  25 %), y lo que mide depende del modelo y del resumen, no del momento de la
  consulta. El disparador hará falta para P2 y P3.
  - **Opción [deducido], aplicada después en E15:** las reglas calibradas se disparan
    entre el 0,7 % y el 7,5 % de la corrida (E12). Un tercer corte cerca de
    ese punto (`--fracciones 1,0.25,0.05`) haría que los resúmenes se
    parezcan más a los que el LLM verá en P2/P3. Lo decide el usuario.
- **Ninguno de estos cambios tiene commit todavía**, igual que la etapa 6
  (regla de E11).

## 2026-12-07 · E15. Tercer corte (5 %) en la comparación de modelos

- **[decisión]** El usuario delegó la decisión: "si tú crees que el tercer
  corte es mejor para probar el rendimiento, hagámoslo". Lo recomendé y se
  aplicó.
- **Por qué:** en P2 y P3 el LLM se consultará muy temprano, porque las
  reglas calibradas se disparan entre el 0,7 % y el 7,5 % de la corrida (E12).
  Un resumen al 5 % se parece más a lo que el modelo verá de verdad que uno
  al 25 % o el de la corrida completa.
- **Alternativas descartadas:**
  - Reemplazar el 25 % por el 5 %: se perdería un punto intermedio.
  - No agregar el corte: la comparación no probaría al modelo con resúmenes
    como los de P2 y P3.
- **Costo [deducido]:** 50 % más de llamadas. 4 modelos × 45 resúmenes × 3
  repeticiones = 540 llamadas, unos 25 a 60 minutos.
- **[ejecutado] Cómo son los resúmenes al 5 %** (r01 y r03 de cada
  escenario): cubren ~1 minuto de negociación (75–235 negociaciones vistas) y
  ocupan 624–826 tokens estimados. Son muy distintos a los de la corrida
  completa:

  | Escenario | DISCONFIRM | Llegan al deadline | Sin propuestas |
  |---|---|---|---|
  | Pequeño | 10–16 % | 14–21 % | 51–65 % |
  | Mediano y grande | 32–40 % | 48–61 % | 0 % |

  Esa variedad sirve para medir la sensibilidad de cada modelo.
- **Cambios en `llm/comparar_modelos.py`:**
  - constante `FRACCIONES = (1.0, 0.25, 0.05)`, que es el valor por defecto
    de `--fracciones` y de `preparar_resumenes()`;
  - nuevas columnas `mediana_corte_<f>` (mediana de la recomendación por
    corte) y una tabla "por corte" en `comparacion_tabla.md`;
  - la columna "cambio completo/25 %" pasó a llamarse "cambio completo vs
    cortes", porque ahora junta los dos cortes.
- **[ejecutado] Pruebas:**
  - se actualizó la prueba de la línea de comandos (12 llamadas por modelo en
    vez de 8, columnas por corte, `fracciones` en `parametros.json`);
  - se agregó la comprobación de las medianas por corte;
  - ensayo con el LLM falso sobre las 15 corridas: 45 resúmenes por
    repetición;
  - suite completa con `TDS_CORRIDAS`: **162 pruebas, todas pasan** (1 se
    salta); `git diff --exit-code 41eedc7 -- '*.java'` vacío.
- `llm/LEEME.md` actualizado: cortes por defecto, 540 llamadas y su tiempo
  estimado.

## 2026-12-07 · E16. Preparación del equipo y primera llamada real a Ollama

### Cierre de procesos (pedido del usuario)

- **[decisión]** El usuario descargó los 4 modelos y pidió cerrar todo lo que
  no hiciera falta para la comparación.
- **Revisión previa [ejecutado]:** procesos con ventana, los que más RAM
  usan y los que aparecen en la GPU (`nvidia-smi --query-compute-apps`).
- **Cerrados [ejecutado]:**
  - el navegador Zen, con cierre normal (`CloseMainWindow`) para que guarde
    la sesión;
  - Steam, con `steam.exe -shutdown`;
  - Discord, Spotify, WhatsApp y Teams, detenidos (son apps de bandeja que
    guardan su estado en la nube).

  Ninguno quedó abierto.
- **No se tocaron**, a propósito:
  - Windows y su shell (explorer y los hosts del sistema);
  - Microsoft Defender (`MsMpEng`), por seguridad;
  - Riot Vanguard y MSI Center, utilidades de sistema del usuario;
  - Ollama;
  - la app de Claude, desde donde se trabaja (también usa un poco de GPU).
- **Efecto [ejecutado]:** la VRAM ocupada bajó de 1.949 a 602 MiB, y la
  libre subió de ~4,2 a ~5,4 GB.
  - **Hallazgo:** con el uso normal del PC (navegador, Discord, etc.) el
    modelo tendría ~1,3 GB menos de VRAM disponible que en la comparación.
    Los resultados de VRAM son en condiciones "limpias".

### Estado base antes de comparar (**[ejecutado]**)

- **GPU:** 604 MiB ocupados, 0 % de uso, ~27–30 W.
- **CPU:** 7 % de carga.
- **RAM:** 9,7 GB libres.
- **Ollama:** sin modelos cargados.
- **Ollama 0.40.21** responde en `localhost:11434` con los 4 modelos. Digests
  según `/api/tags`:

  | Modelo | Digest |
  |---|---|
  | `qwen2.5:3b` | `357c53fb659c…` |
  | `llama3.2:3b` | `a80c4f17acd5…` |
  | `qwen3:4b-instruct-2507-q4_K_M` | `0edcdef34593…` |
  | `phi4-mini:3.8b` | `78fad5d182a7…` |

  `ollama.exe` está en `%LOCALAPPDATA%\Programs\Ollama`, pero no en el PATH
  de la terminal de esta sesión. No importa: el cliente usa HTTP.

### Primera llamada real (prueba de humo con `qwen2.5:3b`, pequeño r01 al 5 %)

- **[ejecutado]** El cliente funciona contra el Ollama real:
  - la respuesta fue JSON válido al primer intento (4000 ms, con
    justificación);
  - Ollama informó todos los campos esperados (tiempos, tokens,
    `prompt_eval_cached_count`, digest, versión);
  - `num_ctx` = 4096 llegó al servidor (`n_ctx_slot = 4096` en su
    registro).
- **Hallazgo 1 [ejecutado]: la primera llamada tardó 105,7 s.**
  - Desglose: carga 41,3 s, evaluación del prompt 46,3 s (26,6 tokens/s) y
    generación 16,1 s (4,8 tokens/s).
  - El registro de Ollama (`%LOCALAPPDATA%\Ollama\server.log`) muestra el
    modelo **entero en la GPU** (37/37 capas en CUDA0, 2.063 MiB proyectados
    de 5.134 libres).
  - Dos llamadas siguientes, con el modelo cargado: **5,3 y 6,7 s**, con
    ~93 tokens/s de generación, ~2,5–3 s de evaluación del prompt y ~5 ms
    de carga.
  - **[deducido] Causa probable:** un costo de primera vez después de
    instalar (lectura del modelo del disco y preparación del backend CUDA).
    No se verificó cuál de las dos pesa más.
  - **Implicancia para P2/P3 [deducido]:** conviene cargar el modelo antes de
    que el disparador consulte (una llamada de calentamiento o
    `keep_alive`), para que la primera consulta no sume ~1 a 2 minutos a la
    negociación.
- **Hallazgo 2 [ejecutado]: la estimación de tokens se queda corta.**
  - El prompt real midió 1.229 tokens (pequeño al 5 %) y 1.407–1.410
    (mediano al 25 % y completo).
  - La estimación caracteres / 3,5 daba ~980 y ~1.090: **subestima en ~25–30 %**
    con este modelo.
  - Sigue cabiendo de sobra en `num_ctx` = 4096.
  - La cifra real queda en cada registro (`tokens_prompt`).
- **Hallazgo 3 [ejecutado]:** con el modelo cargado, la GPU llegó a ~128 W de
  potencia máxima, contra ~28 W en reposo.
- **Recomendaciones de la prueba (solo como ejemplo, no son resultados):**
  4000, 4000 y 5001 ms. La justificación de la primera habla de un
  "equilibrio" sin datos del resumen. **[deducido]** Sin un objetivo en el
  prompt, el modelo no tiene contra qué razonar (ver pendiente "objetivo del
  prompt").

### Comparación completa

- **[ejecutado]** Se lanzó en segundo plano:
  `python -m llm.comparar_modelos --corridas <corridas base> --salida resultados_llm/comparacion_modelos`.
  - Parámetros: 4 modelos, 45 resúmenes (15 corridas × cortes 1, 0,25 y
    0,05), 3 repeticiones = 540 llamadas, `num_ctx` 4096, semilla 42,
    temperatura 0, medición de costo con línea base de 1 s.
- **Duración estimada [deducido]:** 60 a 75 minutos.
- Los resultados van en la entrada siguiente.

## 2026-12-07 · E17. Comparación de modelos: método, resultados y finalistas

### Cómo se probaron (para repetirlo)

- **Comando [ejecutado]:**
  `python -m llm.comparar_modelos --corridas "<carpeta con las 15 corridas base>" --salida resultados_llm/comparacion_modelos`.
  El script y sus valores por defecto están descritos en E14 y E15.
- **Modelos** (Ollama 0.40.21, digests en E16): `qwen2.5:3b`, `llama3.2:3b`,
  `qwen3:4b-instruct-2507-q4_K_M` y `phi4-mini:3.8b`.
- **Entradas:** 45 resúmenes = las 15 corridas base (`DEADLINE_MS` = 5000) ×
  3 cortes (corrida completa, 25 % y 5 % de las negociaciones), hechos con
  `llm/resumen_logs.py`.
- **Prompt:** la plantilla borrador de `llm/plantillas/prompt_deadline.txt`,
  **sin objetivo de "buen plan"** (pendiente del usuario).
- **Parámetros:** temperatura 0, semilla 42, `num_ctx` 4096, `keep_alive`
  "5m", techo 15000 ms, hasta 3 intentos.
- **Repeticiones:** 3 vueltas completas sobre los 45 resúmenes por modelo, sin
  repetir el mismo prompt seguido. En total 540 llamadas.
- **Orden:** un modelo tras otro; antes de cada uno se descargaron de memoria
  los modelos cargados.
- **Equipo:** el PC con las aplicaciones del usuario cerradas (E16), GPU GTX
  1660 Ti de 6 GB y sin ninguna corrida de JADE en paralelo.
- **Mediciones:** en cada llamada, 1 s de línea base de la GPU en reposo
  (fuera de la latencia); durante la llamada, muestreo cada 200 ms de la GPU
  (`nvidia-smi`) y de CPU y RAM de Ollama (`psutil`).
- **Duración [ejecutado]:** 4.923 s (82 minutos), sin errores.
- **Salidas:** `resultados_llm/comparacion_modelos/` contiene
  `comparacion_tabla.md`, `resumen_modelos.csv`, `respuestas.csv` (una fila
  por llamada, con la justificación), `costo.csv`, `parametros.json` y
  `registros/`, con el registro completo de cada llamada (4 archivos de
  ~1,6 MB).

### Qué significa cada métrica

- **% válido al primer intento:** respuestas que fueron un JSON con un entero
  entre 2001 y 15000 sin necesitar reintento. Mide si el modelo sigue el
  formato.
- **% determinista:** de los 45 resúmenes, en cuántos las 3 repeticiones
  dieron el mismo valor. Mide si se puede reproducir un experimento.
- **Sensibilidad:** cuántos valores distintos propone y si cambian según el
  escenario o el corte. Un modelo que responde siempre lo mismo no está
  leyendo el resumen.
- **Uso de los datos:** si la justificación cita cifras del resumen. Se contó
  con una búsqueda de porcentajes o decimales: es aproximado.
- **Latencia p50 / p95:** tiempo típico y casi el peor por consulta, sin la
  primera llamada de cada modelo.
- **VRAM y energía:** cuánto ocupa el modelo en la GPU y cuánta energía
  consume la GPU completa por llamada (estimación).

### Resultados (**[ejecutado]**)

| Modelo | % válido 1er intento | % determinista | Valores propuestos (veces) | Justificaciones que citan cifras | Latencia p50 / p95 | VRAM del modelo | Energía por llamada |
|---|---|---|---|---|---|---|---|
| `qwen3:4b-instruct-2507` | 100 | **100** | 4000 (123), 6000 (12) | **129 de 135 (96 %)** | 7,8 / 8,7 s | 3,03 GB | 461 J |
| `phi4-mini:3.8b` | 100 | 95,6 | 6001 (93), 3000 (31), 6000 (11) | 32 de 135 (24 %) | **5,3 / 6,0 s** | 2,96 GB | **219 J** |
| `qwen2.5:3b` | 100 | 80,0 | 7500 (57), 4000 (38), 5001 (22), 5000 (18) | 2 de 135 (1 %) | 5,5 / 6,6 s | **2,06 GB** | 274 J |
| `llama3.2:3b` | 100 | 88,9 | 4000 (104), 3000 (31) | 3 de 135 (2 %) | 5,5 / 6,3 s | 2,44 GB | 245 J |

- **Robustez:** los cuatro respondieron JSON válido dentro del intervalo
  **en las 540 llamadas, al primer intento**. Ninguno necesitó reintentos ni
  usó el respaldo.
- **Determinismo:** con temperatura 0 y semilla fija, solo `qwen3` repitió
  siempre el mismo valor.
  - En los otros, las diferencias se concentran en los resúmenes cortados
    del mediano y el grande.
  - **[deducido] Causa probable, no verificada:** diferencias numéricas de la
    GPU y del caché del prompt entre llamadas.
- **Sensibilidad.** Ningún modelo usa valores "finos": todos eligen entre 2 y
  4 valores redondos o pegados al actual (3000, 4000, 5000/5001, 6000/6001,
  7500). Además **no coinciden en la dirección**:
  - `llama3.2` y `qwen3` casi siempre bajan el deadline (4000);
  - `phi4-mini` lo sube (6001) salvo en el grande (3000);
  - `qwen2.5` lo sube en la corrida completa del pequeño y del grande (7500)
    y lo baja en los cortes del pequeño (4000).
- **Uso de los datos:**
  - Solo `qwen3` justifica casi siempre con cifras del resumen. Casi siempre
    propone 4000; los 12 casos de 6000 están todos en resúmenes con muchas
    negociaciones que llegan al deadline: 9 de 15 en el corte al 5 % del
    mediano y 3 de 15 en el del grande, donde "llega al deadline" está entre
    ~48 % y ~61 %.
    - **Corrección [ejecutado], 2026-12-07:** antes se escribió aquí "con
      alto propone 6000", que exageraba. En esos mismos resúmenes también
      propone 4000 la mayoría de las veces (6 de 15 en el mediano y 12 de 15
      en el grande). Se revisó al preparar la página para la compañera.
  - `qwen2.5` y `llama3.2` dan justificaciones genéricas ("un buen equilibrio
    entre…") que no citan el resumen.
  - `phi4-mini` cita a veces una cifra, en una frase corta.
- **Hallazgo sobre el prompt [ejecutado]:** varios modelos leen "llega al
  deadline" como "**excede** el tiempo". Por ejemplo, `qwen3`: "un porcentaje
  bajo de negociaciones que llegan al deadline (5.0 %), lo que indica que
  muchas negociaciones exceden el tiempo". La definición del prompt
  ("duración mayor o igual que deadline_ms menos 10 ms") no se entiende como
  "esperó hasta el final". **[deducido]** Hay que redactarla mejor en la
  versión del prompt con objetivo.
- **Costo:**
  - **Latencia y energía:** `phi4-mini` es el más rápido y el que menos
    energía usa; `qwen3`, el más lento (+2,5 s) y el que más energía usa
    (~2 veces). Todos responden en menos de 9 s (p95).
  - **VRAM:** todos caben con holgura en el PC "limpio", con un máximo de
    3,8 GB ocupados en la GPU (`qwen3`). **[deducido]** Con las aplicaciones
    habituales abiertas (+1,3 GB, E16), `qwen3` llegaría a ~5,1 de 6 GB:
    cabe, pero justo.
- **Carga en frío:** 2,1 s (`qwen2.5`), 32,6 s (`llama3.2`), 3,9 s (`qwen3`) y
  4,3 s (`phi4-mini`).
  - **[deducido]** No es comparable entre modelos: depende de si el archivo
    ya estaba en el caché del disco. `qwen2.5` se había usado en la prueba de
    humo; `llama3.2` se cargó por primera vez.
- **Contención con JADE:** no se midió, porque no había ninguna corrida en
  paralelo. Queda pendiente.
- **Descarga entre modelos [ejecutado]:** el log muestra que antes de cada
  modelo se descargó el anterior, y la VRAM en reposo medida antes de la
  primera llamada de cada uno fue 596, 627, 651 y 649 MiB. Cada modelo se
  midió solo.
- **Primera llamada de cada modelo [ejecutado]** (carga más respuesta):
  9,5 s (`qwen2.5`), 54,4 s (`llama3.2`), 14,1 s (`qwen3`) y 26,4 s
  (`phi4-mini`).

### Cuál ganó y por qué

**Primer lugar: `qwen3:4b-instruct-2507-q4_K_M`.** Es el único que cumple las
tres cosas que esta prueba puede medir:
1. es **reproducible** (100 % determinista);
2. **usa el resumen para decidir**: cita las cifras en el 96 % de las
   respuestas, y solo sube a 6000 en resúmenes con muchas negociaciones que
   llegan al deadline. Lo hace en parte de esos casos, no en todos (ver
   arriba);
3. es **viable** (100 % válido, menos de 9 s, cabe en la GPU).

Su costo es el más alto de los cuatro: ~2,5 s más por consulta y el doble de
energía. Frente a una negociación de ~25 minutos es poco.

**Segundo lugar: `phi4-mini:3.8b`.**
- A favor: el más barato y rápido, 95,6 % determinista, y distingue el
  escenario grande del resto.
- En contra: justifica poco con datos (24 %) y propone valores raros, como
  6001.

**`qwen2.5:3b` y `llama3.2:3b` quedan descartados para la ronda siguiente.**
Sus recomendaciones no se apoyan en el resumen (justificaciones genéricas).
`qwen2.5` es el menos determinista (80 %), y `llama3.2` casi no varía (4000 o
3000).

### Cómo se entiende (y qué no dice)

- **Esta prueba no dice qué modelo mejora el plan.** Dice qué modelo responde
  bien, de forma estable, barata y conectada con los datos. Si 4000 o 6000 es
  mejor solo se sabrá corriendo los pipelines con un objetivo definido.
- **Que los modelos no coincidan en la dirección** (unos bajan el deadline y
  otros lo suben) **es la evidencia de que falta el objetivo en el prompt.**
  Sin saber qué es un buen plan, cada modelo adivina un criterio distinto.
- **Por eso la elección no es definitiva.** Los dos finalistas (`qwen3` y
  `phi4-mini`) deben volver a compararse con el prompt nuevo (objetivo y la
  definición de "llega al deadline" mejor redactada) en una ronda corta. El
  resultado puede cambiar.
- **[decisión pendiente]** El modelo lo elige el usuario. Lo anterior es la
  lectura de los datos, no una decisión.

### Otros

- **Tamaño de los resultados:** `resultados_llm/comparacion_modelos/` pesa
  ~6,9 MB, de los cuales los registros son 6,6 MB. **[deducido]** Por la
  regla de "solo archivos pequeños" (duda 23), conviene versionar las tablas
  y los CSV y dejar `registros/` fuera del commit, o decidir otra cosa. Queda
  para el usuario.
- **Commit durante la comparación [ejecutado]:** el usuario hizo el commit
  `560c7a4` ("Documentación", 16:20) y lo subió mientras la comparación
  corría. Incluye la etapa 6 y E13–E15, y además dos registros de la
  comparación: `qwen2.5_3b.json`, completo, y `llama3.2_3b.json`, **a medias**
  (en ese momento tenía 111 de 135 llamadas; el modelo terminó a
  las 16:23).
  - El archivo se escribe de forma atómica, así que el commit tiene un JSON
    válido con menos llamadas.
  - Como dos registros ya están en el historial, **[deducido]** lo más
    coherente era versionar los cuatro completos en el próximo commit (+3,3 MB)
    o sacar `registros/` del seguimiento. Lo decidía el usuario.
  - **[decisión]** El usuario eligió **sacar `registros/` del seguimiento**.
    **[ejecutado]** Commit `cd5d3a5` ("Comparacion de modelos: resultados y
    bitacora E16-E17"), subido a `origin`; HEAD local = `origin/llm-piezas-comunes`.
    - Versiona las tablas, los CSV y `parametros.json` de la comparación.
    - Saca del seguimiento los dos registros.
    - Los cuatro registros completos (~1,6 MB cada uno) siguen **solo en el
      PC**, en `resultados_llm/comparacion_modelos/registros/`, y aparecen como
      archivos sin seguimiento.
    - Las versiones de `560c7a4` (`qwen2.5` completo y `llama3.2` a medias)
      siguen en el historial de git.
  - **[decisión] Cambio posterior:** el usuario prefirió **versionar todo**.
    Los cuatro registros completos vuelven al seguimiento (6,6 MB, opción A)
    en el commit siguiente, junto con esta actualización de la bitácora.
    - **[ejecutado]** Antes se revisó qué quedaba fuera de git en la carpeta
      del repo: solo `registros/` y la bitácora. No había archivos ignorados
      por `.gitignore`.
    - Las corridas base crudas siguen fuera del repositorio, en otra carpeta,
      según la decisión de la etapa 1.
- **Estado del PC:** al terminar, los modelos se descargan solos de la memoria
  después de 5 minutos (`keep_alive`). El usuario puede volver a abrir sus
  aplicaciones.

## 2026-12-07 · E18. Página de resultados para la compañera de tesis

- **[decisión]** El usuario pidió los resultados para explicárselos a su
  compañera.
- Se publicó la página **"Comparación de modelos LLM"** (artifact privado de
  claude.ai, fuera del repo): https://claude.ai/artifact/DjgYcZGNv444zt7Qk8GaVb.
  Contiene:
  - el hallazgo en una frase;
  - las cifras clave;
  - un gráfico de los valores que propuso cada modelo, a escala, contra el
    deadline actual;
  - la tabla de resultados, con cómo leer cada columna;
  - el ranking con citas reales de las justificaciones;
  - cómo se probó, y lo que la prueba no dice.

  El archivo fuente quedó en el scratchpad de la sesión.
- **[ejecutado]** Todas las cifras salen de
  `resultados_llm/comparacion_modelos/` (`resumen_modelos.csv` y
  `respuestas.csv`). Las citas son textuales, recortadas con […].
- **[ejecutado]** Se comprobó que las justificaciones están bien guardadas en
  UTF-8 (0 caracteres de reemplazo y 924 letras con tilde en
  `respuestas.csv`). Los "�" que se veían eran solo de la consola de Windows.
- **[ejecutado] Corrección** al revisar cada afirmación contra los datos: en
  E17 se había escrito que `qwen3` "con 'llega al deadline' alto propone
  6000", y eso exageraba. Los 12 casos de 6000 están en resúmenes con muchas
  negociaciones que llegan al deadline, pero en esos mismos resúmenes
  propone 4000 la mayoría de las veces. Se corrigió en E17 y en la página.

## 2026-12-07 · E19. Objetivo del prompt (plantilla v2) y bloque "plan" del resumen (versión 2)

### Comprobaciones previas (**[ejecutado]**)

- Rama `llm-piezas-comunes` y `git log -1` = `25cac00`.
  `git diff --exit-code 41eedc7 -- '*.java'` vacío.
- `python3 pruebas/correr_pruebas.py` no corre: en este PC `python3` es el
  acceso directo de Microsoft Store (código 49, E0). Con `python` y
  `TDS_CORRIDAS`: 162 pruebas, todas pasan.
- Sin commit desde antes: la corrección de E17 y la entrada E18 en esta
  bitácora.
- **[leído]** `toneladas_descargadas_en_turno` suma las tareas `DESCARGA` de
  camión con `fin <= TURNO_MS` (`EstadisticasPlanInicial.java:214-215`) y se
  escribe en `:225`. El turno es de 6 h (`ParametrosConfiguracion.java:24`).

### Decisiones del usuario (**[decisión]**, 2026-12-07)

1. **Objetivo del prompt: la producción del plan.** La métrica principal de
   la tesis es `toneladas_descargadas_en_turno`. Los solapes por pala son
   condición de validez, no objetivo.
2. **Una sola plantilla, igual para P1, P2 y P3**, sin frases que dependan
   del pipeline, con la marca de BORRADOR y la versión subida.
   - El objetivo va en un párrafo propio, después de todo el primer párrafo
     (respuesta a la duda 1).
   - Se agrega la explicación del bloque `plan` y la definición nueva de
     `pct_llega_deadline`, con el texto exacto del usuario.
   - No se cambia nada más del texto que recibe el modelo. Los comentarios
     `#`, que no se envían, sí se actualizan (duda 2).
3. **Bloque `plan` en el resumen:** copia, sin calcular, cuatro campos de
   `resumen_plan.json`; con el registro completo se llena y en vivo vale
   `null`. Se pasa con un parámetro `plan=None` en `resumir()` y va después
   de `motivo_fin_negociacion` (duda 3). `version_resumen` sube a 2. No se
   lee `schedules.csv`.
4. **`corrida_valida` se copia tal cual.** Qué hacer en P1 con una corrida
   no válida queda como decisión pendiente de los pipelines; no se implementa
   (duda 4).
5. **Nuevo campo `llm_plantilla_version` en el registro del cliente**, con
   sus pruebas (duda 5).
6. **Una sola llamada real** a `qwen3:4b-instruct-2507-q4_K_M` con el prompt
   de P1, para medir `prompt_eval_count` y la latencia. No es la ronda corta
   (duda 6).
7. **P3 (todavía no se construye):** si el LLM devuelve **exactamente** el
   mismo deadline vigente, no se reinicia. La negociación sigue y se
   registra como `"sin_reinicio"`. Solo se anota aquí; no se implementa.
8. **El commit y el push de la etapa 6 y de E13–E17 ya están hechos**
   (`560c7a4`, `cd5d3a5`, `25cac00`).

### Qué se hizo

- **`llm/plantillas/prompt_deadline.txt`, BORRADOR v2.**
  - La primera línea declara `v2 (2026-12-07)`.
  - Los comentarios dicen que el objetivo se definió el 2026-12-07 (opción
    A: toneladas descargadas en el turno) y que la v1 no tenía objetivo.
  - **Cambios en lo que recibe el modelo**, verificados con
    `git diff --word-diff`:
    1. un párrafo nuevo, "Objetivo: un mejor plan es el que transporta mas
       toneladas a destino dentro del turno de 6 horas. Un plan en que una
       pala tiene dos cargas superpuestas no es valido.";
    2. la definición nueva de `pct_llega_deadline`, que reemplaza a "cuenta
       las negociaciones cuya duracion fue mayor o igual que…";
    3. la frase "El bloque "plan" trae cifras del plan terminado, copiadas del
       sistema, y vale null mientras la negociacion sigue en curso".

    Nada más cambió.
- **`llm/resumen_logs.py`:**
  - `VERSION_RESUMEN = 2`;
  - `CAMPOS_PLAN` y `bloque_plan(resumen_plan)`, que copia
    `toneladas_descargadas_en_turno`, `ciclos_planificados_en_turno`,
    `solapes_total` y `corrida_valida` (un campo ausente queda en `null`);
  - `resumir(..., plan=None)`;
  - `resumir_corrida()` pasa el bloque solo con el registro completo; con
    `fraccion` < 1 pasa `None`;
  - sección "PLAN" en el docstring del módulo.
- **`llm/cliente_llm.py`:**
  - `leer_version_plantilla(ruta)` busca `v<número>` en las líneas de
    comentario del inicio de la plantilla;
  - el resultado y el registro llevan `llm_plantilla_version` (`"v2"`, o
    `null` si la plantilla no declara versión), justo antes de `llm_prompt`.
  - **Incidente [ejecutado]:** al escribir la expresión regular desde un
    script, `\b` quedó convertido en caracteres de retroceso (0x08). Se
    detectó porque la función devolvía `None`, se corrigió y se comprobó que
    no queda ningún 0x08 en `llm/`, `pruebas/` ni en la bitácora.
- **`pruebas/test_llm.py`** (79 pruebas, 4 más):
  - el orden de claves incluye `plan`, con `version_resumen` 2;
  - `armar_corrida` escribe los cuatro campos en el `resumen_plan.json`
    sintético;
  - pruebas nuevas:
    - `test_bloque_plan_copiado_de_resumen_plan`: copia exacta, sin
      `toneladas_planificadas_en_turno`, después de `motivo_fin`, `null` al
      25 % y al 5 %, campos ausentes en `null`;
    - `test_plantilla_v2_objetivo_y_definiciones`: el objetivo es el
      segundo párrafo, aparece una sola vez, están la definición y la
      explicación del plan, no queda la definición de la v1 y no aparecen
      "P1", "P2", "P3" ni "pipeline";
    - `test_version_de_plantilla_en_el_registro`;
    - con corridas reales, `test_bloque_plan_igual_a_resumen_plan`;
  - se adaptó la prueba de la tolerancia, que ahora busca
    `deadline_ms - 10 ms`.
- **`resultados_llm/ejemplos_resumen/`:** los 6 ejemplos y `tamanos.csv` se
  regeneraron con la línea de comandos documentada. La corrida completa
  ahora trae `plan`; los cortes, `null`.
- **`resultados_llm/LEEME.md` y `llm/LEEME.md`:** tamaños nuevos, el bloque
  `plan`, `llm_plantilla_version`, la plantilla v2 y su objetivo.

### Tamaño del prompt v2 y llamada real (**[ejecutado]**)

- **Tamaño estimado** (caracteres / 3,5) del prompt completo, corrida
  completa / al 25 %:

  | Escenario | Completa | Al 25 % |
  |---|---|---|
  | Pequeño | 1.121 | 1.084 |
  | Mediano | 1.230 | 1.196 |
  | Grande | 1.346 | 1.311 |

- **Llamada única** a `qwen3:4b-instruct-2507-q4_K_M` (digest
  `0edcdef34593…`, `num_ctx` 4096) con el prompt de P1 de
  `base_mediano_r01` completa. El modelo no estaba cargado y la GPU tenía
  667 MiB ocupados.
  - **`prompt_eval_count` = 1.522 tokens**, contra 1.230 estimados: la
    estimación se queda corta en **~24 %**, igual que en E16.
  - **Latencia de reloj: 15,0 s**, con carga en frío. Ollama informa 12,9 s:
    carga 4,4 s, evaluación del prompt 5,9 s y generación 2,6 s (166 tokens,
    64 tokens/s).
    - **[deducido]** Con el modelo ya cargado sería del orden de los 7,8 s de
      la comparación (E17) más algo por el prompt más largo.
  - 1 intento, sin respaldo. Recomendación: **4000 ms**. VRAM máxima de la
    GPU: 3.771 MiB. Energía: 763 J (incluye la carga).
  - **Justificación (resumida):** cita el 3,3 % que llega al deadline y que
    los tramos 2 y 3 son casi 100 % sin propuestas, y concluye que el plazo
    "es demasiado largo". Habla de "evitar superposiciones" y "mejorar el plan
    de transporte". **No menciona las toneladas del bloque `plan`** y sigue
    leyendo el 3,3 % como "muchas no reciben respuestas".
  - **[deducido]** Es una sola llamada: no permite concluir nada. Es una
    señal para la ronda corta: hay que medir si los modelos usan el bloque
    `plan` y si la nueva definición cambia cómo leen `pct_llega_deadline`.

### Consulta: tiempo de viaje de la flota (punto 6)

- **[leído/ejecutado]** **No existe como métrica registrada.**
  - No está en `resumen_plan.json`: solo trae `tiempo_ocupado_min` y
    `tiempo_ocioso_min` por pala, y sus promedios.
  - No está en `resumen_corridas.csv`: `peso_viaje_vacio` y
    `peso_viaje_cargado` son pesos de la pala, no tiempos.
- **Sí existe tarea por tarea:**
  - **`plan_inicial.csv`:** cabecera
    `agente,tipo,contraparte,operacion,ubicacion,inicio_ms,fin_ms,material`
    (`PlanInicialFijo.java:51`), con filas `CAMION` `VIAJE_VACIO` y
    `VIAJE_CARGADO`. En el pequeño r01 hay 88 de cada una.
  - **`<prefijo>schedules.csv`:** columna `duracionActividad` por operación.
- **[decisión] Plan aprobado, no implementado: un script de evaluación
  aparte**, que no toque el resumen del LLM y calcule desde
  `plan_inicial.csv`:
  - **tiempo de viaje de la flota** = Σ (`fin_ms` − `inicio_ms`) de las filas
    `VIAJE_VACIO` y `VIAJE_CARGADO`, contando solo los viajes con
    `fin_ms <= 6 h` e **incluyendo** el primer `VIAJE_VACIO` de cada camión
    (que empieza en 0);
  - **t/h** = `toneladas_descargadas_en_turno` / (tiempo de viaje de la flota
    en horas), como define Icarte et al., *Appl. Sci.* 2026, 16, 7595,
    sección 3.4.2. **No** se divide por 6 h.
  - **[deducido]** Las toneladas salen de `resumen_plan.json` de la misma
    corrida. Serán métricas secundarias de la evaluación de los pipelines.

### Propuesta de ronda corta (no ejecutada en este encargo)

- **Modelos:** `qwen3:4b-instruct-2507-q4_K_M` y `phi4-mini:3.8b`, con la
  plantilla v2 y el resumen v2.
- **Entradas:** los mismos 45 resúmenes (15 corridas × cortes 1, 0,25 y
  0,05) × 3 repeticiones = 270 llamadas, unos 40 minutos.
- **Comando:**
  `python -m llm.comparar_modelos --corridas <corridas base> --salida resultados_llm/comparacion_modelos_v2 --modelos qwen3:4b-instruct-2507-q4_K_M,phi4-mini:3.8b`.
- **Qué comparar con la ronda 1:**
  - si coinciden en la dirección;
  - si las justificaciones citan las toneladas o el bloque `plan`;
  - si desaparece la lectura de "llega al deadline" como "se excedió"
    (contar "exced", "super", "pas" en las justificaciones);
  - el determinismo;
  - los tokens y la latencia.
- **Deadline vigente distinto de 5000** (las 15 corridas base son de 5000):
  - **(a) Real, el correcto:** corridas nuevas con `DEADLINE_MS` = 3000 y
    8000, al menos una por escenario (6 corridas, unas 3 a 4 horas, de a una
    por el puerto de JADE). Mide si la recomendación cambia con la situación
    real y da las primeras cifras del bloque `plan` con otro deadline.
  - **(b) Sonda barata, solo para ver anclaje:** el mismo resumen de 5000
    cambiando solo `deadline_ms` (en el resumen, `parametros_negociacion` y
    `$deadline_actual`) a 3000 y 8000. Detecta si el modelo solo repite "el
    vigente menos X". Los datos quedan inconsistentes, porque las duraciones
    reflejan 5000, así que no sirve para concluir nada sobre calidad.
    Necesita una opción nueva en `comparar_modelos.py` (por ejemplo
    `--deadline-ficticio`), marcada como sonda en las salidas.
  - **Recomendación [deducido]:** (b) dentro de la ronda corta y (a) cuando se
    lancen corridas con otros deadlines.

### Pruebas finales (**[ejecutado]**)

- `python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`: **166 pruebas (30 +
  38 + 19 + 79), todas pasan** (1 se salta en `test_correr_lote`).
- `git diff --exit-code 41eedc7 -- '*.java'`: vacío (código 0).
- **Sin commit** (regla de E11). Archivos modificados: `llm/BITACORA.md`,
  `llm/LEEME.md`, `llm/cliente_llm.py`, `llm/plantillas/prompt_deadline.txt`,
  `llm/resumen_logs.py`, `pruebas/test_llm.py`, `resultados_llm/LEEME.md` y
  los 7 archivos de `resultados_llm/ejemplos_resumen/`.

## 2026-12-07 · E20. Plantilla v3 (definición de `pct_sin_propuestas`) y plan para los pipelines

### Comprobaciones previas (**[ejecutado]**)

- Rama `llm-piezas-comunes`, `git log -1` = `d063613`, árbol limpio.
  `git diff --exit-code 41eedc7 -- '*.java'` vacío.

### Cambio: definición de `pct_sin_propuestas` en el prompt

- **Motivo:** en la llamada de E19, `qwen3` leyó "casi 100 % sin propuestas"
  (tramos 2 y 3) como "el plazo es demasiado largo". La plantilla v2 no
  definía ese indicador.
- **Verificación en el código [leído]:** el motivo "No hubieron propuestas"
  (`ShovelAgent.java:236`) se asigna cuando ya llegaron todas las respuestas
  (`numResponses == numReceivers`, `:216`) y `listaPropuestas` está vacía
  (`:225`).
  - `numReceivers` es toda la flota (`NUMERODETRUCKS`, `:415`).
  - `numResponses` suma propuestas (`:526`) y rechazos (`:553`).
  - El camión responde cuando faltan 2000 ms o menos para la hora límite
    (`TruckAgent.java:231`).
  - **Matiz:** `handlePropose` cuenta toda propuesta como respuesta
    (`:526-527`), pero solo la guarda en `listaPropuestas` si la hora que pide
    el camión es igual o posterior a la que ofreció la pala (`:535-536`).
    Puede haber un cierre "sin propuestas" con propuestas descartadas, así
    que la frase original del usuario ("ninguno envio una propuesta") no era
    exacta.
- **Verificación en los datos [ejecutado]:** en las 15 corridas base, las
  **37.588** negociaciones con el motivo "No hubieron propuestas" tienen
  **0** propuestas recibidas. **Nunca hubo propuestas descartadas.**
- **[decisión] Texto elegido (opción B, exacta):**
  > pct_sin_propuestas: porcentaje de negociaciones en que todos los camiones
  > respondieron antes de la hora limite y ninguno envio una propuesta valida
  > (con hora igual o posterior a la ofrecida por la pala).

  Alternativa descartada (A): la frase sin "valida", que los datos cumplen
  pero el código no garantiza.
- **[decisión] Ubicación:** justo después de la definición de
  `pct_llega_deadline` y antes de "tramos".
- **Qué se hizo:**
  - **`llm/plantillas/prompt_deadline.txt` → BORRADOR v3:**
    - la primera línea declara `v3 (2026-12-07)`;
    - un comentario nuevo explica el cambio y el motivo;
    - **[ejecutado]** `git diff --word-diff` confirma que lo único nuevo en
      el texto que recibe el modelo es esa frase.
  - **`pruebas/test_llm.py`:**
    - la versión pasa a `v3` (`BORRADOR v3`, `llm_plantilla_version` y
      `leer_version_plantilla`);
    - la prueba de la plantilla se renombró a
      `test_plantilla_v3_objetivo_y_definiciones` y comprueba la frase
      exacta, que aparece una sola vez y en su lugar (después de
      `pct_llega_deadline`, antes de "tramos"), y el comentario de la v3.
  - **Ejemplos:** los JSON de `resultados_llm/ejemplos_resumen/` no cambian,
    porque el resumen no cambió **[decisión]**. Solo se recalcularon los
    tamaños del prompt en `resultados_llm/LEEME.md` **[ejecutado]**: la v3 suma
    204 caracteres (~58 tokens estimados) en los 6 ejemplos. P1 del mediano:
    4.506 caracteres, 1.288 tokens estimados.
  - **`llm/LEEME.md`:** `v3` en la tabla del registro y en la sección de la
    plantilla, con "Cambio de la v3 respecto de la v2".
  - **Sin llamadas a Ollama [decisión]:** el tamaño real de la v3 no se midió.
    Con la v2, el prompt de P1 del mediano midió 1.522 tokens (E19).
- **[decisión] Commits sugeridos sin la línea `Co-Authored-By`.** Quedó
  guardado como preferencia en la memoria de Claude.

### Pregunta del usuario: próximo paso hacia los pipelines

- **[decisión]** No hacer todavía el barrido de sensibilidad del deadline;
  empezar a construir los pipelines. **No se construyó ninguno en esta
  entrada.**
- **¿Se puede cambiar `DEADLINE_MS` en vivo (P2) sin tocar Java? En la
  práctica, no.**
  - **[leído] Dónde se define:** `ParametrosConfiguracion.java:8`,
    `public static long DEADLINE_MS = ConfiguracionCorrida.deadlineMs(5000L);`.
    Es estático, **no `final`**, y se carga una vez al arrancar, desde
    `-Dtds.deadlineMs`.
  - **[leído] Dónde se lee:**
    - `ShovelAgent.java:412`: hora límite del CFP = ahora + `DEADLINE_MS`, en
      cada negociación;
    - `:424`: un registro;
    - `:461`: el temporizador de la pala;
    - `EstadisticasPlanInicial.java:122`: el valor de arranque en
      `configuracion.json`;
    - `ConfiguracionCorrida.java:226`: la validación al arrancar.

    Los camiones no lo leen: usan la hora límite del CFP
    (`TruckAgent.java:210`, `:231`).
  - **[deducido]** Un cambio del valor dentro de la JVM regiría desde la
    siguiente negociación de cada pala. Pero no hay ningún canal para
    cambiarlo desde afuera: el código no lee archivos, mensajes JADE ni JMX
    para esto.
    - Las únicas vías sin editar los `.java` existentes son el depurador
      JDWP o un agente Java (código Java nuevo). Las dos son frágiles; no se
      recomiendan.
    - Lo razonable es un cambio pequeño en `ShovelAgent.java:412` y `:461`,
      que está en la verificación estricta (`SUSTITUCIONES` de
      `pruebas/verificar_codigo_original.py`). Habría que autorizarlo y
      actualizar el verificador.
- **Qué falta en cada pipeline:**
  - **P1 (post-hoc), sin Java.** Un orquestador: resumen v2 con `plan` →
    cliente → corrida nueva con `-Dtds.deadlineMs=<sugerido>` → su
    `resumen_plan.json` → registro y evaluación. Puede reutilizar `comando`,
    `compilar` y `terminar` (`correr_lote.py:276`, `:290`, `:326`)
    importándolos, sin modificar `correr_lote.py`.
  - **P3 (reinicio), sin Java.**
    - Lanzar la corrida y vigilar `negotiations.csv` con el monitor y la
      regla elegida.
    - Al dispararse, resumir sin `plan` y llamar al cliente.
    - Si el valor es igual al vigente, `"sin_reinicio"` (E19).
    - Si no: detener la JVM (`terminar`); **copiar los CSV crudos**, porque
      la corrida siguiente los borra al arrancar
      (`InicializadorSimulador.java:37-45`); esperar a que se libere el
      puerto 1099 (H31); y relanzar con el deadline nuevo.
  - **P2 (ajuste en curso), con Java.** Lo de P3 salvo el reinicio, más el
    canal para cambiar el deadline en vivo, el verificador actualizado y un
    registro de cuándo y desde qué negociación cambió
    (`configuracion.json` solo guarda el valor de arranque).
  - **Común a los tres:**
    - el script de evaluación de tiempo de viaje y t/h (E19);
    - la línea base "sin LLM" (las 15 corridas base) y la "regla simple"
      (función por definir);
    - el modelo.
- **Orden recomendado [deducido]: P1 → P3 → P2.**
  - **P1:** no necesita disparador ni Java, reutiliza las corridas base, da
    la primera evidencia de si el deadline sugerido cambia las toneladas y
    construye la orquestación que reutilizan los demás. Conviene construir
    junto con él el script de evaluación.
  - **P3:** tampoco toca Java, agrega el monitor, el disparador y el
    relanzamiento, y obliga a elegir el criterio del disparador.
  - **P2:** al final, por ser el único que exige cambiar Java y el
    verificador, y el que más riesgo tiene de alterar la negociación.

### Decisiones del usuario para P1 (**[decisión]**, todavía no implementadas)

- **Reutilizar las 15 corridas base como primera negociación.** Ahorra unas
  6 horas, y tienen la misma configuración: deadline 5000 y sin tope.
- **Si el LLM sugiere 5000 (el valor vigente), la segunda corrida se hace
  igual.** A diferencia de P3, en P1 siempre es una corrida nueva, y sirve
  para medir la variación normal entre corridas.
- **Modelo:** por ahora el LLM falso. El definitivo se elige después de la
  ronda corta.

### Pruebas finales (**[ejecutado]**)

- `python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`: **166 pruebas (30 +
  38 + 19 + 79), todas pasan** (1 se salta en `test_correr_lote`).
- `git diff --exit-code 41eedc7 -- '*.java'`: vacío (código 0).
- **Sin commit** (regla de E11). Archivos modificados: `llm/BITACORA.md`,
  `llm/LEEME.md`, `llm/plantillas/prompt_deadline.txt`, `pruebas/test_llm.py`
  y `resultados_llm/LEEME.md`.

## 2026-12-07 · E21. Ronda corta de modelos con la plantilla v3 (qwen3 y phi4-mini)

### Encargo y decisiones (**[decisión]**)

- **Modelos y configuración:** `qwen3:4b-instruct-2507-q4_K_M` y
  `phi4-mini:3.8b`, igual que en E16/E17: temperatura 0, semilla 42,
  `num_ctx` 4096, Ollama local, aplicaciones cerradas y sin JADE.
- **Prompt y resumen:** plantilla v3 y resumen v2.
- **Entradas:** las mismas 45 de E17 (15 corridas base × cortes 100 %, 25 %
  y 5 %), con 3 repeticiones cada una.
- **Sonda de deadline vigente** (propuesta en E19): la corrida `r01` de cada
  escenario × 3 cortes × deadlines 3000, 5000 (control) y 8000 × 1
  repetición. Sirve **solo** para ver anclaje y **no se mezcla** con los
  resultados principales.
- **Registros completos:** van en `resultados_llm/registros_locales/`, que
  queda **ignorado por git** (opción A). En el repo solo quedan archivos
  chicos (tablas y resúmenes).
- **Cambios de código autorizados:** `--sonda-deadlines` y `--registros` en
  `llm/comparar_modelos.py`, con sus pruebas, y una línea en `.gitignore`.
- **Aplicaciones:** se cierran las mismas que en E16.
- **Revisión manual:** la muestra que propuse. Además, en
  `revision_manual.csv` se marcan 5 filas por modelo para que el usuario
  confirme mis etiquetas.
- **No elijo el modelo:** se entregan la tabla y los hechos.
- **Línea de base para comparar:** los resultados de E17
  (`resultados_llm/comparacion_modelos/`, plantilla v1 y resumen v1). El
  encargo decía "E16", pero E16 fue la preparación del equipo y los
  resultados están en E17.

### Comprobaciones previas (**[ejecutado]**)

- Rama `llm-piezas-comunes`, commit `a7b9b1d` (plantilla v3).
  `git diff --exit-code 41eedc7 -- '*.java'` vacío. Árbol limpio.

### Cambios en el código

- **`llm/comparar_modelos.py`:**
  - `aplicar_deadline_ficticio(item, d)` hace una copia del item (con
    `deepcopy` del resumen) y cambia solo tres cosas:
    `resumen["deadline_ms"]`, `resumen["parametros_negociacion"]["deadline_ms"]`
    y el deadline vigente que va a `$deadline_actual`. Marca `sonda=True` y
    guarda `deadline_real_ms`.
  - `clasificar_sonda()` clasifica cada caso como "fija" (el mismo valor con
    cualquier deadline), "relativa" (recomendación − vigente constante),
    "otra" o "con respaldo". `tabla_sonda()` escribe `sonda_tabla.md`.
  - `respuestas.csv` lleva dos columnas nuevas, `deadline_vigente` y `sonda`.
  - El determinismo y el "cambio completo vs cortes" ahora agrupan por
    (corrida, corte, deadline vigente). En la ronda principal el deadline es
    siempre 5000, así que no cambia nada respecto de E17.
  - Opción `--registros <carpeta>` (la carpeta debe estar vacía) y opción
    `--sonda-deadlines` (enteros entre 2001 y el techo).
  - `parametros.json` registra además `plantilla_version`, `resumen_version`,
    `registros` y `sonda`.
- **`.gitignore`:** `resultados_llm/registros_locales/`. **[ejecutado]**
  `git check-ignore` lo confirma con un archivo de prueba, que se borró.
- **`pruebas/test_llm.py`**, 3 pruebas nuevas:
  - `test_sonda_cambia_solo_el_deadline_vigente`: el original no cambia, la
    copia difiere solo en esos tres campos y el modelo recibe el deadline
    ficticio. Un LLM falso con "vigente − 500" da la clase "relativa", y el
    determinismo no mezcla deadlines;
  - `test_clasificar_sonda`;
  - `test_linea_de_comandos_sonda_y_registros`: los registros van a la
    carpeta indicada, aparecen la tabla y los parámetros de la sonda, se
    rechazan entradas inválidas, y la ronda principal no escribe la sonda.
  - **[ejecutado]** Pasan las 8 pruebas de la comparación. Al escribirlas, una
    expectativa mía estaba mal: con "vigente − 1000", el deadline de 3000 da
    2000, que el cliente rechaza por estar bajo el mínimo. Se corrigió la
    prueba, no el código.

### Preparación del equipo y ejecución (**[ejecutado]**)

- **Abierto antes de empezar:** el navegador Zen (12 procesos), Discord,
  Windows Terminal, Warp y la herramienta de recortes.
- **Cerrados**, igual que en E16: Zen con cierre normal (guarda la sesión) y
  Discord detenido. Spotify, WhatsApp, Teams y Steam no estaban abiertos.
- **No se tocaron:** Windows Terminal, Warp y la herramienta de recortes (no
  estaban en la lista de E16), Windows, Defender, Vanguard, MSI Center,
  Ollama ni la app de Claude.
- **Estado base:**
  - GPU con **728 MiB** ocupados (E16: 604) y **11–12 % de uso** en reposo
    (E16: 0 %), a ~12–15 W;
  - CPU al 11 %;
  - 10,0 GB de RAM libres;
  - Ollama 0.40.21, sin modelos cargados. Los digests coinciden con E16:
    `qwen3` `0edcdef34593…` y `phi4-mini` `78fad5d182a7…`.
  - **[deducido]** El uso de GPU en reposo probablemente viene de las
    terminales o de la herramienta de recortes, que quedaron abiertas. Es una
    **diferencia de condiciones con E16**, a tener en cuenta al comparar la
    latencia y la energía.
- **Comandos**, lanzados en segundo plano y en este orden:
  1. **Ronda principal:**
     `python -m llm.comparar_modelos --corridas <corridas base> --salida resultados_llm/comparacion_modelos_v3 --registros resultados_llm/registros_locales/comparacion_modelos_v3 --modelos qwen3:4b-instruct-2507-q4_K_M,phi4-mini:3.8b`
     (270 llamadas).
  2. **Sonda:**
     `python -m llm.comparar_modelos --corridas <corridas base> --salida resultados_llm/comparacion_modelos_v3_sonda --registros resultados_llm/registros_locales/comparacion_modelos_v3_sonda --modelos <los mismos> --patron "base_*_r01" --repeticiones 1 --sonda-deadlines 3000,5000,8000`
     (54 llamadas).

### Método de la revisión manual (puntos 4 y 5)

- **Muestra fija:** de la repetición 1 de la ronda principal, la corrida
  `r01` de cada escenario × 3 cortes = 9 justificaciones por modelo. Se
  suman hasta 5 por modelo marcadas por palabras sospechosas ("exced",
  "super", "pas", "tarde", "demasiado", "no recib…") que no estén ya en la
  muestra.
- **Rúbrica por indicador:** correcta / incorrecta / ambigua / no lo
  menciona.
  - **`pct_llega_deadline`.** **Correcta:** negociaciones que esperaron hasta
    la hora límite porque no respondieron todos. **Incorrecta:** "se
    excedieron", "llegaron tarde", "fallaron", o un porcentaje bajo
    presentado como "muchas".
  - **`pct_sin_propuestas`.** **Correcta:** todos respondieron y ninguno
    propuso algo válido, que no es un problema de tiempo. **Incorrecta:** lo
    atribuye a que el plazo es largo o corto, o a falta de tiempo para
    responder.
- **Punto 4, en el corte al 100 %:** se cuenta automáticamente si la
  justificación menciona "tonelad", la cifra exacta de toneladas de esa
  corrida, "ciclos", "solapes" o "valid", y además se revisa a mano en la
  muestra. No basta la palabra "plan", que aparece en frases genéricas.
- **Revisor:** yo, leyendo cada texto completo. Es un solo revisor y no es a
  ciegas. 5 filas por modelo quedan marcadas en
  `revision_manual.csv` para que el usuario las confirme.

### Ejecución (**[ejecutado]**)

- **Ronda principal:** 270 llamadas en 2.554 s (42,6 min), de 18:19 a 19:01.
- **Sonda:** 54 llamadas en 574 s (9,6 min), de 19:01 a 19:11.
- Las dos terminaron con código 0. **Todas las llamadas fueron válidas al
  primer intento**, sin reintentos ni respaldo.
- Antes de cada modelo se descargó el anterior, de modo que la primera
  llamada de cada uno fue en frío.
- **Registros completos:** 3,6 MB de la ronda y 732 KB de la sonda, en
  `resultados_llm/registros_locales/`, ignorada por git.
- **En el repo:**
  - en `resultados_llm/comparacion_modelos_v3/`: las tablas y CSV de la
    ronda (~105 KB), `revision_manual.csv` (13 KB) y
    `comparacion_e17_e21.md`;
  - `resultados_llm/comparacion_modelos_v3_sonda/` (~27 KB).
- Todas las llamadas registran `llm_plantilla_version` = `v3`.

### Resultados (**[ejecutado]**), comparados con E17

La tabla completa está en
`resultados_llm/comparacion_modelos_v3/comparacion_e17_e21.md`.

| | qwen3 E17 → E21 | phi4-mini E17 → E21 |
|---|---|---|
| Válido al 1er intento | 100 → 100 % | 100 → 100 % |
| Mismo valor en 3 repeticiones | 100 → **95,6 %** | 95,6 → **100 %** |
| Valores propuestos | 4000/6000 → **3000/4000/6000/8000** | 6001/3000/6000 → **6001 (129) y 6000 (6)** |
| Corte al 100 %: menciona toneladas o validez | 0 → **27 de 45** (corregido en E24: **34**) | 0 → **0 de 45** |
| Lee "llega al deadline" como "se excedió" | 19 → 5 de 135 | 57 → **0** de 135 |
| Menciona "sin propuestas" | 1 → 103 de 135 | 0 → 0 |
| Latencia p50 / p95 | 7,8 / 8,7 → 8,1 / 9,1 s | 5,3 / 6,0 → 5,2 / 6,1 s |
| 1ª llamada, en frío | 14,1 → 14,2 s | 26,4 → 12,2 s |
| Tokens del prompt, reales (mediana) | 1.387 → 1.531 | 1.198 → 1.325 |
| VRAM del modelo / máxima de la GPU | 3.033 / 3.805 → 3.033 / 4.361 MiB | 2.957 / 3.721 → 2.957 / 3.771 MiB |
| Energía por llamada | 461 → 469 J | 219 → 231 J |

**Qué muestran los datos:**

- **qwen3 usa el bloque `plan` y el objetivo:** 27 de 45 justificaciones del
  corte al 100 % mencionan las toneladas (14) o la validez/solapes (20).
  - **Corrección [ejecutado], E24:** este conteo se hizo sobre `respuestas.csv`,
    que corta cada justificación a 300 caracteres (`comparar_modelos.py:216`).
    Con el texto completo de los registros son **34 de 45**, y **23** dicen
    "tonelad". En E17 y en phi4-mini no cambia nada (siguen en 0). Los
    conteos de "sin propuestas" (103) y de "exced" (5) sí se hicieron sobre
    los registros completos.
  Ninguna cita la cifra exacta de toneladas.
- **qwen3 varía más:** 4 valores; baja el deadline en 100 casos y lo sube en
  35. Depende del escenario y del corte: el pequeño al 25 % da siempre 3000 y
  al 5 % casi siempre 8000.
- **qwen3 dejó de repetir siempre:** las 2 entradas no deterministas son
  corridas completas, `base_mediano_r01` (4000, 4000, 8000) y
  `base_pequeno_r01` (8000, 3000, 3000).
- **phi4-mini quedó casi constante:** 6001 en 129 de 135 llamadas, sin
  distinguir el escenario (en E17 el grande bajaba a 3000), y nunca menciona
  las toneladas.
- **phi4-mini dejó de leer "llega al deadline" como exceso** (57 → 0). La
  definición de la v3 corrigió esa lectura.
- **Incoherencia numérica en phi4-mini:** en 53 de 135 justificaciones dice
  "aumentar 1 milisegundo" o "1 ms" mientras propone 6001 (sube 1.001 ms
  desde 5000). En E17 eran 15.
- **El prompt es más largo:** los tokens reales suben ~10 %. La latencia de
  qwen3 sube ~0,3 s; la de phi4-mini no cambia.
- **VRAM máxima de la GPU más alta en E21:** 4.361 MiB con qwen3, contra
  3.805 en E17. **[deducido]** Es coherente con que en reposo había ~120 MiB
  más ocupados y otras aplicaciones abiertas; no se aisló la causa.

### Revisión manual (puntos 4 y 5)

- **Muestra [ejecutado]:** 9 fijas por modelo (`r01` × 3 escenarios × 3
  cortes, repetición 1), más las marcadas por palabras sospechosas (5 de
  qwen3 y 3 de phi4-mini: se tomó una por cada combinación de corrida y corte para no repetir textos, y phi4-mini solo tenía 3 combinaciones con esas palabras fuera de la muestra fija). En total, 14
  de qwen3 y 12 de phi4-mini.
- **Archivo:** `resultados_llm/comparacion_modelos_v3/revision_manual.csv`,
  con la justificación completa (sacada del registro; el CSV de respuestas la
  recorta a 300 caracteres), las etiquetas y una nota por fila.
- **Para el usuario:** 5 filas por modelo marcadas en `revisar_usuario`, con
  la columna `confirmacion_usuario` vacía. Son las filas 1, 4, 6, 8 y 11
  (qwen3) y 15, 19, 20, 22 y 26 (phi4-mini), elegidas para cubrir los casos
  distintos: correcta, incorrecta, ambigua, incoherencia numérica y mención
  de toneladas.
- **Resultados (etiquetas mías, un solo revisor, no a ciegas):**

  | | qwen3 (14) | phi4-mini (12) |
  |---|---|---|
  | `pct_llega_deadline` | 2 correctas, 1 incorrecta ("muchas" para un 3,3 %), 2 ambiguas, 9 no lo menciona | **10 correctas**, 2 ambiguas |
  | `pct_sin_propuestas` | **9 incorrectas**, 5 no lo menciona | 12 no lo menciona |
  | Toneladas, en el corte al 100 % | 2 de 5 | 0 de 3 |

- **Hallazgo principal:** qwen3 trata `pct_sin_propuestas` como **un
  problema de tiempo** en las 9 veces que lo usa. Por ejemplo: "más tiempo
  para que los camiones evalúen y respondan… reduciendo el porcentaje de
  negociaciones sin propuestas". Eso pasa **a pesar de la definición de la
  v3**, que dice que todos respondieron antes de la hora límite. Además lo
  usa para justificar tanto subir (8000) como bajar (3000/4000) el deadline.
- **phi4-mini** lee bien `pct_llega_deadline` (por ejemplo, "debido a la
  falta de respuesta de todos los camiones"), pero sus justificaciones son
  cortas y casi siempre el mismo argumento, y a menudo tienen la incoherencia
  numérica de "+1 ms".

### Sonda de deadline vigente (**[ejecutado]**, solo para ver anclaje)

- **Clases:**
  - qwen3: 1 fija, 0 relativa, 8 otra;
  - phi4-mini: 0 fija, 0 relativa, 9 otra.

  **Ninguno copia el valor vigente ni le suma una diferencia fija.**
- **qwen3:**
  - con vigente 3000 propone **4000 en los 9 casos**;
  - con 8000 propone 6000 (5) o 4000 (4);
  - con 5000 depende del resumen (3000, 4000 u 8000).
- **phi4-mini:**
  - con 3000 propone 3000 (4) o 5000 (5);
  - con 5000, **6001 en los 9 casos**;
  - con 8000, 6000 (6), 6001 (2) o 9000 (1).
- **Control:** con 5000, la sonda dio el mismo valor que la repetición 1 de la
  ronda principal en los 18 casos.
- **[deducido], sin verificar:**
  - qwen3 parece llevar los valores extremos hacia una franja de
    4000–6000;
  - el 6001 de phi4-mini aparece solo con vigente 5000, lo que coincide con
    su texto "aumentar 1 ms" (5000 + 1.001).

  La sonda tiene datos inconsistentes a propósito: no sirve para juzgar
  calidad.

### Ejemplos de justificaciones (textuales, de la muestra)

- **qwen3**, `base_grande_r03` al 100 %, 8000 ms (fila 11): "Aumentar el
  DEADLINE_MS mejora la probabilidad de que las palas obtengan respuestas
  válidas de los camiones, reduciendo el porcentaje de negociaciones sin
  propuestas (78.9% actual) y aumentando la posibilidad de completar cargas
  válidas sin superposiciones, lo cual favorece un plan con más toneladas
  descargadas en el turno."
- **qwen3**, `base_grande_r01` al 25 %, 4000 ms (fila 8): "Reducir el deadline
  aumenta la probabilidad de que los camiones respondan antes de la hora
  límite, disminuyendo el porcentaje de negociaciones que llegan al límite
  (pct_llega_deadline) y mejorando la tasa de propuestas válidas
  (pct_con_ganador), lo que favorece un plan con más toneladas transportadas
  en el turno."
- **phi4-mini**, `base_mediano_r01` al 25 %, 6001 ms (fila 19): "Para evitar
  que la pala espere hasta su hora límite debido a la falta de respuesta de
  todos los camiones, se aumenta el límite en 1 milisegundo."
- **phi4-mini**, `base_mediano_r04` al 5 %, 6000 ms (fila 26): "El porcentaje
  de palas que esperan hasta su hora límite es alto, lo que sugiere que el
  intervalo actual es demasiado corto."

### Qué no se decide aquí

- **[decisión]** El modelo lo elige el usuario con la tabla comparativa. No
  se recomienda ninguno.
- **[deducido] Posible ajuste de la plantilla, solo anotado:** la definición
  de `pct_sin_propuestas` no evitó que qwen3 la leyera como un problema de
  tiempo. Cambiarla sería una decisión del usuario.

### Pruebas finales (**[ejecutado]**)

- `python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`: **169 pruebas (30 +
  38 + 19 + 82), todas pasan** (1 se salta en `test_correr_lote`).
- `git diff --exit-code 41eedc7 -- '*.java'`: vacío (código 0).
- `git status`:
  - modificados: `.gitignore`, `llm/BITACORA.md`, `llm/LEEME.md`,
    `llm/comparar_modelos.py`, `pruebas/test_llm.py` y
    `resultados_llm/LEEME.md`;
  - nuevos: `resultados_llm/comparacion_modelos_v3/` (141 KB) y
    `resultados_llm/comparacion_modelos_v3_sonda/` (44 KB);
  - ignorado: `resultados_llm/registros_locales/`.
- **Sin commit** (regla de E11). No se hizo push.

## 2026-12-07 · E22. Página resumen de todo el trabajo (fuera del repo)

- **[decisión]** El usuario pidió un HTML que resuma todo lo hecho, con
  énfasis en cómo se reexplicó `pct_llega_deadline`.
- **[ejecutado]** Se publicó la página **"Resumen LLM TDS-MARL"** (artifact
  privado de claude.ai, fuera del repo):
  https://claude.ai/artifact/Pt5XgH7XRBH1TACDgpZoPQ. El archivo fuente quedó
  en el scratchpad de la sesión. No se modificó ningún archivo del repo salvo
  esta bitácora.
- **Contenido:**
  - un esquema de tres negociaciones en el tiempo (todos responden, falta
    una respuesta, sin propuestas), dibujado a partir de
    `ShovelAgent.java:412`, `:216`, `:236` y `TruckAgent.java:231`. Es
    ilustrativo: los instantes de respuesta no son medidos;
  - los textos de la definición en las plantillas v1, v2 y v3;
  - el efecto medido (E17 → E21): lecturas como "exceso" y menciones de
    toneladas, y la revisión manual;
  - la línea de tiempo E0–E21, las tablas de E17 y E21, la sonda y los
    pendientes.
- **[ejecutado]** Todas las cifras salen de las entradas E17–E21 de esta
  bitácora. "864 llamadas" = 540 (E17) + 270 (E21) + 54 (sonda); no cuenta
  la llamada única de E19 ni las pruebas de humo de E16.

## 2026-12-07 · E23. Modelo elegido: qwen3

- **[decisión]** Con los resultados de E21, el usuario eligió
  `qwen3:4b-instruct-2507-q4_K_M` como modelo principal.
- **[decisión] Abierto:** el usuario quiere atender que qwen3 sigue leyendo
  `pct_sin_propuestas` como falta de tiempo (E21). Se le explicó el problema;
  todavía no se cambió nada.

## 2026-12-07 · E24. Nombre y definición nuevos para "sin propuestas" (plantilla v4, resumen versión 3)

### Encargo y decisiones (**[decisión]**)

- **Motivo:** en E21, qwen3 siguió leyendo `pct_sin_propuestas` como falta de
  tiempo (9 de 14 en la revisión manual), aunque la v3 ya lo definía.
- **Opción elegida (3):** cambiar el nombre y agregar a la definición una
  frase en negativo.
- **Nombre (a):** `pct_todos_responden_sin_propuesta_valida`. Es exacto
  respecto del código. Se descartó `pct_todos_rechazan` (b): los datos lo
  cumplen, pero el código no lo garantiza (`ShovelAgent.java:535-536`), el
  mismo dilema de E20.
- **Frase en negativo**, tal como el borrador: "No indica falta de tiempo: en
  esas negociaciones todos los camiones alcanzaron a responder." No se dice
  que "más tiempo no lo cambia", porque no está comprobado: todas las
  corridas son con 5000.
- **[decisión] El nombre y la definición cambian juntos, así que una mejora
  no se puede atribuir a uno solo.**
- **Otras decisiones:**
  - regenerar los 6 ejemplos de `resultados_llm/ejemplos_resumen/`;
  - ronda solo con qwen3, sin sonda, con el equipo preparado igual que en
    E21;
  - antes de la ronda, el usuario confirma las filas 1, 4, 6, 8 y 11 de
    `resultados_llm/comparacion_modelos_v3/revision_manual.csv`.

### Qué se hizo antes de la ronda (**[ejecutado]**)

- **`llm/resumen_logs.py`:**
  - `VERSION_RESUMEN = 3`;
  - la clave `pct_sin_propuestas` pasa a llamarse
    `pct_todos_responden_sin_propuesta_valida`, en `_indicadores`,
    `CLAVES_TOTALES` y `CLAVES_TRAMOS`;
  - el docstring lo explica. El cálculo no cambia.
- **`llm/plantillas/prompt_deadline.txt` → BORRADOR v4:**
  - comentario con el motivo y la advertencia de atribución;
  - `git diff --word-diff` confirma que, en el texto que recibe el modelo,
    solo cambian el nombre en la definición y la frase nueva.
- **`pruebas/test_llm.py`** (83 pruebas, 1 nueva):
  - el nombre nuevo, `version_resumen` 3 y la plantilla v4;
  - la frase exacta;
  - `test_nombre_viejo_de_sin_propuestas_ya_no_aparece`: el resumen y el
    prompt no traen el nombre viejo, y el nombre nuevo aparece en la
    definición, los totales y cada tramo.
- **Ejemplos:** los 6 JSON se regeneraron con la línea de comandos
  documentada. Cada uno cambia en 5 líneas: la versión y 4 claves. Se
  regeneró también `tamanos.csv`.
- **Tamaño:** cada resumen suma 88 caracteres (nombre más largo, 4 veces) y el
  prompt completo 202 (más 114 de la plantilla). El prompt de la corrida
  completa del mediano pasa de 4.506 a 4.708 caracteres (~1.346 tokens
  estimados). El tamaño real se mide en la ronda.
- **`llm/LEEME.md` y `resultados_llm/LEEME.md`:** el nombre nuevo, la versión
  3 del resumen, la v4 y la tabla de tamaños.

### Etiquetas de E21 confirmadas por el usuario y línea base recalculada

- **[decisión] Respuesta del usuario** sobre las filas de qwen3 marcadas en
  `resultados_llm/comparacion_modelos_v3/revision_manual.csv`:
  - **Filas 1, 4, 6 y 8:** confirmadas, con ajustes.
  - **Fila 4:** "llega al deadline" pasa a **incorrecta (magnitud)**: llama
    "muchas" a un 3,3 %. Es un error distinto del de concepto ("se excedió").
  - **Filas 4 y 8:** se anota **error de causa**: dicen que reducir el
    deadline hace que más camiones respondan a tiempo.
  - **Fila 11:** "sin propuestas" pasa a **ambigua**. No dice que faltó
    tiempo; solo supone que más plazo da propuestas válidas.
  - Recalcular la línea base de E21 con estas etiquetas, dejar aquí la cifra
    anterior y la nueva, y usar el mismo criterio en la ronda v4.
- **Criterio que queda (rúbrica de E21 con los ajustes):**
  - **`pct_llega_deadline`:** correcta / incorrecta (concepto: "se
    excedió", "llegó tarde") / **incorrecta (magnitud)** (un porcentaje bajo
    presentado como "muchas") / ambigua / no lo menciona.
  - **"Sin propuestas"** (nombre viejo o nuevo):
    - **incorrecta:** dice que a los camiones les faltó tiempo para
      responder, o que responder antes de la hora límite lo reduce;
    - **ambigua:** solo supone que más (o menos) plazo da más propuestas
      válidas, sin hablar de falta de tiempo;
    - correcta / no lo menciona.
  - **Error de causa** (columna nueva `error_causa`, sí/no): la
    justificación dice que reducir el deadline hace que más camiones
    respondan a tiempo (o antes de la hora límite).
- **[ejecutado] Cambios en `revision_manual.csv`:**
  - columna nueva `error_causa`; en las 12 filas de phi4-mini queda
    "no revisado";
  - `confirmacion_usuario` llena en las filas 1, 4, 6, 8 y 11;
  - **lo que apliqué yo con el criterio del usuario**, anotado en
    `nota_revisor` de cada fila:
    - fila 2: "sin propuestas" pasa de incorrecta a ambigua ("aumentar la
      probabilidad de que los camiones respondan con propuestas válidas", sin
      hablar de falta de tiempo; es el caso de la fila 11 al revés);
    - error de causa en las filas 5, 6, 9, 10, 12, 13 y 14, que empiezan con
      "Reducir el deadline aumenta la probabilidad de que los camiones
      respondan antes de la hora límite".
  - **Ojo, fila 6:** el usuario la confirmó sin error de causa, pero en la
    cita que le mostré esa frase quedó recortada con "…". Le marqué error de
    causa por el criterio; **queda por confirmar**.
- **Línea base de qwen3 en E21** (14 filas), anterior → recalculada:

  | Etiqueta | Antes (E21) | Recalculada (E24) |
  |---|---|---|
  | "Llega al deadline" correcta | 2 | 2 |
  | Incorrecta (concepto) | 1 | **0** |
  | Incorrecta (magnitud) | — | **1** (fila 4) |
  | Ambigua | 2 | 2 |
  | No lo menciona | 9 | 9 |
  | **"Sin propuestas" incorrecta** | **9** | **7** (filas 1, 3, 4, 5, 7, 12, 14) |
  | "Sin propuestas" ambigua | 0 | **2** (filas 2 y 11) |
  | "Sin propuestas" no lo menciona | 5 | 5 |
  | Error de causa | — | **9 de 14** |

- `comparacion_e17_e21.md` conserva la cifra de E21 (9 de 14), con una nota
  que remite aquí.

### Preparación del equipo y ejecución (**[ejecutado]**)

- **Pruebas antes de la ronda:** `python pruebas/correr_pruebas.py` con
  `TDS_CORRIDAS`: **170 pruebas (30 + 38 + 19 + 83), todas pasan** (1 se salta).
  `git diff --exit-code 41eedc7 -- '*.java'` vacío.
- **Cerrados**, igual que en E21: Zen (cierre normal, guarda la sesión),
  Discord, Steam (`steam://exit`) y WhatsApp. Esta vez Steam y WhatsApp
  estaban abiertos (en E21 no). Quedaron la herramienta de recortes, Windows,
  Ollama y la app de Claude.
- **Estado base:** GPU con **558–575 MiB** y **0 % de uso** (E21: 728 MiB y
  11–12 %), CPU 4,8 %, 9,7 GB de RAM libres, Ollama 0.40.21 sin modelos
  cargados, `qwen3` con digest `0edcdef34593…` (el mismo de E16 y E21).
  **[deducido]** El reposo es más limpio que en E21: puede influir un poco en
  la latencia y la energía.
- **Comando** (de 21:55:06 a 22:19:43):
  `python -m llm.comparar_modelos --corridas <corridas base> --salida resultados_llm/comparacion_modelos_v4 --registros resultados_llm/registros_locales/comparacion_modelos_v4 --modelos qwen3:4b-instruct-2507-q4_K_M`.
  **135 llamadas en 1.472 s (24,5 min)**, código 0, **todas válidas al primer
  intento**, sin reintentos ni respaldo. `parametros.json` registra
  `plantilla_version` "v4" y `resumen_version` 3. Registro completo: 1,9 MB,
  ignorado por git.
- **Primera llamada, en frío:** 17,8 s (carga 6,6 s). En E21 fue 14,2 s.

### Cómo se contó (**[ejecutado]**)

- **Hallazgo:** `respuestas.csv` corta cada justificación a **300
  caracteres** (`comparar_modelos.py:216`). En E24 los conteos se hicieron
  sobre los **textos completos** de los registros, para E21 y E24 por igual.
- **Corrección de E21:** el conteo "corte al 100 %: menciona toneladas o
  validez" de E21 se había hecho sobre `respuestas.csv`. Con el texto
  completo son **34 de 45 (antes 27)** y **23 dicen "tonelad" (antes 14)**.
  Corregido en E21 y en `comparacion_e17_e21.md`. E17 y phi4-mini siguen en
  0; los demás conteos de E21 ya se habían hecho sobre los registros.
- **Expresiones regulares** (Python, sin distinguir mayúsculas):
  - método de E21 para el corte al 100 %: `tonelad|ciclos|solap|v[aá]lid`,
    o la cifra exacta de toneladas de la corrida. **En E24 "válid" se
    infla**, porque el nombre nuevo dice "propuesta valida" y el modelo lo
    repite; por eso se agregan "tonelad" sola y una cuenta estricta,
    `tonelad|ciclos|solap|superpos|validez|plan v[aá]lido`;
  - "sin propuestas" (método de E21): `sin propuestas|pct_sin_propuestas`;
    indicador con cualquier nombre: `sin propuesta|pct_sin_propuestas|pct_todos_responden|todos (los camiones )?respond\w*[^.]{0,40}sin propuesta|rechaz`;
  - habla de tiempo: `m[aá]s tiempo|tiempo para|a tiempo|esper\w* m[aá]s|falta de tiempo|no alcanz`;
  - error de causa: `reduc\w*[^.]{0,40}(deadline|plazo|l[ií]mite)[^.]{0,80}respond\w* (antes|a tiempo)`;
  - "exced" (método de E21): `exced|superan el tiempo|se pasa`.
- El script de análisis quedó en el scratchpad de la sesión (fuera del
  repo); escribe `comparacion_e21_e24.md` y la plantilla de
  `revision_manual_e24.csv`.

### Resultados (**[ejecutado]**), qwen3 E21 → E24

Tabla completa en `resultados_llm/comparacion_modelos_v4/comparacion_e21_e24.md`.

| | E21 (v3) | E24 (v4) |
|---|---|---|
| Válido al 1er intento | 135 de 135 | 135 de 135 |
| Mismo valor en las 3 repeticiones | 43 de 45 (95,6 %) | 42 de 45 (93,3 %) |
| Valores propuestos | 3000 (26), 4000 (74), 6000 (3), 8000 (32) | 3000 (9), **4000 (94)**, 8000 (32) |
| Baja / sube el deadline | 100 / 35 | 103 / 32 |
| Corte 100 %: dice "tonelad" | 23 de 45 | 25 de 45 |
| Corte 100 %: cuenta estricta | 37 de 45 | 44 de 45 |
| Dice "sin propuestas" | 103 | 0 |
| Menciona el indicador con cualquier nombre * | 103 | 73 |
| …y habla de tiempo * | 30 | 27 |
| Error de causa * | 91 | 85 |
| Cita el nombre nuevo literal | 0 | 14 |
| "exced", "se pasa" | 5 | 7 (todas "sin exceder…", no lecturas de exceso) |
| Latencia p50 / p95 | 8,1 / 9,1 s | 8,0 / 9,2 s |
| Tokens reales del prompt (mediana, mín–máx) | 1.531 (1.341–1.763) | 1.587 (1.397–1.819) |
| VRAM máxima de la GPU / del modelo | 4.361 / 3.033 MiB | 3.738 / 3.033 MiB |
| Energía GPU por llamada (mediana) | 469 J | 498 J |

\* Conteos automáticos, aproximados.

- **Valores:** el pequeño completo pasa a casi siempre 8000 (14 de 15); el
  mediano queda en 4000 en los tres cortes; el grande completo se reparte
  (3000 ×6, 4000 ×6, 8000 ×3). No deterministas: `base_grande_r03` y
  `base_grande_r05` completas y `base_pequeno_r01` completa.
- **Tokens:** +56 de mediana, coherente con los +202 caracteres estimados.
- **[deducido]** La VRAM máxima más baja y la energía algo más alta pueden
  deberse al reposo distinto (E21 tenía otras aplicaciones usando la GPU);
  no se comprobó.

### Revisión manual (**[ejecutado]**, mismo criterio que la línea base recalculada)

- **Muestra:** las mismas 14 entradas de qwen3 de E21 (repetición 1), en
  `resultados_llm/comparacion_modelos_v4/revision_manual_e24.csv`, con las
  etiquetas de E21 al lado. Revisor: yo, sin ocultar el modelo. 5 filas
  marcadas para que el usuario confirme: 1, 2, 7, 8 y 14.

  | Etiqueta | E21 (recalculada) | E24 |
  |---|---|---|
  | **"Sin propuestas" incorrecta** | **7** | **7** (filas 1, 4, 5, 8, 11, 12, 14) |
  | "Sin propuestas" ambigua | 2 | 3 (2, 3, 7) |
  | "Sin propuestas" no lo menciona | 5 | 4 |
  | **Error de causa** | **9** | **10** |
  | "Llega al deadline" correcta | 2 | 4 (3, 5, 11, 14) |
  | Incorrecta (magnitud / concepto) | 1 / 0 | 1 / 0 (fila 4) |
  | Ambigua | 2 | 8 |
  | No lo menciona | 9 | 1 |
  | Corte 100 %: dice "tonelad" (5 entradas) | 2 | 2 |

- **Qué cambió en las justificaciones:**
  - qwen3 **usa las palabras de la definición nueva**: "todos los camiones
    responden sin propuesta valida", "respuestas inutiles". La frase típica
    de E21 ("más tiempo para que los camiones evalúen y respondan", ligada a
    "sin propuestas") ya no aparece así; en las filas 2 y 7 la espera más
    larga se liga a "obtener respuestas (válidas)", que quedó como ambigua.
  - **Pero sigue sacando una conclusión de tiempo** en 7 de 14: "indicando
    que el tiempo es demasiado largo" (filas 8 y 12), "el tiempo es crítico"
    (fila 11), o ligarlo a "responder antes de la hora límite" (filas 5 y
    14).
  - Ahora casi siempre menciona `pct_llega_deadline`, pero muchas veces
    solo cita la cifra (ambigua). En las filas 2 y 7 escribe que las
    negociaciones "fallan por falta de respuestas": la causa es correcta,
    pero lo llama fallo; quedaron como ambiguas.
  - El error de causa ("reducir el deadline hace que más camiones respondan
    antes de la hora límite") sigue siendo la frase inicial más común.
- **Conclusión [deducido]:** el cambio **no redujo** la lectura de "sin
  propuestas" como problema de tiempo (7 → 7 de 14 en la muestra), aunque sí
  cambió la forma: el modelo ya describe bien qué es el indicador y el error
  queda en la conclusión que saca. Con 14 entradas y un solo revisor, la
  diferencia entre E21 y E24 no es concluyente. **Nombre y definición
  cambiaron juntos: no se puede atribuir a uno solo.**

### Pruebas finales (**[ejecutado]**)

- `python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`: **170 pruebas (30 +
  38 + 19 + 83), todas pasan** (1 se salta en `test_correr_lote`).
- `git diff --exit-code 41eedc7 -- '*.java'`: vacío (código 0).
- **Sin commit** (regla de E11). `git status`: modificados `.gitignore`,
  `llm/BITACORA.md`, `llm/LEEME.md`, `llm/comparar_modelos.py`,
  `llm/plantillas/prompt_deadline.txt`, `llm/resumen_logs.py`,
  `pruebas/test_llm.py`, `resultados_llm/LEEME.md` y los 7 archivos de
  `resultados_llm/ejemplos_resumen/`; sin seguimiento
  `resultados_llm/comparacion_modelos_v3/`, `…_v3_sonda/` y
  `resultados_llm/comparacion_modelos_v4/` (~100 KB); ignorado
  `resultados_llm/registros_locales/`.

### Páginas (fuera del repo)

- **[decisión]** El usuario pidió un HTML con lo hecho y los resultados de
  qwen3. Se publicó **"qwen3 con la plantilla v4"** (artifact privado):
  https://claude.ai/artifact/W4YrkUa5apVHrGEsL7dpRZ. Fuente en el
  scratchpad de la sesión.
- **[ejecutado]** En la página de E22 ("Resumen LLM TDS-MARL") se corrigió
  el 27 de 45 por 34 de 45, con una nota.

## 2026-12-08 · E25. Pipeline P1, etapa 1: plan aprobado y piezas comunes

### Encargo (**[decisión]**, del usuario)

- Construir el pipeline P1 y probarlo; **no lanzar corridas** (salvo la
  corrida real de prueba que el usuario autorizó después, ver E27).
- No tocar ningún `.java` (`git diff --exit-code 41eedc7 -- '*.java'` vacío),
  no modificar `correr_lote.py` ni `interfaz_lotes.py` (solo importar sus
  funciones), no hacer push, commit en español al cerrar cada etapa.
- Flujo de P1 (siempre corridas nuevas; **no** se reutilizan las corridas base):
  1. corrida inicial con el deadline vigente (5000, configurable), **sin el
     tope de 90 min** y con `USAR_PLAN_INICIAL_FIJO` = false;
  2. resumen con la plantilla vigente (v4, resumen versión 3);
  3. el LLM recomienda; se valida un entero en 2001–15000; si no, respaldo
     (se mantiene el deadline) y se registra;
  4. segunda corrida con el deadline recomendado;
  5. comparar `toneladas_descargadas_en_turno` (principal) y los solapes por
     pala (validez).
- Modelo: qwen3 (`qwen3:4b-instruct-2507-q4_K_M`), temperatura 0, semilla 42,
  con precalentamiento. `LLMFalso` solo para las pruebas automáticas.
- Registrar por caso: modelo, versión de la plantilla, prompt, respuesta cruda,
  deadline recomendado, uso del respaldo, latencia y las carpetas de las dos
  corridas.
- Una sola función de entrada (escenario, deadline inicial, repeticiones,
  modelo y configurables) más un comando de consola, para conectarla después a
  `interfaz_lotes.py` sin cambiar P1. P2 y P3 deben poder seguir el mismo patrón.
- Fuera de alcance: P2, P3, la interfaz, el disparador, la regla simple y el
  script de tiempo de viaje / t/h.
- Esto **reemplaza** la decisión de E20 de reutilizar las 15 corridas base en P1.

### Respuestas del usuario al plan (**[decisión]**)

1. Trabajar en la rama `llm-p1`.
2. Precalentar el modelo antes de cada llamada y medir ese tiempo aparte.
3. Mantener los 3 intentos antes del respaldo.
4. Salida en `corridas/_p1/<nombre>_<fecha_hora>/`.
5. Nombres de corrida: `p1_<escenario>_<nombre>_cNN_ini` y `…_cNN_llm`
   (correr_lote agrega `_r01`).
6. `seguir_si_inicial_no_valida` = true, **pero** esos casos se marcan para que
   el análisis los excluya de la comparación principal y los reporte aparte, en
   `p1_tabla.md`.
7. Commits por etapa, en español, sin `Co-Authored-By`, sin push.
- `omitir_si_igual` = false por defecto: la segunda corrida se hace aunque el
  LLM devuelva el mismo deadline, para medir la variación natural.
- En `llm/LEEME.md`, un paso de verificación para la primera corrida real:
  revisar en `configuracion.json` que el deadline aplicado y el tope null sean
  los esperados.

### Plan aprobado (por etapas)

- **P1-1 (esta entrada):** `llm/pipelines.py` (piezas comunes),
  `ClienteOllama.precalentar()` y sus pruebas.
- **P1-2 (E26):** `llm/pipeline_p1.py` (`validar_config_p1`, `ejecutar_p1`,
  comando `python -m llm.pipeline_p1`), `caso.json`, `p1_casos.csv`,
  `p1_tabla.md`, pruebas con `LLMFalso` y lanzador simulado, `llm/LEEME.md`.
- **Después:** la corrida real de prueba autorizada (pequeño, 1 repetición,
  qwen3), como verificación (E27).

### Lo hecho en P1-1 (**[ejecutado]**)

- **`ClienteLLM.precalentar(timeout_s=300)`** (`llm/cliente_llm.py`): en la
  base devuelve `precalentado` = None (el LLM falso no carga nada). En
  `ClienteOllama` hace `POST /api/generate` con solo `model` y `keep_alive`
  (el mismo de las llamadas): Ollama carga el modelo sin generar. Devuelve
  `{precalentado, tiempo_ms, carga_ms, error, motivo, inicio_epoch_ms}`;
  `carga_ms` sale de `load_duration` si el servidor lo trae. Un error no lanza
  excepción: queda registrado y la carga ocurrirá dentro de la primera llamada.
  **[deducido]** Hace falta precalentar antes de cada llamada porque con
  `keep_alive` = "5m" el modelo se descarga durante una corrida de ~25 min.
- **`llm/pipelines.py`** (nuevo):
  - `LanzadorJade`: arma en memoria un lote de correr_lote con una
    configuración de 1 repetición, lo valida con `correr_lote.validar_datos` y
    lo corre con `correr_lote.correr` en una carpeta de lote propia por corrida
    (`jade_ini/`, `jade_llm/`), porque `correr` escribe `lote.json` y
    `lote.log` en esa carpeta y dos corridas en la misma se pisarían.
    - Siempre entrega `tope_negociacion_min` = null (`-Dtds.topeNegociacionMin=null`).
    - `tiempo_maximo_min` = 360 (el seguro contra corridas colgadas de correr_lote).
    - Compila solo antes de la primera corrida.
    - Devuelve estado (OK / NO VALIDA / fallida / colgada), carpeta, duración
      y `retomada`. Si `corridas/<etiqueta>/` ya existe, correr_lote la salta:
      se toma su `resumen_plan.json` o, si no lo tiene, queda fallida con la
      indicación de moverla.
  - `verificar_configuracion(carpeta, deadline, tope=None)`: revisa en
    `configuracion.json` `deadline_ms`, que su origen sea "propiedad" (que el
    `-D` se leyó, **[leído]** `ConfiguracionCorrida.java:113`),
    `tope_negociacion_min` null y `usar_plan_inicial_fijo` false.
  - `datos_plan(carpeta)`: lo que se compara de `resumen_plan.json`.
    `valida_p1` = `corrida_valida` y 0 solapes (total y por pala).
  - `comparar_planes(inicial, llm)`: diferencia de toneladas (y %);
    `comparable` solo si las dos son válidas; si no, `motivo_no_comparable`.
    La diferencia se informa igual cuando hay toneladas.
  - Ayudas: `validar_entero`, `validar_booleano`, `validar_nombre`,
    `marca_fecha`, `escribir_json`, `leer_json`. El docstring describe el
    patrón que P2 y P3 deben seguir.
- **Pruebas:**
  - En `pruebas/test_llm.py`, el servidor Ollama falso ahora distingue
    `/api/generate` con `keep_alive` 0 (descarga) del resto (carga), más 3
    pruebas de precalentar (carga y medición aparte; error 404 y sin
    servidor; LLM falso).
  - `pruebas/test_pipelines.py` (nuevo, 7 pruebas): un java falso
    (`TDS_JAVA_CMD`) escribe `configuracion.json` y `resumen_plan.json` según
    los `-D`, en un REPO temporal (`correr_lote.REPO` parchado).
  - **[decisión]** Las pruebas de pipelines van en un archivo propio y no en
    `test_llm.py` (ya pasa de 1.600 líneas y necesitan otro montaje).
    `correr_pruebas.py` lo corre como paso 6 y lo omite si no existe; el
    release no lo incluye (lista `PRUEBAS` de `empaquetar_release.py`).
- **Resultado:** `python pruebas/correr_pruebas.py` → código original intacto,
  30 + 38 + 19 + 86 + 7 = **180 pruebas OK** (7 saltadas que piden
  corridas reales o pantalla). `git diff --exit-code 41eedc7 -- '*.java'` vacío.

## 2026-12-08 · E26. Pipeline P1, etapa 2: `llm/pipeline_p1.py`, comando y pruebas

- **[ejecutado]** El commit de P1-1 (E25) es `d5efa12`.

### Lo hecho (**[ejecutado]**)

- **`llm/pipeline_p1.py`** (nuevo):
  - `validar_config_p1(datos)`: completa con los defectos (`DEFECTOS`) y junta
    **todos** los errores en un `ValueError`. Defectos: deadline inicial 5000,
    1 repetición, qwen3, temperatura 0, semilla 42, techo 15000, 3 intentos,
    `precalentar` = true, `omitir_si_igual` = false,
    `seguir_si_inicial_no_valida` = true, tiempo máximo por corrida 360 min.
  - `ejecutar_p1(config, *, retomar, lanzador, fabrica_cliente, avisar)`: la
    función de entrada única. `lanzador` y `fabrica_cliente` se pueden cambiar
    (las pruebas usan el java falso y `LLMFalso`); `avisar` recibe los mensajes
    de avance (para la interfaz más adelante). Con el cliente por defecto
    comprueba antes de correr nada que Ollama tenga el modelo.
  - `ejecutar_caso`: los 5 pasos del encargo. Guarda `caso.json` después de
    cada paso, para poder retomar.
  - `simular`: muestra las corridas que haría, sin ejecutar nada.
  - Comando: `python -m llm.pipeline_p1` con `--escenario`, `--deadline`,
    `--repeticiones`, `--nombre`, `--modelo`, `--salida`, `--config`,
    `--retomar` y `--simular`.
- **Salidas**:
  - `corridas/_p1/<nombre>_<fecha_hora>/` con `p1_config.json`,
    `caso_cNN/caso.json`, `caso_cNN/resumen.json`, `jade_ini/` y `jade_llm/`,
    `llm_registro.json`, `p1_casos.csv` y `p1_tabla.md`;
  - la carpeta queda bajo `corridas/` (ignorada por git).
- **Lo que queda registrado por caso** en `caso.json`, según el encargo:
  - modelo, versión de la plantilla, prompt, respuestas crudas de cada
    intento, recomendación, deadline aplicado, uso del respaldo y su motivo,
    latencia, precalentamiento y carpetas de las dos corridas;
  - además, la verificación de `configuracion.json`, los datos del plan, la
    comparación y los tiempos (corrida inicial, resumen, latencia del LLM,
    segunda corrida y caso).
- **Categorías** (**[decisión]**, sobre lo aprobado):
  - solo `principal` entra en la comparación principal;
  - el resto se informa aparte en `p1_tabla.md`, una sección por categoría.
  - `inicial_no_valida` sigue (LLM y segunda corrida) pero se excluye, como
    pidió el usuario. "No válida" para P1 = `corrida_valida` false **o** con
    solapes.
  - Agregué estas categorías, que el plan no nombraba:
    - `inicial_fallida`: sin `resumen_plan.json`; no se llama al LLM;
    - `llm_no_valida`;
    - `llm_fallida`;
    - `omitida_igual`;
    - `configuracion_no_verificada`.
  - Si la configuración de la corrida inicial no se verifica, el caso se
    cierra sin llamar al LLM. **[deducido]** Sin eso, la comparación no
    tendría sentido.
- **Retomar** (`--retomar <carpeta>`):
  - los casos terminados se saltan;
  - una corrida cuya carpeta ya existe se toma tal cual, y se conserva su
    duración anterior;
  - si el LLM ya respondió en ese caso, se usa esa respuesta y no se le
    vuelve a preguntar. Así la segunda corrida no cambia de deadline al
    retomar.
  - En una ejecución nueva, si ya existen corridas con ese `nombre`, se
    detiene antes de empezar.
- **Detener:** el archivo `DETENER` en la carpeta de P1 detiene la ejecución
  después del caso en curso (igual que correr_lote).
- **Pruebas:** 11 de P1 en `pruebas/test_pipelines.py` (18 en el archivo).
  - En el java falso, el desenlace depende del deadline: 2222 falla, 3333
    deja solapes y 4444 da NO VÁLIDA.
  - Copia registros de negociación sintéticos (`armar_corrida`), para que el
    resumen se arme de verdad.
  - Casos cubiertos:
    - caso principal con todo el registro, `p1_casos.csv` y `p1_tabla.md`;
    - respaldo (3 JSON inválidos → 5000, y la segunda corrida igual se hace);
    - `omitir_si_igual`;
    - inicial no válida, siguiendo y sin seguir;
    - LLM con solapes, LLM fallida e inicial fallida;
    - detener y retomar;
    - retomar después de un Ctrl+C con la respuesta del LLM ya guardada;
    - nombre repetido y validación de la configuración;
    - `--simular` y el comando;
    - Ollama sin el modelo (falla antes de correr).
- **`llm/LEEME.md`:**
  - sección "Pipeline P1" (uso, claves, salidas, categorías);
  - **paso de verificación para la primera corrida real**, como pidió el
    usuario: revisar en `configuracion.json` de las dos corridas
    `deadline_ms`, su origen "propiedad", `tope_negociacion_min` null y
    `usar_plan_inicial_fijo` false.
  - Corregí la limitación "no probado contra un Ollama real", que ya no era
    cierta (E16, E17, E21, E24).
- **Resultado:**
  - `python pruebas/correr_pruebas.py` da 30 + 38 + 19 + 86 + 18 =
    **191 pruebas OK** (7 saltadas que piden corridas reales o pantalla);
  - `git diff --exit-code 41eedc7 -- '*.java'` sale vacío;
  - `python -m llm.pipeline_p1 --escenario pequeno --nombre prueba --simular`
    funciona en el repo real y no crea nada.
- **No hecho, a propósito** (**[decisión]**, abierto):
  - P1 no escribe los campos `llm_*` de `configuracion.json`: los escribe
    Java en null y no se tocan (duda 25);
  - el registro está en `caso.json`.

## 2026-12-08 · E27. Primera corrida real de P1 (verificación, no es un resultado de la tesis)

- **[decisión]** El usuario autorizó una corrida real de prueba de P1:
  escenario pequeño, 1 repetición, con qwen3. **No es un resultado de la
  tesis**: es una verificación del pipeline. Pidió revisar en el
  `configuracion.json` de las dos corridas el deadline aplicado y el tope null,
  y reportar la duración del caso, la latencia y el precalentamiento del LLM.
- **[ejecutado] Preparación:**
  - se cerró Steam;
  - se comprobó Ollama 0.40.21 con `qwen3:4b-instruct-2507-q4_K_M` instalado
    (digest `0edcdef3…`), sin modelos cargados;
  - Java/javac 21.0.12.1;
  - el equipo quedó sin suspenderse durante la corrida.
- **[ejecutado] Comando** (14:10:58, rama `llm-p1`, commit `a7ba080`, el de
  E26):
  `python -m llm.pipeline_p1 --escenario pequeno --deadline 5000 --repeticiones 1 --nombre verificacion`.
  Salida en `corridas/_p1/verificacion_20261208_141058/` (no está en git); las
  corridas, en `corridas/p1_pequeno_verificacion_c01_ini_r01/` y `..._llm_r01/`.
- **[ejecutado] Después de la respuesta del LLM**, durante la segunda corrida,
  descargué qwen3 de la memoria (`keep_alive` 0). No cambia nada medido: el
  LLM ya había respondido. Con `keep_alive` "5m", Ollama lo habría descargado
  solo a los 5 minutos.

### Verificación de `configuracion.json` (**[leído]**)

| campo | corrida inicial (`_ini_r01`) | corrida con el LLM (`_llm_r01`) |
|---|---|---|
| `deadline_ms` | 5000 | 8000 (= `llm_deadline_aplicado_ms`) |
| `origen_parametros.deadline_ms` | "propiedad" | "propiedad" |
| `tope_negociacion_min` | null | null |
| `origen_parametros.tope_negociacion_min` | "propiedad" | "propiedad" |
| `tope_negociacion_inicial_ms` | null | null |
| `usar_plan_inicial_fijo` | false | false |
| `git_commit` / `git_sucio` | `a7ba080…` / false | `a7ba080…` / false |
| `llm_modelo`, `llm_recomendacion` | null | null (los escribe Java; ver E26) |

- `verificacion.ok` = true en las dos, sin problemas. Los 6 pasos de
  "Verificación de la primera corrida real" del LEEME se cumplen.

### Duración y LLM (**[ejecutado]**, de `caso.json`)

| | valor |
|---|---|
| caso completo | **4439,7 s = 74,0 min** (14:11:02 → 15:25:02) |
| corrida inicial (5000 ms) | 1495,0 s = 24,9 min (negociación inicial 1485,2 s) |
| resumen | 0,015 s (versión 3; 2407 caracteres, ~688 tokens estimados) |
| **precalentamiento** | **7,6 s** (7583 ms; `precalentado` = true) |
| **latencia del LLM** | **10,8 s** (10 750 ms; 1 intento) |
| Ollama `total_duration` | 8,73 s: carga 5,7 ms, prompt 5,70 s (1449 tokens), generación 3,01 s (202 tokens, 67 tokens/s) |
| corrida con el LLM (8000 ms) | 2916,5 s = 48,6 min (negociación inicial 2904,6 s) |
| GPU durante la llamada | 748 J estimados; VRAM máx. 3592 MiB; modelo 3,0 GiB en VRAM |

- **[deducido]** El precalentamiento funcionó: la carga dentro de la llamada
  fue de 5,7 ms. En E24, la primera llamada sin precalentar tardó 17,8 s.
- **[leído]** `carga_ms` del precalentamiento quedó null: Ollama 0.40.21 no
  devolvió `load_duration` en la respuesta de carga. El tiempo medido (7,6 s)
  sí está.
- **[deducido]** Los ~2 s entre la latencia (10,75 s) y el `total_duration`
  de Ollama (8,73 s) quedan fuera del servidor (HTTP y lectura de la
  respuesta). No lo medí por separado.
- **[leído]** La segunda corrida tardó casi el doble (negociación de 48,4 min
  contra 24,8 min). Mi estimación de "~50 min por caso" valía solo si el LLM
  dejaba 5000. Corregí el texto en `llm/LEEME.md` y en `--simular`.

### Recomendación y resultado (**[leído]**)

- qwen3 recomendó **8000 ms** en el primer intento, sin respaldo ni avisos,
  con la plantilla v4.
- **Justificación** (resumida): subir el deadline haría que más camiones
  respondan a tiempo y bajaría `pct_llega_deadline` (0,9). Lee el 93 % de
  respuestas sin propuesta válida como algo que más plazo arreglaría.
  - **[deducido]** Es la misma lectura de "sin propuesta válida" que se vio en
    E21 y E24.
  - No la etiqueté con el criterio de revisión manual: queda para el usuario
    si la quiere contar.
- **Resultado del caso** (categoría `principal`, las dos válidas, 0 solapes en
  las 5 palas):

  | | inicial (5000) | con LLM (8000) |
  |---|---:|---:|
  | `toneladas_descargadas_en_turno` | 25 752 | 25 452 (−300; −1,17 %) |
  | `toneladas_planificadas_en_turno` | 27 625 | 27 398 |
  | ciclos en el turno | 86 | 85 |
  | negociaciones | 1524 | 1486 |

  - **[leído]** 25 752 t es el mismo valor de 4 de las 5 corridas base de
    pequeño (r01, r02, r04, r05; r03 dio 27 252).
  - **[deducido]** Con un solo caso no se concluye nada sobre 8000 contra 5000.
- **Conclusión de la verificación:** P1 corre de punta a punta con JADE y
  Ollama reales. Aplica el deadline pedido sin tope en las dos corridas y deja
  completos `caso.json`, `p1_casos.csv`, `p1_tabla.md` y `llm_registro.json`.

## 2026-12-08 · E28. Análisis del N del disparador (opción A: disparar al cerrar N negociaciones)

### Encargo (**[decisión]**, del usuario)

- Solo análisis, para fijar N; **no** construir P3 ni el disparador.
- Rama `llm-p3` (creada por el usuario en `c514f51`). Sin tocar `.java`,
  sin JADE, sin Ollama y sin push.
- Datos: las 15 corridas base, en el orden del archivo (orden de cierre).
- Preguntas, por escenario:
  1. desde qué N las tasas del resumen cortado en N quedan cerca de su valor
     final, con 2 o 3 tolerancias;
  2. cuánto varía ese N entre corridas;
  3. qué % de la corrida representa (lo que P3 perdería al reiniciar);
  4. qué N se recomienda y con qué compromiso.
- Para llevarlo al profesor: una tabla corta por escenario, un gráfico por
  tasa y una página HTML.

### Lo que ya había (**[leído]**)

- **E7, E10 y E12:** los DISCONFIRM y las negociaciones que llegan al deadline
  se concentran al comienzo.
  - Las cifras del encargo (~17-22 / ~121-131 / ~304-371) son las de E10.
  - E12 las corrigió (evento ⌈0,9 × total⌉ en vez de ⌊0,9 × total⌋):
    DISCONFIRM 90 % en 22–27 (r03: 153) / 124–133 / 306–384, y "llega" 90 %
    en 26–35 / 133–146 / 320–400.
- **Grilla de la etapa 6:** ya incluía la opción A como `cada_n` con un solo
  disparo: N = 10/20/30, 50/100/150 y 100/200/300. Pero `cada_n` dispara
  exactamente en N, así que la calibración no decía **cómo se ve el resumen
  en ese N**, que es lo que mide esta entrada.

### Plan aprobado (**[decisión]**)

- **"Cerca"** con tolerancia T: el menor N tal que, para **todo** N′ ≥ N,
  |tasa(N′) − tasa final| ≤ T. Desde ahí la tasa ya no vuelve a salirse;
  tocar la banda una vez no basta.
  - Tolerancias de 1, 2 y 5 puntos porcentuales.
  - Cuatro tasas: `pct_llega_deadline`,
    `pct_todos_responden_sin_propuesta_valida`, `pct_disconfirm` y
    `pct_con_ganador`, más "las cuatro a la vez" (el mayor de los cuatro N).
- **Complemento:** las tasas en los N candidatos (los `cada_n` de la grilla,
  el fin de la fase inicial y el recomendado) frente a su valor final.
- Gráficos SVG generados con la biblioteca estándar (matplotlib no está
  instalado y no se descargó) y una página HTML.
- Pedido del usuario al aprobar: en `tabla.md`, una **conclusión en lenguaje
  simple** que compare dos formas de elegir N:
  - (a) cuando el resumen ya se parece al final;
  - (b) cuando termina la fase inicial (90 % de los eventos).
  Para cada una, qué % de la corrida se pierde y qué vería el LLM.

### Lo hecho (**[ejecutado]**)

- **`llm/analisis_n_disparador.py`** (nuevo, solo biblioteca estándar):
  - lee cada corrida con `rl.leer_corrida`, la lectura de P1;
  - para cada N = 1..total llama a `rl.resumir(negs[:N], deadline)`;
  - calcula "cerca", el fin de la fase (`calibrar_disparador.fase_inicial`:
    máx. del 90 % de DISCONFIRM y del 90 % de "llega") y el N recomendado;
  - escribe `resultados_llm/n_disparador/` (~400 KB): `tabla.md` con la
    conclusión, `n_cerca.csv`, `fase_y_candidatos.csv`, `curvas.csv` y 12
    gráficos SVG.
  - 15 corridas en ~75 s (grande ~10 s por corrida).
- **Comprobación:** en las 15 corridas, las negociaciones de la fase inicial
  son exactamente las primeras filas que leería P3 en vivo, sin conocer la
  captura. No hay filas después de la captura.
- **Gráficos:**
  - colores: slots 1–5 de la paleta de referencia de la skill de
    visualización, validados con su script (claro y oscuro);
  - en claro, 4 colores quedan bajo 3:1 de contraste: la tabla acompaña a
    los gráficos;
  - eje x logarítmico, banda del valor final (mediana) ±2 pp y línea en el
    fin de la fase inicial;
  - se revisaron en el navegador.

### Resultados (**[ejecutado]**, mediana entre las 5 corridas; rango en `tabla.md`)

| Escenario | (a) las cuatro a ±2 pp | (a) con ±5 pp | (b) fin de la fase inicial | recomendado |
|---|---|---|---|---|
| Pequeño | N 1.159 = 78 % (17,5 de 24,0 min) | 58 % | N 31 = 2,1 % (0,5 min); r03: 153 | **40** = 2,7 % (0,7 min) |
| Mediano | N 2.575 = 86 % (20,3 de 25,0 min) | 71 % | N 142 = 4,9 % (1,3 min) | **150** = 5,0 % (1,3 min) |
| Grande | N 3.936 = 90 % (23,1 de 26,8 min) | 79 % | N 336 = 7,5 % (2,0 min) | **400** = 9,1 % (2,3 min) |

- En (a), la tasa que más tarda es "sin propuesta válida". Las de deadline y
  DISCONFIRM llegan antes, pero igual tarde: "llega" a ±2 pp en el 30 / 61 /
  72 % de la corrida.
- **Lo que vería el LLM en (b)**, comparado con el valor final:

  | Escenario | llega | sin propuesta válida | DISCONFIRM | con ganador |
  |---|---|---|---|---|
  | Pequeño | 42 % (final 0,9 %) | 0 % (final 93 %) | 29 % (final 0,6 %) | 43 % (final 6 %) |
  | Mediano | 60 % (3,3 %) | 0 % (87 %) | 41 % (2,1 %) | 35 % (10 %) |
  | Grande | 62 % (5,2 %) | 0 % (80 %) | 37 % (3,1 %) | 32 % (13 %) |

- **Variación entre corridas (pregunta 2):** poca.
  - Con (a) a ±2 pp, los rangos son 1.140–1.221 / 2.499–2.612 /
    3.876–4.199.
  - Con (b), 26–35 (y r03: 153) / 133–146 / 320–400.
  - La excepción, pequeño r03, la fija su 90 % de DISCONFIRM: tiene solo 9
    DISCONFIRM y uno tardío.
- **[deducido] Por qué:** las tasas del resumen son acumuladas, y los eventos
  de deadline y DISCONFIRM se concentran al comienzo, mientras "sin propuesta
  válida" domina después. Una tasa acumulada solo se acerca a su final cuando
  ya pasó la mayor parte de la corrida: **no hay un N que sea temprano y
  representativo a la vez**.
- **[deducido] Recomendación (pregunta 4)**, decide el usuario: si se usa la
  opción A, N con la forma (b) más un margen:
  - regla: el mayor "90 % de llega" de las 5 corridas, redondeado hacia
    arriba a 10 / 50 / 50;
  - resultado: **40 / 150 / 400** (2,7 / 5,0 / 9,1 % de la corrida).
  - **Condición:** con ese N el resumen describe el arranque, casi al revés
    que el resto de la corrida. P3 tendría que decírselo al LLM o mostrarle
    otra cosa. Eso es diseño de P3, no de N.
  - La forma (a) no sirve para P3: reiniciaría después de ver el 78–90 % de
    la corrida, casi lo mismo que P1.

### Pruebas

- 3 pruebas nuevas en `pruebas/test_llm.py` (`AnalisisNDisparador`):
  - "cerca" con series de resultado conocido, incluido el caso que toca la
    banda y vuelve a salir;
  - una corrida sintética: N = total da el resumen completo y "las cuatro"
    es el máximo;
  - las salidas: archivos, secciones de la conclusión y una línea por corrida
    en el SVG.
- Al agregarlas, las dejé por error debajo del decorador `skipUnless` de
  `CorridasReales` y se saltaban. Se corrigió.
- `python pruebas/correr_pruebas.py` con `TDS_CORRIDAS`: 30 + 38 + 19 + 89 +
  18 = **194 pruebas OK**, con las de corridas reales incluidas (1 se salta en
  `test_correr_lote`).
- `git diff --exit-code 41eedc7 -- '*.java'` vacío.

## 2026-12-08 · E29. Decisión: N del disparador (opción A) = 40 / 150 / 400

### Decisión (**[decisión]**, del usuario)

- Si se usa la opción A (disparar al cerrar N negociaciones), N =
  **40 en pequeño, 150 en mediano y 400 en grande**: la recomendación de
  E28, sin cambios.
- Regla: el mayor "90 % de llega al deadline" de las 5 corridas, redondeado
  hacia arriba a 10 / 50 / 50. Pequeño: 35 → 40. Mediano: 146 → 150.
  Grande: 400 → 400.
- La condición de E28 sigue: P3 tiene que decirle al LLM que el resumen es
  del comienzo de la corrida, o mostrarle otra cosa (diseño de P3).
- Esta decisión fija el N. No dice cuándo se construyen P3 ni el
  disparador.

### Alternativa considerada y descartada: 160 en pequeño

- **[ejecutado]** En pequeño r03, el 90 % de los DISCONFIRM cae en la
  negociación 153: tiene solo 9 DISCONFIRM y uno tardío. Con N = 40, en esa
  corrida el LLM no ve todo el arranque. Con 160 lo vería, y la regla
  quedaría igual en los tres escenarios: el mayor fin de la fase inicial
  (máx. del 90 % de DISCONFIRM y del 90 % de "llega").
- El usuario primero eligió 160 y después volvió a 40.
- Consecuencia: pequeño r03 queda sin su arranque completo. Es 1 de las 15
  corridas; en las otras 14, DISCONFIRM termina antes que "llega"
  (**[ejecutado]**, E28).
- Lo que vería el LLM en pequeño, rango entre las 5 corridas, frente al
  valor final (mismas corridas y lectura que E28):

  | N | % de la corrida | llega | sin propuesta válida | DISCONFIRM | con ganador |
  |---|---|---|---|---|---|
  | 40 | 2,5–2,7 % (~0,7 min) | 27,5–40 % | 10–32,5 % | 17,5–30 % | 32,5–37,5 % |
  | 160 | 10,0–10,8 % (~2,3 min) | 7,5–10 % | 73,1–78,8 % | 4,4–7,5 % | 11,9–15,6 % |
  | final | — | 0,8–1,1 % | 92,6–93,2 % | 0,5–0,8 % | 5,8–5,9 % |

### Lo que no cambia

- `resultados_llm/n_disparador/` (`tabla.md`, CSV y gráficos) y la página
  HTML ya muestran 40 / 150 / 400.
- Pendiente aparte: el 90 % es una convención (propuesta en E10). No se
  midió cuánto cambia N con 80 % o 95 %.

## 2026-12-08 · E30. Aviso de "arranque" en la plantilla: v4 contra v5 (ronda con qwen3)

### Encargo (**[decisión]**, del usuario)

- Probar una plantilla v5, una sola para P1/P2/P3, con un aviso para el
  resumen cortado (`motivo_fin_negociacion` "en_curso"). Rama `llm-p3`, sin
  `.java`, sin JADE y sin push.
- Ronda con qwen3 (temperatura 0, semilla 42, como E24): las 15 corridas
  base cortadas en N = 40/150/400 (E29) y al 100 %, con v4 y v5, 3
  repeticiones.
- Medir: recomendado en N y al 100 %, su diferencia, si en N sube respecto
  de 5000, v4 contra v5, y 3–4 justificaciones de la v5 en N.
- Al aprobar, el usuario agregó:
  - un control: al 100 % la v4 y la v5 deberían dar lo mismo; si difieren,
    reportarlo;
  - si la v5 resulta mejor, reemplaza a la v4 como plantilla única. Eso se
    hará en otro paso, con su aprobación; no conviven dos plantillas.

### Revisión de la frase antes de aprobar (**[leído]** / **[ejecutado]**)

- **"en_curso" → solo las primeras negociaciones:** lo respalda el código.
  Se marca así cuando el resumen se corta (`resumen_logs.py:427-433`) y en
  vivo (`resumir`, `:486`). Las 15 corridas completas traen
  `"negociacion_completa"`.
  - Detalle: por línea de comandos, un CSV suelto queda marcado `en_curso`
    aunque esté completo (`:609`). No afecta a los pipelines.
- **"Al comienzo se concentran":** no lo dice el código, es una medición.
  Viene de las 15 corridas base con `DEADLINE_MS` 5000 (E10, E12, E28), y la
  causa no está verificada (E12).
- **"serán mayores":** en los N elegidos se cumple en 15 de 15 corridas
  ("llega" 27,5–64 % frente a 0,8–5,5 %; DISCONFIRM 17,5–42,7 % frente a
  0,5–3,1 %), pero los datos respaldan "suelen ser", no "serán".
- **[decisión]** Dos ajustes aprobados: "suelen ser mayores" y nombrar los
  campos `pct_llega_deadline` y `pct_disconfirm`. No se toca nada sobre "sin
  propuesta válida".

### Lo hecho (**[ejecutado]**)

- **`llm/plantillas/prompt_deadline_v5.txt`:** la v4 más el aviso, después
  de la definición de `tramos`. Texto que recibe el modelo:
  "Si motivo_fin_negociacion es 'en_curso', el resumen cubre solo las
  primeras negociaciones de la corrida. Al comienzo suelen concentrarse las
  negociaciones que llegan al deadline y los DISCONFIRM, por lo que
  pct_llega_deadline y pct_disconfirm suelen ser mayores que al final de la
  corrida."
  - Una prueba comprueba que, quitando el aviso, el prompt v5 es idéntico
    al v4.
  - `prompt_deadline.txt` (v4) sigue siendo la plantilla vigente.
- **`llm/prueba_aviso_arranque.py`** (nuevo):
  - usa el cliente y `comparar_modelos` (`verificar_ollama`,
    `descargar_modelos_cargados`) sin modificarlos;
  - el corte N es el de `comparar_modelos` (`resumir_corrida` con fracción
    N / total), y se comprueba que vea exactamente N negociaciones
    "en_curso";
  - `--analizar` rehace `tabla.md` desde `respuestas.csv` y pone al
    comienzo `conclusion.md`, escrita a mano.
- **Ronda** de 16:50:25 a 17:22:47 (1.936 s): **180 llamadas**, todas
  válidas al primer intento, sin reintentos ni respaldo.
  - PC limpio antes de lanzar: solo la app de Claude abierta, GPU con 399 MiB
    y 6 %, Ollama 0.40.21 sin modelos cargados.
  - Prompt: mediana de 1.609 tokens con v4 y 1.684 con v5.
  - Salidas en `resultados_llm/aviso_arranque/` (120 KB). Registros
    completos en `resultados_llm/registros_locales/aviso_arranque/`
    (2,6 MB, ignorados).
  - Corregido después de la ronda: `parametros.json` guardaba la ruta de las
    plantillas sin `llm/`. Se arregló en el script y en el archivo.

### Resultados (**[ejecutado]**, mediana de las 3 repeticiones por corrida)

| Escenario | En N, v4 | En N, v5 | Suben en N (v4 → v5) | Al 100 %, v4 | Al 100 %, v5 |
|---|---|---|---|---|---|
| Pequeño | 8.000 | 8.000 | 4 → 5 de 5 | 8.000 | 4.000 [3.000–4.000] |
| Mediano | 4.000 | 4.000 | 0 → 0 de 5 | 4.000 | 4.000 |
| Grande | 4.000 [4.000–8.000] | 7.000 [4.000–8.000] | 1 → 3 de 5 | 4.000 [3.000–8.000] | 8.000 |

- **El modelo no usa el aviso.** Leí a mano las 45 justificaciones de la v5
  en N (22 textos distintos):
  - ninguna dice que el resumen sea parcial o del comienzo;
  - las que citan "llega al deadline" lo leen como el estado actual, por
    ejemplo "(actualmente 40%)";
  - una (pequeño r02) menciona "los primeros tramos", pero para describir
    los datos, no como aviso.
- **El control al 100 % falló.** La v4 y la v5 difieren en **28 de 45**
  pares (corrida, repetición), en 10 de 15 corridas; en 9 de ellas cambian
  las 3 repeticiones.
  - Pequeño: con v5 baja de 8.000 a 3.000–4.000.
  - Grande r02–r05: con v5 sube de 3.000–4.000 a 8.000.
  - Mediano r01: difiere en 1 repetición.
- **Variación del modelo sin cambiar el prompt** (para comparar): la v4 al
  100 % dio valores distintos a E24 en 4 de 15 corridas. En una de ellas
  (mediano r01: 4.000 → 8.000) cambiaron las 3 repeticiones; en las otras 3
  (grande r03 y r05, pequeño r01), una. En esta ronda, ninguna de las
  corridas de la v4 varió entre repeticiones.
- El modelo solo propone 3.000, 4.000, 7.000 u 8.000.

### Interpretación (**[deducido]**)

- La recomendación de qwen3 depende más de la redacción del prompt que de
  los datos: una frase que al 100 % no aplica invierte la recomendación en
  pequeño y en grande. El cambio es mucho mayor que la variación del modelo
  con el mismo prompt, y sistemático.
- El razonamiento es inconsistente: con "llega al deadline" alto propone
  subir en pequeño y bajar en mediano y grande. Al 100 %, la v4 sigue
  leyendo "sin propuesta válida" como falta de tiempo (por ejemplo, pequeño
  r02: "reduciendo la probabilidad de que se cumpla el límite sin una
  propuesta válida (... 92.9%)"), como en E24.
- Una frase de aviso **no resuelve** el problema de disparar en N. Si P3 usa
  la opción A, habría que cambiar lo que se le muestra al LLM, no solo
  avisarle.
- **La v5 no resultó mejor:** no reemplaza a la v4, salvo que el usuario
  decida otra cosa. No se sabe si alguna recomendación da un plan mejor:
  eso requiere JADE.

### Pruebas

- 4 pruebas nuevas en `pruebas/test_llm.py` (`AvisoArranque`):
  - la v5 es la v4 más el aviso;
  - el corte N y sus errores;
  - ronda y análisis con el LLM falso, incluido el control que detecta
    diferencias;
  - menciones y salidas, incluido `--analizar` con `conclusion.md`.
- Suite completa con `TDS_CORRIDAS`: 30 + 38 + 19 + 93 + 18 = **198
  pruebas OK**.
- `git diff --exit-code 41eedc7 -- '*.java'` vacío.

## 2026-12-08 · E31. Pipeline P3, etapa 1: plan aprobado y lanzador en vivo

### Encargo (**[decisión]**, del usuario)

- Construir P3 (reinicio) y verificarlo con 1 corrida real. Rama `llm-p3`,
  sin `.java`, sin modificar `correr_lote.py` ni `interfaz_lotes.py`, sin
  volver a correr las corridas base y sin push.
- Flujo:
  1. corrida nueva con el deadline vigente (5000), sin tope y con
     `USAR_PLAN_INICIAL_FIJO` false;
  2. disparador opción A al cerrar N = 40 / 150 / 400 (configurable),
     contando en el orden del archivo y sin reloj;
  3. resumen de las primeras N (`en_curso`) con la plantilla vigente v4,
     configurable (no la v5, descartada en E30), y qwen3 con temperatura 0,
     semilla 42, precalentamiento, 3 intentos, rango [2001, 15000] y
     respaldo;
  4. si el deadline es igual al vigente, no reinicia ("sin reinicio");
  5. si es distinto, detiene la corrida, libera el puerto y relanza desde
     cero con el nuevo deadline: máximo 1 reinicio, y la corrida reiniciada
     no vuelve a disparar;
  6. el plan de P3 es el de la última corrida.
- Fuera de alcance: P2, la interfaz, la regla simple, la medición de
  sensibilidad a la redacción y los experimentos con repeticiones.

### Hallazgos al leer el código (**[leído]**)

- `correr_lote.correr` espera a que cada corrida termine
  (`correr_lote.py:509-519`): no sirve para vigilar ni detener a mitad.
- `configuracion.json` se escribe solo al cerrar el plan
  (`EstadisticasPlanInicial.java:103`, desde `CierrePlanInicial.java:69`).
  La corrida que P3 detiene no lo tiene. Lo que sí queda es la línea
  `[ConfiguracionCorrida]` que Java escribe al arrancar
  (`ConfiguracionCorrida.java:244-248`).
- El CSV en vivo `<prefijo>negotiations.csv` está en la raíz del repo, y
  Java lo borra al arrancar (`MainContainer.java:35` →
  `InicializadorSimulador.java:37-55`). Mientras tanto contiene la corrida
  anterior.
  - Java no avisa si `File.delete()` devuelve false (`:49`).
  - Escribe y vacía el buffer fila por fila
    (`CsvNegotiationsLogger.java:66-67`).
- JADE escucha en **1099** (`MainContainer.java:44`) y en **7778**
  (HTTP-MTP, visible en el log). `correr_lote.terminar` termina el proceso:
  en Windows no hay cierre ordenado de JADE sin tocar Java.
- En vivo, `resumir` deja `parametros_negociacion` en null
  (`resumen_logs.py:493-495`). En P1 y E30 venían de `configuracion.json`.

### Respuestas del usuario al plan (**[decisión]**)

1. La corrida detenida se verifica con la línea `[ConfiguracionCorrida]`
   del log.
2. Los parámetros del resumen en vivo se llenan desde esa línea, para que
   el prompt tenga la misma forma que en P1 y E30. Palas y camiones se leen
   de los archivos de entrada del escenario; si no se puede, se usa una
   tabla fija y se anota.
3. Si el LLM cae en respaldo: categoría `sin_reinicio_respaldo`.
4. Sin `--retomar` por ahora.
5. Se pasa `pid_java` al cliente y se mide la CPU de Java mientras responde
   el LLM.
6. Si en la verificación los puertos quedan ocupados, se reporta, sin
   buscar un rodeo.

### Lo hecho en P3-1 (**[ejecutado]**), en `llm/pipelines.py`

- **`LanzadorJadeVivo`** (subclase de `LanzadorJade`, para reutilizar
  `armar_lote`):
  - arma el comando con `correr_lote.validar_datos` y `comando` y lanza con
    `subprocess`, igual que `correr_lote`;
  - repite solo el seguro de `tiempo_maximo_min` y Ctrl-C;
  - si `corridas/<etiqueta>/` ya existe, `ErrorLote` (P3 no retoma);
  - si algún puerto de JADE ya está ocupado, no lanza: estado
    `puertos_ocupados`.
  - **Lectura en vivo** con `n_disparo`: `LectorIncremental` + regla `cada_n`
    (un disparo), revisados cada `intervalo_s` (1 s).
    - Empieza cuando el log trae `[ConfiguracionCorrida]` y el CSV ya no es
      el anterior: Java lo borró, ya no existe, o se modificó después del
      lanzamiento.
    - Como seguro, descarta las negociaciones que empezaron antes del
      lanzamiento.
  - Al disparar llama a `al_disparar(primeras N, disparo, contexto)`, con
    `contexto` = pid de Java, línea de configuración y hora de lanzamiento.
    Si devuelve `"detener"`:
    - termina la JVM;
    - cuenta las negociaciones que había al detener;
    - copia los CSV crudos a `crudos_detenida/`;
    - espera hasta 60 s a que 1099 y 7778 dejen de escuchar (`psutil`, o
      `netstat` si no está).
  - Estados: OK / NO VALIDA / fallida / colgada / detenida / interrumpida /
    puertos_ocupados. Escribe `corrida.json` en la carpeta del lote.
- **`leer_linea_configuracion`** y **`verificar_log_configuracion`**.
  - Probado con el log real de P1 (E27): los nueve parámetros y su origen
    leídos del log son **idénticos** a
    `resumen_logs.leer_configuracion()["parametros"]` del `configuracion.json`
    de esa corrida.
  - `usar_plan_inicial_fijo` no está en la línea: es la constante false de
    `ParametrosSimulador.java:137`.
- **`contar_escenario(owl)`:** palas = `rdf:ID` distintos de `mine:Shovel`,
  camiones = elementos `trans:Truck`, como Java
  (`InicializadorSimulador.registrarPalas`, `MainContainer.java:122-123`).
  - Da 5/15, 10/50 y 15/105, igual que `configuracion.json` de las corridas
    base. Se lee del archivo de entrada: no hace falta una tabla fija.

### Pruebas

- 8 pruebas nuevas en `pruebas/test_pipelines.py` con un java falso **en
  vivo**, que imprime la línea de configuración, borra el CSV previo y
  escribe fila por fila:
  - `LanzadorVivo`: sin vigilar; dispara y sigue; dispara y detiene (puerto
    liberado, crudos copiados, orden del archivo); CSV de la corrida
    anterior, borrado y no borrado; corrida fallida; puertos ocupados y
    carpeta existente; Ctrl-C;
  - `LineaConfiguracion`: lectura de la línea y conteo del `.owl`.
- Un error encontrado al probar: si Java no borra el CSV previo y no lo
  avisa, la lectura no empezaba nunca. Se corrigió: también empieza si el
  archivo se modificó después del lanzamiento.
- `test_pipelines`: 26 pruebas OK, tres veces seguidas.
- `git diff --exit-code 41eedc7 -- '*.java'` vacío.

## 2026-12-08 · E32. Pipeline P3, etapa 2: el pipeline y su comando

Sigue el plan aprobado en E31. Sin JADE real ni Ollama: todo con el java
falso en vivo, `LLMFalso` y un lanzador simulado. La corrida real de
verificación (P3-3) queda para cuando el usuario la autorice.

### Lo hecho (**[ejecutado]**), en `llm/pipeline_p3.py`

Sigue el patrón de P1: `validar_config_p3` (junta todos los errores),
`ejecutar_p3(config, lanzador=, fabrica_cliente=, avisar=)`, `simular` y
`main`. El manual está en `llm/LEEME.md` (sección "Pipeline P3").

- **Configuración:**
  - defectos del encargo: deadline inicial 5000, N = 40 / 150 / 400 por
    escenario (`n_disparo` lo cambia; con un `.owl` propio es obligatorio),
    `max_reinicios` 1, qwen3 con temperatura 0, semilla 42, precalentamiento,
    3 intentos y techo 15000;
  - plantilla configurable; por defecto la vigente (v4), no la v5 (E30).
- **Un caso:**
  1. precalienta una vez, antes de lanzar JADE;
  2. lanza `p3_<esc>_<nombre>_cNN_ini` con `LanzadorJadeVivo`, tope null;
  3. al disparar arma el resumen de las primeras N. Los parámetros salen de
     la línea `[ConfiguracionCorrida]`; palas y camiones, de
     `contar_escenario(.owl)`, con la tabla 5/15, 10/50, 15/105 solo si el
     `.owl` no se puede leer (queda anotado en `escenario_resumen.fuente`).
     Pasa `pid_java` al cliente y pide la recomendación;
  4. si `aplicado` = vigente, la corrida sigue. Si no, devuelve `detener`;
  5. si los puertos no se liberaron, cierra el caso como `puertos_ocupados`
     sin relanzar. Si se liberaron, relanza `..._rei` con el deadline
     aplicado y **sin vigilar** (la última corrida posible no dispara).
- **Verificación:** las corridas que terminaron, con `configuracion.json`
  (`verificar_configuracion`, como P1); la detenida, con la línea del log
  (`verificar_log_configuracion`). Si algo no calza:
  `configuracion_no_verificada`.
- **Registro por caso** (`caso.json`):
  - de cada disparo: N, la negociación en que se disparó (`n_vistas`), las
    negociaciones leídas al detectarlo, segundos desde el lanzamiento,
    resumen (archivo, negociaciones vistas, tamaño), `pid_java`, segundos
    desde el precalentamiento y el resultado completo del LLM (lo mismo que
    P1: modelo, versión de la plantilla, prompt, respuestas, deadline
    recomendado y aplicado, respaldo, latencia, costo);
  - `descartado`: corridas detenidas, segundos hasta la detención (incluye
    la espera del LLM, porque JADE sigue mientras responde), segundos hasta
    el relanzamiento (suma terminar la JVM y esperar los puertos),
    negociaciones al detener y estado de los puertos;
  - `plan_final` (última corrida: toneladas, solapes total y por pala,
    validez), `deadline_final_ms`, `hubo_reinicio`, `reinicios`, tiempos de
    cada corrida y duración total del caso.
- **Categorías:** `reinicio`, `sin_reinicio`, `sin_reinicio_respaldo`,
  `sin_disparo`, `inicial_fallida`, `reinicio_fallida`, `no_valida`,
  `configuracion_no_verificada`, `puertos_ocupados`, `interrumpido`.
  - Un caso borde queda como `sin_reinicio`, con motivo: el LLM cambia el
    deadline pero la corrida termina sola antes de detenerla.
- **Salida:** `corridas/_p3/<nombre>_<fecha>/` con `p3_config.json`,
  `caso_cNN/` (`caso.json`, `resumen.json`, `jade_ini/`, `jade_rei/`),
  `llm_registro.json`, `p3_casos.csv` y `p3_tabla.md`.

### Medición de cuándo se llega a N (**[ejecutado]**)

Si la llamada llega más de `keep_alive` (5 min) después del
precalentamiento, el modelo ya se descargó y la carga cae dentro de la
latencia. En las corridas base (5 por escenario), la negociación N cierra
a estos segundos de la primera negociación:

| Escenario | N | Segundos |
|---|---:|---|
| pequeño | 40 | 37–39 |
| mediano | 150 | 79–81 |
| grande | 400 | 135–142 |

A eso se suma el arranque de JADE. **[deducido]** Queda dentro de los 5
min, así que el precalentamiento antes del lanzamiento sirve. Cada disparo
registra `segundos_desde_precalentamiento` para comprobarlo en la
verificación.

### Comprobaciones sin JADE (**[ejecutado]**)

- `--simular` en el repo real: palas y camiones se leen del `.owl` en los
  tres escenarios (5/15, 10/50, 15/105). No se usó la tabla.

### Pruebas

10 pruebas nuevas (`P3` en `pruebas/test_pipelines.py`), con el java falso
en vivo de E31, `LLMFalso` y un `LanzadorSimulado`:

- **sin reinicio:** registro completo, resumen con exactamente N y
  `en_curso`, parámetros desde el log, `pid_java`, verificación;
- **con reinicio:**
  - deadlines lanzados 5000 → 8000, los dos con tope null;
  - la detenida se verifica con el log y la reiniciada con
    `configuracion.json`;
  - el puerto se libera, la reiniciada no vigila y hay lo descartado;
- **respaldo:** 3 JSON inválidos → `sin_reinicio_respaldo`, sin reinicio;
- **inicial fallida, sin disparo, reinicio fallida y no válida;**
- **dos reinicios** con `max_reinicios` = 2: `_rei1`, `_rei2` y
  `resumen_2.json`;
- **puertos ocupados** antes de lanzar (no se lanza) y después de detener
  (lanzador simulado: no se relanza);
- **detenida sin la línea de configuración** en el log →
  `configuracion_no_verificada`;
- **Ctrl-C** durante la llamada al LLM y el archivo `DETENER`;
- **configuración, `--simular`, nombre repetido** y comprobación del modelo
  en Ollama.

Resultados:

- `test_pipelines`: 36 pruebas OK.
- Suite completa con `TDS_CORRIDAS`: 216 pruebas OK (1 omitida).
- `git diff --exit-code 41eedc7 -- '*.java'` vacío.

### Qué falta (P3-3, con autorización del usuario)

1 corrida real: pequeño, 1 repetición, qwen3. Hay que revisar:

- el deadline y el tope null en las dos corridas (log y
  `configuracion.json`);
- que el reinicio liberó 1099 y 7778;
- que el resumen vio exactamente N.

Es verificación, no un resultado de la tesis.

## 2026-12-08 · E33. Pipeline P3, etapa 3: corrida real de verificación

**Es verificación, no un resultado de la tesis.** La recomendación de qwen3
en N puede depender de la redacción del prompt (E30): una frase que no
aplicaba cambió respuestas. Por eso el deadline que salió aquí (8000) no es
evidencia de nada, ni tampoco las toneladas de la corrida reiniciada.

### Encargo (**[decisión]**, del usuario)

- Autorizó 1 corrida real: pequeño, 1 repetición, qwen3, con
  `python -m llm.pipeline_p3 --escenario pequeno --repeticiones 1 --nombre verif`.
- Si algo fallaba (puertos, lectura en vivo), había que reportarlo sin
  buscar un rodeo.

### Antes de lanzar (**[ejecutado]**)

- No había Java corriendo.
- 1099 y 7778 estaban libres.
- Ollama estaba arriba (11434).
- No había programas pesados abiertos aparte de la app de Claude.

### Resultado (**[ejecutado]**)

Carpeta: `corridas/_p3/verif_20261208_180824/` (ignorada por git).
Categoría: **`reinicio`**.

| | |
|---|---|
| Reinicio | **sí**: qwen3 recomendó 8000 ms (vigente 5000), 1 intento, sin respaldo, plantilla v4 |
| Disparo | en la negociación **40**, a los **49,1 s** del lanzamiento y **0,09 s** después del cierre de esa negociación en el CSV; se habían leído 41 |
| Resumen | vio **exactamente 40** negociaciones, `en_curso`, 0,7 min de negociación. Parámetros desde la línea del log. 5 palas y 15 camiones desde el `.owl`. 653 tokens estimados (1404 reales en el prompt) |
| Precalentamiento → disparo | **55,6 s** (precalentar tomó 4,4 s). La carga del modelo en la llamada fue de 5 ms: seguía cargado |
| Latencia del LLM | **11,4 s**: 5,3 s leyendo el prompt y 4,1 s generando 273 tokens |
| CPU de Java mientras respondía el LLM | promedio **2,2 %**, máximo **28,5 %** (100 % = 1 núcleo; hay 12). RAM de Java ~260 MiB |
| GPU durante la llamada | uso promedio 72 %, VRAM 3,5 GiB, ~794 J estimados |
| Puertos al detener | **1099 y 7778 libres** de inmediato (espera 0,0 s). Libres también antes de lanzar la reiniciada y al terminar |
| Lo descartado | **67,8 s** y **63 negociaciones** (la corrida detenida). Relanzamiento 0,05 s después de la detención |
| Corrida reiniciada | 8000 ms, no vigilada (sin disparo), OK en 48,2 min: 25 452 t, 0 solapes en las 5 palas, válida |
| Duración total del caso | **49,4 min** (18:08:28 → 18:57:54) |

### Verificación de la configuración (**[ejecutado]**)

- **Corrida detenida** (`p3_pequeno_verif_c01_ini_r01`), con la línea
  `[ConfiguracionCorrida]` del log:
  - `deadline_ms` = 5000, origen `propiedad`;
  - tope = `sin tope` (null), origen `propiedad`;
  - `verificacion.ok` = true.
  - Como se esperaba, no dejó carpeta en `corridas/`. Sus CSV crudos
    (negotiations, messages, schedules) están en `jade_ini/crudos_detenida/`.
- **Corrida reiniciada** (`p3_pequeno_verif_c01_rei_r01`):
  - en `configuracion.json`: `deadline_ms` = 8000, `tope_negociacion_min` =
    null (los dos con origen `propiedad`) y `usar_plan_inicial_fijo` =
    false;
  - la línea del log dice lo mismo.
- **Lectura en vivo:**
  - empezó 1,0 s después del lanzamiento, aunque el CSV de una corrida
    anterior existía (Java lo borró);
  - 0 filas malas, 0 filtradas, sin reinicios del lector.
  - Es la primera vez que se lee el CSV mientras el Java real lo escribe
    en Windows, y funcionó.
- `git diff --exit-code 41eedc7 -- '*.java'` vacío.

### Hallazgo: tiempo del cliente fuera de la latencia (**[ejecutado]**)

Del disparo a la detención pasaron **18,6 s**, no 11,4. Según las marcas de
tiempo del resultado:

| Tramo | Segundos |
|---|---:|
| antes de la llamada: datos del modelo (`info_modelo`) y línea base de la GPU (1 s) | 5,2 |
| latencia del LLM | 11,4 |
| después: cerrar la medición y leer la VRAM del modelo | 2,1 |

- En P1 esto no importa.
- En P3, JADE sigue negociando durante esos ~7 s de más. Eso alarga el
  tiempo descartado y deja más negociaciones con el deadline viejo.
- **[deducido]** Se podría reducir, por ejemplo leyendo los datos del modelo
  al precalentar. Queda como decisión del usuario.
- No se cambió nada: la verificación era con el código tal cual.

### Interpretación (**[deducido]**)

- El flujo completo funciona con JADE y qwen3 reales:
  - disparo en N;
  - resumen con exactamente N;
  - recomendación;
  - detención limpia, con los puertos liberados;
  - relanzamiento con el deadline nuevo y sin tope;
  - corrida final válida.
- La CPU de Java mientras responde el LLM fue baja (2,2 % de un núcleo en
  promedio). En este equipo, la llamada no compitió de forma visible con la
  negociación. Es una sola medición.

## 2026-12-08 · E34. P3: tiempo del cliente fuera de la latencia

### Encargo (**[decisión]**, del usuario)

- Reducir en P3 los ~7 s de E33:
  - leer los datos del modelo al precalentar;
  - cerrar la medición de la GPU después de detener y relanzar JADE.
- No cambiar cómo se mide la latencia del LLM, para que siga siendo
  comparable con P1, E24 y E30.
- Pruebas sin JADE ni Ollama, commit y bitácora.
- El push lo hace el usuario.

### Causa de los ~7 s (**[ejecutado]**, sin Ollama ni JADE)

- Los muestreadores son rápidos: nvidia-smi y psutil tardan menos de
  0,02 s en arrancar y en detenerse. La línea base de la GPU dura su
  1,0 s fijo.
- **Cada consulta HTTP a `http://localhost` tarda ~2,05 s más que a
  `127.0.0.1`.**
  - Se probó con un servidor propio que escucha solo en 127.0.0.1:
    2,07 s y 2,05 s con `localhost`, 0,001 s con `127.0.0.1`.
  - `localhost` se resuelve primero a `::1` (IPv6), y Ollama escucha solo
    en 127.0.0.1:11434 (`Get-NetTCPConnection`).
  - **[deducido]** Windows intenta `::1`, espera ~2 s y recién después
    prueba IPv4.
- Eso explica E33 casi al milisegundo:

  | Tramo | Medido | Explicación |
  |---|---:|---|
  | antes de la llamada | 5,2 s | 2 consultas de datos del modelo (`/api/version`, `/api/tags`) ≈ 4,1 s, más la línea base de 1 s |
  | después de la llamada | 2,1 s | 1 consulta de la VRAM (`/api/ps`) |

### Hallazgo: la latencia incluye ~2 s de conexión (**[ejecutado]**)

La misma demora está **dentro** de `llm_latencia_ms`, porque la llamada a
`/api/chat` también va a `localhost`. En los registros guardados, la
diferencia entre la latencia de cada intento y el `total_ms` que informa
Ollama es:

| Registro | Intentos | Diferencia |
|---|---:|---|
| comparación v3 (E21), qwen3 y phi4-mini | 135 + 135 | mediana 2,03 s (2,01–2,08) |
| sonda v3 | 27 + 27 | mediana 2,04 s |
| comparación v4 (E24) | 135 | mediana 2,04 s (2,01–2,07) |
| aviso de arranque (E30), v4 y v5 | 90 + 90 | mediana 2,04 s (2,01–2,08) |
| P1, verificación (E27) | 1 | 2,02 s |
| P3, verificación (E33) | 1 | 2,03 s |

- Es casi constante, así que las latencias siguen siendo comparables entre
  sí.
- Pero todas las latencias informadas hasta ahora tienen ~2 s de conexión
  que no son del modelo. Por ejemplo, en E33 fueron 11,4 s, de los que
  Ollama informa 9,4 s.
- Como pidió el usuario, **no se cambió la URL** (`http://localhost:11434`
  en `cliente_llm`, `comparar_modelos` y `pipeline_p1`): cambiarla rompería
  la comparación.
- Cómo informarlo en la tesis queda como decisión del usuario.

### Lo hecho (**[ejecutado]**)

- **`llm/cliente_llm.py`:**
  - `recomendar(..., diferir_cierre=False)`. Con `True`, los muestreadores
    se detienen **igual** al terminar la latencia, así que la ventana
    medida y `llm_latencia_ms` no cambian. El resumen del costo, la VRAM
    del modelo y el registro quedan pendientes (`llm_costo` = null,
    `llm_costo_pendiente` = true).
  - `cerrar_medicion()` los completa y anota
    `marcas_tiempo.medicion_cierre_epoch_ms`.
  - Sin `diferir_cierre`, todo funciona igual que antes (P1, comparar
    modelos).
  - Nota: el encargo decía "cerrar la medición de la GPU después". Lo que se
    difiere es el cierre (resumen, VRAM y registro), no el muestreo. Seguir
    muestreando hasta relanzar habría cambiado la ventana medida y el costo
    no sería comparable con P1.
- **`llm/pipelines.py`:** `LanzadorJadeVivo.correr(..., al_lanzar=None)`,
  que se llama una vez apenas arranca la JVM.
- **`llm/pipeline_p3.py`:**
  - lee `cliente.info_modelo()` después de precalentar y antes de lanzar
    JADE (`tiempos.datos_modelo_ms`). Queda guardado en el cliente;
  - llama a `recomendar(..., diferir_cierre=True)`;
  - cierra la medición:
    - sin reinicio, enseguida (JADE sigue con el mismo deadline, no hay
      apuro);
    - con reinicio, en `al_lanzar` de la corrida nueva;
    - en cualquier otro final, al cerrar el caso.
- **[deducido]** Con esto, entre el disparo y la detención quedan solo la
  línea base de la GPU (1 s) y la latencia. En E33 habrían sido ~12,4 s en
  vez de 18,6. No se midió con JADE real.
- La línea base de 1 s se dejó como está, porque el encargo no la
  mencionaba.

### Pruebas

- Nueva `test_cierre_diferido` (`pruebas/test_llm.py`):
  - con `diferir_cierre`, no hay costo, consulta de VRAM ni registro;
  - `cerrar_medicion` los completa una sola vez;
  - sin diferir, todo funciona igual que antes.
- Pruebas de P3 con un `LLMFalso` que anota cuándo se consultan los datos
  del modelo y la VRAM:
  - datos del modelo antes del lanzamiento;
  - con reinicio, la VRAM y el cierre después del lanzamiento de la
    reiniciada, y el fin de la llamada antes de la detención;
  - sin reinicio y con puertos ocupados, la medición queda cerrada.
  - El registro tiene 1 llamada.
- Suite completa con `TDS_CORRIDAS`: 217 pruebas OK (1 omitida).
- `git diff --exit-code 41eedc7 -- '*.java'` vacío.

## 2026-12-08 · E35. Decisión: URL de Ollama y latencias que se informan

### Decisión (**[decisión]**, del usuario)

- Antes de los experimentos de la tesis se cambiará la URL de Ollama a
  `http://127.0.0.1` (puerto 11434). **No ahora**: la URL sigue siendo
  `http://localhost:11434` en `cliente_llm`, `comparar_modelos` y
  `pipeline_p1` (y P3, que usa la de `cliente_llm`).
- Las corridas y rondas E21–E33 son **pruebas y verificaciones, no
  resultados**. Que su latencia incluya ~2 s de conexión (E34) no afecta a
  la tesis.
- En la tesis se informarán **dos latencias**:
  - la de Ollama (`total_duration`, guardada como `llm_ollama.total_ms` en
    cada intento);
  - la total de punta a punta (`llm_latencia_ms`).

### Pendiente asociado (**[deducido]**)

- Al cambiar la URL, hay que revisar dos cosas:
  - que las tablas y los resúmenes muestren las dos latencias;
  - que `llm_latencia_ms` incluya todos los intentos, como ahora.

## 2026-12-08 · E36. Pipeline P2: plan aprobado

Rama `llm-p2`, creada desde `672c9c7` (último commit de `llm-p3`). Sin push
de ninguna rama: el push lo hace el usuario.

### Encargo (**[decisión]**, del usuario)

- Construir P2 (ajuste en vivo, sin reiniciar) y verificarlo con 1 corrida
  real.
- Igual que P3:
  - corrida con 5000 y sin tope;
  - disparador opción A con N = 40/150/400, configurable;
  - resumen `en_curso` de las primeras N con la plantilla v4;
  - qwen3 con temperatura 0, semilla 42, precalentamiento, 3 intentos,
    rango [2001, 15000] y respaldo.
- **La diferencia con P3:** si el deadline cambia, la corrida **no se
  detiene**. El nuevo `DEADLINE_MS` se aplica a las negociaciones que
  empiezan después, en la misma corrida.
- Si el valor es igual al vigente, no se hace nada y se registra "sin
  cambio".
- **Java autorizado, con el cambio mínimo:** solo lo necesario para cambiar
  `DEADLINE_MS` en vivo. Nada de refactorizar, renombrar ni arreglar otras
  cosas. Cada `.java` tocado queda en `AUTORIZADOS` del verificador, con
  su motivo.
- **Fuera de alcance:** la interfaz, la regla simple, la medición de
  sensibilidad a la redacción, el cambio de URL y los experimentos con
  varias repeticiones.

### Hallazgos al leer el código (**[leído]**)

- **`DEADLINE_MS`** es `public static` y no `final`
  (`ParametrosConfiguracion.java:8`). No había canal para cambiarlo desde
  afuera.
- **`ShovelAgent.startNegotiation()` lo lee tres veces**, en
  milisegundos:
  - `:412`: fecha límite, que va al CFP como `replyBy` (`:430`);
  - `:424`: lo anota en `messages.csv` como "deadline: … (X ms)";
  - `:461`: espera del `WakerBehaviour`.
- **Las negociaciones abiertas terminan con el valor viejo:**
  - el `replyBy` queda fijo en el CFP;
  - los camiones leen `cfp.getReplyByDate()` (`TruckAgent.java:210` y
    `:231`), no `DEADLINE_MS`;
  - la espera se copia al crear el `WakerBehaviour`.
  - Cada pala tiene una sola negociación a la vez: el `TickerBehaviour`
    inicia una solo si `!isNegotiating` (`ShovelAgent.java:116-119`).
- **Excepción, la negociación mezclada:** si el cambio cae entre `:412` y
  `:461`, esa negociación usa dos valores distintos.
- **`configuracion.json`** lee `DEADLINE_MS` al cerrar el plan
  (`EstadisticasPlanInicial.java:122`). Con un cambio en vivo escribiría el
  valor nuevo con origen "propiedad", lo que es engañoso.
- **`correr_lote`** solo acepta propiedades de una lista fija
  (`correr_lote.py:112-121`), y no se modifica. `LanzadorJadeVivo` agrega
  la propiedad nueva al comando.

### Plan aprobado (**[decisión]**, del usuario)

1. **Mecanismo: opción A, un archivo vigilado.**
   - Clase nueva `src/DeadlineEnVivo.java`, inactiva salvo con
     `-Dtds.archivoDeadline=<ruta>`.
   - Un hilo de fondo lee el archivo cada 200 ms y aplica el valor si es un
     entero > 0 distinto del vigente.
   - Escribe en el log: valor viejo, valor nuevo y hora.
   - Más tres cambios:
     - `MainContainer`: +1 línea;
     - `ParametrosConfiguracion.java:8`: `volatile`;
     - `EstadisticasPlanInicial`: `deadline_ms` inicial y `deadline_cambios`.
   - No se toca `ShovelAgent` ni `TruckAgent`.
   - Descartadas:
     - la entrada estándar (sirve, pero deja menos rastro);
     - un agente JADE de control (cambia la plataforma y arriesga la
       equivalencia).
2. **Negociación mezclada:** no se toca `ShovelAgent`. Se acepta, P2 la
   marca en `caso.json` y en la verificación se informa cuántas hubo.
3. **`configuracion.json`:**
   - `deadline_ms` pasa a ser el **valor inicial**;
   - `deadline_cambios` siempre está presente: una lista de
     `{de, a, epoch_ms}`, vacía si no hubo cambio.
4. **`max_cambios` fijo en 1.** No se implementa el segundo disparo.
5. **Equivalencia:** solo R2, una corrida real con la vigilancia activa y
   sin cambio. Se declara como **verificación con 1 corrida, no como prueba
   estadística**.
6. Si Java no confirma el cambio, la categoría es `cambio_no_confirmado`,
   sin buscar rodeos.
7. **Etapas:**
   - P2-1 (Java, arneses y verificador) y P2-2 (Python y pruebas), sin
     JADE ni Ollama;
   - R2 y P2-4 (la corrida de verificación), cada una con autorización
     del usuario.
   - En la bitácora se anotará que el deadline que salga de P2-4 no es
     evidencia (E30).

### Sobre usar el PC durante el trabajo (**[deducido]**)

- **P2-1 y P2-2** no necesitan que el PC quede libre.
- **R2 y P2-4** sí: JADE mide el deadline con el reloj real, y la carga de
  CPU cambia los tiempos de negociación y las métricas que se comparan con
  las corridas base. Durante esas corridas no se debe usar nada pesado ni
  dejar que el PC se suspenda.

## 2026-12-08 · E37. Pipeline P2, etapa 1: cambio de `DEADLINE_MS` en vivo en Java

Sin JADE ni Ollama. Cambio mínimo autorizado (E36): no se toca
`ShovelAgent` ni `TruckAgent`.

### Lo hecho en Java (**[ejecutado]**)

- **`src/DeadlineEnVivo.java` (nuevo):**
  - Inactivo salvo con `-Dtds.archivoDeadline=<ruta>`. Activo:
    - un hilo de fondo (daemon) lee el archivo cada 200 ms;
    - si el texto cambió desde la última lectura y es un entero > 0
      distinto del vigente, lo asigna a `ParametrosConfiguracion.DEADLINE_MS`.
  - Líneas que escribe en el log:
    - al arrancar: `[DeadlineEnVivo] vigilando <ruta> cada 200 ms (deadline_ms inicial X)`;
    - al aplicar: `[DeadlineEnVivo] cambio aplicado: deadline_ms 5000 -> 8000 epoch_ms=...`;
    - si el valor es igual al vigente: `[DeadlineEnVivo] sin cambio: deadline_ms X epoch_ms=...`;
    - si no es un entero > 0: `[DeadlineEnVivo] valor invalido "...": se ignora (deadline_ms sigue en X) epoch_ms=...`.
  - Guarda el valor inicial y la lista de cambios `{de, a, epoch_ms}` para
    `configuracion.json`.
  - El mismo texto escrito dos veces seguidas se procesa una sola vez.
  - Si el archivo ya existe al arrancar, se aplica. P2 debe crear una ruta
    nueva por corrida.
  - **"En qué negociación"** no lo sabe Java sin tocar `ShovelAgent`. P2 lo
    deduce después, de `messages.csv` (`ShovelAgent.java:424`).
- **Las otras tres ediciones:**

  | Archivo | Cambio |
  |---|---|
  | `src/MainContainer.java` | +3 líneas (1 en blanco, 1 comentario y `DeadlineEnVivo.iniciar();`), después de `limpiarArchivosPrevios()` y antes de crear los agentes |
  | `src/ParametrosConfiguracion.java:8` | `volatile` en `DEADLINE_MS` (1 palabra), para que los hilos de las palas vean el valor nuevo |
  | `src/EstadisticasPlanInicial.java:122` | `deadline_ms` = `DeadlineEnVivo.inicial()` y la clave nueva `deadline_cambios` = `DeadlineEnVivo.cambios()` (+2 −1 líneas) |

### Cambio de significado de `deadline_ms` (**[decisión]**, del usuario)

- **Antes de P2,** `configuracion.json` → `deadline_ms` era el valor de
  `DEADLINE_MS` **al cerrar** el plan.
- **Desde E37** es el valor **con que arrancó** la corrida (`-Dtds.deadlineMs`
  o el del código). Su origen sigue en `origen_parametros.deadline_ms`.
- Sin cambio en vivo los dos valores son iguales: las corridas anteriores no
  cambian de sentido.
- **`deadline_cambios`** está siempre presente; es `[]` si no hubo cambio.
- `resumen_corridas.csv` → `deadline_ms` también es el inicial: sale de la
  misma clave.
- **Ojo [deducido]:** en una corrida de P2 con cambio, `rl.resumir` sobre la
  corrida completa con un solo `deadline_ms` mezcla negociaciones con dos
  deadlines (por ejemplo, en "llega al deadline"). P2 debe separarlas.
- Documentado en `DOCUMENTACION_REGISTROS.md` (sección de `configuracion.json`).
  La propiedad nueva está en `COMO_CORRER.md`.

### Verificador (**[ejecutado]**)

- **`AUTORIZADOS`** (archivos originales de `f5a5309`): los motivos de
  `MainContainer` y `ParametrosConfiguracion` ahora mencionan P2.
- **Comprobación nueva:**
  - `BASE_LLM = 41eedc7`, el último cambio de Java antes de los pipelines
    del LLM;
  - **`AUTORIZADOS_P2`**: los 4 archivos que pueden cambiar desde ahí, con
    su motivo: `DeadlineEnVivo`, `MainContainer`, `ParametrosConfiguracion`
    y `EstadisticasPlanInicial`.
  - Cualquier otro `.java` cambiado o nuevo desde `41eedc7` hace fallar la
    verificación. Por eso `ShovelAgent` y `TruckAgent` no pueden cambiar.
  - Esto cubre también los archivos que no son originales, que antes no se
    revisaban.
- La regla de `DEFECTOS` para `DEADLINE_MS` acepta `volatile` y sigue
  exigiendo el 5000 por defecto.
- Resultado:
  - `ShovelAgent` y `TruckAgent` siguen idénticos al original, salvo las
    sustituciones de siempre;
  - desde `41eedc7` cambian solo los 4 autorizados: `DeadlineEnVivo` +104,
    `EstadisticasPlanInicial` +2 −1, `MainContainer` +3, `ParametrosConfiguracion` +1 −1.

### Pruebas (**[ejecutado]**)

- **`pruebas/java/ArnesDeadlineEnVivo.java` (nuevo):** arranca la
  vigilancia y escribe valores en el archivo como lo hará P2 (temporal y
  renombrar). Se compila en `test_estadisticas` y en `empaquetar_release.py`.
- **`ArnesEstadisticas.java`:** con `-Darnes.cambiosDeadline=...` aplica
  cambios antes de cerrar.
- **`test_estadisticas`**, pruebas nuevas:
  - **sin la propiedad**, nada se vigila y `DEADLINE_MS` no cambia;
  - **con la propiedad:**
    - aplica 5000 → 8000 y 8000 → 3000;
    - ignora "abc" y "-3" con aviso;
    - el texto repetido se lee una vez;
    - un valor igual al vigente da "sin cambio";
  - **`configuracion.json`:**
    - `deadline_ms` es el inicial (6000, origen "propiedad");
    - `deadline_cambios` = `[{6000 → 8000}]`; el valor igual y el inválido
      no cuentan;
    - `resumen_corridas.csv` lleva 6000;
  - en las corridas normales `deadline_cambios` = `[]`;
  - **verificador:** el repo actual pasa, y un `ShovelAgent` cambiado desde
    `41eedc7` se detecta.
- **Suite completa (`pruebas/correr_pruebas.py`):** verificador OK y **223
  pruebas OK** (1 omitida). Antes eran 217.

## 2026-12-08 · E38. Pipeline P2, etapa 2: el pipeline en Python y sus pruebas

Sin JADE ni Ollama.

### Lo hecho (**[ejecutado]**)

- **`llm/pipelines.py`, `LanzadorJadeVivo`:**
  - `correr(..., propiedades_extra=None)`: opciones `-Dclave=valor` que
    `correr_lote` no conoce. Se insertan en el comando justo antes de
    `-cp`, sin tocar `correr_lote.py`.
  - El `contexto` de `al_disparar` trae además `log`, la ruta del log de
    Java.
  - Si `al_disparar` no devuelve `DETENER`, la corrida sigue, como ya era.
- **`llm/pipeline_p2.py` (nuevo).** Sigue el patrón de P3 y reutiliza sus
  piezas: validación, escenario, cliente y salidas.
  - Una corrida por caso, `p2_<esc>_<nombre>_cNN_r01`, lanzada con
    `-Dtds.archivoDeadline=<caso_cNN/deadline_en_vivo.txt>`. P2 borra ese
    archivo antes de lanzar.
  - Precalentamiento y datos del modelo antes de lanzar; disparo al cerrar
    N; resumen `en_curso`; LLM con `diferir_cierre`. Todo igual que P3.
  - **Si el valor es igual al vigente,** no escribe nada y anota
    `cambio = {"accion": "sin_cambio"}`.
  - **Si es distinto:**
    - escribe el archivo de una vez (temporal y `os.replace`, con
      reintentos si Windows lo tiene tomado);
    - espera la línea `cambio aplicado` de Java (`espera_confirmacion_s`,
      defecto 10);
    - después cierra la medición del LLM, para que VRAM y registro no
      atrasen el cambio.
  - **Registro en `caso.json` → `disparos[0].cambio`:**
    - valor viejo y nuevo;
    - hora de escritura y hora de Java (`epoch_ms_java`);
    - `ms_escrito_a_java` y `ms_deteccion_a_escrito`;
    - la línea de Java, y si quedó confirmado.
  - **`MAX_CAMBIOS = 1`, fijo:** no hay segundo disparo (E36).
  - **Verificación:**
    - `configuracion.json` con `deadline_ms` = inicial, sin tope y plan
      fijo false;
    - `deadline_cambios` = `[]`, o el único cambio confirmado;
    - en el log, la línea `[DeadlineEnVivo] vigilando`.
  - **`analisis_cambio`,** al terminar, desde `messages.csv` y
    `negotiations.csv` de la corrida:
    - negociaciones por deadline anotado;
    - las cerradas y las abiertas al cambio, con su deadline anotado y, si
      cerraron por deadline, su duración;
    - la primera negociación con el valor nuevo por pala;
    - las que tienen otro valor antes o después del cambio (deberían ser
      0);
    - las que empezaron a menos de `margen_mezcla_ms` (defecto 1000) y,
      entre ellas, las **mezcladas**.
  - **Cómo se detecta una mezclada:**
    - la fecha límite del CFP (`:412`, sin milisegundos) indica el otro
      valor, o
    - cerró por deadline con la duración del otro valor (`:461`).
    - El momento de `:412` se toma de los milisegundos del
      `conversationId` (`:413`).
  - Categorías: `cambio`, `sin_cambio`, `sin_cambio_respaldo`,
    `sin_disparo`, `fallida`, `cambio_no_confirmado`, `no_valida`,
    `configuracion_no_verificada`, `puertos_ocupados` e `interrumpido`.
  - Salida en `corridas/_p2/<nombre>_<fecha>/`, más `--simular` y
    `DETENER`, igual que P3.
- **`llm/LEEME.md`:** sección "Pipeline P2".

### Comprobación con una corrida real ya hecha (**[ejecutado]**)

- `leer_inicios` sobre la corrida reiniciada de E33 (8000 ms) lee **1483**
  negociaciones, las mismas del plan.
- En las 1483, la fecha límite indica entre 7,5 y 8,5 s: con 5000 y 8000 no
  hay ambigüedad.
- Con 3 s de diferencia entre los dos valores, el segundo de la fecha
  alcanza para distinguirlos. Si la diferencia es menor de 1,5 s, esa
  comprobación queda "indeterminada" (`None`).

### Pruebas (**[ejecutado]**)

- **Java falso en vivo** (`pruebas/test_pipelines.py`):
  - con `-Dtds.archivoDeadline` vigila el archivo entre filas, con las
    mismas líneas de log que `DeadlineEnVivo`, y el valor nuevo vale para
    las filas siguientes;
  - escribe `messages.csv` con las filas "Iniciando negociacion";
  - `configuracion.json` trae el deadline inicial y `deadline_cambios`.
  - Variables para las fallas: `JAVA_VIVO_NO_VIGILA` (Java no confirma),
    `JAVA_VIVO_MEZCLA` (una negociación mezclada) y
    `JAVA_VIVO_SOBRESCRIBE_CFG` (`configuracion.json` que no calza).
- **12 pruebas nuevas:**
  - cambio en vivo sin detener (una sola corrida, la opción antes de `-cp`,
    archivo, confirmación, verificación, análisis, medición cerrada después
    de escribir, CSV y tabla);
  - sin cambio (no se escribe nada);
  - respaldo;
  - cambio no confirmado;
  - mezclada marcada;
  - configuración no verificada;
  - fallida, sin disparo y no válida;
  - puertos ocupados;
  - Ctrl-C y `DETENER`;
  - propiedades extra y `log` en el contexto;
  - configuración, `--simular` y nombre repetido;
  - `analizar_cambio` con filas en el formato real de Java.
- Las de P2 pasaron tres veces seguidas.
- **Suite completa:** verificador OK y **235 pruebas OK** (1 omitida). Antes
  eran 223.

### Qué falta (con autorización del usuario)

- **R2, equivalencia (verificación con 1 corrida, no prueba estadística):**
  pequeño, 5000 ms, sin tope, con la vigilancia activa y sin escribir
  ningún cambio. Sin LLM ni disparo: solo `LanzadorJadeVivo` con
  `propiedades_extra`. Unos 25 min.
  - **Criterio:** dentro del rango de las 5 corridas base de pequeño:
    - negociación completa, 0 solapes y unos 24–25 min;
    - 1479–1593 negociaciones;
    - 45 375–48 752 mensajes;
    - 24 318–26 148 envíos;
    - 25 752 o 27 252 t.
  - **Además:**
    - `deadline_cambios` = `[]`;
    - la línea `vigilando` está en el log;
    - todas las negociaciones con 5000 en `messages.csv`.
- **P2-4:** 1 corrida real de P2 (pequeño, 1 repetición, qwen3). Se
  informará cuántas negociaciones mezcladas hubo. El deadline que salga no
  es evidencia (E30).

## 2026-12-08 · E39. R2 lanzada y detenida (no es resultado)

### Antes de lanzar (**[ejecutado]**)

- El usuario autorizó R2 y pidió cerrar todo menos el navegador.
- Se cerraron Discord, WhatsApp y Ollama. Quedaron abiertos:
  - el navegador;
  - la app de Claude;
  - las utilidades del sistema (MSI Center, controladores).
- No había Java corriendo y 1099, 7778 y 11434 estaban libres.

### Lo que pasó (**[ejecutado]**)

- R2 se lanzó con `LanzadorJadeVivo` y `propiedades_extra`. El script quedó
  fuera del repo, en la carpeta temporal de la sesión.
  - Configuración: pequeño, 5000 ms, sin tope, con
    `-Dtds.archivoDeadline` y sin escribir ningún cambio.
  - Carpeta: `corridas/_p2/r2_equivalencia_20261208_215755/`.
- Java se recompiló (50 archivos, incluido `DeadlineEnVivo`). El log
  muestra:
  - `[ConfiguracionCorrida] ... deadline_ms=5000 tope_negociacion=sin tope`;
  - `[DeadlineEnVivo] vigilando <ruta> cada 200 ms (deadline_ms inicial 5000)`.
  - **Es la primera comprobación con JADE real de que la vigilancia
    arranca.**
- **El usuario necesitó el PC**, así que la corrida se detuvo (JVM terminada)
  a los pocos minutos, con 165 negociaciones en el CSV en vivo.
  - Los puertos quedaron libres.
  - No hay carpeta `corridas/p2_pequeno_r2_equivalencia_r01/`, porque Java
    la crea al cerrar el plan.

### Interpretación (**[deducido]**)

- **R2 no se completó:** no sirve para la equivalencia y no se compara.
- Mañana se repite desde cero con otro nombre de carpeta, previa
  autorización y con el PC libre. Después viene P2-4.
- Antes de P2-4 hay que volver a abrir Ollama: se cerró para R2.

## 2026-12-11 · E40. R2: equivalencia con la vigilancia activa y sin cambio (1 corrida)

Es una **verificación con 1 corrida, no una prueba estadística** (E36). La
autorizó el usuario: "cierra todos los procesos y haz las corridas, que no
se suspenda el pc".

### Antes de lanzar (**[ejecutado]**)

- Se cerraron Discord, Steam, WhatsApp, Teams y Ollama. Quedó abierta solo
  la app de Claude, más las utilidades del sistema (MSI Center,
  controladores). No había navegador abierto.
- No había Java; 1099, 7778 y 11434 estaban libres. El PC quedó sin
  suspensión mientras dura la sesión.
- Comando: el mismo script de E39 (fuera del repo), con `LanzadorJadeVivo`:
  - pequeño, 5000 ms, sin tope;
  - `propiedades_extra=["-Dtds.archivoDeadline=<carpeta>/deadline_en_vivo.txt"]`;
  - sin disparo, sin LLM y **sin escribir nunca el archivo**.
- Java recompilado desde `a78fc7d` (`git_sucio` false).

### Resultado (**[ejecutado]**)

- Carpetas: `corridas/p2_pequeno_r2_equivalencia_r01/` y
  `corridas/_p2/r2_equivalencia_20261211_164448/`.
- Estado OK, código 0, 24,4 min de proceso. Los puertos quedaron libres al
  terminar.
- **Mecanismo:**
  - el log trae `[DeadlineEnVivo] vigilando ... (deadline_ms inicial 5000)`
    y ninguna otra línea de `DeadlineEnVivo`;
  - el archivo nunca existió;
  - `configuracion.json`: `deadline_ms` 5000 (origen "propiedad"),
    `deadline_cambios` = `[]`, tope null y plan fijo false;
  - la verificación de `pipelines.verificar_configuracion` da OK;
  - `messages.csv`: las 1507 negociaciones iniciadas anotan 5000 ms.
- **Comparación con las 5 corridas base de pequeño** (sin tope y 5000 ms):

  | métrica | base r01–r05 | R2 | |
  |---|---|---|---|
  | motivo / válida | negociacion_completa / sí | negociacion_completa / sí | dentro |
  | negociaciones | 1479–1593 | 1507 | dentro |
  | sin propuestas | 1378–1487 | 1392 | dentro |
  | mensajes | 45 375–48 752 | 46 295 | dentro |
  | envíos | 24 318–26 148 | 24 841 | dentro |
  | duración de la negociación | 24,0–24,4 min | 24,2 min | dentro |
  | solapes / conversationId repetidos | 0 / 0 | 0 / 0 | dentro |
  | camiones con trabajo | 13 | 13 | dentro |
  | **con ganador** | 88–93 | **99** | **fuera** |
  | **ciclos en el turno** | 86–93 | **97** | **fuera** |
  | **t descargadas en el turno** | 25 752 (×4), 27 252 (×1) | **28 971** | **fuera** |
  | t planificadas en el turno | 27 625–29 798 | 31 144 | fuera |

- **Reparto de toneladas por pala:**
  - en 4 corridas base y en la corrida inicial de P1 (E27, también a
    5000 ms), PA03 se lleva casi todo (≈24 600–25 200 t);
  - en `base_r03`, PA04 lleva 21 706 y PA02 5 846;
  - en R2, PA03 lleva 22 006 y **PA02 7 565**.
  - R2 se parece al patrón de `base_r03` (una segunda pala con carga
    importante), más marcado.

### Interpretación (**[deducido]**)

- **El mecanismo funciona como se diseñó:** con la vigilancia activa y sin
  cambio, Java no tocó `DEADLINE_MS` y todas las negociaciones usaron 5000.
- **La negociación quedó dentro del rango base** (cantidad, mensajes,
  envíos, duración y solapes). **El plan resultante no:** más negociaciones
  con ganador, más ciclos y más toneladas que cualquier corrida previa a
  5000 ms.
- **Con una sola corrida no se puede atribuir la diferencia:**
  - **a favor de variación normal:** la simulación no es determinista
    (plazos con el reloj real e hilos de JADE). Las corridas base ya tienen
    resultados discretos distintos (25 752 y 27 252, con dos repartos entre
    palas), y R2 cae en el segundo patrón. Hasta ahora solo hay 6 corridas
    previas a 5000 ms.
  - **en contra:** 28 971 t no apareció nunca, y el cambio en Java
    (`volatile` y un hilo que revisa un archivo cada 200 ms) es lo único
    distinto en el código.
  - No se ha medido si un hilo extra o `volatile` cambian los tiempos de
    JADE lo suficiente como para mover el resultado.
- **Por el criterio propuesto en E38, R2 NO cumple la equivalencia.** No se
  declara equivalente.

### Qué decide el usuario

- Cómo resolverlo, por ejemplo:
  1. una corrida de control con el Java de antes de P2 (`672c9c7`, igual al
     de las corridas base) en las mismas condiciones de hoy: si también
     sale fuera, apunta a variación o a las condiciones del PC;
  2. repetir R2 (y/o R1, sin la propiedad) para ver si 28 971 se repite;
  3. aceptarlo como variación e informarlo así.
- Mientras tanto se corre P2-4, que verifica el mecanismo del cambio en vivo
  y no depende de esta equivalencia (autorizado en el mismo mensaje).

## 2026-12-11 · E41. P2-4: corrida real de verificación de P2

Autorizada por el usuario en el mismo mensaje que R2. Es **verificación
del mecanismo, no un resultado de la tesis**. **El deadline que recomendó
el LLM (8000) no es evidencia** de que 8000 sea mejor (E30: el modelo es
sensible a la redacción y el resumen es solo del arranque).

### Antes de lanzar (**[ejecutado]**)

- Mismas condiciones que R2 (E40): solo la app de Claude abierta y el PC
  sin suspensión.
- Se volvió a abrir Ollama (`ollama app.exe`). Tiene qwen3; 1099 y 7778
  estaban libres y no había Java corriendo.
- Comando: `python -m llm.pipeline_p2 --escenario pequeno --repeticiones 1 --nombre verif`.
  - Defectos: 5000 ms inicial, sin tope y N = 40.
  - qwen3 con temperatura 0, semilla 42 y plantilla v4; precalentamiento;
    3 intentos.
- Java ya compilado desde `e096b2a`.

### Resultado (**[ejecutado]**), `corridas/_p2/verif_20261211_171036/`

- **Categoría `cambio`.** Una sola corrida, `corridas/p2_pequeno_verif_c01_r01/`:
  - OK, válida y 0 solapes;
  - los puertos quedaron libres al terminar;
  - caso de 47,8 min.
- **Disparo:** en la negociación 40 (41 leídas), a los 49,2 s del
  lanzamiento y 61,4 s después del precalentamiento (5,8 s).
- **LLM:**
  - qwen3 recomendó **8000** en 1 intento, sin respaldo;
  - latencia 10,3 s, de la que Ollama `total_ms` fue 8,25 s;
  - tokens: 1405 de prompt y 189 generados;
  - CPU de Java mientras respondía: 3,9 % promedio y 46,2 % máximo de un
    núcleo (49 muestras).
- **Cambio en vivo:**
  - P2 escribió 8000 en `deadline_en_vivo.txt` 11,33 s después de detectar
    la negociación 40 (≈1 s de preparación + 10,3 s de latencia);
  - Java lo aplicó **196 ms después de la escritura**:
    `[DeadlineEnVivo] cambio aplicado: deadline_ms 5000 -> 8000 epoch_ms=1797019913261`;
  - P2 lo vio a los 0,21 s;
  - **la corrida no se detuvo**;
  - la medición del LLM se cerró 2,2 s después de escribir (VRAM y
    registro).
- **`configuracion.json`:** `deadline_ms` = 5000 (inicial, origen
  "propiedad") y `deadline_cambios` = `[{de 5000, a 8000, epoch_ms ...}]`.
  La verificación de P2 da OK, y el log trae la línea `vigilando`.
- **Análisis de `messages.csv`** (`caso.json` → `analisis_cambio`):
  - 1599 negociaciones iniciadas: **57 con 5000 y 1542 con 8000**;
  - **antes del cambio, ninguna con otro valor que 5000; después, ninguna
    con otro valor que 8000;**
  - 52 negociaciones cerradas al momento del cambio;
  - **5 abiertas** (una por pala), las 5 con 5000 anotado. Terminaron en
    ≈3,1 s, antes de su plazo, así que ninguna cerró por deadline y su
    espera (`:461`) no se pudo observar. Su fecha límite (`:412`) sí indica
    5000;
  - primera negociación con 8000 por pala: 1,37–1,38 s después del cambio
    en PA01, PA03, PA04 y PA05, y 3,38 s en PA02 (el siguiente ciclo del
    `TickerBehaviour` de 2 s);
  - cerca del cambio (±1000 ms): 1 negociación (PA02, empezó 624 ms antes),
    coherente: 5000 anotado y fecha límite de 5000;
  - **negociaciones mezcladas: 0.**
- **Plan** (es de una corrida con dos deadlines; no se compara con nada):
  - 1599 negociaciones, 88 ciclos en el turno y **26 352 t** descargadas;
  - 47,4 min de negociación. Con 8000 desde el arranque fueron 48,4 min
    (E27) y 48,0 min (E33).

### Interpretación (**[deducido]**)

- **P2 funciona con JADE real:**
  - el valor llega a Java en vivo (0,2 s) sin detener la corrida;
  - las negociaciones que empiezan después usan el valor nuevo;
  - las que estaban abiertas terminan con el viejo, como se confirmó en el
    código (E36);
  - todo queda registrado en el log, en `configuracion.json` y en
    `caso.json`.
- **Mezcladas: 0 en esta corrida.** Es una sola corrida; la probabilidad
  sigue siendo una estimación (E36), no una medición.
- **El tiempo hasta aplicar el cambio** (11,5 s desde la detección) es casi
  todo la latencia del LLM, que incluye los ~2 s de `localhost` (E34–E35).
  Durante ese tiempo se iniciaron unas 17 negociaciones más con 5000
  (57 − 40).
- **Pendiente del usuario (E40):** cómo resolver R2, cuyo plan quedó fuera
  del rango base.

## 2026-12-11 · E42. Control de R2: la misma corrida con el Java de antes de P2

El usuario eligió la opción 1 de E40: una corrida de control con el Java de
antes de P2, en las mismas condiciones. Es **1 corrida, no una prueba
estadística**.

### Cómo se hizo (**[ejecutado]**)

- **Sin tocar el checkout de trabajo:** copia temporal del repo
  (`git worktree`, `../TDS-MARL-control`) en `672c9c7`.
  - Ese commit tiene el mismo `src/` que `41eedc7`, el de las corridas base
    (`git diff 41eedc7 -- src/` vacío).
  - No tiene `DeadlineEnVivo` ni `volatile`.
  - Java recompilado ahí: 49 archivos (R2 tuvo 50).
- **Mismas condiciones que R2 (E40):**
  - solo la app de Claude abierta; Ollama cerrado;
  - 1099 y 7778 libres; sin suspensión.
  - Corrida: pequeño, 5000 ms, sin tope y sin LLM, con `LanzadorJadeVivo`
    de ese commit, sin propiedades extra.
- **Dónde quedaron los archivos:** copiados a
  `corridas/_p2/control_java_antiguo_20261211_180202/`:
  - la corrida `control_pequeno_java_antiguo_r01/`;
  - el lote en `lote/`;
  - la fila de `resumen_corridas.csv` de la copia en
    `resumen_corridas_worktree.csv`.
  - Después se quitó la copia temporal.

### Resultado (**[ejecutado]**)

- OK, código 0, `git_commit` `672c9c7` sin cambios locales.
  `configuracion.json` no trae `deadline_cambios`, porque es el Java
  anterior.

  | métrica | base r01–r05 | **control (Java antiguo)** | R2 (Java de P2) |
  |---|---|---|---|
  | motivo / válida | completa / sí | completa / sí | completa / sí |
  | negociaciones | 1479–1593 | 1593 | 1507 |
  | con ganador | 88–93 | **88** | **99** (fuera) |
  | sin propuestas | 1378–1487 | 1486 | 1392 |
  | mensajes | 45 375–48 752 | **48 825** (fuera, +73) | 46 295 |
  | envíos | 24 318–26 148 | **26 162** (fuera, +14) | 24 841 |
  | duración de la negociación | 24,0–24,4 min | **23,5 min** (fuera) | 24,2 min |
  | ciclos en el turno | 86–93 | 87 | **97** (fuera) |
  | t descargadas en el turno | 25 752 / 27 252 | **25 752** | **28 971** (fuera) |
  | solapes | 0 | 0 | 0 |

- **Reparto por pala del control:** PA04 21 633, PA05 5 019, PA02 900,
  PA01 373 y PA03 373.
  - Es un reparto que no tenía ninguna corrida base, pero da el mismo
    total, 25 752 t.
  - En R2: PA03 22 006 y PA02 7 565.

### Interpretación (**[deducido]**)

- **El Java antiguo tampoco queda entero dentro del rango de las 5 corridas
  base:** mensajes, envíos y duración salen un poco. El rango de 5 corridas
  subestima la variación normal. El criterio "dentro del rango base" es
  estricto para una sola corrida, con cualquiera de los dos Java.
- **Las toneladas del control (25 752) son las de siempre.** Las de R2
  (28 971) siguen sin aparecer en ninguna otra corrida a 5000 ms (7 en
  total con el control).
- **Con 1 corrida de cada Java no se puede decidir** si la diferencia de R2
  viene del cambio o de la variación:
  - **apunta a variación:** el control muestra que el mismo Java cambia de
    reparto entre palas de una corrida a otra, y que el rango base es
    estrecho;
  - **sigue abierto:** el valor de R2 es el único fuera de los dos totales
    conocidos.
- **No se declara la equivalencia** ni se descarta. Para decidirlo con
  datos harían falta varias corridas de cada Java en las mismas condiciones
  (por ejemplo, 5 y 5) y comparar la distribución de toneladas, ganadores y
  ciclos. Unos 25 min por corrida.

## 2026-12-12 · E43. Experimento 5 + 5: ¿el Java de P2 altera el plan cuando el deadline no cambia?

Encargo del usuario (2026-12-12), después de E42:
- 5 corridas con el Java antiguo (como el control de E42) y 5 con el Java de P2 sin cambio de deadline (como R2, E40).
- Pequeño, 5000 ms, sin LLM, sin tope de 90 min, `USAR_PLAN_INICIAL_FIJO = false` y `METODO_RESCHEDULING = NINGUNO`.
- Comparar con Mann-Whitney:
  - `toneladas_descargadas_en_turno` (principal);
  - mensajes, negociaciones con ganador, duración y solapes por pala.
- Informar medianas, rangos y p, y la DE de las toneladas de las 5 corridas base como referencia.
- Aclarar que con n = 5 solo se detectan diferencias grandes. Si aparece una diferencia clara, buscar la causa en el código.
- PC sin suspensión; preguntar antes de cerrar programas; corridas en secuencia; commits solo locales.

### Preparación (**[leído]** / **[ejecutado]** / **[decisión]**)

- **[leído]** Configuración de R2, del control y de `base_pequeno_r01` (`configuracion.json`), la misma en las tres:
  - deadline 5000 y tope `null`;
  - `usar_plan_inicial_fijo` false y `metodo_rescheduling` NINGUNO;
  - `terminar_tras_plan_inicial` true.

  Coincide con lo pedido: no hubo nada distinto que avisar.
- **[ejecutado]** Rama `llm-p2` en `72c0f8c`, sin cambios locales.
- **[ejecutado]** Java antiguo: copia temporal del repo (`git worktree add --detach ../TDS-MARL-e43-antiguo 672c9c7`).
  - Su `src/` es idéntico al de `41eedc7`, el de las corridas base (`git diff --stat 41eedc7 -- src/` vacío).
  - No tiene `DeadlineEnVivo.java`.
- **[ejecutado]** Java de P2: el checkout de trabajo (`llm-p2`, `72c0f8c`). Cada corrida lleva `-Dtds.archivoDeadline=<lote>/deadline_en_vivo.txt`, un archivo que nunca se escribe, igual que R2.
- **[decisión]** Corridas **alternadas**:

  `antiguo_c01, p2_c01, antiguo_c02, p2_c02, …, antiguo_c05, p2_c05`

  Así, una deriva del PC a lo largo de ~4 h (temperatura, procesos de Windows) se reparte entre los dos grupos y no cae en uno solo. Son en secuencia, una a la vez, cada una en un proceso Python aparte.
- **[ejecutado]** Scripts (copias en `corridas/_p2/e43_5mas5/`):
  - `una_corrida.py`: una corrida con `LanzadorJadeVivo` del repo indicado.
    - Parámetros: `{"deadline_ms": 5000}`, sin tope y sin disparo; recompila el Java de ese repo.
    - Límite de 120 min; espera de puertos 60 s.
  - `serie.py`: las 10 en orden y bitácora propia (`serie.log`).
    - Se detiene si una corrida no queda OK/NO VALIDA, si los puertos no se liberan o si aparece el archivo vigilado.
    - Copia las corridas del Java antiguo a `corridas/_p2/e43_5mas5/corridas_antiguo/`.
    - Las de P2 quedan en `corridas/e43_p2_cNN_r01/`.
  - `analisis.py`: la comparación.
- **[decisión] Prueba:** Mann-Whitney U **exacto**, bilateral, con rangos promedio para empates.
  - Se recorren los C(10,5) = 252 repartos posibles de las 10 corridas en dos grupos de 5.
  - El p es exacto también con empates, que aquí son frecuentes porque las toneladas toman pocos valores.
  - `scipy` no está instalado y no se descargó (regla de no descargar sin permiso); se usó solo la biblioteca estándar.
  - **[ejecutado]** Comprobaciones:
    - separación total → p = 2/252 = 0,0079 (el mínimo posible con 5 + 5);
    - todo igual → p = 1.
- **[ejecutado] Referencia, DE de las toneladas de la base de pequeño:**
  - valores 25 752 ×4 y 27 252 ×1; media 26 052;
  - **DE muestral (n − 1) = 670,8 t** (poblacional 600,0).
- **[ejecutado]** Antes de lanzar, el usuario eligió "cerrar todo".
  - Se cerraron Discord, WhatsApp, Spotify, Zen Browser y Ollama; quedó solo la app de Claude.
  - 1099 y 7778 libres; sin Java corriendo.
  - PC sin suspensión mientras haya corridas.
- **[ejecutado]** Lanzada el 2026-12-12 a las 13:28:07. La primera corrida (`e43_antiguo_c01`) compiló 49 archivos (Java antiguo); su log no menciona `DeadlineEnVivo` y `ConfiguracionCorrida` dice deadline 5000, sin tope.
- **[decisión] Bitácora fuera del repo mientras corre la serie:** el borrador de esta entrada (`borrador_E43.md`) se escribe en el scratchpad y se pasa a `llm/BITACORA.md` al terminar.
  - Editar `BITACORA.md` durante la serie dejaría el árbol con cambios.
  - Las corridas de P2 se lanzan desde ese checkout y anotarían `git_sucio = true`, con lo que se distinguirían de las del Java antiguo por algo ajeno al experimento.

### Avance de la serie (**[ejecutado]**, `serie.log` completo)

```
2026-12-12 13:28:07 serie E43 desde 1; orden: e43_antiguo_c01 e43_p2_c01 e43_antiguo_c02 e43_p2_c02 e43_antiguo_c03 e43_p2_c03 e43_antiguo_c04 e43_p2_c04 e43_antiguo_c05 e43_p2_c05
2026-12-12 13:28:07 [1/10] e43_antiguo_c01 (antiguo, vigilar=False) ...
2026-12-12 13:52:22 [1/10] e43_antiguo_c01: OK en 24.2 min, puertos libres=True, archivo escrito=False
2026-12-12 13:52:22 [2/10] e43_p2_c01 (p2, vigilar=True) ...
2026-12-12 14:17:12 [2/10] e43_p2_c01: OK en 24.8 min, puertos libres=True, archivo escrito=False
2026-12-12 14:17:12 [3/10] e43_antiguo_c02 (antiguo, vigilar=False) ...
2026-12-12 14:40:59 [3/10] e43_antiguo_c02: OK en 23.8 min, puertos libres=True, archivo escrito=False
2026-12-12 14:40:59 [4/10] e43_p2_c02 (p2, vigilar=True) ...
2026-12-12 15:05:53 [4/10] e43_p2_c02: OK en 24.9 min, puertos libres=True, archivo escrito=False
2026-12-12 15:05:53 [5/10] e43_antiguo_c03 (antiguo, vigilar=False) ...
2026-12-12 15:30:08 [5/10] e43_antiguo_c03: OK en 24.2 min, puertos libres=True, archivo escrito=False
2026-12-12 15:30:08 [6/10] e43_p2_c03 (p2, vigilar=True) ...
2026-12-12 15:55:03 [6/10] e43_p2_c03: OK en 24.9 min, puertos libres=True, archivo escrito=False
2026-12-12 15:55:03 [7/10] e43_antiguo_c04 (antiguo, vigilar=False) ...
2026-12-12 16:18:53 [7/10] e43_antiguo_c04: OK en 23.8 min, puertos libres=True, archivo escrito=False
2026-12-12 16:18:53 [8/10] e43_p2_c04 (p2, vigilar=True) ...
2026-12-12 16:43:12 [8/10] e43_p2_c04: OK en 24.3 min, puertos libres=True, archivo escrito=False
2026-12-12 16:43:12 [9/10] e43_antiguo_c05 (antiguo, vigilar=False) ...
2026-12-12 17:07:32 [9/10] e43_antiguo_c05: OK en 24.3 min, puertos libres=True, archivo escrito=False
2026-12-12 17:07:32 [10/10] e43_p2_c05 (p2, vigilar=True) ...
2026-12-12 17:32:23 [10/10] e43_p2_c05: OK en 24.8 min, puertos libres=True, archivo escrito=False
2026-12-12 17:32:23 SERIE COMPLETA
```

- Las 10: estado OK, `corrida_valida`, `negociacion_completa`, 0 solapes y puertos libres al terminar.
  - El archivo vigilado no se escribió nunca.
  - `git_sucio` false en las 10: antiguo `672c9c7`, P2 `72c0f8c`.
- Los 5 logs de P2 tienen la línea `[DeadlineEnVivo] vigilando` y ninguna de `cambio aplicado`, `sin cambio` ni `valor invalido`. `deadline_cambios = []`.
- Los 5 logs del Java antiguo no mencionan `DeadlineEnVivo`, y su `configuracion.json` no trae `deadline_cambios`.
- Duración de la serie: 13:28 a 17:32 (4 h 04 min).

### Resultado (**[ejecutado]**, `corridas/_p2/e43_5mas5/analisis.json`)

Mann-Whitney U exacto, bilateral, 5 corridas del Java antiguo y 5 del Java de P2 sin cambio:

| métrica | antiguo: mediana [mín..máx] | P2: mediana [mín..máx] | U | p |
|---|---|---|---:|---:|
| **t descargadas en el turno (principal)** | 25 752 [24 852..27 252] | 25 452 [24 852..25 752] | 15 | **0,738** |
| mensajes | 46 293 [45 411..48 841] | 45 960 [45 563..49 156] | 15 | 0,690 |
| negociaciones con ganador | 88 [82..93] | 87 [82..88] | 15 | 0,738 |
| **duración de la negociación (min)** | 24,04 [23,57..24,14] | 24,65 [24,11..24,71] | 1 | **0,016** |
| solapes (total y por pala, PA01–PA05) | 0 en las 10 | 0 en las 10 | 12,5 | 1,000 |
| *negociaciones (extra)* | 1505 [1480..1598] | 1497 [1484..1608] | 16 | 0,548 |
| *envíos (extra)* | 24 824 [24 338..26 168] | 24 618 [24 414..26 339] | 16 | 0,548 |
| *ciclos en el turno (extra)* | 86 [82..91] | 85 [82..86] | 15 | 0,738 |

- **Toneladas por corrida:**
  - antiguo: 24 852, 27 252, 25 752, 26 952 y 24 852 (media 25 932, DE 1134,5);
  - P2: 25 152, 25 752, 24 852, 25 452 y 25 752 (media 25 392, DE 391,2).
- **Referencia, DE de la base de pequeño:** 670,8 t (n − 1).
  - El Java antiguo, por sí solo, ya produjo **24 852 y 26 952 t**, que no estaban en las 5 corridas base (25 752 / 27 252). Su DE en E43 (1134,5) es mayor que la de la base.
  - Ninguna de las 10 corridas repitió las 28 971 t de R2. El máximo de las 10 es 27 252 t, del Java antiguo.
- **Todas las negociaciones** de las 10 corridas anotaron 5000 ms (`leer_inicios` sobre `messages.csv`).
  - Las que cerraron por "deadline cumplido" duraron 5001–5004 ms en los dos grupos.
- **Las tres métricas marcadas como extra** no estaban en el encargo y se informan como contexto.
  - Con las 5 métricas pedidas, la corrección de Bonferroni lleva el p de la duración a 0,016 × 5 = 0,08.

### Aviso sobre el tamaño de muestra (**[deducido]**)

- **Con n = 5 por grupo**, el p más chico posible es 2/252 = 0,0079 (separación total).
- **La prueba solo detecta diferencias grandes:** grupos casi sin solapamiento.
- **Un p alto no demuestra que los dos Java sean iguales:** solo dice que, si hay diferencia, no es grande comparada con la variación entre corridas.
- **Ejemplo con las toneladas:** la diferencia de medianas (300 t) es menor que la DE de cualquiera de los grupos, y con 5 + 5 no se puede distinguir de cero.

### La diferencia en la duración: búsqueda de la causa (**[ejecutado]** / **[leído]** / **[deducido]**)

La duración es la única métrica con grupos casi separados (U = 1: solo `p2_c04`, 24,11 min, queda por debajo de una corrida del antiguo). Siguiendo el encargo, se buscó la causa (`descomponer.py`, salida en `descomposicion.txt`).

1. **[ejecutado] El ritmo de cada negociación es el mismo:**
   - el ciclo por pala (duración media de la negociación + hueco hasta la siguiente) es de **4,02–4,05 s en las 10 corridas**;
   - antiguo: 4026, 4042, 4032, 4039 y 4023 ms; P2: 4030, 4045, 4025, 4032 y 4037 ms.

   Es el `TickerBehaviour` de 2 s (`ShovelAgent:115`): cada negociación ocupa dos tics. **El Java de P2 no hace más lentas las negociaciones.**
2. **[ejecutado] La duración es la de la pala que termina última:** su número de negociaciones × ~4,03 s.
   - Antiguo: la más larga hace 359, 350, 358, 351 y 360 negociaciones → 24,04, 23,57, 24,04, 23,64 y 24,14 min.
   - P2: 367, 366, 368, 359 y 366 → 24,65, 24,71, 24,71, 24,11 y 24,64 min.

   Esas palas tienen 0–3 ganadores. La diferencia está en **cuántas negociaciones hace la pala más larga**: 7–8 más en 4 de las 5 corridas de P2, unos 30 s.
3. **[leído] Qué decide cuántas negociaciones hace una pala** (`ShovelAgent:1040`, `:1053`, `:1089-1103`):
   - una negociación "sin ganadores" avanza la hora ofertada 60 s (`PASO_REOFERTA_MS`);
   - con ganador, la pala sigue desde el fin de su último slot;
   - la pala para cuando la hora ofertada pasa el fin del turno.

   Así, una pala sin ganadores hace ~361 negociaciones, y cada `Disconfirm` o `refuse` tras el request suma reintentos. Ejemplos: P2 c01 PA05 tuvo 0 ganadores, 3 disconfirm y 2 refuse → 367; P2 c03 PA05, 0, 3 y 3 → 368. El número depende de los **resultados de las subastas**: quién gana, quién confirma, quién rechaza.
4. **[leído] Los 4 archivos Java cambiados en P2** (`git diff --stat 672c9c7 72c0f8c`: `DeadlineEnVivo` +104, `MainContainer` +3, `ParametrosConfiguracion` +1 −1, `EstadisticasPlanInicial` +2 −1):
   - **`ParametrosConfiguracion`:** solo agrega `volatile` a `DEADLINE_MS`. El valor sigue en 5000, como lo confirman las 7578 negociaciones de P2. `volatile` no cambia ningún resultado; solo cómo se publica el valor entre hilos.
   - **`EstadisticasPlanInicial`:** solo escribe `configuracion.json` al cerrar. No interviene en la negociación.
   - **`MainContainer`:** llama a `DeadlineEnVivo.iniciar()` después de `InicializadorSimulador.limpiarArchivosPrevios()`.
     - Esa llamada ya inicializa `ParametrosConfiguracion` (línea 35), así que el inicializador estático de `DeadlineEnVivo` (`INICIAL = DEADLINE_MS`) no cambia el orden de carga de clases.
     - Las semillas aleatorias (`TruckAgent:102`, `RegistroSimulacion:52`) vienen de `ParametrosSimulador.SEMILLA_ALEATORIA` y no se tocan.
   - **`DeadlineEnVivo`:** con la propiedad presente arranca **un hilo daemon que cada 200 ms llama a `File.isFile()`** sobre un archivo que no existe. No lee ni escribe nada más y no toca ningún dato de la negociación.
5. **[deducido] Conclusión del código:**
   - no hay ningún camino lógico por el que el Java de P2 cambie qué ofrece una pala, el deadline o cuándo se detiene;
   - la única diferencia en ejecución es el hilo que despierta 5 veces por segundo (~7400 despertares por corrida);
   - las subastas tienen carreras entre hilos (por eso la simulación no es determinista con semilla fija), y un hilo extra puede cambiar levemente el reparto de CPU y, con eso, qué resultados salen en cada carrera;
   - **no se encontró un mecanismo que empuje sistemáticamente hacia más reintentos en la pala más larga**;
   - con 5 + 5 no se puede distinguir entre "efecto real del hilo" y "casualidad en un máximo de 5 palas":
     - el máximo es una estadística ruidosa;
     - el p no corregido es 0,016 y con Bonferroni sobre las 5 métricas pedidas es 0,08;
     - R2, con el mismo Java de P2, dio 24,2 min, dentro del rango del antiguo.
6. **[deducido] Qué permitiría separarlo, si se quisiera:** correr el Java de P2 **sin** `-Dtds.archivoDeadline` (el hilo no arranca y solo queda el `volatile`) contra el mismo Java con el hilo. Si la duración vuelve a ~24,0 sin el hilo, la causa es el hilo. No se hizo: no estaba en el encargo.

### Interpretación (**[deducido]**)

- **Con n = 5, no se detectó diferencia en el plan entre el Java antiguo y el de P2 sin cambio de deadline.** Toneladas (la métrica principal), mensajes, ganadores y solapes por pala tienen p ≥ 0,69.
- **La única diferencia grande es la duración** de la negociación: +0,6 min de mediana, alrededor de +2,5 %. No viene de negociaciones más lentas: viene de 7–8 reintentos más en la pala que termina última. Las toneladas y los ganadores no cambian.
- **R2 (E40) queda explicado como variación:** el Java antiguo por sí solo ya da toneladas fuera del rango base (24 852 y 26 952). El rango de 5 corridas base era estrecho, como se sospechó en E42.
- **Lo que no se puede afirmar:**
  - que los dos Java sean equivalentes: solo que, con n = 5, no difieren en más de lo que varían entre corridas;
  - que la duración no dependa del hilo.
- **Para los experimentos de la tesis** se mantiene la recomendación de E42: correr las corridas sin LLM (las de comparación) con el mismo Java de P2. Así ni el hilo ni el `volatile` quedan como diferencia entre condiciones. Si la duración se va a informar como resultado, conviene que todas las condiciones lancen Java igual: con la propiedad, aunque no se cambie el deadline.

### Cierre (**[ejecutado]**)

- La copia temporal `../TDS-MARL-e43-antiguo` se quitó después de comprobar (`diff -rq`) que las 5 corridas del Java antiguo estaban copiadas en `corridas/_p2/e43_5mas5/corridas_antiguo/`.
- Archivos del experimento en `corridas/_p2/e43_5mas5/`:
  - `serie.log` y `analisis.json`;
  - `descomposicion.txt`;
  - los scripts (`una_corrida.py`, `serie.py`, `analisis.py`, `descomponer.py`);
  - los lotes de cada corrida (`lotes/`);
  - el borrador de esta entrada (`borrador_E43.md`).
- Las corridas de P2 están en `corridas/e43_p2_c0N_r01/`.
- Los programas cerrados (Discord, WhatsApp, Spotify, Zen Browser y Ollama) quedan cerrados hasta que el usuario los abra.

## 2026-12-12 · E44. Decisión: no se aísla ahora el efecto del hilo; queda como trabajo futuro

- **[leído]** El usuario preguntó si la diferencia de duración de E43 es grande y si justifica otras 4 h de prueba.
- **[deducido]** La respuesta que se le dio:
  - **tamaño:** son +0,6 min (unos 37 s) en una negociación de unos 24 min, alrededor del 2,5 %. El Java antiguo, por sí solo, ya varió 0,57 min entre sus 5 corridas (23,57 a 24,14).
  - **plan:** no cambia; toneladas, ganadores, mensajes y solapes, sin diferencia detectable.
  - **cuándo importaría:** solo al comparar la duración entre condiciones que usan Java distinto (por ejemplo, las corridas base con el Java antiguo contra corridas de P2). Se evita corriendo todas las condiciones de la tesis con el mismo Java de P2 y la misma propiedad.
  - **cuándo valdría la prueba:** si la tesis quiere afirmar que el mecanismo de P2 no altera los tiempos de negociación.
- **[decisión del usuario]** No se hace ahora. Queda como **trabajo futuro: confirmar que el hilo de `DeadlineEnVivo` produce esa pequeña variación en la duración de la negociación.**
  - **Diseño propuesto** (no ejecutado): 5 + 5 corridas del Java de P2, con y sin `-Dtds.archivoDeadline`.
    - Sin la propiedad el hilo no arranca y solo queda el `volatile`.
    - Pequeño, 5000 ms, sin tope, sin LLM, alternadas; ~4 h.
  - **Criterio:** si sin el hilo la duración vuelve a ~24,0 min y con el hilo queda en ~24,6, el hilo es la causa. Mismo Mann-Whitney exacto de E43, y la misma descomposición en ciclo por negociación × negociaciones de la pala más larga.
  - **Si se confirma y se quisiera eliminar** (requeriría autorizar otro cambio en Java): por ejemplo, vigilar el archivo con menos frecuencia o con `WatchService` en vez de sondear cada 200 ms. No se evaluó.
- **[decisión]** Consecuencia práctica para los experimentos de la tesis, ya recomendada en E42 y E43:
  - todas las condiciones con el mismo Java de P2, lanzadas con la propiedad aunque no se cambie el deadline;
  - no comparar la duración de la negociación contra las corridas base del Java antiguo sin tener presente esta diferencia.

## 2026-12-12 · E45. Decisiones del día y antecedentes agregados (sin código)

- **[decisión] Barrido de sensibilidad del deadline: descartado del todo**, ni siquiera como limitación. La tesis evalúa si el LLM mejora o empeora el plan; no tiene que mejorarlo. Esto reemplaza "no hacer todavía" (E20).
- **[decisión] Limitaciones aceptadas** (ya no son decisiones abiertas):
  - qwen3 lee "sin propuesta válida" como falta de tiempo (E21, E24, E27 y E30);
  - qwen3 es muy sensible a la redacción del prompt: el aviso de arranque v5 invirtió recomendaciones (E30).
  - La plantilla vigente sigue siendo la v4. La redacción se podrá revisar más adelante.
- **[decisión] Regla para la línea base (fijada antes de E43):** el 5 + 5 decide si las corridas con LLM se comparan contra las 15 corridas base.
  - Si no hay diferencia, P1, P2 y P3 se comparan contra esas 15 corridas.
  - Si la hay, solo P2 queda en duda y primero se busca un error en el código. P1 y P3 no tocan Java y pueden usar la línea base antigua.
  - Esto reemplaza "decide el usuario si se hacen más repeticiones" (E42).
  - **Resultado en E43:** no hay diferencia detectable en el plan (toneladas p = 0,74), pero la duración sube 0,6 min (p = 0,016 sin corregir y 0,08 con Bonferroni). E44 fija que todas las condiciones de la tesis usen el mismo Java de P2 y la misma propiedad. Queda por decidir si las 15 corridas base (Java antiguo) siguen sirviendo como línea base para las métricas del plan (ver pendientes).
- **[decisión] Reserva de descarga de 8 s** (`ReservasDescarga.java:29`): no se cambia. El camión consulta el punto de descarga a 2 s o menos del deadline (`TruckAgent.java:231`).
  - **[ejecutado]** Se confirmó en 2 corridas cortas del escenario pequeño. Las carpetas de esas corridas no se anotaron aquí.
  - Falta confirmarlo en el escenario grande.
- **[decisión] Carácter provisorio:** las decisiones de esta bitácora son provisorias: el usuario aún no las conversa con el profesor guía, así que pueden cambiar después de esa reunión.
- **[ejecutado] Antecedentes agregados a esta bitácora:** se reescribió la cabecera y se agregó la sección "Antecedentes (antes de E0)", con el cambio de alcance, el origen de los tres pipelines, la razón del mínimo de 2001 ms y la variabilidad previa. También se reescribió la sección de pendientes. Fuentes: `HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md`, `src/PlanInicialFijo.java`, los archivos del proyecto en `knowledge/claude/` y la conversación del 2026-11-17. Sin cambios de código.

## 2026-12-12 · E46. Línea base nueva sin LLM con el código de `llm-p2` (`base_p2`)

**[decisión]** Encargo del usuario del 2026-12-12 (ver E44 y E45): una línea base nueva sin LLM, con el código de `llm-p2`.
- **Reemplaza** a las 15 corridas base (`Corridas TDS-MARL`, Java antiguo, `a545b69`) como grupo de comparación de P1, P2 y P3.
- Las 15 corridas base **no se borran**: siguen como datos de calibración.

### Paso 0: bitácora (**[ejecutado]**)

- **El diff tenía cambios hechos desde el chat de Claude:** la cabecera, "Antecedentes (antes de E0)", E45 y los pendientes reescritos.
- **Se revisó y no se vio nada raro.** Se comprobaron las citas:
  - `PlanInicialFijo.java:15-21`, "reunion con el profesor, 14-oct-2026";
  - `ParametrosSimulador.java:137`, `USAR_PLAN_INICIAL_FIJO = false`;
  - `ReservasDescarga.java:29`, 8000 ms;
  - `TruckAgent.java:231`, −2000;
  - `4345db7`, presente en `origin/llm-piezas-comunes`;
  - las líneas citadas de `HISTORIAL_TRABAJO_CIERRE_SCHEDULE.md`.
- **Commit local:** `3fe90b9` "Bitacora: antecedentes, E45 y pendientes". Árbol limpio.

### Configuración (**[ejecutado]**)

- **Código:** rama `llm-p2`, commit `3fe90b9`. Java recompilado desde ahí (una vez, al lanzar la primera corrida).
- **Corridas:** en el encargo original, pequeño, mediano y grande, 5 cada uno (15), con nombres `base_p2_<escenario>_rNN`. **Se redujo a pequeño y mediano (10):** ver "Cambio de plan".
- **Parámetros:**
  - `DEADLINE_MS` 5000 (`-Dtds.deadlineMs=5000`);
  - sin tope (`-Dtds.topeNegociacionMin=null`);
  - `USAR_PLAN_INICIAL_FIJO = false` y `METODO_RESCHEDULING = NINGUNO`: son constantes del Java en `llm-p2`, sin cambios;
  - sin LLM.
- **Hilo de `DeadlineEnVivo` activo**, como en las corridas con LLM (regla de E44): `-Dtds.archivoDeadline=corridas/_base_p2/deadline_en_vivo_NUNCA_SE_ESCRIBE.txt`. Ese archivo no existe y nunca se escribe.
- **Lanzador:** `LanzadorJadeVivo` de `llm/pipelines.py`, sin cambios en el repo.
  - El script `linea_base.py` (copia en `corridas/_base_p2/`) agrega una subclase con `correr_rep`.
  - `correr_rep` hace lo mismo que `correr`, pero corre la repetición r de un lote de 5, para que la etiqueta sea `_rNN` y no siempre `_r01`.
  - Por eso el `experimento.json` de cada corrida dice `repeticiones: 5`.
  - Límite de 120 min por corrida.
- **[decisión] Orden intercalado:** pequeño r01, mediano r01, grande r01, pequeño r02, … El usuario lo pidió; no se vio motivo para no hacerlo.
- **Pausa y retomar:**
  - Para pausar, se crea `corridas/_base_p2/PAUSAR`. El lote lo revisa **antes** de lanzar cada corrida y nunca corta una en curso.
  - Al retomar se saltan las corridas que ya tienen `corridas/<etiqueta>/resumen_plan.json`.
  - Si una carpeta existe sin `resumen_plan.json` (corrida a medias), el lote se detiene y no la toca: decide el usuario.
  - Si quedó un lote de una corrida sin carpeta, se renombra a `_intento_<fecha>` y no se borra.
- **Revisión automática después de cada corrida**; si algo no calza, el lote se detiene:
  - estado OK/NO VALIDA y puertos libres;
  - `configuracion.json` con deadline 5000, tope null, plan fijo false, NINGUNO, `git_sucio` false, `deadline_cambios` [], el commit esperado y el escenario correcto;
  - el log dice `[DeadlineEnVivo] vigilando` y no trae `cambio aplicado`, `sin cambio` ni `valor invalido`;
  - el archivo vigilado no existe.
- **Antes de cada corrida** se comprueba que el commit no cambió y que el árbol sigue limpio.

### Antes de lanzar (**[ejecutado]**)

- No había ventanas abiertas fuera de la app de Claude. Steam y Teams corrían en segundo plano, y **el usuario eligió cerrarlos**.
- Ollama ya estaba cerrado desde E43. Los puertos 1099, 7778 y 11434 estaban libres.
- PC sin suspensión mientras dure el lote.
- Lanzado el 2026-12-12 a las 18:59:36.

### Primera corrida revisada (**[ejecutado]**)

- `base_p2_pequeno_r01`: OK en 24,3 min.
- `configuracion.json`:
  - deadline 5000, tope null, `usar_plan_inicial_fijo` false, NINGUNO;
  - `git_commit` `3fe90b9`, `git_sucio` false, `deadline_cambios` [];
  - escenario `datosShovelTrucksPequeno.owl`.
- El log: `[DeadlineEnVivo] vigilando …deadline_en_vivo_NUNCA_SE_ESCRIBE.txt cada 200 ms (deadline_ms inicial 5000)`.
- Válida, negociación completa, 0 solapes, 82 ganadores, 24 852 t.
- **Todo calza;** el lote sigue.
- Nota: `configuracion.json` no tiene un campo `origen_deadline` (mi primera lectura buscó esa clave y dio `null`). El origen está en `origen_parametros`: `deadline_ms`, `tope_negociacion_min`, `escenario` y `etiqueta` vienen de "propiedad"; el resto, de "codigo" (valores por defecto).

### Cambio de plan: 10 corridas, sin el grande (**[decisión]** / **[ejecutado]**)

- **[decisión] Del usuario, 2026-12-12, ~20:20:** la entrega es solo del ramo, así que **el escenario grande queda para la defensa**.
  - El lote se ajusta a **10 corridas**: 5 del pequeño y 5 del mediano, intercaladas entre esos dos (pequeño r01, mediano r01, pequeño r02, …).
  - No se lanza ninguna corrida más del grande.
  - Si una del grande ya había empezado, se la deja terminar y después se saca del análisis.
- **[ejecutado] Estado al recibir el cambio (20:22):**
  - **`base_p2_grande_r01` ya estaba hecha:** 19:49–20:16, OK en 27,1 min y revisión OK. No estaba en curso. **Queda fuera del análisis**; su carpeta no se borra.
  - **En curso:** `base_p2_pequeno_r02`, desde las 20:16.
- **[ejecutado] Pausa:** a las 20:22:34 se creó `corridas/_base_p2/PAUSAR`.
  - El lote termina `pequeno_r02` sin cortarla y se detiene antes de lanzar la siguiente, que en el orden de 15 era `mediano_r02` y después `grande_r02`.
- **[ejecutado] `linea_base.py` ajustado:**
  - `ESCENARIOS = ("pequeno", "mediano")`; el orden pasa a 10 corridas;
  - el contador del log va sobre 10;
  - la versión de 15 queda guardada como `linea_base_v1_15corridas.py`.
- **Al retomar:** se borra `PAUSAR` y se relanza. Se saltan las corridas ya hechas (`pequeno_r01`, `mediano_r01` y `pequeno_r02`).
- **[ejecutado] `tabla.py`:** solo pequeño y mediano; `base_p2_grande_r01` no entra en la tabla.
- **Referencias descriptivas:** solo las 10 corridas base de pequeño y mediano.

- **[ejecutado] Pausa y reanudación:**
  - `base_p2_pequeno_r02` terminó OK a las 20:40:35 (24,4 min, revisión OK). El lote de 15 se detuvo ahí ("LOTE EN PAUSA antes de base_p2_mediano_r02") **sin lanzar ninguna corrida más del grande**; puertos libres y sin Java.
  - A las 20:40:44 se borró `PAUSAR` y se relanzó con la versión de 10, mismo commit `3fe90b9` y árbol limpio.
  - Se saltaron `pequeno_r01`, `mediano_r01` y `pequeno_r02` (ya tenían `resumen_plan.json`), y siguió con `[4/10] base_p2_mediano_r02`.

- Segunda pausa (pedida por el usuario para usar el PC en otra cosa): archivo PAUSAR creado a las 2026-12-12 21:49:30, mientras corría [6/10] base_p2_mediano_r03 (inicio 21:30:14). Esa corrida se deja terminar; el lote se detiene antes de [7/10]. El uso del PC empieza después de que termine la corrida.
  [ejecutado] mediano_r03 terminó OK a las 21:55:28 (25.2 min, revisión OK); el lote quedó en pausa antes de [7/10] base_p2_pequeno_r04 (EXIT=0). A las 21:55:31: sin procesos java y puertos 1099, 7778 y 11434 libres. Ninguna corrida coincidió con el uso del PC.

- [ejecutado] Tercera reanudación (2026-12-13):
  - [decisión] El usuario eligió cerrar el cliente del juego, que seguía abierto en segundo plano; se cerró a las 00:22:11.
  - Comprobado antes de relanzar: commit `3fe90b9`, árbol limpio, sin Java ni Ollama, puertos 1099, 7778 y 11434 libres.
  - 00:22:18: se borró `PAUSAR` y se relanzó; se saltaron las 6 hechas y siguió con `[7/10] base_p2_pequeno_r04`.
  - [decisión] Mientras arrancaba, el usuario pidió cerrar todos los procesos salvo los necesarios. A las 00:22:46 se cerraron Discord, WhatsApp, Zen Browser y el ícono de bandeja del antitrampas del juego, es decir, unos 30 s después de que empezara `pequeno_r04`. La terminal Warp no se pudo cerrar ("Acceso denegado": corre elevada); estaba ociosa, sin procesos hijos. Quedaron solo los procesos del sistema, los controladores, los servicios (TeamViewer, playitd) y la app de Claude.

### Avance del lote (**[ejecutado]**, `corridas/_base_p2/lote_base_p2.log`)

- `base_p2_pequeno_r01`: OK en 24,3 min, revisión OK (terminó 2026-12-12 19:23:52).
- `base_p2_mediano_r01`: OK en 25,2 min, revisión OK (terminó 2026-12-12 19:49:02).
- `base_p2_grande_r01`: OK en 27,1 min, revisión OK (terminó 2026-12-12 20:16:11); **fuera del análisis** (grande, E46).
- `base_p2_pequeno_r02`: OK en 24,4 min, revisión OK (terminó 2026-12-12 20:40:35).
- `base_p2_mediano_r02`: OK en 25,2 min, revisión OK (terminó 2026-12-12 21:05:56).
- `base_p2_pequeno_r03`: OK en 24,3 min, revisión OK (terminó 2026-12-12 21:30:14).
- `base_p2_mediano_r03`: OK en 25,2 min, revisión OK (terminó 2026-12-12 21:55:28).
- `base_p2_pequeno_r04`: OK en 23,6 min, revisión OK (terminó 2026-12-13 00:45:56).
- `base_p2_mediano_r04`: OK en 26,0 min, revisión OK (terminó 2026-12-13 01:11:56).
- `base_p2_pequeno_r05`: OK en 24,9 min, revisión OK (terminó 2026-12-13 01:36:47).
- `base_p2_mediano_r05`: OK en 25,4 min, revisión OK (terminó 2026-12-13 02:02:13).
- El lote terminó con `LOTE COMPLETO`; puertos libres después.

### Resultado (**[ejecutado]**, `corridas/_base_p2/tabla_base_p2.md`)

Las corridas base (Java antiguo, `a545b69`) van **solo como referencia descriptiva, sin prueba estadística** (encargo de E46).

`base_p2_grande_r01` queda fuera del análisis (el grande es para la defensa, E46).

Mediana [mín..máx]. La columna "base (Java antiguo)" es solo descriptiva: sin prueba estadística (E46).

#### Pequeno (base_p2: n = 5; base: n = 5)

| métrica | base_p2 (llm-p2) | base (Java antiguo, referencia) |
|---|---|---|
| t descargadas en el turno (principal) | 25 752 [24 852..28 298] | 25 752 [25 752..27 252] |
| negociaciones con ganador | 88 [82..97] | 88 [88..93] |
| mensajes | 45 962 [45 475..48 586] | 45 579 [45 375..48 752] |
| duración de la negociación (min) | 24,14 [23,43..24,69] | 24,04 [24,04..24,42] |
| solapes (total) | 0 [0..0] | 0 [0..0] |

Solapes por pala (suma en las corridas; base_p2 / base): PA01 0 / 0, PA02 0 / 0, PA03 0 / 0, PA04 0 / 0, PA05 0 / 0

Corridas base_p2:

| corrida | t | ganador | mensajes | min | solapes | válida | motivo |
|---|---:|---:|---:|---:|---:|:---:|---|
| base_p2_pequeno_r01 | 24 852 | 82 | 48 586 | 24,08 | 0 | True | negociacion_completa |
| base_p2_pequeno_r02 | 25 452 | 87 | 45 811 | 24,24 | 0 | True | negociacion_completa |
| base_p2_pequeno_r03 | 25 752 | 88 | 45 475 | 24,14 | 0 | True | negociacion_completa |
| base_p2_pequeno_r04 | 28 298 | 97 | 45 962 | 23,43 | 0 | True | negociacion_completa |
| base_p2_pequeno_r05 | 26 652 | 91 | 46 463 | 24,69 | 0 | True | negociacion_completa |

#### Mediano (base_p2: n = 5; base: n = 5)

| métrica | base_p2 (llm-p2) | base (Java antiguo, referencia) |
|---|---|---|
| t descargadas en el turno (principal) | 80 321 [78 594..83 086] | 81 813 [80 613..84 132] |
| negociaciones con ganador | 275 [271..285] | 280 [274..291] |
| mensajes | 315 706 [314 126..317 636] | 316 586 [308 574..321 514] |
| duración de la negociación (min) | 25,05 [24,98..25,79] | 24,99 [24,45..25,85] |
| solapes (total) | 0 [0..0] | 0 [0..0] |

Solapes por pala (suma en las corridas; base_p2 / base): PA01 0 / 0, PA02 0 / 0, PA03 0 / 0, PA04 0 / 0, PA05 0 / 0, PA06 0 / 0, PA07 0 / 0, PA08 0 / 0, PA09 0 / 0, PA10 0 / 0

Corridas base_p2:

| corrida | t | ganador | mensajes | min | solapes | válida | motivo |
|---|---:|---:|---:|---:|---:|:---:|---|
| base_p2_mediano_r01 | 80 321 | 275 | 315 706 | 24,99 | 0 | True | negociacion_completa |
| base_p2_mediano_r02 | 78 594 | 271 | 315 386 | 24,98 | 0 | True | negociacion_completa |
| base_p2_mediano_r03 | 79 113 | 271 | 317 636 | 25,05 | 0 | True | negociacion_completa |
| base_p2_mediano_r04 | 83 086 | 285 | 316 140 | 25,79 | 0 | True | negociacion_completa |
| base_p2_mediano_r05 | 81 140 | 279 | 314 126 | 25,25 | 0 | True | negociacion_completa |

**[deducido] Lectura descriptiva** (cálculo automático: ¿cae la mediana de `base_p2` dentro del rango [mín..máx] de las corridas base?):

- **Pequeno** (n = 5): toneladas: mediana dentro del rango base; negociaciones con ganador: mediana dentro del rango base; mensajes: mediana dentro del rango base; duración: mediana dentro del rango base; solapes: mediana dentro del rango base.
- **Mediano** (n = 5): toneladas: mediana **fuera del** rango base; negociaciones con ganador: mediana dentro del rango base; mensajes: mediana dentro del rango base; duración: mediana dentro del rango base; solapes: mediana dentro del rango base.

### Cierre (**[ejecutado]**)

- `base_p2` (5 pequeño + 5 mediano, commit `3fe90b9`) queda como **grupo de comparación de P1, P2 y P3**. Las 15 corridas base siguen como datos de calibración. `base_p2_grande_r01` queda fuera del análisis.
- Copiados a `corridas/_base_p2/`: `linea_base.py`, `tabla.py`, `borrador_E46.md`, la tabla (`.md` y `.json`) y el log del lote.
- Entrada escrita y commit hecho por la cadena de la noche (`corridas/_noche/cadena.py`, E47), sin push.

## 2026-12-13 · E47. Noche: preparación (URL de Ollama, Ollama, regla de E44) y P1 en el escenario pequeño (5 casos)

**[decisión]** Plan del usuario (13-12, 00:20), encadenado sin esperarlo:
1. Terminar las 4 corridas de `base_p2` que faltaban, la tabla y el commit de E46.
2. Antes de P1:
   - cambiar la URL de Ollama a `http://127.0.0.1:11434` en el Python, con commit local y árbol limpio;
   - levantar Ollama con `qwen3:4b-instruct-2507-q4_K_M`;
   - comprobar que P1 y P2 usen el mismo Java y la misma propiedad de vigilancia que `base_p2` (regla de E44);
   - si el cambio de URL no es trivial o Ollama no levanta, no lanzar los pipelines y dejarlo anotado.
3. P1: escenario pequeño, 5 casos, desde `llm-p2`.
4. Después P2: escenario pequeño, 5 casos.
   - `DEADLINE_MS` inicial 5000; disparador N = 40 negociaciones cerradas (E29).
   - qwen3 recomienda el deadline y se aplica en vivo, con la validación [2001, 15000] y 3 intentos.
- **En todo:**
  - plantilla v4 sin cambios;
  - registrar por caso el modelo, la versión del prompt, la temperatura, la semilla y el deadline recomendado y aplicado (en P2, también el momento del disparo);
  - PC sin suspensión; preguntar antes de cerrar programas;
  - pausa entre casos cerca del mediodía, sin cortar un caso a la mitad.
- P3 y el mediano quedan para el 13-12.

### Comprobación de la regla de E44 (**[leído]**, antes de lanzar)

- **P2** (`llm/pipeline_p2.py:434-436`): lanza con `pipelines.LanzadorJadeVivo` y `-Dtds.archivoDeadline=<caso>/deadline_en_vivo.txt`. Usa la misma propiedad que `base_p2`.
- **P1** (`llm/pipeline_p1.py:461`) usa por defecto `pipelines.LanzadorJade`. Ese lanzador corre con `correr_lote.correr` y **no pasa `-Dtds.archivoDeadline`**. Con el defecto, las corridas de P1 quedarían **sin** el hilo de `DeadlineEnVivo`, a diferencia de `base_p2` y P2. No cumple la regla de E44.
- **[decisión]** No se tocó `pipeline_p1.py`. `ejecutar_p1` acepta un parámetro `lanzador` (`pipeline_p1.py:445-449`), y el script de la noche (`noche.py`) le entrega una subclase de `LanzadorJadeVivo` que:
  - agrega `-Dtds.archivoDeadline=corridas/_noche/deadline_en_vivo_P1_NUNCA_SE_ESCRIBE.txt` (un archivo que nunca existe, igual que en `base_p2`);
  - al retomar, toma una corrida existente tal cual, como `LanzadorJade`.
- **Mismo Java:** se comprueba `git diff 3fe90b9 HEAD -- src` vacío antes de lanzar, porque los commits de la noche solo tocan Python y la bitácora. Las tres condiciones compilan desde `src/` en `llm-p2`.

### Revisión automática de cada corrida (`noche.py`)

- Estado OK o NO VALIDA.
- `configuracion.json`: tope null, plan fijo false, NINGUNO, `git_sucio` false y el commit de la noche.
  - En P1, además, `deadline_cambios` vacío y sin líneas de cambio en el log.
  - P1 y P2 verifican aparte el deadline pedido.
- El log dice `[DeadlineEnVivo] vigilando`.
- Antes de cada corrida: el mismo commit y el árbol limpio.
- Si algo no calza, `noche.py` crea `DETENER` en la carpeta del pipeline. El caso en curso termina, no empieza otro y P2 no arranca.
- **Pausa:** crear `corridas/_noche/PAUSAR`. `noche.py` crea entonces `DETENER` en el pipeline en curso.

### Corte por el reinicio de Windows Update y retoma (2026-12-13)

- **[leído] Qué pasó:** a las 06:44:07 el registro de eventos del sistema (evento 1074 de User32) muestra que `C:\WINDOWS\uus\AMD64\MoUsoCoreWorker.exe` (Windows Update) pidió un reinicio en nombre de `NT AUTHORITY\SYSTEM`. Motivo: "Sistema operativo: service pack (planeado)", código 0x80020010. El equipo volvió a arrancar a las 06:44:34.
- **[deducido] Por qué no se evitó:** lo configurado para la noche (el PC sin suspensión) impide que el equipo se duerma, pero no impide los reinicios de Windows Update. No se pausaron las actualizaciones antes de lanzar, y quedó como lección para las próximas noches.
- **[ejecutado] Qué alcanzó a correr:** P1 terminó los casos 1 a 4 completos y con la revisión OK en todas las corridas.
  - Del caso 5 quedaron guardadas la corrida inicial `p1_pequeno_noche_c05_ini_r01` (OK en 24,2 min) y la respuesta del LLM (4000 ms, 7,7 s).
  - La corrida con el deadline del LLM, `p1_pequeno_noche_c05_llm`, había empezado a las 06:35:05 y se cortó a ~9 min con el reinicio, sin `resumen_plan.json`.
  - P2 no alcanzó a empezar. La cadena (`cadena.py`) murió con el reinicio, sin escribir E47 ni E48.
- **[decisión] Cómo seguir (Vito, 2026-12-13 ~08:15):** retomar.
  - Vito pausa Windows Update.
  - P1 se retoma con `--retomar` sobre la misma carpeta. Los casos 1 a 4 se saltan. En el caso 5 se reusa la corrida inicial y la respuesta del LLM ya guardada, sin volver a llamar al modelo, y solo se repite la corrida con el deadline del LLM.
  - Después sigue P2 como estaba previsto.
- **[ejecutado] Procesos cerrados después del reinicio (08:25, a pedido de Vito):** se cerraron Discord, Teams, el cliente del juego y su ayudante de fallos, Spotify, Steam y su ayudante web, el ícono de bandeja del antitrampas y WhatsApp.
  - No se pudo cerrar el ayudante de sistema de Discord (Acceso denegado, proceso elevado).
  - Siguen abiertos el sistema, los servicios, el explorador y la app de Claude.
- **[ejecutado] Corrida a medias:** la carpeta `caso_c05/jade_llm` (con el log de la corrida cortada) se movió a `caso_c05/jade_llm_interrumpida_0644`. No se borró. La corrida nueva escribe en `jade_llm`.

### Preparación de la noche (**[ejecutado]**, `corridas/_noche/cadena.log`)

- **Commits locales de la noche** (sin push): `c6848c2` (E46), `5f550c2` (URL).
- **Bases:** el lote `base_p2` terminó con `LOTE COMPLETO` (E46); la cadena esperó a que los puertos de JADE quedaran libres.
- **URL:** `http://localhost:11434` → `http://127.0.0.1:11434` en `cliente_llm.py` (2), `comparar_modelos.py` (2), `pipeline_p1.py` (1) y `pipeline_p3.py` (1); P2 toma el defecto de P3. Solo esas 6 líneas (`git diff --numstat`: 2	2	llm/cliente_llm.py; 2	2	llm/comparar_modelos.py; 1	1	llm/pipeline_p1.py; 1	1	llm/pipeline_p3.py).
- **Pruebas automáticas** (`pruebas/correr_pruebas.py`): antes del cambio código 0 con 0 fallas/errores; después código 0 con 0; fallas nuevas: ninguna. Salidas en `corridas/_noche/pruebas_antes_url.txt` y `pruebas_despues_url.txt`.
- **Ollama** 0.40.22 levantado con `ollama serve` (log en `corridas/_noche/ollama_serve.log`); responde en `http://127.0.0.1:11434` con `qwen3:4b-instruct-2507-q4_K_M`.
- **Comprobaciones de `noche.py` antes de lanzar:** árbol limpio; `src/` igual a `3fe90b9` (el Java de `base_p2`); defectos de P1 y P2 con la URL nueva; rango [2001, 15000] y 3 intentos; plantilla vigente v4; Ollama con el modelo.
- **Durante la noche:** antes de cada corrida, mismo commit, árbol limpio, Ollama vivo y ningún caso anterior con falla; después de cada corrida, la revisión de `configuracion.json` y del log.

### P1: configuración (**[ejecutado]**)

- Carpeta: `corridas/_p1/noche_20261213_020800/` (`p1_config.json`, `p1_casos.csv`, `p1_tabla.md`, `llm_registro.json`, `caso_cNN/caso.json`).
- Escenario pequeno; 5 casos; deadline inicial 5 000 ms; tope null; modelo `qwen3:4b-instruct-2507-q4_K_M`; temperatura 0; semilla 42; rango [2001, 15 000]; 3 intentos; precalentar True; tiempo máximo por corrida 360 min.
- Lanzador: subclase de `LanzadorJadeVivo` de `noche.py`, con `-Dtds.archivoDeadline` hacia un archivo que nunca existe (regla de E44, igual que `base_p2`).

### P1: caso por caso (**[ejecutado]**)

- **Caso 1** — categoría `principal`; 2026-12-13 02:08:00 → 2026-12-13 03:22:40; caso 74,7 min.
  - **Inicial `p1_pequeno_noche_c01_ini_r01`** (deadline 5 000 ms): 25 452 t; 87 con ganador; 45 945 mensajes; negociación 24,64 min; corrida 24,8 min; solapes 0; válida True (negociacion_completa).
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 8 000 → **aplicado 8 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 49,45 s de punta a punta; total de los intentos 49,45 s; tokens prompt 1447, generados 200; precalentamiento 38,91 s (precalentado: True).
  - **Justificación del LLM:** «Aumentar el DEADLINE_MS a 8000 ms permite que las palas esperen más tiempo para recibir respuestas de los camiones, reduciendo la probabilidad de que se cumpla el límite sin una propuesta válida (pct_todos_responden_sin_propuesta_valida = 93.3%), lo que mejora la posibilidad de encontrar un camión con una propuesta válida y evitar solapes. El valor actual de 5000 ms provoca que muchas negociaciones terminen sin ganador (pct_con_ganador solo 5.8%), y el tramo 3 muestra que casi todos los camiones responden sin ofrecer una propuesta válida, lo que indica una baja eficiencia. Un valor más alto pe…»
  - **Con LLM `p1_pequeno_noche_c01_llm_r01`** (deadline 8 000 ms): 24 852 t; 82 con ganador; 48 985 mensajes; negociación 48,14 min; corrida 48,3 min; solapes 0; válida True (negociacion_completa).
  - **Diferencia (con LLM − inicial):** -600 t (-2,36 %). Verificación de configuración: inicial True, con LLM True. Tiempo del resumen: 0,01 s.
- **Caso 2** — categoría `principal`; 2026-12-13 03:22:40 → 2026-12-13 04:11:14; caso 48,6 min.
  - **Inicial `p1_pequeno_noche_c02_ini_r01`** (deadline 5 000 ms): 26 425 t; 91 con ganador; 45 787 mensajes; negociación 23,51 min; corrida 23,7 min; solapes 0; válida True (negociacion_completa).
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 4 000 → **aplicado 4 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 7,50 s de punta a punta; total de los intentos 7,50 s; tokens prompt 1452, generados 136; precalentamiento 3,23 s (precalentado: True).
  - **Justificación del LLM:** «Reducir el deadline mejora la eficiencia al disminuir el tiempo de espera para respuestas, lo que reduce superposiciones y aumenta el número de cargas válidas. El valor actual de 5000 ms tiene un 1.2% de negociaciones que llegan al límite, lo que indica que muchas pala esperan demasiado; reducirlo a 4000 ms aumenta la presión para que los camiones respondan, mejorando la calidad del plan sin violar el requisito de no superposiciones.»
  - **Con LLM `p1_pequeno_noche_c02_llm_r01`** (deadline 4 000 ms): 25 452 t; 87 con ganador; 45 886 mensajes; negociación 24,49 min; corrida 24,7 min; solapes 0; válida True (negociacion_completa).
  - **Diferencia (con LLM − inicial):** -973 t (-3,68 %). Verificación de configuración: inicial True, con LLM True. Tiempo del resumen: 0,01 s.
- **Caso 3** — categoría `principal`; 2026-12-13 04:11:14 → 2026-12-13 05:23:15; caso 72,0 min.
  - **Inicial `p1_pequeno_noche_c03_ini_r01`** (deadline 5 000 ms): 25 752 t; 88 con ganador; 46 094 mensajes; negociación 24,58 min; corrida 24,7 min; solapes 0; válida True (negociacion_completa).
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 8 000 → **aplicado 8 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 8,66 s de punta a punta; total de los intentos 8,66 s; tokens prompt 1449, generados 214; precalentamiento 3,19 s (precalentado: True).
  - **Justificación del LLM:** «Aumentar el deadline permite que las palas esperen más tiempo para recibir respuestas de los camiones, reduciendo la probabilidad de que se cumpla el límite sin respuesta válida. El valor actual de 5000 ms tiene un 1.1% de negociaciones que llegan al límite sin respuesta, y en el tramo 3 se observa que casi todos los camiones responden pero sin propuesta válida (98.8% en tramo 2, 100% en tramo 3), lo que indica que el tiempo es insuficiente para que los camiones evalúen y ofrezcan propuestas válidas. Con 8000 ms se mejora el equilibrio entre tiempo de espera y calidad de las propuestas, favore…»
  - **Con LLM `p1_pequeno_noche_c03_llm_r01`** (deadline 8 000 ms): 26 052 t; 89 con ganador; 48 947 mensajes; negociación 46,88 min; corrida 47,1 min; solapes 0; válida True (negociacion_completa).
  - **Diferencia (con LLM − inicial):** +300 t (+1,17 %). Verificación de configuración: inicial True, con LLM True. Tiempo del resumen: 0,01 s.
- **Caso 4** — categoría `principal`; 2026-12-13 05:23:15 → 2026-12-13 06:10:39; caso 47,4 min.
  - **Inicial `p1_pequeno_noche_c04_ini_r01`** (deadline 5 000 ms): 25 752 t; 88 con ganador; 45 351 mensajes; negociación 23,54 min; corrida 23,7 min; solapes 0; válida True (negociacion_completa).
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 4 000 → **aplicado 4 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 7,92 s de punta a punta; total de los intentos 7,92 s; tokens prompt 1452, generados 165; precalentamiento 3,21 s (precalentado: True).
  - **Justificación del LLM:** «Reducir el deadline aumenta la probabilidad de que los camiones respondan antes de la hora límite, evitando superposiciones y mejorando la calidad del plan. El valor actual de 5000 ms tiene un alto porcentaje de negociaciones que llegan al límite (1.3%) y un alto porcentaje de respuestas sin propuesta válida (92.6%), lo que indica que el tiempo es demasiado largo para una respuesta eficiente. Un valor de 4000 ms equilibra la necesidad de respuesta con la viabilidad del sistema, permitiendo que los camiones actúen con mayor agilidad sin comprometer la validez del plan.»
  - **Con LLM `p1_pequeno_noche_c04_llm_r01`** (deadline 4 000 ms): 27 698 t; 94 con ganador; 45 703 mensajes; negociación 23,29 min; corrida 23,5 min; solapes 0; válida True (negociacion_completa).
  - **Diferencia (con LLM − inicial):** +1946 t (+7,56 %). Verificación de configuración: inicial True, con LLM True. Tiempo del resumen: 0,01 s.
- **Caso 5** — categoría `principal`; 2026-12-13 06:10:39 → 2026-12-13 08:49:57; caso 24,2 min.
  - **Inicial `p1_pequeno_noche_c05_ini_r01`** (deadline 5 000 ms): 25 452 t; 87 con ganador; 45 724 mensajes; negociación 24,08 min; corrida 24,2 min; solapes 0; válida True (negociacion_completa).
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 4 000 → **aplicado 4 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 7,73 s de punta a punta; total de los intentos 7,73 s; tokens prompt 1447, generados 151; precalentamiento 2,85 s (precalentado: True).
  - **Justificación del LLM:** «Reducir el deadline mejora la eficiencia al disminuir el tiempo de espera para respuestas, lo que reduce superposiciones y aumenta el número de cargas válidas. El valor de 4000 ms equilibra la necesidad de completar las negociaciones en tiempo real con la viabilidad de que los camiones respondan antes de la hora límite, especialmente dado que el 93% de las negociaciones ya reciben respuestas, y el 0.8% llega al límite, indicando que el tiempo actual es demasiado largo para mantener un flujo eficiente sin superposiciones.»
  - **Con LLM `p1_pequeno_noche_c05_llm_r01`** (deadline 4 000 ms): 25 452 t; 87 con ganador; 45 313 mensajes; negociación 23,96 min; corrida 24,1 min; solapes 0; válida True (negociacion_completa).
  - **Diferencia (con LLM − inicial):** +0 t (+0,00 %). Verificación de configuración: inicial True, con LLM True. Tiempo del resumen: 0,02 s.

### P1: tabla del pipeline (`p1_tabla.md`, copiada tal cual)

#### P1 · noche · escenario pequeno

- Deadline inicial: 5000 ms; tope de la negociacion: ninguno (null); modelo: `qwen3:4b-instruct-2507-q4_K_M` (temperatura 0, semilla 42); techo 15000 ms; 3 intentos antes del respaldo.
- Casos: 5 de 5 terminados; 5 en la comparacion principal; 0 excluidos (abajo).
- Principal: `toneladas_descargadas_en_turno`. Valida = `corrida_valida` y 0 solapes por pala.

#### Comparacion principal

| caso | deadline LLM (ms) | respaldo | t inicial | t con LLM | diferencia | dif. % | latencia LLM (s) | precalentamiento (s) |
|---:|---:|:---:|---:|---:|---:|---:|---:|---:|
| 1 | 8000 | no | 25452 | 24852 | -600 | -2.36 | 49.4 | 38.9 |
| 2 | 4000 | no | 26425 | 25452 | -973 | -3.68 | 7.5 | 3.2 |
| 3 | 8000 | no | 25752 | 26052 | +300 | +1.17 | 8.7 | 3.2 |
| 4 | 4000 | no | 25752 | 27698 | +1946 | +7.56 | 7.9 | 3.2 |
| 5 | 4000 | no | 25452 | 25452 | +0 | +0.00 | 7.7 | 2.8 |

Diferencia media: +134.6 t en 5 casos (2 con mas toneladas, 2 con menos, 1 iguales).

#### Casos excluidos de la comparacion principal (informados aparte)

Ninguno.

#### Respaldo del LLM

0 de 5 llamadas usaron el respaldo (se mantuvo el deadline inicial).

### P1: hallazgos (**[deducido]**, cálculo automático; sin prueba estadística)

Mediana [mín..máx]. Referencia: `base_p2` pequeño (n = 5, E46).

| métrica | base_p2 pequeño | P1 inicial (n = 5) | P1 con LLM (n = 5) |
|---|---|---|---|
| t descargadas (principal) | 25 752 [24 852..28 298] | 25 752 [25 452..26 425] | 25 452 [24 852..27 698] |
| con ganador | 88 [82..97] | 88 [87..91] | 87 [82..94] |
| mensajes | 45 962 [45 475..48 586] | 45 787 [45 351..46 094] | 45 886 [45 313..48 985] |
| duración negociación (min) | 24,14 [23,43..24,69] | 24,08 [23,51..24,64] | 24,49 [23,29..48,14] |
| solapes | 0 [0..0] | 0 [0..0] | 0 [0..0] |

- **Corridas iniciales de P1 vs `base_p2`:** tienen la misma configuración que la línea base (5000 ms, sin LLM, misma propiedad). Mediana de t 25 752: dentro del rango de `base_p2` pequeño. Sirven como control de que la línea base se reproduce.
- **Deadlines aplicados por el LLM:** 4 000: 3, 8 000: 2 (valor: veces).
- **Diferencia de t (con LLM − inicial), casos principales:** media +134,6; 2 con más t, 2 con menos, 1 iguales.
- **t con LLM vs rango de `base_p2`:** 24 852 dentro, 25 452 dentro, 26 052 dentro, 27 698 dentro, 25 452 dentro.
- **Duración de las corridas (min):** inicial 24,24 [23,68..24,81]; con LLM 24,68 [23,48..48,34].

### P1: dudas (**[deducido]**, avisos automáticos)

- Con n = 5, solo una diferencia grande sería detectable (igual que en E43). Falta decidir la prueba estadística (pendiente del plan experimental).

### P1: revisión de cada corrida (`noche.log`)

- `2026-12-13 02:32:51   corrida p1_pequeno_noche_c01_ini: OK en 24.8 min; revision: OK`
- `2026-12-13 03:22:40   corrida p1_pequeno_noche_c01_llm: OK en 48.3 min; revision: OK`
- `2026-12-13 03:46:21   corrida p1_pequeno_noche_c02_ini: OK en 23.7 min; revision: OK`
- `2026-12-13 04:11:14   corrida p1_pequeno_noche_c02_llm: OK en 24.7 min; revision: OK`
- `2026-12-13 04:35:58   corrida p1_pequeno_noche_c03_ini: OK en 24.7 min; revision: OK`
- `2026-12-13 05:23:15   corrida p1_pequeno_noche_c03_llm: OK en 47.1 min; revision: OK`
- `2026-12-13 05:46:58   corrida p1_pequeno_noche_c04_ini: OK en 23.7 min; revision: OK`
- `2026-12-13 06:10:39   corrida p1_pequeno_noche_c04_llm: OK en 23.5 min; revision: OK`
- `2026-12-13 06:34:54   corrida p1_pequeno_noche_c05_ini: OK en 24.2 min; revision: OK`
- `2026-12-13 08:49:57   corrida p1_pequeno_noche_c05_llm: OK en 24.2 min; revision: OK`


## 2026-12-13 · E48. Noche: P2 en el escenario pequeño (5 casos, cambio en vivo con N = 40)

**[decisión]** Parte del plan de la noche (E47): P2 después de P1, escenario pequeño, 5 casos, `DEADLINE_MS` inicial 5000, disparador N = 40 negociaciones cerradas (E29), qwen3 recomienda y se aplica en vivo con la validación [2001, 15000] y 3 intentos, plantilla v4, máximo 1 cambio por corrida (E36).

### Configuración (**[ejecutado]**)

- Carpeta: `corridas/_p2/noche_20261213_084957/` (`p2_config.json`, `p2_casos.csv`, `p2_tabla.md`, `llm_registro.json`, `caso_cNN/`).
- Escenario pequeno; 5 casos; deadline inicial 5 000 ms; N = 40; modelo `qwen3:4b-instruct-2507-q4_K_M`; temperatura 0; semilla 42; techo 15 000 ms; 3 intentos; plantilla vigente (v4).
- Lanzador: `LanzadorJadeVivo` con `-Dtds.archivoDeadline=<caso>/deadline_en_vivo.txt` (el de P2), envuelto por `noche.py` solo para revisar cada corrida al terminar.

### Caso por caso (**[ejecutado]**)

- **Caso 1** — categoría `cambio`; 2026-12-13 08:49:57 → 2026-12-13 09:14:45; caso 24,8 min.
  - **Disparo:** a los 49,13 s del lanzamiento, con 40 negociaciones vistas (40 leídas del CSV); deadline vigente 5 000 ms.
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 4 000 → **aplicado 4 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 7,78 s de punta a punta; total de los intentos 7,78 s; tokens prompt 1407, generados 156; precalentamiento 5,19 s (precalentado: True).
  - **Justificación del LLM:** «Reducir el deadline en un 20% mejora la eficiencia de las negociaciones al disminuir el tiempo de espera, lo que aumenta la probabilidad de que los camiones respondan con propuestas válidas antes de la hora límite, sin comprometer la viabilidad del plan (evitando superposiciones de cargas). El valor de 4000 ms se justifica porque el porcentaje de negociaciones que llegan al deadline (55%) es aceptable, y reducirlo ligeramente permite un mejor equilibrio entre tiempo y calidad de respuesta, manteniendo un alto porcentaje de propuestas válidas.»
  - **Cambio en vivo:** escrito True, confirmado por Java True, 5 000 → 4 000 ms, espera 0,01 s; cerradas al cambio 50, abiertas 5 (con el valor viejo 5), cerca del cambio 2, mezcladas 0; negociaciones por deadline declarado {'5000': 55, '4000': 1442}.
  - **Corrida `p2_pequeno_noche_c01_r01`** (deadline 5000→4000 ms): 25 452 t; 87 con ganador; 45 988 mensajes; negociación 24,49 min; corrida 24,7 min; solapes 0; válida True (negociacion_completa).
  - `configuracion.json`: deadline_ms 5000, deadline_cambios [{'de': 5000, 'a': 4000, 'epoch_ms': 1797162663199}], git_commit 5f550c2, git_sucio False; verificación del pipeline True.
- **Caso 2** — categoría `cambio`; 2026-12-13 09:14:45 → 2026-12-13 10:01:08; caso 46,4 min.
  - **Disparo:** a los 47,12 s del lanzamiento, con 40 negociaciones vistas (40 leídas del CSV); deadline vigente 5 000 ms.
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 8 000 → **aplicado 8 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 7,56 s de punta a punta; total de los intentos 7,56 s; tokens prompt 1406, generados 149; precalentamiento 1,94 s (precalentado: True).
  - **Justificación del LLM:** «Aumentar el deadline permite que las palas esperen más tiempo para recibir respuestas de los camiones, reduciendo el porcentaje de negociaciones que llegan al límite (pct_llega_deadline: 42.5%), lo que mejora la probabilidad de obtener propuestas válidas y evitar superposiciones de cargas. El valor de 8000 ms equilibra la eficiencia del plan con la necesidad de evitar que las palas se queden sin respuesta, y se mantiene dentro del rango permitido (2001-15000).»
  - **Cambio en vivo:** escrito True, confirmado por Java True, 5 000 → 8 000 ms, espera 0,11 s; cerradas al cambio 50, abiertas 3 (con el valor viejo 3), cerca del cambio 2, mezcladas 0; negociaciones por deadline declarado {'5000': 53, '8000': 1418}.
  - **Corrida `p2_pequeno_noche_c02_r01`** (deadline 5000→8000 ms): 25 752 t; 89 con ganador; 45 162 mensajes; negociación 46,14 min; corrida 46,3 min; solapes 0; válida True (negociacion_completa).
  - `configuracion.json`: deadline_ms 5000, deadline_cambios [{'de': 5000, 'a': 8000, 'epoch_ms': 1797164143821}], git_commit 5f550c2, git_sucio False; verificación del pipeline True.
- **Caso 3** — categoría `cambio`; 2026-12-13 10:01:08 → 2026-12-13 10:49:18; caso 48,2 min.
  - **Disparo:** a los 49,12 s del lanzamiento, con 40 negociaciones vistas (41 leídas del CSV); deadline vigente 5 000 ms.
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 8 000 → **aplicado 8 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 7,50 s de punta a punta; total de los intentos 7,50 s; tokens prompt 1405, generados 140; precalentamiento 1,93 s (precalentado: True).
  - **Justificación del LLM:** «Aumentar el deadline permite que las palas esperen más por respuestas de camiones, reduciendo el porcentaje de negociaciones que llegan al límite (pct_llega_deadline: 50% actual), lo que mejora la probabilidad de obtener una propuesta válida y evitar superposiciones de cargas. El valor de 8000 ms equilibra la eficiencia del plan con la viabilidad de las respuestas, y se mantiene dentro del rango permitido (2001-15000).»
  - **Cambio en vivo:** escrito True, confirmado por Java True, 5 000 → 8 000 ms, espera 0,21 s; cerradas al cambio 51, abiertas 3 (con el valor viejo 3), cerca del cambio 2, mezcladas 0; negociaciones por deadline declarado {'5000': 54, '8000': 1470}.
  - **Corrida `p2_pequeno_noche_c03_r01`** (deadline 5000→8000 ms): 26 652 t; 91 con ganador; 46 890 mensajes; negociación 47,94 min; corrida 48,1 min; solapes 0; válida True (negociacion_completa).
  - `configuracion.json`: deadline_ms 5000, deadline_cambios [{'de': 5000, 'a': 8000, 'epoch_ms': 1797166928025}], git_commit 5f550c2, git_sucio False; verificación del pipeline True.
- **Caso 4** — categoría `cambio`; 2026-12-13 10:49:18 → 2026-12-13 11:13:39; caso 24,4 min.
  - **Disparo:** a los 47,13 s del lanzamiento, con 40 negociaciones vistas (41 leídas del CSV); deadline vigente 5 000 ms.
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 4 000 → **aplicado 4 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 7,10 s de punta a punta; total de los intentos 7,10 s; tokens prompt 1400, generados 121; precalentamiento 1,93 s (precalentado: True).
  - **Justificación del LLM:** «Reducir el deadline mejora la probabilidad de que los camiones respondan antes de la hora límite, evitando cargas superpuestas y aumentando la cantidad de toneladas transportadas. El valor de 4000 ms equilibra la eficiencia de la negociación con la viabilidad de respuesta de los camiones, y se basa en que el 30% actual de negociaciones llega al deadline, lo que indica un margen de mejora.»
  - **Cambio en vivo:** escrito True, confirmado por Java True, 5 000 → 4 000 ms, espera 0,11 s; cerradas al cambio 51, abiertas 2 (con el valor viejo 2), cerca del cambio 3, mezcladas 0; negociaciones por deadline declarado {'5000': 53, '4000': 1441}.
  - **Corrida `p2_pequeno_noche_c04_r01`** (deadline 5000→4000 ms): 25 452 t; 87 con ganador; 45 885 mensajes; negociación 24,12 min; corrida 24,3 min; solapes 0; válida True (negociacion_completa).
  - `configuracion.json`: deadline_ms 5000, deadline_cambios [{'de': 5000, 'a': 4000, 'epoch_ms': 1797169815833}], git_commit 5f550c2, git_sucio False; verificación del pipeline True.
- **Caso 5** — categoría `cambio`; 2026-12-13 11:13:39 → 2026-12-13 12:00:01; caso 46,4 min.
  - **Disparo:** a los 47,12 s del lanzamiento, con 40 negociaciones vistas (40 leídas del CSV); deadline vigente 5 000 ms.
  - **LLM:** `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`, Ollama 0.40.22); prompt v4; temperatura 0; semilla 42; num_ctx 4096; keep_alive 5m.
  - **Deadline:** vigente 5 000 ms → recomendado 8 000 → **aplicado 8 000 ms**; respaldo no.
  - **Intentos:** 1 (reintentos 0; rechazos sobre el techo 0, bajo el mínimo 0; por motivo {}).
  - **Latencia:** 7,30 s de punta a punta; total de los intentos 7,30 s; tokens prompt 1403, generados 132; precalentamiento 1,95 s (precalentado: True).
  - **Justificación del LLM:** «Aumentar el deadline permite que las palas esperen más tiempo para obtener respuestas válidas de los camiones, reduciendo la probabilidad de que se pierdan oportunidades de carga. Los datos muestran que actualmente 45% de las negociaciones llegan al límite, y en tramos como el 3, donde el porcentaje de respuestas válidas es bajo, un mayor tiempo de espera mejora la probabilidad de encontrar un ganador válido, optimizando así el transporte total de toneladas en el turno.»
  - **Cambio en vivo:** escrito True, confirmado por Java True, 5 000 → 8 000 ms, espera 0,11 s; cerradas al cambio 50, abiertas 2 (con el valor viejo 2), cerca del cambio 3, mezcladas 0; negociaciones por deadline declarado {'5000': 52, '8000': 1423}.
  - **Corrida `p2_pequeno_noche_c05_r01`** (deadline 5000→8000 ms): 25 452 t; 87 con ganador; 45 274 mensajes; negociación 46,14 min; corrida 46,3 min; solapes 0; válida True (negociacion_completa).
  - `configuracion.json`: deadline_ms 5000, deadline_cambios [{'de': 5000, 'a': 8000, 'epoch_ms': 1797171277297}], git_commit 5f550c2, git_sucio False; verificación del pipeline True.

### Tabla del pipeline (`p2_tabla.md`, copiada tal cual)

#### P2 · noche · escenario pequeno

- Deadline inicial: 5000 ms; tope de la negociacion: ninguno (null); disparo al cerrar N = 40 negociaciones; maximo 1 cambio en vivo (sin detener la corrida).
- Modelo `qwen3:4b-instruct-2507-q4_K_M` (temperatura 0, semilla 42), plantilla v4 (prompt_deadline.txt); techo 15000 ms; 3 intentos antes del respaldo.
- Valida = `corrida_valida` y 0 solapes por pala. "Abiertas": negociaciones en curso al aplicar el cambio (terminan con el valor viejo). "Mezcladas": empezaron a menos de 1000 ms del cambio y usaron dos valores.

| caso | categoria | disparo (neg.) | deadline LLM (ms) | respaldo | cambio confirmado | abiertas (con el viejo) | mezcladas | deadline final | neg. | t | solapes | valida | latencia LLM (s) | caso (min) |
|---:|---|---:|---:|:---:|:---:|---:|---:|---:|---:|---:|---:|:---:|---:|---:|
| 1 | cambio | 40 | 4000 | no | si | 5 (5) | 0 | 4000 | 1497 | 25452 | 0 | True | 7.8 | 24.8 |
| 2 | cambio | 40 | 8000 | no | si | 3 (3) | 0 | 8000 | 1471 | 25752 | 0 | True | 7.6 | 46.4 |
| 3 | cambio | 40 | 8000 | no | si | 3 (3) | 0 | 8000 | 1524 | 26652 | 0 | True | 7.5 | 48.2 |
| 4 | cambio | 40 | 4000 | no | si | 2 (2) | 0 | 4000 | 1494 | 25452 | 0 | True | 7.1 | 24.4 |
| 5 | cambio | 40 | 8000 | no | si | 2 (2) | 0 | 8000 | 1475 | 25452 | 0 | True | 7.3 | 46.4 |

### Hallazgos (**[deducido]**, cálculo automático; sin prueba estadística)

Mediana [mín..máx]. Referencia: `base_p2` pequeño (n = 5, E46).

| métrica | base_p2 pequeño | P2 (n = 5) |
|---|---|---|
| t descargadas (principal) | 25 752 [24 852..28 298] | 25 452 [25 452..26 652] |
| con ganador | 88 [82..97] | 87 [87..91] |
| mensajes | 45 962 [45 475..48 586] | 45 885 [45 162..46 890] |
| duración negociación (min) | 24,14 [23,43..24,69] | 46,14 [24,12..47,94] |
| solapes | 0 [0..0] | 0 [0..0] |

- **Deadlines aplicados:** 4 000: 2, 8 000: 3 (valor: veces).
- **Momento del disparo (s desde el lanzamiento):** 47,13 [47,12..49,13].
- **t de P2 vs rango de `base_p2`:** 25 452 dentro, 25 752 dentro, 26 652 dentro, 25 452 dentro, 25 452 dentro.
- **Negociaciones mezcladas** (dos valores de deadline, aceptado en E36): 0 en total.

### Dudas (**[deducido]**, avisos automáticos)

- En P2 las negociaciones abiertas al cambio terminan con el valor viejo; el plan es de una sola corrida con dos deadlines. Cómo se informa "llega al deadline" sigue pendiente (E37–E38).
- Con n = 5 solo una diferencia grande sería detectable. La prueba estadística sigue por decidir.

### Revisión de cada corrida (`noche.log`)

- `2026-12-13 09:14:45   corrida p2_pequeno_noche_c01: OK en 24.7 min; revision: OK`
- `2026-12-13 10:01:08   corrida p2_pequeno_noche_c02: OK en 46.3 min; revision: OK`
- `2026-12-13 10:49:18   corrida p2_pequeno_noche_c03: OK en 48.1 min; revision: OK`
- `2026-12-13 11:13:39   corrida p2_pequeno_noche_c04: OK en 24.3 min; revision: OK`
- `2026-12-13 12:00:01   corrida p2_pequeno_noche_c05: OK en 46.3 min; revision: OK`

### Cierre (**[ejecutado]**)

- Fin de `noche.py`: código 0; 2026-12-13 12:00:01 NOCHE COMPLETA.
- Registro por caso de las dos etapas: `corridas/_noche/registro_casos.csv`.
- Entradas E47 y E48 escritas por `cadena.py` con los datos de los archivos; la lectura y la interpretación las completa el usuario con Claude al revisar.


## 2026-12-13 · E49. Lote P3: preparación (P3 en el pequeño, después el mediano intercalado P1, P2 y P3)

**[decisión]** Encargo de Vito (2026-12-13, después de E48):
- **A:** P3 en el escenario pequeño, 5 casos.
- **B:** el mediano intercalado, encadenado justo después de A sin esperar a la noche. Son 5 rondas y cada ronda corre P1, luego P2 y luego P3, con 1 caso cada uno.
- La base de comparación del mediano es `base_p2` mediano (E46). P2 y P3 disparan en N = 150; P1 no usa N.
- Todo con deadline inicial 5000, qwen3:4b-instruct-2507-q4_K_M, plantilla v4, temperatura 0 y semilla 42.

### Preguntas de Vito antes de lanzar y respuestas (**[leído]**, sin cambiar nada)

1. **Regla de disparo de P3:** es la opción A, la misma de P2: disparar al cerrar N negociaciones, contadas en el orden del archivo y sin reloj. N = 40 / 150 / 400 (E29).
   - `llm/pipeline_p3.py:7-8` y `N_POR_ESCENARIO` en la línea 76.
   - P2 no tiene tabla propia: `llm/pipeline_p2.py:78` toma `p3.N_POR_ESCENARIO`.
   - Las reglas de la grilla están en `resultados_llm/calibracion/`; no existe una carpeta `calibracion/` en la raíz.
2. **Lo implementado para P3 en `llm-p2`:**
   - `max_reinicios` = 1 por defecto (E31). La corrida reiniciada no vuelve a disparar.
   - Si el deadline aplicado es *exactamente* el vigente, no se reinicia, la corrida sigue y el caso queda `sin_reinicio`. Si fue por respaldo del LLM, queda `sin_reinicio_respaldo` (`pipeline_p3.py:14-15` y `:347`).
3. **Tiempo descartado (E32), dos formas:**
   - `segundos`: del lanzamiento a la detención. Incluye la espera del LLM, porque JADE sigue corriendo mientras responde.
   - `segundos_hasta_relanzar`: del lanzamiento al relanzamiento. Suma terminar la JVM, esperar los puertos y copiar los crudos.
   - Las dos quedan en `caso.json` de cada caso (`pipeline_p3.py:416-427`), pero `p3_casos.csv` y `p3_tabla.md` solo traen la primera.
   - **[decisión]** El registro del lote lleva las dos. Cuál se informa en la tesis lo decide Vito al redactar.
4. **Java, propiedad y plantilla:**
   - Java: `src/` es igual a `3fe90b9`, el Java de `base_p2`.
   - Plantilla: la vigente es la v4.
   - Propiedad: **P3 no pasa `-Dtds.archivoDeadline`** (`pipeline_p3.py:351` llama a `lanzador.correr` sin `propiedades_extra`). Es lo mismo que pasaba con P1 (E47).
   - **[ejecutado]** El script se probó contra la P3 de verificación del 2026-12-08 (`corridas/_p3/verif_20261208_180824`). Su revisión marca en las dos corridas "el log no dice `[DeadlineEnVivo] vigilando`", lo que confirma que P3 corrió sin la propiedad por defecto.
5. **Estimación con las duraciones reales de E47–E48 (pequeño):**
   - 4000 y 5000 ms duran ~24 min y 8000 ms ~47 min.
   - P3 por caso: ~26 min si no hay reinicio o el deadline es 4000; ~49 min con 8000. El mediano estaría en el mismo orden, pero no hay ninguna corrida del mediano con 8000 ms.
   - A: ~2,5–4 h. B: ~8,5–15 h.

### Verificación de P1 de anoche (**[ejecutado]**, pedida por Vito)

Las 10 corridas de P1 de E47 (inicial y con LLM de los casos 1 a 5) tienen en su log la línea `[DeadlineEnVivo] vigilando C:\Users\Vito\Documents\TDS-MARL\corridas\_noche\deadline_en_vivo_P1_NUNCA_SE_ESCRIBE.txt cada 200 ms`.
- El deadline inicial de cada línea es 5000 en las iniciales y 8000, 4000, 8000, 4000 y 4000 en las de los casos 1 a 5 con LLM.
- Ninguna tiene líneas de cambio (`cambio aplicado`, `sin cambio:`, `valor invalido`).
- Las 10 corridas de `base_p2` (E46) tienen la misma línea, con su propio archivo que nunca se escribe.
- Conclusión: P1 cumplió la regla de E44.

### Windows Update (**[leído]**)

Vito lo pausó después del reinicio de E47. El registro (`HKLM\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings`) dice:
- `PauseUpdatesStartTime` 2026-12-13T11:24:25Z;
- `PauseUpdatesExpiryTime` 2026-12-16T11:24:07Z, es decir **miércoles 16-12 a las 08:24 hora local**.

El lote (A + B, ~11–19 h) termina antes.

### Script del lote: `llm/lotes/lote_p3.py` (**[ejecutado]**, en este commit)

**[decisión]** Vito pidió que el script vaya en el commit de la preparación, para que las corridas queden con el script que las lanzó.
- El `noche.py` de E47 no está en el repo: quedó solo en `corridas/_noche/`, que git ignora.
- Se lanza desde `llm/lotes/lote_p3.py` y se copia a `corridas/_lote_p3/` junto con sus salidas (`lote.log`, `registro_casos.csv`, `pasos_hechos.json`).

**Pasos:**
- `A`: P3 pequeño, 5 casos, nombre `lote_peq`.
- `B1-P1`, `B1-P2`, `B1-P3` … `B5-P3`: mediano, 1 caso cada uno, nombres `med_r01` … `med_r05`. Llevan un nombre por ronda porque P2 y P3 no se pueden retomar (E31).

**Regla de E44:**
- P1 y P3 reciben un lanzador (`LanzadorRevisado`, subclase de `pipelines.LanzadorJadeVivo`, pasado por el parámetro `lanzador`, sin tocar los pipelines). Agrega `-Dtds.archivoDeadline=corridas/_lote_p3/deadline_en_vivo_NUNCA_SE_ESCRIBE.txt` en todas sus corridas, incluidas la detenida y la reiniciada de P3.
- P2 pasa su propio archivo de cambio.

**Comprobaciones antes de lanzar:**
- árbol limpio y `src/` igual a `3fe90b9`;
- URL `http://127.0.0.1:11434` por defecto en P1, P2 y P3;
- rango [2001, 15000] y 3 intentos;
- `max_reinicios` = 1;
- N = 40 en el pequeño y 150 en el mediano, en P2 y P3;
- plantilla v4;
- Ollama con el modelo;
- el archivo vigilado no existe.

**Antes de cada corrida:** mismo commit, árbol limpio, Ollama vivo y ningún caso anterior con una categoría de falla.
- Categorías de falla en P1: `inicial_fallida`, `llm_fallida` y `configuracion_no_verificada`.
- En P2: `fallida`, `cambio_no_confirmado`, `configuracion_no_verificada`, `puertos_ocupados`, `interrumpido` y `sin_disparo`.
- En P3: `inicial_fallida`, `reinicio_fallida`, `configuracion_no_verificada`, `puertos_ocupados`, `interrumpido` y `sin_disparo`.
- `no_valida` es un resultado, no una falla.

**Después de cada corrida:**
- Corrida terminada:
  - `configuracion.json` con tope null, plan fijo false, NINGUNO, `git_sucio` false, el commit del lote y, en P1 y P3, `deadline_cambios` vacío;
  - el log con `[DeadlineEnVivo] vigilando` y, en P1 y P3, sin líneas de cambio y sin el archivo vigilado.
- Corrida detenida de P3, que no deja `configuracion.json`:
  - la vigilancia;
  - `[ConfiguracionCorrida]` con el deadline pedido y `tope_negociacion=sin tope`;
  - sin líneas de cambio;
  - los puertos libres.
- Si algo no calza, crea `DETENER` en el pipeline en curso y el lote no sigue.

**Pausa:** crear `corridas/_lote_p3/PAUSAR`. El caso en curso termina y no empieza otro paso. Se sigue con `--desde <paso>`.

**Registro** (`corridas/_lote_p3/registro_casos.csv`): por caso, paso, etapa, ronda, pipeline, escenario, categoría, modelo, versión del prompt, temperatura, semilla, deadline inicial, N, deadline recomendado y aplicado, respaldo, intentos, latencia, disparo (segundos y negociaciones vistas), cambio confirmado (P2), reinicio (P3), **`descartado_s` y `descartado_hasta_relanzar_s`** y negociaciones descartadas (P3), deadline final, etiqueta, toneladas, solapes, validez y duración del caso.

**Prueba en seco (**[ejecutado]**):**
- `--simular` lista los 16 pasos con N y propiedad correctos y no encuentra problemas previos.
- `revisar` da:
  - OK en la corrida con LLM de P1 c02 y en P2 c01 de anoche;
  - con P2 c01 revisada como si fuera P1 o P3, detecta `cambio aplicado` y `deadline_cambios` no vacío;
  - con la P3 de verificación, marca la falta de vigilancia, y en la detenida la línea `[ConfiguracionCorrida]` y los puertos calzan.
- `escribir_registro` con esa P3 (reinicio a 8000 ms) da 67,8 s / 67,8 s y 63 negociaciones descartadas, con 49,4 min por caso. Con P1 y P2 de anoche da las mismas filas que el registro de la noche.

### Resultados de E49: P3 en el pequeño (parte A del lote) (**[ejecutado]**)

Carpeta `corridas/_p3/lote_peq_20261213_121658`. Corrió de 12:16 a 16:20 del 2026-12-13 con el commit `8304967`. Las 10 corridas (detenida y reiniciada de los 5 casos) pasaron la revisión del lote, incluida la vigilancia de E44 (`[DeadlineEnVivo] vigilando …\_lote_p3\deadline_en_vivo_NUNCA_SE_ESCRIBE.txt`).

| caso | disparo | LLM | latencia | descartado hasta detener / hasta relanzar | neg. descartadas | t final | duración del caso |
|---:|---|---:|---:|---|---:|---:|---:|
| 1 | 47,1 s (40 vistas) | 8000 | 8,1 s | 56,3 s / 56,5 s | 50 | 25 452 | 50,3 min |
| 2 | 47,1 s (40) | 8000 | 7,5 s | 55,7 s / 55,9 s | 51 | 27 325 | 47,7 min |
| 3 | 47,1 s (40) | 8000 | 6,8 s | 55,0 s / 55,2 s | 48 | 28 598 | 47,9 min |
| 4 | 45,1 s (40) | 8000 | 7,5 s | 53,6 s / 53,8 s | 50 | 26 125 | 47,9 min |
| 5 | 45,1 s (40) | 8000 | 7,4 s | 53,5 s / 53,7 s | 50 | 25 752 | 49,8 min |

- Los 5 casos son `reinicio`: el LLM recomendó 8000 ms en todos, en 1 intento y sin respaldo. Las 5 corridas finales son válidas, con 0 solapes.
- **Tiempo descartado:** las dos formas difieren en solo 0,2 s por caso (53,5–56,3 s contra 53,7–56,5 s). Con esta máquina da casi lo mismo cuál se informe; sigue siendo decisión de Vito.
- **Costo en duración:** con 8000 ms el caso dura ~48–50 min, contra ~24–26 min de una corrida a 4000 o 5000 ms.
- **Toneladas contra `base_p2` pequeño:** ver la tabla de pruebas de E50 (P3 pequeño): mediana 26 125 contra 25 752, Hodges-Lehmann +373 t, **no se detectó diferencia** (p = 0,52).

## 2026-12-14 · E50. Lote P3, parte B: el mediano intercalado (P1, P2, P3 × 5 rondas) y análisis de E47–E50

**[decisión]** Vito pidió no tocar el repo ni la bitácora mientras corría el lote (memoria `no-tocar-repo-durante-lotes`). Por eso todo lo de E49 y E50 se escribe ahora, después de `LOTE COMPLETO` (2026-12-14 01:24:49).

### Corte del lote a las 17:11 y relanzamiento (**[ejecutado]**)

- **Corte:** 2026-12-13 17:11:25, justo después de terminar B1-P1 (P1 mediano `med_r01`, principal, 4000 ms, 82 486 t, revisión OK). El proceso terminó con `EXIT=1`.
- **Causa:** `KeyError: 'hubo_reinicio'` en la línea de resumen del log de `main()`. Usaba `f[...]` con campos propios de P3, y las filas de P1 y P2 no los traen. En la parte A no saltó porque todas las filas eran de P3, y `--simular` no recorre esa línea. Fue un error del script, no de las corridas.
- **Estado al corte:** `pasos_hechos.json` con A y B1-P1; `registro_casos.csv` correcto (6 filas); ninguna corrida a medias; puertos libres; sin Java vivo; árbol limpio en `8304967`.
- **A y B1-P1 corrieron con `8304967`.** La copia del script que los corrió quedó en `corridas/_lote_p3/lote_p3_8304967_A_y_B1-P1.py`, porque el relanzamiento sobrescribe `corridas/_lote_p3/lote_p3.py`.
- **Arreglo:** función `linea_resumen()` con `f.get`. Antes de relanzar se probó, a pedido de Vito, con filas reales: P1 de E47 (5), P2 de E48 (5), P3 de la parte A (5) y B1-P1 (1), 16 filas sin error. Las líneas de P3 salieron idénticas a las del log original. La prueba escribió en una carpeta temporal y el registro del lote quedó intacto (md5).
- Commit `7cfa2b8` (solo `llm/lotes/lote_p3.py`; `src/` sigue igual a `3fe90b9`). `--simular --desde B1-P2`: ningún problema previo.
- **Relanzado** 2026-12-13 17:38:29 con `--desde B1-P2` y el commit `7cfa2b8`. Se perdieron ~27 min y el intercalado se mantuvo (B1-P2 siguió a B1-P1).
- Salidas de los dos lanzamientos y estas notas: `corridas/_lote_p3/notas_sesion/`.

### Mediano: caso por caso (**[ejecutado]**)

Las 25 corridas de B (P1: inicial y con LLM; P2: una; P3: detenida y reiniciada) pasaron la revisión del lote. Todas las finales son válidas, con 0 solapes y `negociacion_completa`.

| ronda | P1 inicial (5000) | P1 con LLM | P2 (cambio en vivo) | P3 (reinicio) |
|---:|---:|---:|---:|---:|
| 1 | 81 586 | 82 486 (4000) | 81 732 (4000, disparo 84,3 s) | 78 586 (4000) |
| 2 | 80 986 | 79 494 (4000) | 80 313 (4000, 86,4 s) | 79 940 (4000) |
| 3 | 80 840 | 85 713 (4000) | 78 667 (4000, 90,4 s) | **93 862** (4000) |
| 4 | 81 286 | **95 970** (4000) | 82 340 (4000, 85,3 s) | 79 713 (4000) |
| 5 | 78 067 | 79 267 (4000) | 81 213 (4000, 83,3 s) | 81 959 (4000) |

- **El LLM recomendó 4000 ms en los 15 casos del mediano**, en 1 intento y sin respaldo, con latencias de 7,6–8,7 s. En el pequeño (E47–E49) eligió 8000 o 4000 en P1 y P2 y siempre 8000 en P3.
- **P2:** disparo a los 83,3–90,4 s con 150 negociaciones vistas; Java aplicó el cambio en vivo en 0,11–0,21 s.
- **P3:** disparo a los 87,3 s; descartado 96,4–96,8 s hasta detener y 96,6–97,0 s hasta relanzar, con 170–174 negociaciones. Las dos formas vuelven a diferir en 0,2 s.
- **P1, con LLM − inicial:** +900, −1 492, +4 873, +14 684 y +1 200 t.
- **Las 5 iniciales de P1** (5000 ms, sin LLM, misma configuración que la base) dan 78 067–81 586: dentro del rango de `base_p2` mediano. La línea base se reproduce.
- **Duración del caso:** P1 ~51 min (dos corridas); P2 ~25,5 min; P3 ~27 min.

### Los dos casos altos: B3-P3 (93 862 t) y B4-P1 (95 970 t) (**[ejecutado]** la lectura de los planes, **[deducido]** la interpretación)

Están ~7–9 DE sobre la media de `base_p2` mediano (80 451, DE 1 780). Se compararon los `resumen_plan.json` de las 30 corridas del mediano de este lote y de `base_p2`:
- **No son un artefacto visible:** son válidos, con 0 solapes, `negociacion_completa`, los mismos 43 camiones con trabajo de 50 y la misma configuración que las demás corridas a 4000 ms. Entre las 20:30 y las 22:56 no se abrió ningún programa nuevo en el PC, aparte de la sesión de Claude Code.
- **La diferencia está en cómo se reparten las palas.** En casi todas las corridas cargan 3 palas: o una pala "grande" (~40 000 t, ~125 cargas: PA04 o PA09) con una de ~27 000 y otras pequeñas (~78–81 mil t), o tres palas de ~27 000 (~81–83 mil t). En los dos casos altos coinciden la pala grande **y** dos más de ~22 000–28 000 t:
  - B3-P3: PA04 41 312, PA08 27 252, PA07 22 460 (en las otras 29 corridas PA07 no pasa de 6 300 t).
  - B4-P1: PA04 40 558, PA02 27 795, PA03 27 017.
  - Eso da 318 y 325 ciclos planificados, contra 269–295 en las demás.
- **Sin LLM no se ha visto:** en 15 corridas del mediano a 5000 ms sin LLM (5 `base_p2`, 5 bases antiguas y las 5 iniciales de P1) el máximo es 84 132 t.
- **Con 4000 ms es 2 de 10** (las 5 de P1 con LLM y las 5 de P3; P2 cambia a 4000 a los ~85 s). Las otras 8 a 4000 ms dan 78 586–85 713.
- **[deducido]** Parece un resultado real del sistema (otra combinación de asignaciones), no un error. Con 2 de 10 no se puede decir si el deadline de 4000 ms lo hace más probable o si es azar. **Duda para Vito:** si se estudia (por ejemplo, más corridas a 4000 ms sin LLM) o se informa como observación.

### Pruebas: cada pipeline contra `base_p2` (**[ejecutado]**)

Script `corridas/_lote_p3/analisis_e49_e50.py` (salidas `.md` y `.json` al lado). Reglas de Vito (2026-12-13):
- comparar contra la **DE** de `base_p2`, no contra el rango;
- con n = 5, escribir "no se detectó diferencia" e informar el tamaño del efecto con su intervalo;
- la prueba formal es cada pipeline contra `base_p2`, con el Mann-Whitney U exacto bilateral de E43 (mismo código, `corridas/_p2/e43_5mas5/analisis.py`, solo biblioteca estándar) y Bonferroni ×3 (tres pipelines por escenario);
- juntar P1 + P2 + P3 es solo descriptivo.

**[decisión]** Tamaño del efecto: Hodges-Lehmann (mediana de las 25 diferencias LLM − base) con su intervalo exacto de la distribución de U. Con 5 + 5 el nivel alcanzable más cercano sobre 95 % es **96,8 %**. Con empates (frecuentes en el pequeño) el nivel es aproximado.

Toneladas descargadas en el turno. P1 = corrida con LLM; P2 y P3 = corrida final.

| escenario | pipeline | mediana | dif. de medias | dif./DE base | HL (LLM − base) | IC 96,8 % | p exacto | p Bonferroni |
|---|---|---:|---:|---:|---:|---|---:|---:|
| pequeño (base 25 752; DE 1 340) | P1 | 25 452 | −300 | −0,22 | −300 | [−2 846, +1 946] | 0,730 | 1,000 |
| | P2 | 25 452 | −449 | −0,34 | 0 | [−2 846, +900] | 0,746 | 1,000 |
| | P3 | 26 125 | +449 | +0,34 | +373 | [−2 173, +2 846] | 0,516 | 1,000 |
| mediano (base 80 321; DE 1 780) | P1 | 82 486 | +4 135 | +2,32 | +2 165 | [−1 873, +15 649] | 0,310 | 0,929 |
| | P2 | 81 213 | +402 | +0,23 | +592 | [−2 473, +3 138] | 0,690 | 1,000 |
| | P3 | 79 940 | +2 361 | +1,33 | +600 | [−3 146, +13 541] | 1,000 | 1,000 |

- **En ningún pipeline ni escenario se detectó diferencia** en toneladas contra `base_p2`.
- En el mediano, las diferencias de medias de P1 (+2,32 DE) y P3 (+1,33 DE) se deben a los dos casos altos. Las medianas y Hodges-Lehmann son mucho menores, y los intervalos son anchos e incluyen el 0.
- **Potencia:** con 5 + 5 el p bilateral exacto mínimo es 2/252 ≈ 0,008 (solo con separación total) y el umbral con Bonferroni es 0,05/3 ≈ 0,017. Solo una diferencia con separación total o casi total sería detectable.
- **Descriptivo, P1 + P2 + P3 juntos (n = 15):** pequeño, mediana 25 752 (igual a la base) y diferencia de medias −100 t (−0,07 DE); mediano, mediana 81 213 y diferencia de medias +2 300 t (+1,29 DE, por los dos casos altos).

### `noche.py` al repo (**[ejecutado]**, en este commit)

- Vito pidió el 2026-12-13, mientras corría el lote, copiar `corridas/_noche/noche.py` a `llm/lotes/` y sumarlo a un commit local.
- **[decisión]** Se hizo recién al terminar el lote: el lote exige el mismo commit y un árbol limpio antes de cada corrida, así que copiarlo antes lo habría detenido. Vito aceptó esperar.
- Es la versión final de E47, con `--retomar-p1` (la que retomó P1 después del reinicio de Windows Update).

### Cierre (**[ejecutado]**)

- `LOTE COMPLETO` a las 01:24:49 del 2026-12-14, `EXIT=0`. 16 pasos en `pasos_hechos.json` y 20 casos en `registro_casos.csv` (5 de A y 15 de B).
- Sin Java vivo, puertos libres, árbol limpio en `7cfa2b8` antes de este commit.
- Con esto quedan 5 casos por pipeline en el pequeño y en el mediano, más `base_p2`: los datos de la comparación principal están completos. El grande sigue para la defensa (E46).

## Pendientes y decisiones abiertas (al 2026-12-14, después de E50)

### Cerrado (solo para referencia)

- **Línea base (E46):** línea base nueva sin LLM con el Java de P2, `base_p2`, 5 + 5 en pequeño y mediano; es el grupo de comparación de P1, P2 y P3. Las 15 corridas base quedan como calibración. El grande queda para la defensa.
- **LLM:** qwen3, elegido en E23 a partir de E21 (tabla en `resultados_llm/comparacion_modelos_v3/comparacion_e17_e21.md`).
- **P1 con una corrida inicial no válida:** se sigue, pero el caso se excluye de la comparación principal y se informa aparte (E25).
- **Latencias:** la URL pasa a `http://127.0.0.1` antes de los experimentos y se informan `total_duration` y la latencia de punta a punta (E35). El tiempo del cliente fuera de la latencia se redujo en E34. Queda 1 s de línea base de la GPU, sin medir con JADE real.
- **P2:** mecanismo de archivo vigilado, sin tocar `ShovelAgent` (E36). Java en E37, Python en E38, P2-4 en E41 (5000 → 8000 aplicado en vivo en 0,2 s, 5 abiertas con el valor viejo y 0 mezcladas).
- **R2 (E40) y control (E42):** resueltos en E43. No hay diferencia detectable en el plan entre el Java antiguo y el de P2 (toneladas p = 0,74; mensajes, ganadores y solapes p ≥ 0,69), y R2 se explica como variación. La única diferencia es la duración (+0,6 min). Aislar si la causa el hilo de `DeadlineEnVivo` queda como trabajo futuro (E44), y todas las condiciones de la tesis usan el mismo Java de P2 con la misma propiedad (E44).
- **Barrido de sensibilidad del deadline:** descartado (E45).
- **Commit y push de E21:** hechos en `4345db7` ("… bitacora E21-E24"), en `origin/llm-piezas-comunes`. Los registros de `resultados_llm/registros_locales/` no se suben (están ignorados).

### Limitaciones aceptadas (E45)

- qwen3 lee "sin propuesta válida" como falta de tiempo (7 de 14 en E21 y en E24, y también en E27 y E30). La v4 sigue vigente.
- qwen3 es muy sensible a la redacción del prompt: una frase que no aplica invierte recomendaciones (E30). Afecta a P1, P2 y P3, porque comparten la plantilla.

### Decide el usuario

- **Etiquetas por confirmar:**
  - las 5 de phi4-mini en `resultados_llm/comparacion_modelos_v3/revision_manual.csv` (filas 15, 19, 20, 22 y 26; las de qwen3 ya se confirmaron en E24);
  - el error de causa marcado en la fila 6 de E21 (E24);
  - las 5 marcadas de E24 en `resultados_llm/comparacion_modelos_v4/revision_manual_e24.csv` (filas 1, 2, 7, 8 y 14).
- **P1, corrida de verificación (E27):** si la justificación de qwen3 cuenta en la revisión manual.
- **P3:**
  - el máximo de reinicios quedó en 1 (E31, configurable);
  - el tiempo descartado se registra de dos formas, hasta la detención y hasta el relanzamiento (E32); desde E49 las dos van en el registro del lote; en E49 y E50 difieren en solo 0,2 s por caso. Cuál se informa lo decide Vito al redactar.
- **P2, corrida con dos deadlines (E37–E38):** cómo se informan indicadores como "llega al deadline". `analisis_cambio` separa por deadline anotado, pero `resumen_logs` usa un solo `deadline_ms`.
- **Disparador:** N = 40 / 150 / 400 (E29). Queda por decidir:
  - ~~si P3 usa la opción A u otra regla de `resultados_llm/calibracion/`~~: **cerrado en E49**, P3 usa la opción A con N = 40 / 150 (Vito lanzó el lote así);
  - qué se le muestra al LLM, que solo ve el arranque. El aviso v5 no funcionó (E30); falta probar otros datos (por ejemplo, solo los tramos recientes) u otra regla de disparo;
  - si se mide la sensibilidad del N al 80 % y al 95 %.
- **Casos altos del mediano (E50):** B3-P3 (93 862 t) y B4-P1 (95 970 t), ambos a 4000 ms, válidos y con un reparto de palas que no aparece sin LLM. Si se estudian (por ejemplo, más corridas a 4000 ms sin LLM) o se informan como observación.
- **Plantilla v5 (E30):** si `llm/plantillas/prompt_deadline_v5.txt` se queda como registro del experimento (lo usa `prueba_aviso_arranque.py`) o se borra.
- **Confirmar que `LLMFalso` no mida el costo por defecto** (E9).
- **Release:** si `empaquetar_release.py` debe incluir `llm/` (**[leído]** `empaquetar_release.py:54`).
- **Campos `llm_*` de `configuracion.json`:** quedan para los pipelines, sin tocar Java **[decisión, duda 25]**.

### Plan experimental por definir

- Repeticiones por escenario y por pipeline. Referencia: un caso de P1 en el escenario pequeño tomó 74 min con 8000 ms (E27), y una corrida a 5000 ms toma unos 24 min (E43).
- ~~Prueba estadística para comparar con y sin LLM~~: **aplicada en E50** (Mann-Whitney U exacto de E43 por pipeline contra `base_p2`, Bonferroni ×3, Hodges-Lehmann con IC 96,8 %). Falta que Vito la confirme para la tesis.
- Segundo baseline: la regla simple de `LLMFalso`. Hoy solo existe el mecanismo `funcion=` **[decisión, duda 22]**.
- Métricas: la principal es `toneladas_descargadas_en_turno` y la validez son 0 solapes por pala (E19). Secundarias: t/h y tiempo de viaje (script pendiente, ver "Hago yo"), la carga de comunicación (mensajes y envíos; `resumen_logs` los cuenta de forma opcional, duda 12) y las dos latencias (E35).
- Las decisiones de esta bitácora son provisorias hasta conversarlas con el profesor guía (E45).

### Hago yo

- **Construir los pipelines en el orden P1 → P3 → P2** (E20), cuando el usuario
  lo pida. **P1: hecho** (E25–E27). **P3: hecho y verificado** (E31–E33). **P2: hecho y verificado** (E36–E41); R2 se explica como variación (E43).
  P2 debe seguir el patrón de `llm/pipelines.py`. El script de tiempo de viaje y t/h quedó fuera del
  encargo de P1.
- **Antes de los experimentos de la tesis:** cambiar la URL de Ollama a
  `http://127.0.0.1:11434` (defectos de `cliente_llm`, `comparar_modelos`
  y `pipeline_p1`) y mostrar las dos latencias en las tablas (E35).
- **Script de evaluación de tiempo de viaje de la flota y t/h** desde
  `plan_inicial.csv` (definición aprobada en E19; no implementado).
- ~~**Al construir P3:** si el LLM devuelve exactamente el deadline vigente,
  no se reinicia~~: **hecho en E32** (`sin_reinicio`).
- **Medir la contención con JADE**: el modelo elegido respondiendo mientras
  corre una negociación (`pid_java`). Primera medición real en E33: CPU de
  Java 2,2 % promedio (máx. 28,5 % de un núcleo) durante 11,4 s. Es una sola
  medición.
- Sin probar en el cliente: `think`, porque ningún finalista lo usa (el resto del cliente contra Ollama real funciona desde E16 y E17).

**No probado todavía** (**[deducido]** que funciona, sin comprobarlo):

- ~~El monitor en vivo con JADE real y la lectura del CSV mientras Java lo
  escribe en Windows~~: **comprobados en E33**.
- Una corrida que cruce un cambio de horario (afectaría el cálculo del
  desfase de la captura, E5).

### Trabajo futuro

- **Hilo de `DeadlineEnVivo` (E44):** confirmar que el hilo de `DeadlineEnVivo` causa la pequeña variación de duración de la negociación vista en E43 (+0,6 min, ~2,5 %, sin efecto detectable en el plan). Diseño: 5 + 5 del Java de P2 con y sin `-Dtds.archivoDeadline`, ~4 h. No bloquea nada mientras todas las condiciones usen el mismo Java y la misma propiedad.

### Otras notas

- La prueba de equivalencia con `negociacion_inicial.csv` supone que la zona
  horaria del PC que la corre es la misma de las corridas (Chile).
- La calibración describe solo las corridas con `DEADLINE_MS` = 5000. Con
  otro deadline, la fase inicial y las tasas pueden ser distintas.
  **[deducido]** No se ha medido.
