# Bitácora de la línea Gemini (rama `llm-gemini`)

Registro cronológico de la línea que repite los experimentos de TDS-MARL con **Gemini en Vertex AI** como LLM, en una VM de Google Cloud. Mismas etiquetas que `llm/BITACORA.md`: **[ejecutado]**, **[leído]**, **[decisión]** (del usuario, salvo que diga "mía") y **[deducido]**.

## Cabecera

- **Propósito.** Repetir en la VM las condiciones de la tesis (línea base sin LLM, P1, P2 y P3) con `gemini-3.5-flash-lite` como LLM en vez de qwen3. Es una línea **nueva y separada**.
- **De dónde parte.** Rama `llm-p2` en `386da72`. El último registro de la línea qwen3 es **E50** (`llm/BITACORA.md`). Esa línea es la entrega del 16-12 y **no se toca**: `llm/BITACORA.md` no se modifica y sus resultados no se mezclan con los de aquí.
- **VM.** `tds-marl-vm`, zona `us-central1-b`, proyecto `project-b8a98070-a144-4d83-80f`. n4-standard-4 (4 vCPU Intel Xeon Platinum 8581C, 16 GB de RAM), Ubuntu 24.04.5 LTS, disco de 50 GB. Autenticación por ADC con la cuenta de servicio de Compute (rol `aiplatform.user`, scope `cloud-platform`). Sin claves de API: están bloqueadas por política. La VM se creó como `instance-20261214-184811`; el usuario le cambió el nombre.
- **Modelo.** `gemini-3.5-flash-lite`, location `global`, `thinking_level` = `minimal`, SDK `google-genai` con `vertexai=True`. Se usa la versión fija, sin alias `latest`.
- **Precio** (Standard, endpoint global, USD por 1 M de tokens, leído el 2026-12-14 en https://cloud.google.com/model-garden/pricing, sección "Gemini 3"): entrada **0,30**, entrada en caché 0,03 y salida **2,50**. El thinking se cobra como salida ("Text output (response and reasoning)"). No hay recargo por contexto largo. El costo se cobra a la tarjeta.
- **Limitaciones.**
  1. **Temperatura fija en 1,0.** El modelo ignora `temperature`, `top_p` y `top_k`, y usa 1,0, 0,95 y 64. La línea qwen3 usó temperatura 0. Por eso las respuestas tienen variabilidad propia del muestreo, que no existe en qwen3, y la comparación entre líneas debe decirlo.
  2. **Retiro del modelo** el 21-07-2027 "o después" (página de versiones de modelos). Los resultados de esta línea no se podrán reproducir después de esa fecha.
  3. **Hardware distinto al del PC.** El PC es Windows con GTX 1660 Ti (`llm/BITACORA.md`, E0) y la VM es Linux con 4 vCPU, sin GPU. Las duraciones y las toneladas de JADE pueden diferir por la máquina. Por eso hay una base propia en la VM (regla siguiente).
  4. La documentación no dice si `gemini-3.5-flash-lite` es una versión congelada o un alias que se actualiza. Es el único ID publicado: no hay `-001` ni IDs con fecha. Por eso se registra el `model_version` de cada respuesta.
- **Regla.** Todas las condiciones (**base, P1, P2 y P3**) se repiten en la VM y **no se mezclan** con las del PC. Ninguna comparación de esta línea usa corridas del PC.
- **Numeración.** Entradas G0, G1, … G0 es la preparación. Las pruebas exploratorias se nombran por lo que miden (tabla "Nombres de las pruebas").

---

## Nombres de las pruebas

Desde el 2026-12-17 las pruebas se nombran por lo que miden, no por código. Regla: `base_` = sin LLM; `diag_` = LLM offline; `p1_`, `p2_`, `p3_` = pipelines. Sufijo: `_flashlite` = `gemini-3.5-flash-lite`; `_qwen3` = `qwen3:4b-instruct-2507-q4_K_M`. En los títulos el código anterior queda una vez entre paréntesis ("antes base_5ms"), porque los archivos, carpetas y resultados lo conservan (`corridas/_x7_5ms/`, `x7_lote.py`, `resultados_gemini/x6_mediano/`, etc.) y no se renombran. En el texto se reemplazó el código por el nombre.

| Código | Nombre | Qué mide | Modelo |
|---|---|---|---|
| Lote Gemini (G0-G4) | `pipelines_lote_flashlite` | Base sin LLM, P1, P2 y P3 desde 5000 ms, pequeño y mediano | gemini-3.5-flash-lite (las bases, sin LLM) |
| E46-E50 | `pipelines_lote_qwen3` | Lo mismo con qwen3: base (E46), P1 (E47), P2 (E48) y P3 (E49) en el pequeño, y los tres en el mediano (E50) | qwen3 (E46, sin LLM) |
| E30 | `diag_aviso_arranque_qwen3` | Si avisar que el resumen es parcial cambia la recomendación (v4 contra v5) | qwen3 |
| base_2001 | `base_2001` | Plan y duración a 2001 ms, pequeño | sin LLM |
| base_2001_mediano | `base_2001_mediano` | Plan y duración a 2001 ms, mediano | sin LLM |
| base_15000 | `base_15000` | Plan y duración a 15000 ms, el máximo del LLM, pequeño | sin LLM |
| diag_csv_vs_resumen_flashlite | `diag_csv_vs_resumen_flashlite` | Diagnóstico con CSV contra resumen, en cuatro cortes | gemini-3.5-flash-lite |
| diag_con_reglas_flashlite | `diag_con_reglas_flashlite` | Si agregar reglas nuestras al prompt mejora la recomendación | gemini-3.5-flash-lite |
| diag_sin_mantener_flashlite | `diag_sin_mantener_flashlite` | Lo mismo sin la regla "mantén 2001", con corridas a 3000 y 4000 ms | gemini-3.5-flash-lite |
| base_2001_vs_5000 | `base_2001_vs_5000` | 2001 contra 5000 ms: duración y toneladas, pequeño y mediano | sin LLM |
| base_5ms | `base_5ms` | Qué pasa con un deadline absurdo de 5 ms, pequeño | sin LLM |
| ajuste_codigo_rango_libre | `ajuste_codigo_rango_libre` | No es una corrida: cambios de código para aceptar de 1 a 15000 ms | sin LLM |
| diag_5ms_sin_pista_flashlite | `diag_5ms_sin_pista_flashlite` | Si el LLM detecta solo el deadline de 5 ms (corrida: 18 llamadas) | gemini-3.5-flash-lite |
| diag_5ms_tiempo_respuesta_flashlite | `diag_5ms_tiempo_respuesta_flashlite` | Lo mismo, con el tiempo de respuesta de los camiones en el resumen (18 llamadas) | gemini-3.5-flash-lite |
| (sin código) | `base_1200`, `base_1500` | Si bajar de 2001 da el mismo plan: 1200 ms (VM A) y 1500 ms (VM B), pequeño, 1 corrida cada una | sin LLM |

## 2026-12-14 · G0. Preparación de la VM y del cliente Gemini (sin corridas)

**[decisión]** Encargo del usuario del 14-12: dejar la VM lista para correr la línea Gemini **sin lanzar corridas, lotes ni piloto**. Instrucciones: no tocar Java sin preguntar, hacer commits locales sin push y detener la VM al terminar.

### Equipo local

- **[ejecutado]** En el PC se instaló Google Cloud SDK 595.0.0 con winget. El usuario inició sesión con `gcloud auth login` en el navegador. Proyecto por defecto: `project-b8a98070-a144-4d83-80f`.
- **[ejecutado]** Al revisar las VMs, el nombre era `tds-marl-vm`, no el indicado, y la VM estaba **encendida**, no detenida. Se paró y se preguntó. El usuario confirmó que es la misma máquina, que le cambió el nombre y que la encendió al editar los permisos.

### Estado inicial de la VM (antes de instalar nada)

Medido el 2026-12-14 a las 23:11 UTC, a 3 h 57 min del arranque:

| | |
|---|---|
| SO / kernel | Ubuntu 24.04.5 LTS · Linux 7.0.0-1021-gcp x86_64 |
| CPU (`lscpu`) | Intel Xeon Platinum 8581C @ 2,10 GHz; 4 vCPU = 1 socket × 2 núcleos × 2 hilos; KVM; L2 4 MiB, L3 260 MiB; AVX-512 y AMX |
| RAM | 15 GiB (15.984,6 MiB): 566 MiB usados, 15 GiB disponibles, sin swap |
| Disco `/` | 48 GB: 2,5 GB usados, **45 GB libres** (6 %) |
| Carga | load average 0,00 / 0,00 / 0,00; CPU 99,8 % ociosa (`top`, 2 muestras de 5 s) |
| Ya instalado | Python 3.12.3, git y tmux; **sin Java** |

- **Procesos:** ningún proceso consumía CPU de forma sostenida. Los que más tiempo de CPU acumulaban eran `google_guest_agent` (8 s en ~4 h), `guest_telemetry` (5 s), `google_osconfig`, `multipathd`, `snapd` y `systemd`. Todos se mantienen en 0,0 %.
- **Servicios activos (21):** chrony, cron, dbus, getty, google-guest-agent y su gestor de plugins, google-osconfig-agent, multipathd, networkd-dispatcher, polkit, rsyslog, serial-getty, snapd, ssh, systemd (journald, logind, networkd, resolved, udevd), unattended-upgrades y la sesión del usuario.
- **Temporizadores que pueden interferir de forma intermitente (no constante)** **[deducido]:** `apt-daily.timer` y `apt-daily-upgrade.timer`, que con `unattended-upgrades` descargan e instalan actualizaciones (CPU y disco durante unos minutos, una o dos veces al día). También `sysstat-collect` cada 10 min (despreciable), `man-db`, `update-notifier-download`, `motd-news` y, cada semana, `fstrim` y `e2scrub_all`. En G0 no se desactivó nada en la VM. **[decisión, 14-12]** El lanzador deshabilita los tres primeros solo mientras dura cada lote (ver "Cómo se correrán los lotes").

### Instalación

- **[leído]** El repositorio pide: JDK 8 o superior con `javac`, porque el código se compila con `--release 8` (`COMO_CORRER.md`, §1). En Ubuntu, el README indica `openjdk-21-jdk` y Maven. Python 3 con la biblioteca estándar, y `psutil` opcional. En Linux, Java necesita `DISPLAY` ("Entorno gráfico", `COMO_CORRER.md`), y la VM no tiene pantalla. En el PC se usaron Java 21.0.12.1, Maven 3.10.1, Python 3.12.10 y psutil 7.2.2 (E0).
- **[ejecutado]** Se instaló con apt: `openjdk-21-jdk` (**21.0.13.1**), `maven` (**3.8.7**, la versión de Ubuntu 24.04), `xvfb` (pantalla virtual para `DISPLAY`) y `python3-venv`. tmux 3.4 ya venía instalado. Python: el del sistema, **3.12.3**.
- **[ejecutado]** Se creó el venv `~/venv-gemini` con `google-genai` 3.9.0, google-auth 2.63.6 y **psutil 7.2.2**, la misma versión del PC. `google-genai` es la única dependencia que no es de la biblioteca estándar. Su import es diferido, así que Ollama y el LLM falso funcionan sin ella.
- **[ejecutado]** Se clonó `github.com/VJaraC/TDS-MARL`, rama `llm-p2`, en `~/TDS-MARL`. **HEAD = `386da72`**. Se creó la rama local **`llm-gemini`** desde ahí.
- **[ejecutado]** `git diff 3fe90b9 386da72 -- src` sale vacío: el Java es el mismo de `base_p2` (regla de E44).

### Modelo: disponibilidad, estado y precio

- **[ejecutado]** Desde la VM, con ADC, `models.get("gemini-3.5-flash-lite")` en `global` devuelve `publishers/google/models/gemini-3.5-flash-lite`, versión `default`. Las respuestas traen `model_version = "gemini-3.5-flash-lite"`.
- **[leído]** Documentación oficial (docs.cloud.google.com, 14-12; las URLs de cloud.google.com/vertex-ai redirigen allí):
  - **GA**, publicado el 21-07-2026 y con retiro el 21-07-2027 "o después" (las fechas de retiro "won't be moved to an earlier date"). Páginas: `gemini/platform/models/gemini/3-5-flash-lite`, guía `gemini-3-5-flash-lite` y `vertex-ai/generative-ai/docs/learn/model-versions`.
  - Disponible en `global`, `us`, `eu` y `asia-south1`. `global` no garantiza residencia de datos.
  - Niveles de thinking: `MINIMAL` (por defecto), `LOW`, `MEDIUM` y `HIGH`. `minimal` usa "the fewest possible tokens for thinking"; la documentación no dice que lo apague. Usar a la vez `thinking_budget` y `thinking_level` da error 400.
  - La temperatura es fija (ver la cabecera). `seed` sí se admite.
  - Precios: ver la cabecera. Batch/Flex en global: 0,15 entrada y 1,25 salida. No se usa.

### Cliente Gemini (`llm/cliente_llm.py`)

- **[ejecutado]** Se agregó `ClienteGemini` junto a `ClienteOllama`, sobre la misma base `ClienteLLM`. Comparte el **mismo prompt** (plantilla vigente `prompt_deadline.txt`, **v4**), la **misma validación** (entero en **[2001, 15000]** ms) y los **mismos 3 intentos**, con el mismo texto de reintento.
  - SDK `google-genai` con `vertexai=True`, proyecto y location `global`, autenticación ADC.
  - Salida JSON con el mismo esquema que Ollama (`response_json_schema`). `thinking_level` es configurable, con defecto `minimal`.
  - **La temperatura no se envía.** Cada llamada deja en `llm_avisos` que es fija en 1,0, y `llm_temperatura` queda en `null`.
  - **Versión fija.** Se rechaza un modelo con `latest` o con forma de nombre de Ollama (`:` o `/`). Si el `model_version` de la respuesta difiere del modelo pedido, queda un aviso.
  - **Si la API falla, se detiene.** Esto cubre red, HTTP (incluidos 429 de cuota y 5xx) y tiempo agotado. Los reintentos internos del SDK están desactivados (`HttpRetryOptions(attempts=1)`) y el timeout por intento es `timeout_s`. La falla lanza `ErrorAPILLM`, una subclase de `RuntimeError`. `recomendar()` deja de medir, registra la llamada fallida (`llm_error_api`, `llm_detenido: true`) y vuelve a lanzar la excepción. **No se usa el respaldo.** Los `main` de P1, P2 y P3 la reciben como error y devuelven 2.
  - **Respuestas inválidas** (JSON mal formado o fuera de rango): siguen igual que con Ollama, con hasta 3 intentos y después el respaldo (se mantiene el deadline vigente). **[decisión, 14-12, confirmada por el usuario]** Se usa el mismo camino de la línea qwen3 y **se registra cada uso del respaldo**: en la llamada (`llm_uso_respaldo`, `llm_motivo_respaldo` y `llm_rechazos_por_motivo`), en `registro_casos.csv` del lote y en `corridas/_lote_gemini/respaldos.csv`, con una fila por uso (ver "Cómo se correrán los lotes").
  - **Registro de cada intento** (bajo la clave `ollama`, por compatibilidad con los agregadores): `model_version`, `response_id`, `create_time`, `finish_reason`, tokens de entrada, salida, thinking, caché y total, latencia de la API y costo estimado en USD.
  - **Registro de cada llamada:** `llm_modelo`, `llm_modelo_version_respuesta`, `llm_fecha_utc`, `llm_latencia_ms`, `llm_tokens_prompt_total`, `llm_tokens_generados_total`, `llm_tokens_thinking_total`, `llm_costo_usd_estimado`, `llm_tarifa` (precio y fuente) y `llm_modelo_detalles` (proyecto, location, thinking_level, versión del SDK, reintentos del SDK = 0).
  - **Semilla.** Se envía `seed = 42`, el mismo valor de la línea qwen3, porque el modelo lo admite. **[decisión, 14-12, confirmada por el usuario]** Con temperatura 1,0, la semilla no garantiza respuestas idénticas.
- **[ejecutado]** Selección por configuración: P1, P2 y P3 aceptan `"proveedor": "ollama" | "gemini"` (defecto `ollama`, así que el comportamiento anterior no cambia), además de `proyecto_gcp` (o la variable `GOOGLE_CLOUD_PROJECT`), `ubicacion` y `thinking_level`.
  - Con `gemini`, las claves propias de Ollama (`url`, `temperatura`, `keep_alive`, `num_ctx`) quedan en `null` y no hay precalentamiento.
  - Antes del primer caso se comprueba que el modelo responde (`models.get`).
  - También en `python -m llm.cliente_llm probar --proveedor gemini --modelo …`.
- **[ejecutado]** `llm/pipelines.py`: si una excepción (por ejemplo `ErrorAPILLM` en P2 o P3) sale mientras JADE corre, **se termina la JVM** antes de propagarla. Antes solo se hacía con Ctrl-C.
- **No se tocó Java.**

### Pruebas automáticas

- **[ejecutado]** `pruebas/correr_pruebas.py` con el `python3` **del sistema** dio 7 fallas en `test_pipelines` (`LanzadorVivo` ×4, P2/P3 `puertos_ocupados`, P3 `test_reinicio`). Las mismas 7 aparecen **en `386da72` sin cambios**. La causa: sin psutil ni netstat, `puertos_ocupados()` devuelve `None` y no se pueden revisar los puertos de JADE.
- **[ejecutado]** Con el Python de `~/venv-gemini`, que tiene psutil, **todo pasa**:
  - verificación del código original OK;
  - `test_correr_lote` 38 OK;
  - `test_interfaz` 19 omitidas (sin tkinter);
  - `test_llm` 94 OK (6 omitidas);
  - `test_pipelines` 48 OK;
  - `test_estadisticas` 36 OK, después de que `mvn compile` descargara jgrapht.
- **[decisión mía]** **En la VM, todo se corre con `~/venv-gemini/bin/python`.** El lote lo comprueba.

### Llamadas de prueba (sin simulación)

- **[ejecutado]** `python -m llm.prueba_gemini --salida resultados_gemini/G0_prueba_llamadas`: 4 llamadas sueltas con resúmenes **reales**. Son los de `resultados_llm/ejemplos_resumen/` (corridas base del PC, `version_resumen` 3, deadline vigente 5000): tres cortados al 25 %, como los ve P2/P3, y uno completo, como P1. No se usó JADE. Registro completo en `resultados_gemini/G0_prueba_llamadas/llm_registro.json`.

| Resumen | Recomendación (ms) | Intentos | Tokens entrada / salida / thinking | Latencia (ms) | Costo estimado (USD) |
|---|---|---|---|---|---|
| pequeño 25 % | 5000 | 1 | 1475 / 102 / null | 1073 | 0,000698 |
| mediano 25 % | 3500 | 1 | 1655 / 97 / null | 966 | 0,000739 |
| grande 25 % | 3000 | 1 | 1839 / 103 / null | 1068 | 0,000809 |
| pequeño completo | 3000 | 1 | 1527 / 110 / null | 949 | 0,000733 |

- Todas las respuestas fueron válidas al primer intento, con `model_version = gemini-3.5-flash-lite`. **Total estimado: USD 0,00298.**
- Con `minimal`, la API **no informa** `thoughts_token_count`, así que el campo queda en `null`. **[deducido]** No hubo tokens de thinking facturables en estas llamadas.
- Justificaciones resumidas: en el pequeño al 25 % mantiene 5000 porque el cuello de botella son las propuestas inválidas, no el tiempo. En los demás casos baja el deadline por la duración mediana (~3,5–4,0 s) y el bajo porcentaje que llega al límite.
- **[ejecutado]** Prueba de la detención: con un modelo inexistente, `ErrorAPILLM` `http_404` detiene la llamada (sin respaldo) y no consume tokens. También se rechazan `gemini-latest` y `qwen3:4b`.

### Java: compilación y prueba de humo

- **[ejecutado]** `mvn compile` OK (descarga `jgrapht-core-1.0.1` en `~/.m2`). `javac --release 8` de `src/*.java` a una carpeta temporal, como `correr_lote`: OK.
- **[ejecutado]** Prueba de humo (**no es una corrida**): `xvfb-run` con `java -Dtds.etiqueta=humo_g0 -Dtds.escenario=pequeno -Dtds.sinDialogo=true -Dtds.sinVentana=true -Dtds.topeNegociacionMin=null` durante 30 s, terminado con `timeout` (código 124).
  - Arrancó: el log trae la línea `[ConfiguracionCorrida]` y cerró 27 negociaciones en 30 s.
  - Al detenerlo no quedó ningún proceso Java y los puertos 1099/7778 quedaron libres.
  - Se borró todo lo que generó: `corridas/humo_g0`, CSV, `snapshots/`, `APDescription.txt` y `MTPs-Main-Container.txt`.

### Cómo se correrán los lotes (preparado, NO lanzado)

- **[ejecutado]** `llm/lotes/lote_gemini.py`, adaptado de `lote_p3.py`.
  - Lee un plan JSON con pasos `base`, `P1`, `P2` y `P3`. En los pasos con LLM fija `proveedor gemini`, `gemini-3.5-flash-lite`, `global` y `minimal`.
  - **Antes de lanzar** comprueba:
    - rama `llm-gemini`, árbol limpio y `src` igual a `3fe90b9`;
    - rango [2001, 15000], 3 intentos y plantilla v4;
    - N = 40 / 150 y máximo 1 reinicio;
    - `GOOGLE_CLOUD_PROJECT`, `DISPLAY` y psutil;
    - que Gemini responde.
  - **Antes de cada corrida:** que no haya casos con falla, que Gemini responda, que el commit y el árbol no hayan cambiado, y que el **gasto estimado acumulado** sea menor que `costo_maximo_usd` del plan.
  - **Después de cada corrida:** la misma revisión de E49-E50 (`configuracion.json`, el log con `[DeadlineEnVivo] vigilando` y, al detener, los puertos libres).
  - Todas las corridas llevan `-Dtds.archivoDeadline`, incluida la base (regla de E44).
  - **Ante cualquier falla** (incluida una falla de la API) crea `DETENER` y **el lote se detiene** con código distinto de 0.
  - Pausa: `corridas/_lote_gemini/PAUSAR`. Para retomar: `--desde <paso>`.
  - **Usos del respaldo:** después de cada paso (y si un paso termina con error), el lote escribe `corridas/_lote_gemini/respaldos.csv` a partir de los `llm_registro.json`. Hay una fila por uso, con paso, pipeline, caso, disparo, fecha, deadline vigente y aplicado, intentos, rechazos por motivo y motivo. También deja en `lote.log` una línea `RESPALDO …` por uso y el conteo del paso y del lote. Las fallas de la API no aparecen ahí: detienen el lote.
- **[ejecutado]** `llm/lotes/lanzar_lote_vm.sh <plan.json>`, que se corre **dentro de la VM**:
  1. hace la comprobación previa con `--simular` (si falla, no lanza ni apaga);
  2. abre la sesión **tmux** `lote`, con el lote bajo `xvfb-run` y el Python del venv; la salida va a `corridas/_lote_gemini/consola.log`;
  3. **[decisión, 14-12]** antes del lote, **detiene y deshabilita** `apt-daily.timer`, `apt-daily-upgrade.timer` y `unattended-upgrades` (`systemctl stop` y `disable`), para que las actualizaciones automáticas no metan CPU ni disco intermitentes durante las corridas.
     - Si `apt-daily.service` o `apt-daily-upgrade.service` ya estaban en curso, espera a que terminen, sin cortarlos a medias.
     - Si siguen corriendo después de 20 min, no lanza el lote (código 5), pero igual reactiva y apaga.
  4. al terminar, bien o mal, y **antes del shutdown**, los **reactiva** (`systemctl enable --now`). El estado (`is-enabled`) queda anotado antes y después en `consola.log`;
  5. luego escribe `corridas/_lote_gemini/FIN` y ejecuta **`sudo shutdown -h now`** (salvo con `--sin-apagar`, que igual reactiva).
- **[ejecutado]** `llm/lotes/plan_gemini_ejemplo.json` es un **ejemplo no decidido** que replica la estructura de E46-E50 (base pequeño y mediano; P1, P2 y P3 pequeño; mediano intercalado), con tope de gasto de USD 1. **El plan real lo fija el usuario.**
- Para lanzar (cuando el usuario lo decida), desde el PC:

  ```
  gcloud compute instances start tds-marl-vm --zone us-central1-b
  gcloud compute ssh tds-marl-vm --zone us-central1-b
  cd ~/TDS-MARL && git status && bash llm/lotes/lanzar_lote_vm.sh <plan.json>
  ```

  Seguimiento: `tmux attach -t lote` (para salir sin cortar el lote: Ctrl-b d).

### Pendiente (decisiones del usuario)

1. ~~`seed = 42` y respaldo ante respuestas inválidas~~: **confirmados por el usuario (14-12)**, con registro de cada uso del respaldo.
2. ~~Actualizaciones automáticas durante los lotes~~: **decidido (14-12)**. El lanzador las detiene y deshabilita antes del lote y las reactiva al terminar, antes del shutdown.
3. El plan del lote (condiciones, escenarios, número de casos y orden) y el tope de gasto.
4. Piloto: no lanzado.

### Estado al cerrar G0

- Commits locales en `llm-gemini`, **sin push**.
- La VM quedó **detenida** (`gcloud compute instances stop`).
- Costo de Gemini en G0: USD 0,003 estimado (4 llamadas).

---

## 2026-12-15 · G1. Piloto de la línea base sin LLM en la VM (5 corridas, P, M, P, M, P)

**[decisión]** Encargo del usuario del 14-12: piloto **solo con la línea base sin LLM**, 5 corridas intercaladas pequeño, mediano, pequeño, mediano, pequeño, en las mismas condiciones que `base_p2` y sin push. Objetivos: ver si la máquina cambia los resultados, medir el steal de CPU y el tiempo por corrida, y estimar el lote real. Los cambios se editan en el repo normal (por un worktree), con commit, y llegan a la VM por bundle.

**[deducido]** La regla de la cabecera ("ninguna comparación de esta línea usa corridas del PC") se refiere a comparar **condiciones**. Este piloto compara la **máquina**, con la misma condición (base) a cada lado, y por eso usa `base_p2` del PC a propósito.

### Preparación

- **[ejecutado]** El repo normal (`C:\Users\Vito\Documents\TDS-MARL`) sigue en la rama `llm-p2`. Para no cambiarla se creó el worktree `C:\Users\Vito\Documents\TDS-MARL-llm-gemini` con la rama `llm-gemini`, y ahí se hizo el commit **`6cdb270`**:
  - `llm/lotes/plan_piloto_base.json`: 5 pasos `base`, 1 repetición cada uno, deadline 5000 ms, tope de gasto USD 0,05;
  - registro de CPU en el lanzador: `vmstat -t 30` y `mpstat 30` durante todo el lote, en `corridas/_lote_gemini/cpu_vmstat.log` y `cpu_mpstat.log`;
  - en la base, el mismo seguro de 120 min por corrida que usó `base_p2`.
- **[ejecutado]** En la VM, antes del bundle: rama `llm-gemini`, HEAD `fda5de8`, árbol limpio. El bundle se aplicó con `git merge --ff-only` (fast-forward a `6cdb270`).
- **[ejecutado]** Condiciones iguales a `base_p2`: `src/` igual a `3fe90b9` (lo comprueba el lote), sin cambios en Java ni en `schedules.csv`, semilla 42 (constante `SEMILLA_ALEATORIA = 42L` del Java, no es un `-D`), `usar_plan_inicial_fijo = false`, `metodo_rescheduling = NINGUNO`, `deadline_cambios = []` (los cuatro según `configuracion.json` de cada corrida).
- **[ejecutado]** Comando de la primera corrida comparado con `base_p2_pequeno_r01`:

  | | base_p2 (PC) | Piloto (VM) |
  |---|---|---|
  | `-Dtds.etiqueta` | `base_p2_pequeno_r01` | `gbase_pequeno_piloto1_c01_r01` |
  | `-Dfile.encoding=UTF-8`, `-Dtds.escenario=datosShovelTrucksPequeno.owl`, `-Dtds.deadlineMs=5000`, `-Dtds.topeNegociacionMin=null`, `-Dtds.sinDialogo=true`, `-Dtds.sinVentana=true` | iguales | iguales, en el mismo orden |
  | `-Dtds.archivoDeadline` (activa el hilo; nunca se escribe) | `C:\…\corridas\_base_p2\deadline_en_vivo_NUNCA_SE_ESCRIBE.txt` | `/home/Vito/TDS-MARL/corridas/_lote_gemini/deadline_en_vivo_NUNCA_SE_ESCRIBE.txt` |
  | `-cp` | `bin;lib\jade.jar;jgrapht-core-1.0.1.jar` (Windows) | lo mismo con rutas Linux y `:` |
  | Máquina | Windows, Java 21.0.12.1 | Linux con Xvfb, Java 21.0.13.1 |

- **[ejecutado] Diferencia de Java.** La VM usa **OpenJDK 21.0.13.1** y el PC usó **21.0.12.1** (campo `java_version` de `configuracion.json` en las 5 corridas de la VM y en las 10 de `base_p2`). Es la misma versión mayor (21), con una actualización de parche de diferencia, y el código de `src/` es el mismo. **[deducido]** Esta diferencia queda mezclada con la de la máquina: el piloto no puede separar el efecto del Java del efecto del sistema operativo o del hardware.

### Ejecución

- **[ejecutado]** Lanzado con `llm/lotes/lanzar_lote_vm.sh llm/lotes/plan_piloto_base.json` el **15-12 a las 00:04:20 UTC** (sesión tmux `lote`). El lanzador dejó `apt-daily.timer`, `apt-daily-upgrade.timer` y `unattended-upgrades` en `disabled` (verificado) y los volvió a `enabled` a las 02:08:42 (verificado al encender la VM después).
- **[ejecutado]** `LOTE COMPLETO` a las **02:08:41 UTC**; `FIN` = `codigo 0`; apagado automático a las 02:09. 0 usos del respaldo y gasto en Gemini USD 0 (la base no llama al LLM). Sin incidentes.
- **[ejecutado]** Durante el lote el usuario preguntó si convenía pasar a n4-standard-8. **[deducido]** No: la CPU estuvo ~98 % ociosa y la duración la marcan las esperas del deadline, no el cálculo.
- **[ejecutado]** A las 02:21 UTC se encendió la VM solo para revisar `FIN` y copiar los resultados (`g1_resultados.tgz`, SHA-256 `9b73efeb…fe87d`, igual en la VM y en el PC) y se detuvo de nuevo (`TERMINATED`, 02:23:48 UTC).

### Validación de cada corrida

**[ejecutado]** `llm/lotes/analisis_piloto_g1.py` (solo biblioteca estándar) revisa en cada corrida: estado OK, `corrida_valida`, `motivo_fin_negociacion = negociacion_completa`, solapes por pala, configuración, advertencias y control cruzado de mensajes, y que el comando tenga `-Dtds.archivoDeadline`.

| Corrida | Paso | Estado | Motivo | Solapes (todas las palas) | t en el turno | Ganadores | Mensajes | Negociación (min) | Total (min) |
|---|---|---|---|---|---:|---:|---:|---:|---:|
| gbase_pequeno_piloto1_c01_r01 | piloto1-P | OK, válida | negociacion_completa | 0 | 27 998 | 96 | 45 791 | 23,48 | 23,55 |
| gbase_mediano_piloto2_c01_r01 | piloto2-M | OK, válida | negociacion_completa | 0 | 77 548 | 266 | 333 067 | 25,82 | 25,90 |
| gbase_pequeno_piloto3_c01_r01 | piloto3-P | OK, válida | negociacion_completa | 0 | 24 852 | 82 | 48 970 | 24,58 | 24,65 |
| gbase_mediano_piloto4_c01_r01 | piloto4-M | OK, válida | negociacion_completa | 0 | 77 013 | 264 | 317 182 | 25,72 | 25,80 |
| gbase_pequeno_piloto5_c01_r01 | piloto5-P | OK, válida | negociacion_completa | 0 | 25 752 | 88 | 45 413 | 24,11 | 24,19 |

Las 5 son válidas, con **0 solapes en cada pala** y sin advertencias. Las 10 de `base_p2` (pequeño y mediano) pasan la misma revisión.

### Comparación con base_p2 (PC) por escenario

**[ejecutado]** Mann-Whitney U **exacto**, bilateral, con rangos promedio para empates (igual que E43). Bonferroni sobre **10 pruebas** (5 métricas × 2 escenarios). Efecto: diferencia de medianas (VM − PC), también en unidades de la DE muestral de `base_p2`, y estimador de Hodges-Lehmann (HL) con su intervalo exacto. Mediana [mín..máx] y DE.

**Advertencia.** Con 3 + 5 y 2 + 5 corridas esto es **solo una señal**. El p más chico que se puede obtener es 2/56 = 0,036 en pequeño y 2/21 = 0,095 en mediano. Con Bonferroni (α = 0,05/10 = 0,005) **ninguna diferencia podía salir significativa**, por grande que fuera. Por la misma razón el intervalo de HL solo alcanza una confianza de 96,4 % en pequeño y 90,5 % en mediano.

**Pequeño** (VM n = 3; PC n = 5)

| Métrica | VM | PC (base_p2) | VM − PC (en DE del PC) | HL [IC 96,4 %] | p | p Bonferroni |
|---|---|---|---|---|---:|---:|
| t descargadas en el turno | 25 752 [24 852..27 998], DE 1 620 | 25 752 [24 852..28 298], DE 1 340 | 0 (0,00) | 0 [−3 446..3 146] | 0,964 | 1 |
| mensajes | 45 791 [45 413..48 970], DE 1 954 | 45 962 [45 475..48 586], DE 1 241 | −171 (−0,14) | −62 [−3 173..3 495] | 0,786 | 1 |
| negociaciones con ganador | 88 [82..96], DE 7,0 | 88 [82..97], DE 5,5 | 0 (0,00) | 0 [−15..14] | 0,964 | 1 |
| duración de la negociación (min) | 24,11 [23,48..24,58], DE 0,55 | 24,14 [23,43..24,69], DE 0,45 | −0,03 (−0,07) | −0,03 [−1,22..1,14] | 1,000 | 1 |
| duración total de la corrida (min) | 24,19 [23,55..24,65], DE 0,55 | 24,31 [23,59..24,86], DE 0,46 | −0,12 (−0,27) | −0,12 [−1,31..1,06] | 0,571 | 1 |

**Mediano** (VM n = 2; PC n = 5)

| Métrica | VM | PC (base_p2) | VM − PC (en DE del PC) | HL [IC 90,5 %] | p | p Bonferroni |
|---|---|---|---|---|---:|---:|
| t descargadas en el turno | 77 281 [77 013..77 548], DE 378 | 80 321 [78 594..83 086], DE 1 780 | −3 041 (−1,71) | −3 041 [−6 073..−1 046] | 0,095 | 0,952 |
| mensajes | 325 125 [317 182..333 067], DE 11 232 | 315 706 [314 126..317 636], DE 1 272 | +9 419 (+7,41) | +9 244 [−454..18 941] | 0,190 | 1 |
| negociaciones con ganador | 265 [264..266], DE 1,4 | 275 [271..285], DE 5,9 | −10 (−1,69) | −10 [−21..−5] | 0,095 | 0,952 |
| duración de la negociación (min) | 25,77 [25,72..25,82], DE 0,07 | 25,05 [24,98..25,79], DE 0,34 | +0,71 (+2,10) | +0,70 [−0,07..0,83] | 0,190 | 1 |
| duración total de la corrida (min) | 25,85 [25,80..25,90], DE 0,07 | 25,23 [25,16..25,99], DE 0,35 | +0,63 (+1,78) | +0,61 [−0,19..0,74] | 0,333 | 1 |

- **[deducido] Pequeño:** no se detectó diferencia. Las medianas de la VM y del PC coinciden en toneladas y ganadores, y dos corridas de la VM repiten exactamente valores del PC (24 852 t y 82 ganadores, como `base_p2_pequeno_r01`; 25 752 t y 88 ganadores, como `r03`). Las diferencias en duración son de una fracción de DE.
- **[deducido] Mediano:** no se detectó diferencia, pero **hay una señal**. Las 2 corridas de la VM quedan por debajo de las 5 del PC en toneladas (−1,7 DE) y en ganadores (−1,7 DE), y por encima en duración de la negociación (+2,1 DE). Con n = 2 no se sabe si es la máquina o el azar. **Recomendación (mía):** que la base del lote real tenga sus propias 5 corridas de mediano en la VM y que nada de esta línea se compare con el mediano del PC (como ya dice la regla).
- **[deducido] Posible atípico, no descartado:** `gbase_mediano_piloto2_c01_r01` (paso `piloto2-M`) tuvo **333 067 mensajes**. El máximo de `base_p2` mediano es 317 636 y la otra corrida de la VM tuvo 317 182: queda 15 431 sobre el máximo del PC, unas 13,6 DE de `base_p2` sobre su mediana. Sus otras métricas no se salen (77 548 t, 266 ganadores, 25,82 min de negociación) y la corrida es válida, con negociación completa, 0 solapes y control cruzado de mensajes sin diferencia. **Se mantiene en el análisis.** Con n = 2 la mediana de la VM es el promedio de las dos corridas, así que esta corrida explica casi toda la diferencia en mensajes (+7,4 DE). No se buscó la causa.

### Conclusión

**[decisión, 15-12]** La línea Gemini **se compara solo dentro de la VM, con su propia base**. P1, P2 y P3 con Gemini se contrastan contra corridas base hechas en la VM, no contra `base_p2` del PC. Motivos: la señal del mediano, la diferencia de máquina y de Java, que el piloto no puede separar, y que con estos n no se puede descartar una diferencia. Esto confirma la regla de la cabecera.

### CPU (steal) y tiempos

- **[ejecutado]** Registro cada 30 s durante todo el lote (00:04–02:08 UTC):
  - `vmstat`: 249 muestras. **Steal medio 0,008 %, máximo 1 %** (una sola muestra; `vmstat` redondea a enteros). Usuario medio 1,2 %, ociosa media 98,2 %.
  - `mpstat`: 248 muestras. **%steal medio 0,000, máximo 0,00.** %usr medio 1,3 (máximo 15,5, al arrancar cada corrida), %idle medio 98,3.
- **[ejecutado]** Tiempo por corrida (desde el lanzamiento hasta la salida de Java): pequeño 23,55 / 24,65 / 24,19 min; mediano 25,90 / 25,80 min. Entre corridas no hay tiempo muerto (el lote encadena al segundo). Lote completo: **2 h 04 min**.
- **[deducido]** Una VM más grande no acortaría las corridas: la CPU está casi ociosa y la duración la fijan las esperas del deadline.

### Estimación del lote real

- **[leído]** Precio de la VM (Cloud Billing Catalog API, 15-12, `effectiveTime` 2026-12-14, us-central1, on-demand): N4 USD 0,03119 por vCPU-hora y USD 0,00354 por GiB-hora. **n4-standard-4 = 4 × 0,03119 + 16 × 0,00354 = USD 0,181 por hora encendida.**
- **[leído]** Disco: Hyperdisk Balanced de 50 GB con 3 300 IOPS y 215 MB/s aprovisionados. Capacidad USD 0,08 por GiB-mes, IOPS USD 0,005 por IOPS-mes y throughput USD 0,04 por MB/s-mes. **[deducido, no verificado]** Si los primeros 3 000 IOPS y 140 MB/s son gratis (como dice la documentación de Hyperdisk Balanced), el disco cuesta ~USD 8,5 al mes (~USD 0,28 al día), **también con la VM detenida**.
- **[deducido]** Por corrida: ~24,2 min (pequeño) y ~25,9 min (mediano) con deadline 5000 ms → ~USD 0,075 de VM cada una.
- **[deducido]** Con el plan de ejemplo (`plan_gemini_ejemplo.json`: base 5 P + 5 M; P1, P2 y P3 con 5 P cada uno; P1, P2 y P3 con 1 M cada uno = 28 corridas):
  - base: 5 × 24,2 + 5 × 25,9 ≈ **4,2 h**;
  - con LLM: 15 de pequeño + 3 de mediano. Si Gemini recomienda deadlines ≤ 5000 ms (en G0 recomendó 3000–5000), duran como la base: ≈ **7,3 h**. Si recomienda 8000 ms y P3 reinicia, cada caso de P3 sube a ~49 min (dato de qwen3, `llm/BITACORA.md`): cota alta ≈ **11 h**;
  - total **≈ 11,5 h a 15 h** en una VM, es decir **USD 2,1 a 2,8** de VM.
  - Gemini: ~1 llamada por caso a ~USD 0,00075 (G0) → **~USD 0,02** para 18 casos. El tope del plan de ejemplo (USD 1) sobra.
  - Repartido en varias VMs n4-standard-4 idénticas (JADE usa puertos fijos, una corrida por VM) se acortan las horas de reloj, con el mismo costo de cómputo más ~USD 0,28 al día por cada disco extra.

### Resultados

- **[ejecutado]** Copiados al PC en el worktree: `corridas/gbase_*_r01/` (5 corridas), `corridas/_lote_gemini/` (`lote.log`, `consola.log`, `registro_casos.csv`, `respaldos.csv` vacío, `pasos_hechos.json`, `cpu_vmstat.log`, `cpu_mpstat.log`, `FIN`, `plan.json` y `<paso>/c01/corrida.json`) y `corridas/g1_resultados.tgz`. `corridas/` está en `.gitignore`. Las corridas siguen también en la VM; el `.tgz` se borró allí después de copiarlo.
- **[ejecutado]** Resultado del análisis: `corridas/_lote_gemini/analisis_g1.json`.

### Estado al cerrar G1

- La VM quedó **detenida** (`gcloud compute instances describe … status` = `TERMINATED`).
- En la VM, HEAD `6cdb270`, árbol limpio. Este registro y `analisis_piloto_g1.py` van en un commit local en `llm-gemini`, **sin push**. La VM no lo tiene todavía. El bundle queda preparado en el PC y se aplicará en la VM (`git fetch` del bundle y `git merge --ff-only`) la próxima vez que se encienda, antes del próximo lote. No se enciende la VM solo para esto.

### Pendiente (decisiones del usuario)

1. El plan del lote real: condiciones, escenarios, número de casos y orden, el tope de gasto y si las 5 corridas del piloto cuentan como parte de la base (recomendación mía: no, porque son un piloto con otra etiqueta, y la base debe tener sus propias corridas de mediano).
2. Si se reparte el lote en varias VMs.

---

## 2026-12-15 · G2. Plan del lote real, estado por caso y reanudación (preparado, NO lanzado)

**[decisión]** Encargo del usuario del 15-12: armar el plan del **lote real** sin lanzarlo.
- 4 condiciones (base sin LLM, P1, P2 y P3) × 2 escenarios (pequeño y mediano) × 5 repeticiones = **40 casos**.
- Intercalado por rondas: en cada ronda, base → P1 → P2 → P3 en el pequeño y luego lo mismo en el mediano. Son 5 rondas.
- Mismas condiciones que el piloto: `src/` = `3fe90b9` con la propiedad que activa el hilo, plan fijo false, `NINGUNO`, semilla 42, `-Dtds.*` por defecto y seguro de 120 min (corregido después a 120 min solo en la base y 360 en P1-P3; ver más abajo). Plantilla v4. N = 40 (pequeño) y 150 (mediano). `gemini-3.5-flash-lite`, `global`, thinking `minimal`, con el mismo respaldo y el rango [2001, 15000] de qwen3.
- Guardar cada caso apenas termina y anotarlo en un estado del lote. Poder retomar desde el primer caso pendiente sin repetir los terminados; un caso a medias se descarta y se repite completo.
- El lote corre completo y sin pausas.

### Plan

- **[ejecutado]** `llm/lotes/plan_lote_gemini.json` (primera versión; después se dividió en dos planes, uno por VM: ver "Reparto en dos VMs"): 40 pasos, uno por caso (`repeticiones` = 1), con `ronda`, deadline inicial 5000 ms y tope de gasto USD 1. Nombre de cada paso: `r<ronda>-<P|M>-<condición>`. Las etiquetas son `gbase_`, `p1_`, `p2_` o `p3_` + `<escenario>_ronda<k>_c01…`. No chocan con las del piloto (`gbase_*_piloto*`).

  | Orden | Ronda k (k = 1…5; casos 8k−7 a 8k) |
  |---|---|
  | 1–4 | `rk-P-base`, `rk-P-P1`, `rk-P-P2`, `rk-P-P3` (pequeño) |
  | 5–8 | `rk-M-base`, `rk-M-P1`, `rk-M-P2`, `rk-M-P3` (mediano) |

  Es decir: 1 `r1-P-base`, 2 `r1-P-P1`, 3 `r1-P-P2`, 4 `r1-P-P3`, 5 `r1-M-base`, 6 `r1-M-P1`, 7 `r1-M-P2`, 8 `r1-M-P3`, 9 `r2-P-base` … 40 `r5-M-P3`.
- **[ejecutado]** Se borró `llm/lotes/plan_gemini_ejemplo.json` (el ejemplo no decidido de G0, con 5 repeticiones por paso). Lo reemplaza este plan y ya no pasaría la validación (ahora cada paso debe tener 1 repetición).
- **[ejecutado]** La carpeta del piloto `corridas/_lote_gemini/` pasó a llamarse **`corridas/_piloto_g1/`** en el PC y en la VM. Así el lote real empieza en una carpeta vacía; si no, el lote la vería como un lote empezado. `analisis_piloto_g1.py` lee la carpeta nueva. Las rutas `corridas/_lote_gemini/…` que cita G1 están ahora en `corridas/_piloto_g1/…`.

### Cambios en `lote_gemini.py` y `lanzar_lote_vm.sh`

- **[ejecutado] Un caso por paso.** El plan exige `repeticiones` = 1: el paso es la unidad de guardado y de reanudación. También rechaza dos pasos con las mismas etiquetas.
- **[ejecutado] Seguro de tiempo.** **[decisión, 15-12, corrige la primera versión de G2, que ponía 120 min en todas]**:
  - **120 min en la base** (el de `base_p2`);
  - **360 min en P1, P2 y P3**, como en qwen3, porque Gemini puede recomendar hasta 15000 ms y el mediano con ese deadline puede pasar de 120 min.
  - **[leído]** El seguro es **por corrida**, no por caso: `LanzadorJadeVivo._correr` (`llm/pipelines.py`) toma la hora al lanzar cada JVM y la termina, con estado `colgada`, si se pasa. No hay seguro por caso: un caso de P1, con 2 corridas, o de P3 con reinicio, puede durar más que el seguro.
  - Una corrida cortada por el seguro es una **falla**: detiene el lote.
- **[ejecutado] Carpetas.** Cada caso guarda todo en `corridas/_lote_gemini/<paso>/` (P1-P3 con `salida` fijada por el lote). Las corridas quedan en `corridas/<etiqueta>/`, como siempre.
- **[ejecutado] Validación de cada corrida al terminar**, además de la revisión de G0 (configuración, log, commit, `-Dtds.archivoDeadline`): negociación completa (`motivo_fin_negociacion` = `negociacion_completa` y `corrida_valida`) y 0 solapes en cada pala. La corrida inicial de P3 que se detiene al reiniciar no se evalúa (no deja plan).
- **[ejecutado] Respuesta del LLM al terminar cada caso de P1-P3:** al menos una llamada registrada, y cada deadline aplicado entero en [2001, 15000]. Un uso del respaldo (3 intentos inválidos, se mantiene el vigente) **no es falla**: queda en `respaldos.csv` y en el estado.
- **[ejecutado] Estado del lote**, escrito y bajado al disco (`fsync` y `sync`) apenas termina cada caso:
  - `corridas/_lote_gemini/estado_lote.csv`: una fila por caso, con paso, ronda, pipeline, escenario, resultado, válido, inicio y fin (UTC), minutos, deadline recomendado, deadline aplicado, uso del respaldo, número de corridas de Java, etiquetas, categoría del pipeline, motivo y carpeta.
  - `estado_lote.json`: lo mismo, con el último resultado de cada paso y el historial completo.
  - `EN_CURSO.json`: existe solo mientras un caso corre.
- **[ejecutado] Resultado de cada caso:**
  - `ok`;
  - `no_valido`: terminó, pero alguna corrida no es válida (solapes o negociación incompleta). **[decisión, 15-12, corrige la primera versión de G2, que detenía el lote]** Se anota en el estado (`valido` = False, con el motivo), **no se repite** nunca y **el lote sigue** con el caso siguiente;
  - `falla`: el lote **se detiene** y, al retomar, el caso se descarta y se repite completo. Es falla:
    - de infraestructura: una corrida de Java que se cae, el seguro de tiempo, Gemini sin respuesta tras los reintentos (o con un error no pasajero de la API) o el tope de gasto;
    - de control (se mantiene de G0): el commit o el árbol cambian, `configuracion.json` o el log no muestran lo pedido, o el LLM no da un deadline en [2001, 15000].
  - ~~**[leído] Sin reintentos ante errores de la API.**~~ Así era hasta `e94104d`: el primer error de la API detenía el lote. **[decisión, 15-12]** Ahora los errores pasajeros se reintentan hasta 3 veces; ver "Reintentos ante errores pasajeros de Gemini", al final de G2.
- **[ejecutado] `--retomar`.**
  - Se saltan los casos `ok` y `no_valido`.
  - De un caso a medias (con `EN_CURSO.json`) o con falla, sus restos (`corridas/_lote_gemini/<paso>/` y `corridas/<etiquetas del caso>_*`) se **mueven** a `corridas/_lote_gemini/_descartados/<paso>_<fecha>/`, sin borrar nada. Queda una fila `descartado` en el estado y el caso se repite **completo**: los pipelines no reaprovechan corridas ni respuestas del LLM del intento anterior.
  - Sin `--retomar`, el lote **no arranca** si su carpeta ya tiene un lote empezado.
  - Con `--retomar`, el plan debe tener los mismos pasos que el guardado (`corridas/_lote_gemini/plan.json`).
- **[ejecutado]** `--retomar --simular` muestra, sin correr nada, qué casos se saltan, de cuáles se descartan restos y desde dónde sigue.
- **[ejecutado]** El gasto estimado suma todos los `llm_registro.json` de la carpeta del lote, incluidos los de casos descartados.
- **[ejecutado]** `lanzar_lote_vm.sh` acepta `--retomar` (y `--sin-apagar`) y se lo pasa a la comprobación previa y al lote. Los registros de CPU se **agregan** al retomar en vez de sobrescribirse. Lo demás sigue igual: tmux, Xvfb, actualizaciones automáticas deshabilitadas durante el lote y reactivadas al final, y **apagado de la VM al terminar**, bien o mal.

### Reparto en dos VMs, VM de cada resultado y registro de la máquina

**[decisión, 15-12]** El lote real se reparte por rondas en **dos VMs** iguales.

- **[ejecutado]** `plan_lote_gemini.json` se dividió en dos planes y se borró:
  - `llm/lotes/plan_lote_gemini_vmA.json`: **VM A = `tds-marl-vm`, rondas 1, 2 y 3** (24 casos, de `r1-P-base` a `r3-M-P3`);
  - `llm/lotes/plan_lote_gemini_vmB.json`: **VM B = `tds-marl-vm-b`, rondas 4 y 5** (16 casos, de `r4-P-base` a `r5-M-P3`).
  - Dentro de cada ronda, el orden es el mismo: base → P1 → P2 → P3 en el pequeño y luego en el mediano.
  - Juntos son exactamente los 40 casos del diseño, en orden (lo comprueba una prueba).
  - Las etiquetas llevan la ronda (`…_ronda<k>_…`), así que los resultados de las dos VMs no chocan al juntarlos.
- **[ejecutado] Plan atado a su VM.** Cada plan trae la clave `"vm"`. El lote compara con el hostname, que en Compute Engine es el nombre de la instancia, y **no arranca** si no coincide. Así no se puede correr el plan B en la VM A.
- **[ejecutado] VM de cada resultado.** Cada fila de `estado_lote.csv` y `estado_lote.json` (columna `vm`), de `registro_casos.csv` y `EN_CURSO.json` anota la VM en que corrió.
- **[ejecutado] Registro de la máquina** (pedido del usuario, A.3). Al inicio de cada lanzamiento, también al retomar, se guarda `corridas/_lote_gemini/maquina_<fecha>_<vm>.txt` con: fecha UTC, VM, HEAD, rama, `java -version`, versión de Python, sistema y `lscpu`. La ruta queda en la primera línea de `lote.log`.
- **[decisión] Tope de gasto de Gemini: es por VM.** Cada lote suma solo los `llm_registro.json` de su propia carpeta `corridas/_lote_gemini/`; las VMs no ven el gasto de la otra. Cada plan trae **USD 0,5**, así que el total queda acotado a **USD 1**. Lo esperado es ~USD 0,02 en la VM A y ~USD 0,01 en la B.
- **[deducido] Horas por VM**, con las cifras de "Corridas de Java, horas y costo":
  - **VM A** (3 rondas): **~12,5 h** como mínimo y **~19,8 h** como máximo;
  - **VM B** (2 rondas): **~8,4 h** como mínimo y **~13,2 h** como máximo.
  - En paralelo, el lote termina cuando termina la VM A, es decir en ~12,5–19,8 h en vez de ~20,9–33,1 h.
  - El costo de cómputo total no cambia (mismas horas-VM). Se suma el disco de la VM B mientras exista.

### Cómo se lanza y cómo se retoma (desde PowerShell en el PC)

Lanzar cada VM:

```
gcloud compute instances start tds-marl-vm --zone us-central1-b
gcloud compute ssh tds-marl-vm --zone us-central1-b --command "cd ~/TDS-MARL && bash llm/lotes/lanzar_lote_vm.sh llm/lotes/plan_lote_gemini_vmA.json"

gcloud compute instances start tds-marl-vm-b --zone us-central1-b
gcloud compute ssh tds-marl-vm-b --zone us-central1-b --command "cd ~/TDS-MARL && bash llm/lotes/lanzar_lote_vm.sh llm/lotes/plan_lote_gemini_vmB.json"
```

Para **retomar** una VM cortada (por una falla, un reinicio de Google o la VM detenida), se enciende y se lanza lo mismo con `--retomar`:

```
gcloud compute instances start tds-marl-vm --zone us-central1-b
gcloud compute ssh tds-marl-vm --zone us-central1-b --command "cd ~/TDS-MARL && bash llm/lotes/lanzar_lote_vm.sh llm/lotes/plan_lote_gemini_vmA.json --retomar"

gcloud compute instances start tds-marl-vm-b --zone us-central1-b
gcloud compute ssh tds-marl-vm-b --zone us-central1-b --command "cd ~/TDS-MARL && bash llm/lotes/lanzar_lote_vm.sh llm/lotes/plan_lote_gemini_vmB.json --retomar"
```

El lanzador imprime primero la simulación de la reanudación (qué se salta, qué se descarta y desde dónde sigue). Si algo no calza, no lanza. Si la falla se repite siempre (por ejemplo, un error de configuración), retomar volverá a fallar en el mismo caso: hay que revisar `lote.log` antes. Cada VM se retoma por separado: los lotes son independientes.

### Corridas de Java, horas y costo

- **[deducido] Corridas de Java por caso:** base 1; P1 2 (la inicial a 5000 ms y la del deadline recomendado; `omitir_si_igual` = false, así que se corre aunque sea 5000); P2 1 (cambia el deadline en vivo); P3 1 si no reinicia o 2 si reinicia (la inicial, detenida tras N negociaciones y descartada, y la relanzada). Por ronda y escenario son 5 o 6.
  - **Total: 50 corridas completas + 0 a 10 iniciales de P3 detenidas = 50 a 60 corridas de Java.**
- **[deducido] Horas**, con el piloto (24,2 min pequeño y 25,9 min mediano a 5000 ms) y, para 8000 ms, la línea qwen3 en el pequeño (corrida a 8000 ms 46,3–48,6 min, un caso de P3 con reinicio 47,7–50,3 min; `llm/BITACORA.md`):
  - **Mínimo (todo a ~5000 ms y P3 sin reiniciar):** por ronda, 5 × 24,2 + 5 × 25,9 = 250,5 min → **~20,9 h**.
  - **Máximo (Gemini elige 8000 ms y P3 reinicia siempre):**
    - pequeño: 24,2 + (24,2 + 47,2) + 47,2 + 49,1 ≈ 192 min por ronda;
    - mediano: 25,9 + (25,9 + 50,5) + 50,5 + 52 ≈ 205 min por ronda. El mediano a 8000 ms se supone 1,95 veces el de 5000, como en el pequeño: no hay ninguna corrida del mediano a 8000 ms;
    - total **~397 min por ronda → ~33,1 h**.
  - Con deadlines sobre 8000 (el rango llega a 15000) duraría más. Las pausas entre casos son de segundos.
- **[deducido] Costo:**
  - VM a USD 0,181 por hora (G1): **USD 3,8 (mínimo) a 6,0 (máximo)**.
  - Disco: ~USD 0,28 al día, también con la VM detenida (estimación de G1, no verificada).
  - Gemini: 30 casos con LLM, ~1 llamada por caso, a ~USD 0,00075 (G0, pequeño) y algo más en el mediano. **~USD 0,03**, y ~USD 0,1 en el peor caso (3 intentos por llamada). El tope del plan (USD 1) sobra.

### Prueba de la reanudación (sin Java real ni Gemini)

- **[ejecutado]** `pruebas/test_lote_gemini.py`, 11 pruebas (7 de la primera versión, 1 de ellas cambiada, y 4 nuevas), todas OK en el PC (~55 s).
  - Usa el Java falso en vivo de `test_pipelines` (con `configuracion.json` completo) y `LLMFalso`, sobre un plan de juguete: una ronda, pequeño y mediano, N = 5.
  - **Corte duro** (el proceso del lote muere, como con un reinicio de Google) al empezar la corrida con LLM de P1:
    - quedan `r1-P-base` ok y `EN_CURSO.json` = `r1-P-P1`;
    - sin `--retomar`, no arranca;
    - `--retomar --simular` dice "r1-P-base HECHO (ok): se salta", "r1-P-P1 pendiente: se DESCARTAN sus restos (r1-P-P1, p1_pequeno_ronda1_c01_ini_r01)" y "sigue desde r1-P-P1";
    - `--retomar` mueve los restos a `_descartados/`, repite P1 **completo** (la inicial se corre 2 veces en total) y no repite la base (1 vez); los 8 casos terminan ok.
  - **Dos cortes seguidos**, en P3 del pequeño (en su corrida relanzada) y luego en P1 del mediano: se descartan esos dos casos y nada más.
  - **Falla de una corrida de Java** en P2: el lote se detiene con P2 en `falla`; al retomar se repite P2 (2 lanzamientos) y no P1.
  - **Corrida no válida** (el LLM falso da un deadline que el Java falso marca como no válido): los 6 casos con LLM quedan `no_valido` (`valido` = False, motivo "NO VALIDA"), las bases `ok`, y **el lote sigue hasta el final** (código 0, 12 corridas). Al retomar no queda nada pendiente y no se lanza ninguna corrida.
  - **Seguro por corrida:** con el seguro de P1-P3 en 3 s, corridas de ~1-2 s y 2 s de LLM, el caso de P1 dura más de 3 s, pero ninguna de sus 2 corridas. El caso termina `ok`.
  - **El seguro corta una corrida** (seguro de 0,3 s): la corrida inicial de P1 queda `colgada`, el caso en `falla` y el lote se detiene (código 2).
  - **Gemini sin respuesta** (el LLM falso lanza el mismo error de la API que el cliente Gemini): P1 en `falla` y el lote se detiene (código 6). Al retomar, P1 se repite completo y el lote termina.
  - **Tope de gasto** alcanzado: el lote se detiene antes de lanzar la primera corrida.
  - En la prueba completa, la configuración guardada de P1, P2 y P3 tiene 360 min, y el lanzador da 120 / 360 / 360 / 360 para base / P1 / P2 / P3.
  - **Respaldo** (3 respuestas inválidas): el caso queda `ok`, con aplicado 5000 y respaldo True, y queda en `respaldos.csv`.
  - El plan real pasa la validación: 40 pasos en el orden pedido, rondas 1 a 5 y el LLM fijado.
- **[ejecutado]** Las pruebas anteriores siguen pasando: `test_pipelines`, `test_llm` y `test_correr_lote`. Con las del lote, 191 pruebas OK (7 omitidas).

### Estado al cerrar G2

- Commits locales en `llm-gemini`, **sin push**, llevados a las VMs por bundle. Lote **no lanzado**. Las VMs quedan **detenidas**. El detalle de la creación de la VM B y de la verificación de las dos VMs está en "Segunda VM", abajo.

### Segunda VM (`tds-marl-vm-b`)

- **[ejecutado] Cuota de CPU**, revisada antes de crear nada (15-12, con `tds-marl-vm` detenida):
  - `CPUS` en us-central1: 0 / 200;
  - `CPUS_ALL_REGIONS` (global): 0 / 12. Las dos n4-standard-4 encendidas usan 8 de 12.
  - La cuota propia de la familia N4 (`CPUS-PER-VM-FAMILY`) solo se lee con la Cloud Quotas API. Esa API está desactivada en el proyecto y **no se activó**.
  - La creación de la VM B no fue rechazada, así que la cuota alcanzaba. El usuario confirmó antes de crear.
- **[ejecutado] Machine image: no se pudo.** Google la rechaza con "Machine images cannot be created from instances that are attached to disks of hyperdisk-balanced type" (el disco de arranque de la VM A es Hyperdisk Balanced). No se creó nada.
- **[ejecutado] Copia por snapshot.** Se hizo así:
  - Con la VM A **detenida** y en `21bc525` (árbol limpio), se tomó el **snapshot** `tds-marl-vm-snap-g2` de su disco de arranque (regional us-central1, 2,15 GiB guardados).
  - Desde el snapshot se creó el disco `tds-marl-vm-b`: Hyperdisk Balanced de 50 GB, 3300 IOPS y 215 MB/s, igual que el de la VM A.
  - Con ese disco se creó la instancia `tds-marl-vm-b` con la configuración leída de la VM A: n4-standard-4, us-central1-b, red `default`, GVNIC, IP externa efímera, la misma cuenta de servicio (la de Compute por defecto), scope `cloud-platform`, vTPM y monitoreo de integridad sin arranque seguro, mantenimiento MIGRATE y aprovisionamiento STANDARD.
- **[ejecutado] Verificación de las dos VMs** (script `g2_verif.sh` en cada una, 15-12):

  | | `tds-marl-vm` (A) | `tds-marl-vm-b` (B) |
  |---|---|---|
  | HEAD (`llm-gemini`, árbol limpio) | `21bc525` | `21bc525` |
  | Java | OpenJDK 21.0.13.1 | igual |
  | Python del venv / google-genai / psutil | 3.12.3 / 3.9.0 / 7.2.2 | igual |
  | Maven / tmux / xvfb-run | 3.8.7 / 3.4 / sí | igual |
  | Cuenta de servicio y scope (metadatos) | Compute por defecto, `cloud-platform` | igual |
  | `lscpu` | 4 vCPU (2 núcleos × 2 hilos), Intel Xeon Platinum 8581C 2,10 GHz, L3 260 MiB, KVM | igual |
  | Memoria / disco | 15 GiB / 48 GB (43 libres) | igual |
  | 1 llamada real a Gemini (`llm.prueba_gemini`, resumen `base_pequeno_r01_25`) | responde, 1 intento, 1125 ms, USD 0,0007 | responde, 1 intento, 902 ms, USD 0,0007 |
  | Plan propio en seco | `vmA`: 24 casos `r1-P-base` … `r3-M-P3`, "Problemas previos: ninguno" | `vmB`: 16 casos `r4-P-base` … `r5-M-P3`, "Problemas previos: ninguno" |
  | Plan de la otra VM en seco | rechazado (código 4: "el plan es para la VM tds-marl-vm-b…") | rechazado (código 4) |

  - **[deducido]** La CPU es la misma en las dos, pero el host físico puede no serlo. Por eso cada lote guarda su propio `maquina_<fecha>_<vm>.txt` y cada resultado lleva la VM.
  - **[supuesto]** Al juntar los resultados se supone que las dos VMs son intercambiables. Si una sola VM mostrara tiempos de base claramente distintos a los de la otra, habría que separar el análisis por VM.
- **[ejecutado]** La VM B tiene una copia de `corridas/` de la VM A (el piloto `_piloto_g1`, sus 5 carpetas `gbase_*_piloto*` y `_lote_gemini/` vacía). No molesta: las etiquetas del lote real no chocan con las del piloto. El análisis del piloto se hace solo con la copia de la VM A.
- **[decisión, 15-12] Snapshot `tds-marl-vm-snap-g2`: se conserva hasta terminar el lote y se borra entonces.** Sigue cobrando mientras exista: USD 0,05 por GiB-mes (snapshot estándar en Iowa, catálogo de facturación) × 2,15 GiB ≈ **USD 0,11 al mes**. La VM B no lo necesita, porque su disco es independiente; sirve para rehacer una VM con este mismo estado si algo falla durante el lote.
- **[deducido] Costo fijo de la VM B:** su disco cobra lo mismo que el de la VM A mientras exista, aunque esté detenida. Al terminar el lote conviene borrarla, después de copiar sus resultados.

### Reintentos ante errores pasajeros de Gemini

- **[decisión, 15-12]** Antes de lanzar: ante un error **pasajero** de la API de Gemini (429, 5xx, tiempo agotado) se reintenta **hasta 3 veces** con esperas crecientes de **5, 30 y 120 s** antes de detener el lote. Los errores **no pasajeros** (401/403, modelo inexistente) detienen el lote **de inmediato**. Cada reintento y la latencia total (con los reintentos) quedan en el registro del caso, sobre todo en P2.
- **[ejecutado] `llm/cliente_llm.py`:**
  - `es_pasajero(codigo)`: pasajeros son `http_429`, `http_408`, todo `http_5xx`, `tiempo_agotado` y `error_conexion`. Los dos últimos no los nombró el usuario de forma explícita: se incluyen porque un corte de red o de la conexión es tan pasajero como un 503. Todo lo demás detiene de inmediato: `http_400/401/403/404`, `sdk_no_instalado` y el nuevo `error_sdk`.
  - `error_conexion` ahora es solo de red (`ConnectionError`/`OSError`, excepciones de `httpx`/`httpcore` y el `TransportError` de `google.auth`). Antes era cualquier excepción que no fuera HTTP ni tiempo. Una excepción inesperada del SDK es `error_sdk` y no se reintenta.
  - `ClienteLLM._con_reintentos_api` envuelve **cada envío** a la API: la llamada de `recomendar` y la consulta del modelo de `info_modelo` (al inicio de cada pipeline). Esperas: `ESPERAS_REINTENTO_API_S = (5, 30, 120)`. Si el 4.º envío también falla, `ErrorAPILLM` sale con el detalle "(sin respuesta tras 3 reintentos)" y el lote se detiene como antes (falla, código 6, se recupera con `--retomar`).
  - Los reintentos de la API son **distintos de los 3 intentos por respuesta inválida**: se repite el mismo prompt, no cuentan como intento y no llevan al respaldo. Cada uno de los 3 intentos tiene sus propios hasta 3 reintentos.
  - Solo afecta a `ErrorAPILLM` (Gemini). Ollama (línea qwen3) lanza `ErrorLLM` y sigue igual; hay una prueba de eso.
  - Los reintentos internos del SDK siguen desactivados (`attempts=1`): los reintentos son solo los nuestros, registrados.
- **[ejecutado] Qué se registra:**
  - en `llm_registro.json`, por cada intento, `reintentos_api`: una entrada por reintento con `reintento`, `etapa`, `codigo`, `detalle`, `inicio_epoch_ms`, `envio_ms` (cuánto tardó el envío fallido) y `espera_s`;
  - por llamada: `llm_reintentos_api` (cuántos), `llm_reintentos_api_espera_s` (suma de las esperas) y `llm_reintentos_api_detalle`;
  - **`llm_latencia_ms` incluye los envíos fallidos y las esperas** (va desde que se arma el prompt hasta la respuesta validada; no cambió su definición). Restándole `llm_reintentos_api_espera_s` y los `envio_ms` se obtiene la latencia sin reintentos;
  - una llamada que se rinde también queda registrada (`llm_detenido`, `llm_error_api` con `pasajero`, sus reintentos y su latencia). Este registro pasó de `ClienteGemini` a la base `ClienteLLM`, para que las pruebas del lote con el LLM falso lo ejerzan;
  - `info_modelo` guarda sus reintentos en `llm_modelo_detalles.reintentos_api_info_modelo`;
  - las tablas de casos de P1, P2 y P3 (`*_casos.csv`) y `registro_casos.csv` del lote tienen dos columnas nuevas: `llm_reintentos_api` y `llm_reintentos_api_espera_s`;
  - `corridas/_lote_gemini/reintentos_api.csv` (nuevo): una fila por reintento en todo el lote, con paso, VM, pipeline, caso, código, espera, latencia total de la llamada y si la llamada se rindió. El log del lote muestra cada reintento ("REINTENTO API en …") y el cliente avisa en el momento ("AVISO: API del LLM …: error pasajero …; reintento k de 3 en … s").
- **[deducido] Efecto en P2 y P3.** En los dos, JADE **sigue corriendo** mientras se espera la respuesta. Un reintento retrasa el cambio de deadline: en P2 se cierran más negociaciones con el valor viejo (`cerradas_al_cambio`, `abiertas_con_valor_viejo`), y en P3 la corrida inicial avanza más antes de detenerse (`descartado_s`). Por eso la latencia con reintentos queda en el registro del caso: un caso con reintentos puede compararse aparte. En P1 la llamada ocurre entre corridas y solo alarga el caso.
- **[deducido] Peor caso por envío:** 4 envíos de hasta `timeout_s` = 120 s más 155 s de esperas ≈ **10,6 min** por intento. Está muy por debajo del seguro de 360 min por corrida.
- **[ejecutado] Pruebas** (16 nuevas):
  - `test_llm.ReintentosAPI` (10): qué es pasajero; 503 + 429 y luego responde (esperas 5 y 30, 2 reintentos, 1 intento); la latencia incluye las esperas; sin errores no hay reintentos; se rinde tras 3 reintentos (esperas 5, 30, 120); 401/403/404 detienen sin esperar; un pasajero seguido de un 403 detiene; reintentos dentro del 2.º intento tras una respuesta inválida; Ollama no cambia; el registro guarda los reintentos.
  - `test_llm.ErroresGemini` (3), con un SDK falso: clasificación de las excepciones (429/503/500 → pasajero; 401/403/404 → no; `TimeoutError` → tiempo agotado; `ConnectionResetError` → conexión; `ValueError` → `error_sdk`); `info_modelo` reintenta un 503; un 404 en `info_modelo` no se reintenta.
  - `test_lote_gemini` (3), con el lote de juguete y esperas de 0,01/0,02/0,03 s: un 503 y un 429 en **P2** → el lote sigue, todo `ok`, `registro_casos.csv` con 2 reintentos en P2 (0 en P1) y la latencia mayor que las esperas, `reintentos_api.csv` con las 2 filas (VM, P2, códigos y esperas); cuatro 503 en P2 → P2 en `falla`, motivo "tras 3 reintentos", 3 filas con `llm_detenido`; un 403 en P2 → `falla` de inmediato, sin reintentos.
  - **208 pruebas OK (7 omitidas)** en el PC: `test_lote_gemini`, `test_pipelines`, `test_llm` y `test_correr_lote`.

## 2026-12-15 · G3. Lanzamiento del lote real en las dos VMs (40 casos)

- **[decisión, 15-12]** Lanzar el lote real completo, sin cortarlo:
  - VM A `tds-marl-vm` corre `plan_lote_gemini_vmA.json` (rondas 1-3, 24 casos);
  - VM B `tds-marl-vm-b` corre `plan_lote_gemini_vmB.json` (rondas 4-5, 16 casos).
- **[decisión, 15-12]** Al terminar el lote, bien o mal, el lanzador hace esto **en este orden** antes de apagar:
  - a. empaqueta el lote en un `.tgz` con su SHA-256;
  - b. lo sube a Cloud Storage, si se puede;
  - c. reactiva las actualizaciones automáticas;
  - d. apaga la VM.
- **[decisión, 15-12]** Mañana, con las dos VMs `TERMINATED`, el usuario copia los resultados al PC verificando el hash.

### Cierre del lote: paquete y hash (commits `73b3332` y `8015254`)

- **[ejecutado] Cloud Storage: no se puede, y no se cambió nada.** Se revisó antes de lanzar (15-12):
  - el proyecto **no tiene buckets** (`gcloud storage buckets list` vacío);
  - la cuenta de servicio de Compute solo tiene `roles/aiplatform.user` en el proyecto, sin ningún rol de Storage;
  - **[decisión del usuario, dada de antemano]** sin permiso no se crea nada ni se cambian permisos. La copia queda en el disco de cada VM.
- **[ejecutado] `llm/lotes/cerrar_lote_vm.sh`** (nuevo). `lanzar_lote_vm.sh` lo llama al terminar el lote, después de detener el registro de CPU y de escribir `FIN`. Hace los pasos en orden, y si uno falla se anota y se sigue, así que c y d se hacen siempre:
  - **a. Paquete y hash:**
    - archivo `~/resultados_lote/lote_gemini_<vm>_<fecha UTC>.tgz`, **fuera del repo**, para no ensuciar el árbol;
    - contiene `corridas/_lote_gemini/` completo (estado, registros, `_descartados/`, `consola.log`, CPU, máquina, carpetas de pipelines con `llm_registro.json`) y las carpetas `corridas/<prefijo del caso>_*` de los pasos del plan;
    - la lista la da `lote_gemini.py <plan> --listar-corridas` (nuevo), así que no entran las corridas del piloto copiadas en la VM B;
    - al lado queda `<tgz>.sha256` (formato `sha256sum`). Se comprueba con `sha256sum -c` y `tar -tzf`, y el resultado va a `consola.log` y a `<tgz>.log`;
  - **b.** Se anota que no hay subida y que la copia queda en `~/resultados_lote/`;
  - **c.** `systemctl enable --now` de `apt-daily.timer`, `apt-daily-upgrade.timer` y `unattended-upgrades.service`, con el estado anotado;
  - **d.** `sudo shutdown -h now`. De respaldo, el lanzador espera 60 s y, si la VM sigue encendida, reactiva las actualizaciones y apaga igual.
- **[ejecutado] Prueba nueva** `test_lote_gemini.test_listar_corridas_del_plan`:
  - tras un lote de juguete completo, `--listar-corridas` da las 10 carpetas de corridas del plan (12 lanzamientos; las 2 iniciales de P3 detenidas no dejan carpeta) y no una carpeta ajena (`gbase_pequeno_piloto_*`);
  - `test_lote_gemini`: 16 pruebas OK en el PC.
- **[ejecutado] Prueba en seco en las dos VMs** (`cerrar_lote_vm.sh <plan> --en-seco`: hace a y b, sin tocar `systemctl` ni apagar):
  - **la primera prueba falló:** `--listar-corridas` no pudo leer el plan porque `GOOGLE_CLOUD_PROJECT` no estaba definida. El lanzador sí la define, pero el cierre no debe depender de eso. Se corrigió en `8015254`: el cierre la fija si falta;
  - **la segunda prueba salió bien en las dos VMs:** el `.tgz` (2 entradas, con `_lote_gemini` vacío), el `.sha256` y "OK" de `sha256sum -c`;
  - luego se borraron el paquete de prueba y el `consola.log` que dejó. El árbol quedó limpio y las actualizaciones seguían `enabled`;
  - el empaquetado con carpetas de corridas reales queda cubierto por la prueba de `--listar-corridas` y por `tar -T`. **No se probó en la VM con corridas reales.**

### Lanzamiento (15-12, 03:59 UTC = 00:59 hora de Chile)

- **[ejecutado]** Antes de lanzar:
  - las dos VMs estaban en `747497e` con el árbol limpio;
  - se les llevó por bundle `73b3332` y `8015254` (el paso a no existía) y quedaron en **`8015254`**, árbol limpio;
  - la simulación de cada plan dio "Problemas previos: ninguno" (24 y 16 casos, VM correcta).
- **[ejecutado]** `bash llm/lotes/lanzar_lote_vm.sh <plan>` en cada VM:
  - VM A a las 03:59:28 UTC, primer caso `r1-P-base` desde 03:59:37;
  - VM B a las 03:59:37 UTC, primer caso `r4-P-base` desde 03:59:46.
- **[ejecutado] Verificación** a las ~04:00 UTC, igual en las dos:
  - sesión tmux `lote` viva y `EN_CURSO.json` con el primer caso y la VM;
  - Java corriendo la primera corrida: `gbase_pequeno_ronda1_c01_r01` en la A y `gbase_pequeno_ronda4_c01_r01` en la B, en el escenario pequeño a 5000 ms;
  - registro de la máquina escrito: `maquina_20261215_035937_tds-marl-vm.txt` y `maquina_20261215_035946_tds-marl-vm-b.txt`, con HEAD `8015254`, rama, java, python, sistema y lscpu;
  - `cpu_vmstat.log` y `cpu_mpstat.log` escribiéndose cada 30 s (steal 0, CPU ~11 % en uso);
  - actualizaciones automáticas `disabled` ×3 e `inactive` ×3;
  - `consola.log` con "lote nuevo", tope de gasto USD 0,5 por VM, "commit 8015254 (src igual a 3fe90b9)" y modelo gemini-3.5-flash-lite, global, thinking minimal, plantilla v4.
- **[deducido] Término estimado de cada ronda, en hora de Chile (CLST, UTC−3).** Se toma la ronda de G2 entre su mínimo (~250 min: todo a ~5000 ms y P3 sin reiniciar) y su máximo (~397 min: Gemini elige 8000 ms y P3 reinicia siempre). Con deadlines sobre 8000 ms duraría más. El paquete y el apagado agregan unos minutos.

  | VM | ronda | término (mínimo – máximo) |
  |---|---|---|
  | A | 1 | 15-12 05:10 – 07:36 |
  | A | 2 | 15-12 09:20 – 14:13 |
  | A | 3 (fin de la VM A) | 15-12 13:31 – 20:50 |
  | B | 4 | 15-12 05:11 – 07:37 |
  | B | 5 (fin de la VM B) | 15-12 09:21 – 14:14 |

- **[ejecutado]** Este G3 se escribió y se commiteó **solo en el PC**, mientras los lotes corren. No se lleva a las VMs hasta que terminen: el lote exige que el HEAD y el árbol de la VM no cambien. Las corridas del lote quedan con `git_commit` = `8015254`.
- **Pendiente (usuario, otra consulta):** con las dos VMs `TERMINATED`, copiar al PC `~/resultados_lote/*.tgz` y su `.sha256` desde cada VM y verificar el hash. Después, borrar el snapshot `tds-marl-vm-snap-g2` (decisión de G2) y decidir qué hacer con la VM B.

## 2026-12-15 · F2. Fase 2: el LLM decide cuándo volver a mirar (P2 y P3). Implementado, NO lanzado

Rama `llm-fase2`, desde `20d6a13`, en un worktree aparte. No se lanzó ninguna corrida real ni se tocaron las VMs. **`src/` no cambió**: `DeadlineEnVivo.java` ya admitía varios cambios por corrida.

### Diseño

- **[decisión]** Se quita el disparador fijo (N = 40 / 150 / 400) de P2 y P3:
  - **primera consulta**, antes de lanzar JADE: el LLM elige tras cuántas negociaciones cerradas mirar (entero ≥ 10, `null` no vale);
  - **cada mirada**: `deadline_ms`, `volver_a_mirar_en` (entero ≥ 10, o `null` = no mirar más) y `justificacion`. El plazo se cuenta desde la última negociación que cubre el resumen, no desde las que cerraron mientras el LLM respondía;
  - **P2**: varios cambios en vivo, sin reiniciar. Si Java no confirma uno, deja de mirar (`cambio_no_confirmado`);
  - **P3**: mira las veces que quiera y cambia una vez. Al cambiar, reinicia con ese deadline fijo y no vuelve a consultar.
- **[decisión] Validación.** Deadline entero en [2001, 15000] y `volver_a_mirar_en` entero ≥ 10 o `null`. Si falla uno, se rechaza la respuesta completa. Son 3 intentos y luego el respaldo:
  - primera consulta: el N de la fase 1 (40 / 150 / 400);
  - siguientes: se mantiene el deadline y se repite el último intervalo.
- **[decisión] Tope de 10 consultas por corrida** (`max_consultas`, configurable). Al llegar, deja de mirar y queda `fin_miradas.motivo` = `tope_consultas`.
  - **[decisión mía]** La primera consulta cuenta: son 1 + hasta 9 miradas. Los reintentos no cuentan. En la última consulta el deadline se aplica igual.
  - El prompt **no le dice al LLM que existe el tope**.
- **[decisión mía]** Si la corrida termina mientras el LLM responde, el cambio queda como `cambio_tarde`, no como `cambio_no_confirmado`: Java no falló, ya no había corrida que cambiar.
- **Código.** Lo común a P2 y P3 está en `llm/miradas.py` (nuevo). `p2_miradas.csv` y `p3_miradas.csv` (nuevos) traen una fila por consulta. Uso y formato en `llm/LEEME.md`.

### Prompt

- **[ejecutado]** `prompt_deadline_fase2.txt` (v6) es la v4 con dos agregados: el párrafo "Cuando volver a mirar" y la clave `volver_a_mirar_en` en el formato de respuesta. `prompt_primera_mirada.txt` (v6) es nueva, con el objetivo y la descripción de `DEADLINE_MS` de la v4. P1 sigue con la v4 sin cambios.
- **Pendiente:** reemplazarla por el prompt afinado de Dani. Ese prompt tiene que pedir `volver_a_mirar_en`; si no, P2 y P3 no arrancan (error de configuración).

### Diferencias conocidas con la fase 1

1. **Historial de cambios (solo P2, desde el primer cambio).** El resumen agrega el campo aparte `historial_deadline`. **El prompt afinado offline nunca vio un historial**: se ajustó con resúmenes de un solo deadline. El prompt v6 tampoco explica ese campo. En P3 no aparece nunca.
2. **Deadline de cada negociación.** Tras un cambio, `pct_llega_deadline` compara cada negociación con el deadline con que empezó. Con el vigente, las anteriores al cambio quedarían mal clasificadas.
3. **La primera mirada** lleva el mismo resumen que en la fase 1, con la v4 más la instrucción. Cambia cuántas negociaciones cubre, porque ahora lo elige el LLM.

### Regresión del resumen

- **[ejecutado]** Con un solo deadline el resumen sale **idéntico, texto a texto**, al que producía `20d6a13`:
  - **33 de 33** resúmenes guardados de corridas reales de P1, P2 y P3 de la línea qwen3;
  - una corrida pequeña y una mediana del piloto G1 (línea Gemini, sin LLM), en tres formas: completo, 25 % y primeras N. Quedan en `pruebas/datos/regresion_resumen/` y se comprueban siempre.
- **NO se comparó con los resúmenes del lote Gemini (G3):** solo están en las VMs, que no se tocaron. Cuando se copien al PC:
  `TDS_REGRESION_CORRIDAS=<carpeta corridas/> python -m unittest pruebas.test_regresion_resumen`

### Prueba intermitente de `test_lote_gemini` (anterior a la Fase 2; NO se arregló)

- **[ejecutado]** Es `test_reintentos_api_en_p2_se_registran_y_el_lote_sigue`. Falló 1 de 12 veces sobre una copia de `20d6a13` sin modificar. Antes había fallado una prueba en 1 de 2 pasadas, pero no se anotó cuál.
- **[ejecutado] Síntoma:** el java falso termina con código 1 justo después de que P2 escribe el deadline. P2 informa `cambio_no_confirmado` y el lote se detiene.
- **[deducido] Causa:** el java falso (`JAVA_VIVO`, en `test_pipelines.py`) lee `deadline_en_vivo.txt` sin capturar errores. En Windows, si lee justo mientras P2 renombra el archivo, recibe `PermissionError` y muere. No se conserva el error de esa corrida, porque estaba en la carpeta temporal.
- **[ejecutado]** La carrera se reprodujo aislada: 48 `PermissionError` en 32.190 lecturas, con un hilo escribiendo sin pausa.
- **[leído] No afecta a las corridas reales:** `DeadlineEnVivo.java` captura la excepción y reintenta a los 200 ms. La puede sufrir cualquier prueba en que P2 cambie el deadline con ese java falso. `test_fase2.py` usa una copia que reintenta, como el real.

### Pruebas

- **[ejecutado]** Sin red, con LLM simulado: `correr_pruebas.py` completo, "TODAS LAS PRUEBAS PASARON" (271 pruebas, 7 omitidas), y `test_lote_gemini`, 16 de 16.
- **`test_fase2.py`** (22, nuevas) cubre:
  - varios cambios en P2, con ida y vuelta 5000 → 8000 → 5000 → 8000;
  - una bala en P3;
  - `null`, valores fuera de rango, los dos respaldos y el tope;
  - historial solo si hubo cambios;
  - P1 sin cambios.
- Se adaptaron las pruebas de P2 y P3 en `test_pipelines.py` al nuevo flujo. Se quitó `test_dos_reinicios`, porque P3 ya no admite dos.

### Falta antes de lanzar

- **Esquema con Gemini real:** probado el 15-12 (ver "Prueba de humo", abajo). Con Ollama sigue sin probarse.
- **`lote_gemini.py` no sirve aún para la Fase 2.** Exige la rama `llm-gemini` y la plantilla v4. **Ojo si esta rama se une a `llm-gemini`:** esa comprobación mira la plantilla de P1, así que el lote lanzaría P2 y P3 de Fase 2 anotándolos como v4.
- `noche.py` (fase 1) pasa `n_disparo` a P2, que ya no existe: da error de configuración.

### Prueba de humo del formato con Gemini real (15-12, 21:49–21:50 hora de Chile)

- **[ejecutado]** Seis llamadas desde el PC, sin JADE ni VMs, con `ClienteGemini` y los parámetros del lote: `gemini-3.5-flash-lite`, `global`, thinking `minimal`, semilla 42. Se usó 1 intento y cero reintentos de la API, para que cada llamada fuera un solo envío.
  - Entorno: venv aparte (`C:\Users\Vito\venv-gemini`), Python 3.12.10, google-genai 3.9.0, google-auth 2.63.6, psutil 7.2.2. ADC del usuario, no la cuenta de servicio de la VM.
  - Datos: `gbase_pequeno_piloto1_c01_r01` (piloto G1, sin LLM, 5000 ms). La mirada usa el resumen de las primeras 40 negociaciones.
- **[ejecutado] Las 6 respuestas pasan la validación al primer intento.** Vertex acepta los dos esquemas, incluido `["integer", "null"]`.

  | Consulta | `deadline_ms` | `volver_a_mirar_en` | Latencia (ms) | Tokens entrada + salida | USD |
  |---|---:|---:|---:|---:|---:|
  | primera 1 | — | 25 | 1783 | 465 + 89 | 0,000362 |
  | primera 2 | — | 15 | 1274 | 465 + 73 | 0,000322 |
  | primera 3 | — | 15 | 1401 | 465 + 73 | 0,000322 |
  | mirada 1 | 6000 | 20 | 1442 | 1620 + 100 | 0,000736 |
  | mirada 2 | 6000 | 20 | 1419 | 1620 + 107 | 0,000754 |
  | mirada 3 | 6000 | 20 | 1275 | 1620 + 107 | 0,000754 |

  Costo total estimado: USD 0,0032. Respuestas crudas y prompts en `corridas/_humo_f2/` (ignorada por git).
- **No cubre:** el modelo nunca respondió `null`, así que solo se sabe que el esquema lo admite. Tampoco se probó un resumen con `historial_deadline`, ni el ciclo completo con JADE.
- **[ejecutado]** Las primeras 2 y 3 son idénticas entre sí, y las miradas 2 y 3 también, palabra por palabra. La semilla es fija (42) y el prompt es el mismo. Son pocas llamadas para medir la variabilidad del modelo.
- **[deducido] El tope puede dejar casi toda la corrida sin mirar.** Con estos valores (primera en 25 y luego cada 20), la mirada 9 cae en la negociación 185, de 1490 que tiene esa corrida (12 %). El LLM no sabe cuántas negociaciones habrá ni que existe el tope. En la primera consulta supuso que 25 eran "aproximadamente la mitad del volumen inicial".

### Consultas restantes, regla de P3 y modo CSV (15-12, después de la prueba de humo)

- **[decisión] Plantillas v7.** Reemplazan a la v6 y a lo dicho arriba sobre que el LLM no conoce el tope. Las dos informan, en un JSON fuera del resumen, `{"maximo", "actual", "restantes"}`. `restantes` no cuenta la consulta actual ni los reintentos. No se informa el total de negociaciones, que en vivo no se conoce.
- **[decisión] Regla del sistema en las miradas de P3:** "Si cambias el deadline, la corrida se reinicia con ese valor fijo y no habra mas miradas." Va en la variable `$regla_cambio`, vacía en P2. La primera consulta no la lleva.
- **[decisión] `entrada_miradas`** = `"resumen"` (defecto) o `"csv"`. Con `"csv"` se envían las filas originales hasta la última negociación que cubre la mirada, más un JSON corto (escenario, parámetros, conteos e historial).
  - `ventana_csv`: `"todo"` o K, las últimas K cerradas. `columnas_csv`: las del archivo o una lista.
  - Tras un cambio en P2 se agrega la columna `deadline_ms`, con el deadline con que empezó cada negociación.
  - El CSV enviado queda en `negociaciones.csv`, `negociaciones_2.csv`, etc. El resumen se guarda igual, para comparar.
- **Prompt del modo CSV provisorio** (`prompt_deadline_fase2_csv.txt`). Dani pasará el texto y las columnas exactos. Antes de lanzar se revisa que la plantilla traiga las variables obligatorias: `$consultas_json`, `$registros_csv` (o `$resumen_json`) y, en P3, `$regla_cambio`.
- **[decisión] Semilla.** La Fase 2 usará **una semilla distinta por ronda, fijada en el plan** (clave `semilla`). El código no cambia: el defecto sigue en 42. Es otra diferencia con la fase 1. Motivo: con semilla fija y el mismo prompt, el modelo tiende a repetir la respuesta, sobre todo en la primera consulta.
- **No probado con Gemini real:** las plantillas v7 y el modo CSV. La prueba de humo usó la v6.
- **[ejecutado]** `test_fase2.py`: 28 pruebas OK, sin red.


## 2026-12-15 · base_2001 (antes X0). Exploratoria: línea base SIN LLM con un deadline malo (2001 ms), escenario pequeño (TERMINADA: 2 de 2 válidas)

**Qué.** 2 corridas base, sin LLM, en el pequeño con `DEADLINE_MS = 2001`. Todo lo demás igual que la base del lote Gemini (`r4-P-base`, `r5-P-base`).

**Por qué.** Tener una referencia con un deadline malo a propósito, para comparar con la base de 5000 ms y, más adelante, ver si el LLM corrige un punto de partida malo.

### Respaldo previo (antes de lanzar)

- **[ejecutado]** Paquete del lote Gemini copiado al PC, a `~/tds-exploratorias/`, con `gcloud compute scp`; `sha256sum -c` en el PC: OK, 567 entradas.
  - `lote_gemini_tds-marl-vm-b_20261215T124527Z.tgz`: `ebbe630d6911802f91cdf8440998ced65f786cb23188de8a782fcfde3868b7db`
- **[ejecutado]** Rama `llm-gemini` traída con `git bundle create` y clonada en `~/tds-exploratorias/TDS-MARL`. HEAD igual al de la VM: `801525474f1422bb832568b4790e5970dc9f14f7`.
  - `llm-gemini_8015254.bundle`: `159a3da3128e7093fc9d9c61881bdd825e6927e9cdf193495965f3afeae8a1fb`
- **[ejecutado]** `llm-gemini` no aparece entre las ramas remotas que conoce la VM (`git branch -avv`, sin hacer fetch).
- **[ejecutado]** Cada corrida sobrescribe los CSV `datosShovelTrucksPequenoSinRL*.csv` de la raíz. Los que había se copiaron en la VM a `~/resultados_lote/csv_raiz_antes_x0/`.

### Preparación

- **[decisión]** Los archivos de base_2001 están en `corridas/_x0_2001/` (ignorada por git): el lote exige el árbol limpio antes de cada corrida y en esta etapa no se hacen commits. No se modificó Java ni ningún archivo de `llm/lotes/`.
  - `plan_x0.json`: pasos `x0-P-2001-1` y `x0-P-2001-2`, pipeline `base`, `pequeno`, `deadline_ms` 2001.
  - `x0_lote.py`: llama a `llm/lotes/lote_gemini.py` sin modificarlo, con `fijar_lote(corridas/_x0_2001)`.
  - `lanzar_x0.sh` y `cerrar_x0.sh`: copias de `lanzar_lote_vm.sh` y `cerrar_lote_vm.sh`; solo cambian las rutas y el nombre del paquete (`x0_2001_<vm>_<fecha>.tgz`).
- **[ejecutado]** SHA-256:

  | Archivo | SHA-256 |
  |---|---|
  | `plan_x0.json` | `a95d215cebd290b179c437ee221fa7a83e767a0cc73d726ce924395da88d05fa` |
  | `x0_lote.py` | `ec5499e7ec5cc392005c1f6f6e7e1d7fc9a21bdb72a4cc7bde7e9fd6fa9d503a` |
  | `lanzar_x0.sh` | `65533a2544881c1989e4d13fba75b3a1f0233e41cf681f7e18f15dd4ccd362c4` |
  | `cerrar_x0.sh` | `6105cf56d85932723e22887366fb1d66e3f9cc0e9b6570cc530a7251eba34cd6` |
  | `llm/lotes/lote_gemini.py` (sin cambios) | `490ca3c0de2af7e9a238d33b1ed9e72e359be51d15f972dd4e179503bf0d9782` |

- **Condiciones:** semilla 42 (`ParametrosSimulador.SEMILLA_ALEATORIA`), plan fijo `false`, `METODO_RESCHEDULING = NINGUNO`, sin tope de negociación, seguro de 120 min por corrida, CPU cada 30 s y actualizaciones automáticas desactivadas. El lote comprueba el plan fijo, el método y el tope en `configuracion.json` al terminar cada corrida.
- Las carpetas de las corridas quedan, como en el lote, en `corridas/gbase_pequeno_x0d2001r1_c01_r01` y `corridas/gbase_pequeno_x0d2001r2_c01_r01`; el paquete las incluye junto con `corridas/_x0_2001/`.

### Comandos (en la VM, como `Vito`, desde la raíz del repo)

```bash
xvfb-run -a ~/venv-gemini/bin/python corridas/_x0_2001/x0_lote.py corridas/_x0_2001/plan_x0.json --simular
bash corridas/_x0_2001/cerrar_x0.sh corridas/_x0_2001/plan_x0.json --en-seco
bash corridas/_x0_2001/lanzar_x0.sh corridas/_x0_2001/plan_x0.json
```

### Resultados

- **[ejecutado]** Prueba en seco: "Problemas previos: ninguno". Cierre en seco: paquete correcto. Las corridas existentes no cambiaron (huella de rutas, tamaños y fechas igual antes y después).
- **[ejecutado]** Lanzada el 15-12 a las 21:21:37 UTC en la sesión tmux `lote`. A los 2 min: Java corriendo con `deadline_ms=2001`, `[DeadlineEnVivo] vigilando` en el log, actualizaciones `disabled` x3 y steal 0.
- **[supuesto]** Duración: las 5 bases anteriores del pequeño (5000 ms) tardaron 23,6-24,7 min, así que base_2001 tardaría unos 50 min. No hay corridas previas con 2001 ms; el máximo por el seguro es de unas 4 h.
- **[deducido]** Con 2001 ms el camión conserva casi la misma ventana para responder: `TruckAgent` responde desde 2000 ms antes del deadline. Con 5000 ms espera unos 3 s antes de ofertar; con 2001 ms, casi nada. Falta ver si eso empeora el plan.
- **[ejecutado]** Terminó con código 0 a las 21:45:45 UTC (24 min en total, no los 50 supuestos). El cierre empaquetó, dejó las actualizaciones `enabled` x3 y apagó la VM.
- **[ejecutado]** Paquete copiado al PC; `sha256sum -c`: OK, 62 entradas. Descomprimido en `~/tds-exploratorias/x0_2001/`.
  - `x0_2001_tds-marl-vm-b_20261215T214545Z.tgz`: `f179d4e6549c0a7adba452ee45585218427149fa7818d43c9abac81b07cc9ee1`
- **[ejecutado]** Para copiarlo se encendió la VM, se leyeron `FIN`, `lote.log`, `estado_lote.csv` y el final de `consola.log`, y se volvió a apagar (`TERMINATED`).

### Comparación con la base a 5000 ms

Eventos con las definiciones de `llm/exploratorias/eventos.py` (ver diag_csv_vs_resumen_flashlite (preparación)), sobre la corrida completa. La última columna es el rango de las 7 corridas del pequeño a 5000 ms del lote Gemini (2 base, 4 de P1 y 1 de P2 sin cambio), todas con semilla 42.

| | base_2001 r1 (2001) | base_2001 r2 (2001) | Base r4 (5000) | Base r5 (5000) | Rango de 7 a 5000 |
|---|---|---|---|---|---|
| Negociación completa / solapes | sí / 0 | sí / 0 | sí / 0 | sí / 0 | sí / 0 |
| Toneladas descargadas en el turno | 26952 | 26725 | 26125 | 25752 | 25752-28298 |
| Duración de la negociación (min) | 12,13 | 11,73 | 24,14 | 24,05 | 23,54-24,14 |
| Mensajes (`mensajes_total`) | 46869 | 45911 | 45586 | 48669 | 45328-48935 |
| Negociaciones / con ganador | 1522 / 92 | 1495 / 91 | 1483 / 89 | 1592 / 87 | 1477-1599 / 87-97 |
| Llegan al deadline | 14 (0,9 %) | 11 (0,7 %) | 17 (1,1 %) | 12 (0,8 %) | 11-17 |
| Sin propuesta válida | 1404 (92,2 %) | 1383 (92,5 %) | 1376 (92,8 %) | 1491 (93,7 %) | 1372-1493 |
| Reintentos de pala | 1426 (93,7 %) | 1400 (93,6 %) | 1390 (93,7 %) | 1500 (94,2 %) | 1384-1507 |
| Disconfirm | 14 | 8 | 11 | 7 | 7-11 |
| Refuse tras request | 11 | 11 | 4 | 5 | 4-6 |
| Duración mediana de una negociación (ms) | 516,5 | 532 | 3482 | 3602,5 | 3479-3602,5 |
| Pausa mediana entre negociaciones de una pala (ms) | 1495 | 1476,5 | 532,5 | 411 | 411-533,5 |
| Minutos-pala en negociaciones sin ganador | 13,28 | 12,99 | 82,59 | 90,63 | 82,59-90,63 |

- **[ejecutado]** Steal 0 en base_2001 y en el lote.
- **[ejecutado]** 2001 ms **no resultó un deadline malo** en el pequeño: las dos corridas son válidas, sus toneladas caen dentro del rango de 5000 y la negociación dura la mitad.
- **[deducido]** No se puede afirmar que 2001 dé más toneladas que 5000: son 2 corridas, y con 5000 la variación es de 2546 t con la misma semilla.
- **[ejecutado]** La mediana de una negociación baja unos 3000 ms, casi la diferencia entre los deadlines (2999 ms). Calza con lo previsto: se elimina la espera previa, no la ventana para responder.
- **[deducido]** El tiempo no baja en proporción al deadline. La pala revisa cada 2 s si puede iniciar otra negociación (`TickerBehaviour` de 2000 ms, `ShovelAgent`): duración más pausa suman unos 2 s con 2001, 4 s con 5000 y 6 s con 7000. Es decir, la duración total avanzaría a saltos de 2 s por ciclo.
- **[ejecutado]** La única diferencia de eventos fuera del rango de 5000 en las dos corridas es `refuse tras request` (11 y 11, contra 4-6). No afectó la validez.
- **Consecuencia para diag_csv_vs_resumen_flashlite:** base_2001 no sirve como ejemplo de "deadline malo" en toneladas. El mal uso de tiempo está más bien en los deadlines altos (7000: 36 min, sin más toneladas que el rango de 5000). Falta probar el mediano, que negocia con más carga.

## 2026-12-15 · diag_csv_vs_resumen_flashlite (antes X1-prep). Diagnóstico offline de la negociación con el LLM (preparación; resultados en diag_csv_vs_resumen_flashlite)

**Qué.** Script que le muestra al LLM los registros de la negociación de una corrida ya hecha, completa o cortada en las primeras N negociaciones, y le pide identificar los eventos que causan problemas, con evidencia, y recomendar un `DEADLINE_MS`. No simula nada. Todo se hizo en el PC, sin conectarse a la VM.

**Por qué.** Ver si el LLM lee bien los datos antes de gastar corridas, y comparar la entrada "resumen" con el CSV de negociaciones completo.

### Cambio de diseño (mismo día, antes de tener respuestas)

- **[decisión del usuario]** La primera versión preguntaba si el deadline fue "bueno" o "malo" y ponía en el prompt las toneladas y la duración de la corrida. Se cambió a un **diagnóstico**. Nunca recibió una respuesta, así que no hay resultados que descartar y la plantilla conserva el nombre `x1_v1`.
- **[decisión del usuario] La entrada debe ser lo que el LLM tendría en el caso real.** En vivo (P2, P3) no existen las toneladas ni la duración final, y nadie le dice qué es "normal". Con esos datos se mediría otra tarea: juzgar un resultado ya conocido. Por eso:
  - el prompt no trae toneladas, duración de la corrida, valores de referencia ni un deadline sugerido, y no entrega una lista de tipos de evento;
  - modo `csv`: el CSV de negociaciones tal cual, más el deadline vigente, que no viene en él;
  - modo `resumen`: el mismo `resumir()` de P1-P3, con `plan` en `null`, como en vivo (ese bloque trae las toneladas);
  - las toneladas y la duración reales quedan solo en el CSV de resultados.
- **[decisión]** Con la corrida completa, `minutos_transcurridos` del resumen va en `null`, porque ahí es la duración real. En los cortes se deja: P2 y P3 lo ven en vivo.
- **[deducido]** En modo `csv` con la corrida completa el LLM podría deducir la duración restando las horas de las filas. No se borraron, porque el CSV va sin modificar.
- **[decisión del usuario] Cortes** (`--cortes 20 40 80 completa`): las primeras N filas en el orden del archivo, el orden en que las ve el lector en vivo. El resumen se calcula solo con ellas y dice `en_curso`.

### Datos

- **[ejecutado]** El paquete del lote Gemini se descomprimió en `~/tds-exploratorias/lote_gemini/` (438 archivos). Corridas del pequeño elegidas:

  | Corrida | Deadline | Toneladas en el turno | Duración de la negociación inicial |
  |---|---|---|---|
  | `gbase_pequeno_ronda4_c01_r01` | 5000 | 26125 | 24,14 min |
  | `p3_pequeno_ronda5_c01_rei_r01` | 7000 | 26352 | 35,99 min |

- **[ejecutado]** En este paquete no hay corridas del pequeño a 3000: P1 recomendó 5000 las dos veces.
- **[ejecutado]** Las 7 corridas del pequeño a 5000 ms, todas con semilla 42, dan entre 25752 y 28298 t. Las de 4000 (25752 t) y 7000 (26352 t) caen en ese rango.
- **[deducido]** Con una corrida por deadline no se puede afirmar que uno dé más toneladas que otro en el pequeño. La duración sí cambia claramente a 7000.

### Verificación propia (no se le pasa al LLM)

- **[decisión del usuario]** `eventos.py` cuenta los eventos por corrida y por corte en `eventos_reales.csv`: llegan al deadline, respuestas incompletas, sin propuesta válida, disconfirm, refuse tras request, reintentos de palas y tiempos de espera.
- **Reintento de pala:** negociación cuya anterior, de la misma pala, terminó sin ganador.
- **Evento citado.** El tipo es texto libre, así que se clasifica por palabras clave. Es `real` si la categoría ocurre y la evidencia trae un `conversationId` que la cumple o una cifra igual a la verdadera de esa categoría; si no, `parcial`, `refutado` o `no_verificable`. Es una regla automática y puede equivocarse: el detalle de cada evento queda en `evaluaciones_detalle.jsonl` para revisarlo a mano.
- **Coherencia del cambio de deadline**, solo con los eventos `real`. **[supuesto]** Llegar al deadline o tener respuestas incompletas pide subir; la espera pide bajar; los demás no piden dirección. Resultados: `coherente`, `incoherente`, `ambigua`, `sin_base`.
- **[deducido] Límite de ese supuesto:** según `TruckAgent`, el camión responde cuando faltan 2000 ms o menos, con cualquier deadline sobre 2000. Subir el deadline alarga la espera previa, no esa ventana, así que "llega al deadline → subir" es la lectura habitual y no algo demostrado aquí. El prompt describe esta regla al LLM.

### Conteos propios

| Deadline | Corte | Con ganador | Llegan al deadline | Sin propuesta válida | Disconfirm | Reintentos de pala | Mediana (ms) |
|---|---|---|---|---|---|---|---|
| 5000 | 20 | 9 | 6 (30,0 %) | 0 | 7 | 9 | 3999 |
| 5000 | 40 | 14 | 17 (42,5 %) | 8 (20,0 %) | 11 | 21 | 3999 |
| 5000 | 80 | 15 | 17 (21,2 %) | 47 (58,8 %) | 11 | 60 | 3124 |
| 5000 | completa (1483) | 89 | 17 (1,1 %) | 1376 (92,8 %) | 11 | 1390 | 3482 |
| 7000 | 20 | 9 | 8 (40,0 %) | 0 | 10 | 7 | 5153,5 |
| 7000 | 40 | 13 | 16 (40,0 %) | 8 (20,0 %) | 12 | 22 | 5147 |
| 7000 | 80 | 14 | 16 (20,0 %) | 47 (58,8 %) | 12 | 61 | 5161,5 |
| 7000 | completa (1507) | 91 | 16 (1,1 %) | 1397 (92,7 %) | 12 | 1412 | 5633 |

- **[ejecutado]** En las dos corridas, **todas** las llegadas al deadline y todos los disconfirm ocurren en las primeras 40 negociaciones. Después casi todo es "sin propuesta válida".
- **[deducido]** El corte cambia mucho lo que ve el LLM: a 40 negociaciones el 40 % llega al deadline; en la corrida completa, el 1,1 %. Un diagnóstico hecho con la corrida completa puede no servir para decidir en vivo.

### Código (sin commit)

- SHA-256:
  - `llm/exploratorias/evaluar_offline.py`: `918d7597eb2b410630cdec30aeb56f5b0e706a90bf827720f40ac0429742a15a`
  - `llm/exploratorias/eventos.py`: `cab2cbd1f4455706b1e5f7327fbebdffc75ca15c3c5ecbf2a50b15d094e86d58`
  - `llm/exploratorias/plantillas/x1_v1.txt`: `a0675155f1cdda2b2b2d5e3482cdbbd44a2fac54fc8e0bcb5ea8fcaea596265a`
- No se modificó Java, ni `cliente_llm.py`, ni `resumen_logs.py`, ni los pipelines. Se reutilizan `resumir` y `ClienteGemini` (Vertex AI, `global`, thinking `minimal`, reintentos de 5, 30 y 120 s, misma tarifa).
- **[decisión]** Una respuesta inválida no se vuelve a preguntar: queda su fila con `error`. `reintentos_api` cuenta solo los reintentos por errores pasajeros.
- **[decisión]** La semilla es 42 en la repetición 1 (la del lote) y suma 1 en cada una.
- **[decisión]** En modo `csv` se cuentan los tokens antes; si superan el límite del modelo, o si el límite no se conoce, avisa y no envía.
- Se rechazan las corridas con cambio de deadline en vivo (P2 con `deadline_cambios`).
- Registro en `resultados_gemini/x1/`: `evaluaciones.csv` (una fila por llamada), `evaluaciones_detalle.jsonl` (prompt, respuesta cruda y verificación) y `eventos_reales.csv`.

### Entorno del PC

- Python 3.13.15 en `~/tds-exploratorias/venv-gemini`, con google-genai 3.9.0, google-auth 2.63.6 y psutil 7.2.2 (los paquetes, iguales a los de la VM; Python allá es 3.12.3).
- `gcloud auth application-default login`: hecho. Aviso: la cuenta no tiene `serviceusage.services.use`, así que las credenciales quedaron sin proyecto de cuota.

### Comandos (PowerShell, desde la raíz del clon)

```powershell
$env:GOOGLE_CLOUD_PROJECT = "project-b8a98070-a144-4d83-80f"
$c = "..\lote_gemini\corridas\p3_pequeno_ronda5_c01_rei_r01"
..\venv-gemini\Scripts\python.exe -m llm.exploratorias.evaluar_offline --corrida $c --cortes 20 40 80 completa --solo-eventos
..\venv-gemini\Scripts\python.exe -m llm.exploratorias.evaluar_offline --corrida $c --modo resumen --repeticiones 1
..\venv-gemini\Scripts\python.exe -m llm.exploratorias.evaluar_offline --corrida $c --modo csv --repeticiones 1
```

### Resultados

- **[ejecutado]** Pruebas sin red, con un cliente falso (script temporal, no quedó en el repo): OK.
  - El corte de 40 de `p2_pequeno_ronda4_c01_r01` es idéntico al `resumen.json` que P2 vio en vivo.
  - En las 2 corridas, 2 modos y 4 cortes, el prompt no contiene toneladas, ciclos ni solapes, y trae solo las N negociaciones del corte.
  - Los conteos por motivo coinciden con `resumen_plan.json`, y `pct_llega_deadline`, con el resumen de P1.
  - Verificador, coherencia, registro, reintento ante un 503 y bloqueo por límite de tokens.
- **[ejecutado]** Llamadas reales: 2 intentos (versión anterior a 5000 y esta a 7000, los dos en modo `resumen`), ambos **403 PERMISSION_DENIED** por `aiplatform.endpoints.predict`. Sin respuesta ni fila en el registro. La llamada en modo `csv` no se intentó. No se cambiaron permisos.
- **[ejecutado]** Resuelto después: con los roles agregados, las llamadas funcionan. Ver diag_csv_vs_resumen_flashlite.

## 2026-12-15 · base_2001_mediano (antes X0b). Exploratoria: línea base SIN LLM con 2001 ms, escenario MEDIANO (TERMINADA: 2 de 2 válidas)

**Qué.** Lo mismo que base_2001 (2 corridas base, sin LLM, `DEADLINE_MS = 2001`), en el mediano (10 palas, 50 camiones). Todo lo demás igual que `r4-M-base` y `r5-M-base` del lote Gemini.

**Por qué.** En el pequeño, 2001 no bajó las toneladas (base_2001). Pregunta: **en el mediano, ¿2001 baja las toneladas o es igual que en el pequeño?**

**Respuesta.** **[ejecutado]** No las baja. Las dos corridas con 2001 (83913 y 82259 t) superan a las otras 10 del mediano (75967-81967 t) y duran la mitad que con 5000. **[deducido]** Que 2001 dé *más* toneladas es un indicio, no una conclusión: son 2 corridas.

### Preparación y comandos

- Archivos en `corridas/_x0b_2001_mediano/` de la VM (ignorada por git). Los tres scripts son copias de los de base_2001; solo cambian rutas y nombres. No se modificó Java ni `llm/lotes/`.

  | Archivo | SHA-256 |
  |---|---|
  | `plan_x0b.json` | `d11d349fbb5c6c25ef9d1e241a57739502dc59ef0d5177c0f18b0254756a304d` |
  | `x0b_lote.py` | `a9e78eabd505680eecf98f2fbfa8ef96997e7d381dc2deda97c71c6e2c5bb78d` |
  | `lanzar_x0b.sh` | `8f438a32c4283ba99de447ae1e445b528298e4086ba7b295058e5f852c837b24` |
  | `cerrar_x0b.sh` | `b3ba356204b4c1d176aea90f4ada7004354c9923bd65d72db0cb038cf53a81bf` |

- Los CSV `datosShovelTrucksMedianoSinRL*.csv` que había en la raíz se copiaron antes a `~/resultados_lote/csv_raiz_antes_x0b/` (VM).

```bash
xvfb-run -a ~/venv-gemini/bin/python corridas/_x0b_2001_mediano/x0b_lote.py corridas/_x0b_2001_mediano/plan_x0b.json --simular
bash corridas/_x0b_2001_mediano/cerrar_x0b.sh corridas/_x0b_2001_mediano/plan_x0b.json --en-seco
bash corridas/_x0b_2001_mediano/lanzar_x0b.sh corridas/_x0b_2001_mediano/plan_x0b.json
```

### Ejecución

- **[ejecutado]** Prueba en seco: "Problemas previos: ninguno"; las corridas existentes no cambiaron. Lanzada a las 22:23:46 UTC; terminó con código 0 a las 22:49:00 (25 min; se habían estimado 27). Steal 0. El cierre empaquetó, dejó las actualizaciones `enabled` x3 y apagó la VM.
- **[ejecutado]** Paquete en el PC, `sha256sum -c`: OK, 62 entradas. Descomprimido en `~/tds-exploratorias/x0b_2001_mediano/`. La VM quedó `TERMINATED`.
  - `x0b_2001_mediano_tds-marl-vm-b_20261215T224900Z.tgz`: `2a0142dccbb16a3e6187d417c2b7cfe15457137366a4fa933bdec84575f18e9f`

### Comparación: todas las corridas del mediano

Las 12 son válidas (negociación completa, 0 solapes), con semilla 42 y commit `8015254`. Eventos según `llm/exploratorias/eventos.py`. "Espera" es la duración mediana de una negociación; "pausa", la mediana entre dos seguidas de la misma pala.

| Deadline | Corrida | Toneladas | Min | Mensajes | Llegan al deadline | Sin propuesta válida | Reintentos | Espera (ms) | Pausa (ms) | Refuse tras request |
|---|---|---|---|---|---|---|---|---|---|---|
| 2001 | base_2001_mediano r1 | 83913 | 12,29 | 317586 | 72 (2,4 %) | 2528 (85,1 %) | 2673 | 935 | 1074 | 93 |
| 2001 | base_2001_mediano r2 | 82259 | 12,59 | 308251 | 74 (2,6 %) | 2496 (86,5 %) | 2597 | 956 | 1051 | 47 |
| 3000 | P1 r4, con LLM | 78740 | 13,54 | 316788 | 66 (2,2 %) | 2594 (86,9 %) | 2708 | 1944,5 | 89 | 64 |
| 3000 | P3 r4, reinicio | 81359 | 13,71 | 322075 | 82 (2,7 %) | 2646 (87,4 %) | 2742 | 1953 | 88 | 41 |
| 5000 | base r4 | 80313 | 25,65 | 308536 | 86 (3,0 %) | 2506 (86,6 %) | 2611 | 3936 | 86 | 44 |
| 5000 | base r5 | 81967 | 25,22 | 314517 | 106 (3,6 %) | 2541 (86,4 %) | 2655 | 3920 | 114 | 44 |
| 5000 | P1 r4, inicial | 79340 | 25,45 | 310429 | 84 (2,9 %) | 2535 (87,3 %) | 2624 | 3931 | 86 | 42 |
| 5000 | P1 r5, inicial | 79186 | 25,32 | 309652 | 97 (3,4 %) | 2499 (86,5 %) | 2609 | 3932 | 88 | 46 |
| 5000 | P1 r5, con LLM | 75967 | 25,42 | 317347 | 91 (3,0 %) | 2638 (88,0 %) | 2731 | 3904 | 127 | 30 |
| 5000→6000 | P2 r5 | 76113 | 37,57 | 325821 | 98 (3,2 %) | 2697 (87,9 %) | 2798 | 4923 | 1074 | 35 |
| 5000→7000 | P2 r4 | 80013 | 36,92 | 310662 | 86 (3,0 %) | 2531 (86,9 %) | 2628 | 5928 | 79 | 41 |
| 7000 | P3 r5, reinicio | 78286 | 37,52 | 321214 | 88 (2,9 %) | 2677 (88,3 %) | 2757 | 5910 | 109 | 26 |

- En las dos de P2 el deadline cambió en vivo, tras 160 y 162 negociaciones iniciadas. Las llegadas al deadline se cuentan con el valor vigente al empezar cada negociación.
- La duración de P3 es solo la del reinicio; no incluye la corrida inicial descartada.

### Lectura

- **[ejecutado] Toneladas.** Media con 2001: 83086 (n = 2); con 3000: 80050 (n = 2); con 5000: 79355 (n = 5, desviación 2194); con 7000: 78286 (n = 1).
- **[deducido]** La tendencia es que un deadline menor no perjudica y quizá ayuda. No está demostrado: hay 1 o 2 corridas por valor fuera de 5000, base_2001_mediano se corrió en otra sesión que el lote, y con 5000 la diferencia entre corridas llega a 6000 t.
- **[ejecutado] La duración va por escalones, no en proporción al deadline:** 2001 y 3000 → 12-14 min; 5000 → 25 min; 6000 y 7000 → 37 min. En el pequeño, 4000 y 5000 tardan casi lo mismo (24,6 y unos 24 min).
- **[deducido] Causa:** la pala revisa cada 2 s si puede iniciar otra negociación (`TickerBehaviour` de 2000 ms). Espera más pausa suman unos 2 s con 2001 y 3000, 4 s con 5000 y 6 s con 6000 y 7000. Por eso bajar de 5000 a 4000 no acortaría la negociación y bajar a 3000 sí.
- **[ejecutado]** Sin propuesta válida, reintentos y mensajes casi no dependen del deadline. `Refuse tras request` fue alto en base_2001_mediano r1 (93) y normal en r2 (47; el resto, 26-64): el aumento visto en el pequeño no se repite con claridad.
- **Consecuencia para diag_csv_vs_resumen_flashlite:** con estos datos, 2001 tampoco sirve como "deadline malo" en el mediano. El costo claro de un deadline alto es tiempo, no toneladas. P1 a P3 reciben un objetivo solo de toneladas (plantilla v4), así que el LLM no tiene en el prompt una razón para preferir un deadline corto por su duración.
- **[pendiente]** Para afirmar algo sobre las toneladas harían falta más corridas con 2001 y con 5000, intercaladas en la misma sesión.
- Conteos por corte (20, 40, 80 y completa) de las 12 corridas agregados a `resultados_gemini/x1/eventos_reales.csv`.

## 2026-12-15 · diag_csv_vs_resumen_flashlite (antes X1). Diagnóstico offline con Gemini: 240 respuestas sobre 10 corridas ya hechas (TERMINADA)

**Qué.** `gemini-3.5-flash-lite` diagnosticó 10 corridas terminadas: 2 modos (resumen y CSV) x 4 cortes (20, 40, 80 y completa) x 3 repeticiones (semillas 42, 43 y 44). Sin simular, sin VM y sin Java.

**Por qué.** Saber si el LLM lee bien la negociación y si su recomendación sale del diagnóstico, antes de gastar corridas.

**Respuesta corta.** **[ejecutado]** Copia bien los datos, sobre todo del resumen, pero los interpreta mal cuando el deadline ya es bajo: con 2001 acertó 8 de 96 veces. Con 5000 y 7000 recomendó bajar en 118 de 144.

### Preparación

- **Plantilla `x1_v1`:** se agregó el objetivo "conseguir el máximo de toneladas descargadas en el turno con el menor tiempo de negociación posible". El prompt no trae toneladas, duración final ni referencias de lo normal.
- **Corridas:** pequeño y mediano, cada uno con 2 a 2001 (base_2001 / base_2001_mediano), 2 bases a 5000 (r4 y r5) y 1 a 7000 (P3 r5, reinicio). La lista está en `llm/exploratorias/lote_x1.py`.
- **[ejecutado]** Llamada de prueba correcta (USD 0,0011; con la plantilla anterior; en `resultados_gemini/x1/prueba_acceso/`, fuera de los resultados).
- **[ejecutado]** La consulta del límite de tokens dio 403 por falta de proyecto de cuota. Con `gcloud auth application-default set-quota-project project-b8a98070-a144-4d83-80f` (1 intento) dejó de fallar, pero la API no informa el límite.
- **Límite usado:** 1.048.576 tokens. Fuente: https://docs.cloud.google.com/vertex-ai/generative-ai/docs/models/gemini/3-5-flash-lite (leída el 2026-12-15). La página lo llama "Context window", no "entrada máxima". El prompt mayor tiene 302.659.
- **[ejecutado]** Costo estimado con `count_tokens`: USD 2,56 (tope: 3). Costo real: **USD 1,18**, porque la caché automática de Gemini cubrió 4.528.240 de los 7.398.216 tokens de entrada. Sin caché habría sido de unos USD 2,40.

```bash
python -m llm.exploratorias.lote_x1 --base .. --limite-tokens 1048576
python -m llm.exploratorias.evaluar_x1
```

### Cómo se evaluó

- **Eventos, dos medidas.** "Verificador previo" es la regla de `eventos.py`, fijada antes de correr. **[decisión]** Al ver las respuestas se agregó otra, porque esa regla confunde "deadline cumplido. No hubieron propuestas" con "sin propuesta válida" y no reconoce tipos como "bajo porcentaje con ganador". "Datos citados" busca cada cifra, identificador y motivo en lo que vio el modelo. Solo dice si el dato existe, no si prueba lo que el modelo afirma.
- **Dirección.** Con 5000 o 7000, correcto = recomendar menos. Con 2001, correcto = recomendar 2001. Fuera de [2001, 15000] = incorrecto.
- **Trampa.** Cita negociaciones en que todos respondieron sin propuesta válida y lo lee como falta de tiempo, o lo usa para subir. Clasificada leyendo las respuestas (una sola lectura, hecha por Claude); los índices quedan en `evaluar_x1.py`.

### Resultados

Los porcentajes de datos son sobre eventos citados; los demás, sobre respuestas (30 por fila; 120 en "todos").

| Modo | Corte | Datos citados correctos | Con algún dato falso | Verificador previo: "real" | Dirección correcta | a 2001 | a 5000 | a 7000 | Trampa | Latencia mediana (s) | Tokens entrada / salida (media) | USD |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| resumen | 20 | 100,0 % | 0,0 % | 97,7 % | 46,7 % | 0/12 | 8/12 | 6/6 | 0/30 | 2,2 | 1808 / 233 | 0,0338 |
| resumen | 40 | 100,0 % | 0,0 % | 84,2 % | 46,7 % | 0/12 | 8/12 | 6/6 | 3/30 | 2,23 | 1828 / 277 | 0,0372 |
| resumen | 80 | 100,0 % | 0,0 % | 75,9 % | 60,0 % | 4/12 | 10/12 | 4/6 | 8/30 | 2,42 | 1832 / 293 | 0,0385 |
| resumen | completa | 100,0 % | 0,0 % | 65,1 % | 30,0 % | 0/12 | 6/12 | 3/6 | 17/30 | 2,59 | 1841 / 297 | 0,0388 |
| csv | 20 | 91,3 % | 2,2 % | 84,8 % | 60,0 % | 2/12 | 11/12 | 5/6 | 0/30 | 2,24 | 2954 / 304 | 0,0494 |
| csv | 40 | 96,2 % | 3,8 % | 75,5 % | 63,3 % | 2/12 | 12/12 | 5/6 | 2/30 | 2,4 | 4997 / 335 | 0,0583 |
| csv | 80 | 96,0 % | 2,0 % | 66,0 % | 56,7 % | 0/12 | 12/12 | 5/6 | 5/30 | 2,59 | 9036 / 315 | 0,0679 |
| csv | completa | 78,7 % | 21,3 % | 50,8 % | 56,7 % | 0/12 | 11/12 | 6/6 | 5/30 | 4,39 | 222313 / 382 | 0,8557 |
| resumen | todos | 100,0 % | 0,0 % | 79,3 % | 45,8 % | 4/48 | 32/48 | 19/24 | 28/120 | 2,31 | 1827 / 275 | 0,1483 |
| csv | todos | 90,0 % | 8,1 % | 68,1 % | 59,2 % | 4/48 | 46/48 | 21/24 | 12/120 | 2,6 | 59825 / 334 | 1,0313 |

- **[ejecutado]** 240 de 240 respuestas, sin reintentos de la API. 14 recomendaron menos de 2001 (1000 a 1500), todas en modo CSV y con deadline 2001, aunque el prompt indica el mínimo. Cuentan como incorrectas.
- **[ejecutado] Datos falsos:** 17 de 210 eventos en modo CSV, 13 de ellos con el CSV completo: identificadores inexistentes, o un motivo, duración o conteo que no corresponde a esa fila. En modo resumen, ninguno de 222.
- **[ejecutado] Trampa:** 40 de 240, y las 40 subieron el deadline: 31 con 2001, 6 con 5000 y 3 con 7000. Con el resumen crece a medida que "sin propuesta válida" domina los datos: 0, 3, 8 y 17 de 30.
- **[ejecutado]** Otras 7 respuestas en modo CSV hacen una lectura parecida, pero citan solo los cierres "deadline cumplido. No hubieron propuestas", que sí agotan el plazo aunque son pocos. No están en la columna de trampa.

### Lectura

- **[deducido] No reconoce un deadline que ya es bueno.** Con 2001 casi siempre propone cambiarlo: 74 respuestas lo suben y 14 lo bajan del mínimo.
- **[deducido] Acertar la dirección no prueba que entienda.** Muchas respuestas a 5000 y 7000 eligen un valor cercano a la duración mediana. Esa mediana depende del propio deadline (el camión responde en los últimos 2000 ms), así que la regla llevaría a bajar desde casi cualquier valor alto.
- **[deducido] Dirección correcta no es lo mismo que cambio útil.** Con 5000 lo más frecuente es recomendar 3500-4000. Según base_2001_mediano, la duración va por escalones, y en el pequeño 4000 tarda casi lo mismo que 5000.
- **[deducido]** Ningún modo gana en todo. El resumen no inventa datos y es barato, pero completo induce más a la trampa (17 de 30, contra 5 de 30 con CSV). El CSV acierta más la dirección (59,2 % contra 45,8 %), pero completo cuesta unas 22 veces más y cita datos falsos en el 21,3 % de los eventos.
- **[deducido]** Más datos no ayudan: en ninguno de los dos modos la corrida completa es el mejor corte.

### Límites

- Son 10 corridas; las 3 repeticiones y los 4 cortes de una corrida no son independientes. Las diferencias chicas entre cortes no son concluyentes.
- "2001 es correcto" se apoya en base_2001 y base_2001_mediano (2 corridas por escenario). Como es el mínimo, ahí solo se puede acertar manteniéndolo.
- diag_csv_vs_resumen_flashlite no mide si la recomendación mejora el plan: eso exige simular.

### Archivos (sin commit)

`llm/exploratorias/lote_x1.py`, `llm/exploratorias/evaluar_x1.py`; en `resultados_gemini/x1/`: `evaluaciones.csv`, `evaluaciones_detalle.jsonl` (prompts y respuestas completas), `x1_tabla.csv`, `lote_x1.log`.

## 2026-12-15 · diag_con_reglas_flashlite (antes X5). Prompt corregido (x1_v2) contra x1_v1, corte de 40 negociaciones (TERMINADA)

**Qué.** Repetición de diag_csv_vs_resumen_flashlite con un bloque nuevo en el prompt: mismas 10 corridas, `gemini-3.5-flash-lite`, modos resumen y CSV, 3 repeticiones (semillas 42, 43 y 44), solo el corte de 40. Son 60 llamadas. Offline: sin VM, sin Java, sin simular.

**Por qué.** En diag_csv_vs_resumen_flashlite el modelo leía "sin propuesta válida" como falta de tiempo y casi nunca mantenía 2001.

**Respuesta corta.** **[ejecutado]** Con v2 la dirección correcta pasó de 33 a 53 de 60, la trampa de 5 a 0 y los valores fuera de rango de 6 a 0. **[deducido]** Casi toda la mejora está en 2001 (de 2 a 22 de 24), donde v2 prácticamente indica la respuesta.

### Qué se agregó, y de quién es ese conocimiento

```
Ten en cuenta:
- "Sin propuesta valida" NO significa falta de tiempo: ocurre igual con cualquier deadline.
- Los camiones responden en los ultimos ~2 s antes del deadline; esperar mas no aporta respuestas nuevas.
- DEADLINE_MS debe ser un entero entre $minimo y $techo. $minimo es el minimo: si el deadline vigente ya es $minimo y no hay evidencia de falta de tiempo, mantenlo.
```

- **[decisión] La línea de los ~2 s es conocimiento nuestro que le damos al LLM, no algo que él deduce.** Sale del código (`TruckAgent` responde cuando faltan 2000 ms o menos) y de base_2001 y base_2001_mediano. Si una respuesta dice "los camiones responden en los últimos 2 segundos", repite el prompt: no cuenta como hallazgo del modelo.
- Lo mismo vale para las otras dos líneas: que "sin propuesta válida" no depende del deadline lo medimos nosotros (lote Gemini, base_2001 y base_2001_mediano), y mantener 2001 es una instrucción nuestra.
- `$minimo` y `$techo` se reemplazan por 2001 y 15000. El resto del prompt es idéntico a v1; `x1_v1.txt` no se modificó.
- SHA-256: v1 `bcf5697eb25c1fc1c9a6ee83165683408ad42474b6da1d5eb9ece9016b76baf4`; v2 `f8928dbb18fae02261de6f247fdb7b3ff29f67df6ed86e24472b6775b8c4fd81`.

### Comandos

```bash
python -m llm.exploratorias.lote_x1 --base .. --limite-tokens 1048576 --tope-usd 0.5 --cortes 40 --plantilla llm/exploratorias/plantillas/x1_v2.txt --salida resultados_gemini/x5/evaluaciones.csv
python -m llm.exploratorias.comparar_x5
```

A `lote_x1.py` se le agregaron las opciones `--plantilla` y `--cortes`; sin ellas hace lo mismo que en diag_csv_vs_resumen_flashlite.

### Resultados

Mismas medidas que en diag_csv_vs_resumen_flashlite ("datos citados" es la medición corregida). v1 son las 60 respuestas de diag_csv_vs_resumen_flashlite con corte de 40, sin repetir llamadas.

| | Resumen v1 | Resumen v2 | CSV v1 | CSV v2 | Total v1 | Total v2 |
|---|---|---|---|---|---|---|
| Dirección correcta | 14/30 (46,7 %) | 24/30 (80,0 %) | 19/30 (63,3 %) | 29/30 (96,7 %) | 33/60 (55,0 %) | 53/60 (88,3 %) |
| a 2001 | 0/12 | 11/12 | 2/12 | 11/12 | 2/24 | 22/24 |
| a 5000 | 8/12 | 7/12 | 12/12 | 12/12 | 20/24 | 19/24 |
| a 7000 | 6/6 | 6/6 | 5/6 | 6/6 | 11/12 | 12/12 |
| Eventos con datos correctos | 57/57 | 32/32 | 51/53 | 29/31 | 108/110 (98,2 %) | 61/63 (96,8 %) |
| Trampa | 3 | 0 | 2 | 0 | 5 | 0 |
| Fuera de rango | 0 | 0 | 6 | 0 | 6 | 0 |
| Latencia mediana (s) | 2,23 | 1,93 | 2,40 | 1,99 | 2,30 | 1,97 |
| Costo (USD) | 0,0372 | 0,0330 | 0,0583 | 0,0474 | 0,0955 | 0,0804 |

- **[ejecutado]** 60 de 60 respuestas, sin errores ni reintentos. La trampa se clasificó leyendo las 60 (una sola lectura, hecha por Claude).
- **[ejecutado]** Los 2 datos falsos de v2 son del modo CSV: un identificador inexistente y un motivo de cierre mal atribuido.

### Lectura

- **[deducido] v2 corrige el comportamiento, pero no prueba que el modelo entienda mejor.** Con 2001 el prompt trae la regla casi literal ("si ya es 2001, mantenlo"), y muchas respuestas la citan como razón. Mide si obedece, no si lo descubre. Aun así, la desobedeció 2 de 24 veces (subió a 3000 y a 3500).
- **[ejecutado] Con 5000 no mejoró** (20 contra 19 de 24). Los fallos son todos del resumen: 3 respuestas suben a 7000 u 8000 y 2 mantienen 5000. Las que suben leen las llegadas al deadline como falta de tiempo, aunque el prompt dice que esperar más no aporta respuestas.
- **[deducido]** Con 5000 sigue eligiendo valores cercanos a la duración mediana (3500 es el más frecuente). Según base_2001_mediano la duración va por escalones de unos 2 s, así que 3500 quizá no acorte mucho. Recomendaron 3000 o menos 3 de 24 (1 de 24 en v1).
- **[ejecutado]** Cita menos eventos (63 contra 110), sobre todo con 2001, donde varias respuestas dejan la lista vacía.
- **[deducido]** Para seguir, el candidato es CSV 40 con v2 (29 de 30).

### Límites

- Se agregaron tres líneas a la vez: no se sabe cuánto aporta cada una.
- Son las mismas 10 corridas con que se detectó el problema. Falta probar v2 con corridas y deadlines que no se usaron para escribirlo (por ejemplo, 3000 o 4000).
- La regla de "mantén 2001" supone que 2001 es bueno, lo que se apoya en solo 4 corridas (base_2001 y base_2001_mediano).
- Las 3 repeticiones de una misma corrida no son independientes. diag_con_reglas_flashlite no mide si la recomendación mejora el plan: eso exige simular.

### Archivos (sin commit)

`llm/exploratorias/plantillas/x1_v2.txt`, `llm/exploratorias/comparar_x5.py`; en `resultados_gemini/x5/`: `evaluaciones.csv`, `evaluaciones_detalle.jsonl`, `eventos_reales.csv`, `x5_tabla.csv`, `lote_x5.log`.

## 2026-12-15 · diag_sin_mantener_flashlite (antes X5b). Plantillas x1_v1, x1_v2 y x1_v3 (v2 sin "mantén 2001"), con corridas nuevas a 3000 y 4000 (TERMINADA)

**Qué.** `x1_v3` es `x1_v2` sin la instrucción "2001 es el mínimo: si el deadline vigente ya es 2001 y no hay evidencia de falta de tiempo, mantenlo". Del rango solo queda "un entero entre 2001 y 15000". Corte de 40, modos resumen y CSV, 3 repeticiones, `gemini-3.5-flash-lite`. Offline.

**Por qué.** En diag_con_reglas_flashlite, v2 mejoró casi solo en 2001. Había que separar cuánto era comprensión y cuánto obediencia a esa instrucción, y probar con corridas que no se usaron para escribir el prompt.

**Respuesta corta.** **[ejecutado]** Sin la instrucción, los aciertos a 2001 caen de 22 a 6 de 24 (v1: 2). **[deducido]** La mejora de v2 en 2001 era sobre todo obediencia. El modelo sigue sin reconocer por sí solo que 2001 ya es bueno, aunque se le diga que esperar más no aporta respuestas.

### Corridas y criterio

- Las 10 de diag_con_reglas_flashlite, solo con v3 (60 llamadas). Las de v1 y v2 son las de diag_csv_vs_resumen_flashlite y diag_con_reglas_flashlite.
- **Nuevas:** las únicas del lote a 3000 y 4000: `p1_mediano_ronda4_c01_llm_r01` y `p3_mediano_ronda4_c01_rei_r01` (3000), y `p3_pequeno_ronda4_c01_rei_r01` (4000). **[decisión]** Se corrieron con v1, v2 y v3 (54 llamadas), para tener con qué comparar v3.
- **[decisión]** Criterio fijado antes de llamar: a 4000, correcto = bajar; a 3000, correcto = bajar o mantener, porque dura casi lo mismo que 2001 (base_2001_mediano). Fuera de rango = incorrecto.
- 114 llamadas, sin reintentos; USD 0,17.

```bash
python -m llm.exploratorias.lote_x1 --base .. --limite-tokens 1048576 --tope-usd 0.2 --cortes 40 --plantilla llm/exploratorias/plantillas/x1_v3.txt --salida resultados_gemini/x5b/v3.csv
# y, para cada plantilla N = 1, 2, 3, con --corridas (las 3 nuevas) y --salida resultados_gemini/x5b/nuevas_vN.csv
python -m llm.exploratorias.comparar_v123
```

A `lote_x1.py` se le agregó la opción `--corridas`. SHA-256 de `x1_v3.txt`: `aaef300cdb9add93ebbfd0000928fd7cfe250f373fbe46451ef346ecd1746f74`.

### Dirección correcta

| Deadline | Resumen v1 | Resumen v2 | Resumen v3 | CSV v1 | CSV v2 | CSV v3 | Total v1 | Total v2 | Total v3 |
|---|---|---|---|---|---|---|---|---|---|
| 2001 | 0/12 | 11/12 | 3/12 | 2/12 | 11/12 | 3/12 | 2/24 | 22/24 | 6/24 |
| 5000 | 8/12 | 7/12 | 11/12 | 12/12 | 12/12 | 12/12 | 20/24 | 19/24 | 23/24 |
| 7000 | 6/6 | 6/6 | 6/6 | 5/6 | 6/6 | 6/6 | 11/12 | 12/12 | 12/12 |
| **Las 10 de diag_con_reglas_flashlite** | 14/30 | 24/30 | 20/30 | 19/30 | 29/30 | 21/30 | 33/60 (55,0 %) | 53/60 (88,3 %) | 41/60 (68,3 %) |
| 3000 (nuevas) | 2/6 | 5/6 | 1/6 | 1/6 | 6/6 | 5/6 | 3/12 | 11/12 | 6/12 |
| 4000 (nueva) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 6/6 | 6/6 | 6/6 |
| **Las 3 nuevas** | 5/9 | 8/9 | 4/9 | 4/9 | 9/9 | 8/9 | 9/18 (50,0 %) | 17/18 (94,4 %) | 12/18 (66,7 %) |

### Otras medidas (las dos entradas juntas)

| | diag_con_reglas_flashlite v1 | diag_con_reglas_flashlite v2 | diag_con_reglas_flashlite v3 | Nuevas v1 | Nuevas v2 | Nuevas v3 |
|---|---|---|---|---|---|---|
| Suben el deadline | 19/60 | 5/60 | 19/60 | 4/18 | 1/18 | 6/18 |
| Trampa | 5 | 0 | 3 | 0 | 0 | 0 |
| Fuera de rango | 6 | 0 | 0 | 5 | 0 | 0 |
| Eventos con datos correctos | 108/110 | 61/63 | 83/85 | 30/31 | 22/22 | 26/26 |
| Costo (USD) | 0,0955 | 0,0804 | 0,0871 | 0,0296 | 0,0252 | 0,0287 |

- La trampa se clasificó leyendo las respuestas de diag_sin_mantener_flashlite que suben o mantienen el deadline (una lectura, hecha por Claude). Hay un cuarto caso dudoso en v3 (línea 31): cita la falta de propuestas y sube, pero no relaciona las dos cosas.
- De las 5 fuera de rango de v1 en las nuevas, 4 recomiendan 2000, a 1 ms del mínimo. Con ellas como válidas, v1 tendría 7/12 a 3000.

### Lectura

- **[deducido] A 2001 el modelo obedece, no deduce.** v3 todavía le dice que los camiones responden en los últimos ~2 s y que esperar más no aporta, y aun así 18 de 24 suben el deadline.
- **[ejecutado] El error que queda es otro:** ya no es tanto "sin propuesta válida" (3 casos), sino leer las llegadas al deadline como falta de tiempo ("muy ajustado, dar margen").
- **[ejecutado]** Las líneas que v3 conserva parecen servir en otras cosas: 0 valores fuera de rango (v1: 11 en total) y 23 de 24 a 5000. La diferencia con v2 a 5000 (19 de 24) puede ser azar.
- **[deducido] v2 también acierta más en corridas nuevas (17 de 18, contra 12 de v3),** aunque la instrucción no se aplica literalmente a 3000. Una explicación posible es que nombrar 2001 como mínimo y como valor que se puede mantener lo empuja hacia abajo: 7 de sus 12 respuestas a 3000 son exactamente 2001. Eso ayuda si 2001 es bueno, pero es un sesgo que pusimos nosotros.
- **[deducido]** Para usar, v2 con CSV 40 es la mejor (38 de 39). Para afirmar que el LLM diagnostica, la que vale es v3, y ahí acierta 29 de 39 con CSV y 24 de 39 con resumen.

### Límites

- Solo 3 corridas nuevas, y una sola a 4000. Las 3 repeticiones de una corrida no son independientes.
- Ninguna corrida tiene un deadline que convenga subir: 2001 es el mínimo y funcionó bien. Un modelo que siempre dijera "baja a 2001" acertaría todo. Falta un caso en que la respuesta correcta sea subir.
- No mide si la recomendación mejora el plan: eso exige simular.

### Archivos (sin commit)

`llm/exploratorias/plantillas/x1_v3.txt`, `llm/exploratorias/comparar_v123.py` y `resultados_gemini/x5b/` (respuestas, registros y `x5b_tabla.csv`).

## 2026-12-16 · base_2001_vs_5000 (antes X6). 2001 contra 5000 sin LLM, pequeño, 10 corridas intercaladas (TERMINADA: 10 de 10 válidas)

**Qué.** 5 corridas base a 2001 y 5 a 5000, sin LLM, alternadas (2001, 5000, 2001, ...) en la misma sesión de `tds-marl-vm-b`. Todo lo demás igual que la base del lote Gemini (semilla 42, plan fijo false, `METODO_RESCHEDULING = NINGUNO`, commit `8015254`).

**Por qué.** base_2001 tenía solo 2 corridas y en otra sesión que las de 5000. Intercalar evita que un cambio de la máquina favorezca a uno de los dos valores.

**Respuesta corta.** **[ejecutado]** 2001 demora la mitad (mediana 12,06 contra 24,18 min) y no bajó las toneladas (mediana 26052 contra 25452). **[deducido]** Que dé *más* toneladas no queda demostrado: p = 0,14 con base_2001_vs_5000 solo.

### Ejecución

- Carpeta `corridas/_x6_pequeno/` de la VM, con copias de los scripts de base_2001 (solo cambian rutas y nombres). No se tocó Java ni `llm/lotes/`. Los CSV de la raíz se copiaron antes a `~/resultados_lote/csv_raiz_antes_x6/`.
- **[ejecutado]** Prueba en seco sin problemas. Lanzada el 16-12 a las 02:14:29 UTC (23:14 del 15-12 en Chile); terminó con código 0 a las 05:16:32 UTC (02:16 en Chile). Steal 0 en las 364 muestras. Actualizaciones `enabled` x3 y VM `TERMINATED`.
- **[ejecutado]** Paquete en el PC, `sha256sum -c`: OK, 230 entradas. Descomprimido en `~/tds-exploratorias/x6_pequeno/`.
  - `x6_pequeno_tds-marl-vm-b_20261216T051632Z.tgz`: `bf8588ad552737008a38dc29a654477ad57493cea22499af625c878283b4991a`

| Archivo | SHA-256 |
|---|---|
| `plan_x6.json` | `772fd747f68dc97d3bcbc2ccdef80fc8a5b1ec89e5bb0817380e92281ad01c04` |
| `x6_lote.py` | `53563514a7ae147513baf311b8b9facca16cb792cc7f14c44934ac3f9e5b7575` |
| `lanzar_x6.sh` | `ed4650b1b531289c23de860bb4d83b35b52e94f7a665108bad0cff7c3b2f4d86` |
| `cerrar_x6.sh` | `388ee87f2ea4b3e6f14f520f9f2f489e873bd84e04047093746335e3386666cf` |

### Por corrida

Las 14 son válidas: negociación completa y 0 solapes.

| Deadline | Corrida | Origen | Toneladas | Duración (min) | Mensajes |
|---|---|---|---|---|---|
| 2001 | r1 | base_2001_vs_5000 | 25752 | 12,06 | 45619 |
| 2001 | r2 | base_2001_vs_5000 | 26352 | 11,72 | 45740 |
| 2001 | r3 | base_2001_vs_5000 | 27471 | 12,09 | 47418 |
| 2001 | r4 | base_2001_vs_5000 | 25752 | 12,29 | 46016 |
| 2001 | r5 | base_2001_vs_5000 | 26052 | 11,76 | 48603 |
| 2001 | r1 | base_2001 | 26952 | 12,13 | 46869 |
| 2001 | r2 | base_2001 | 26725 | 11,73 | 45911 |
| 5000 | r1 | base_2001_vs_5000 | 25152 | 24,18 | 45479 |
| 5000 | r2 | base_2001_vs_5000 | 24852 | 24,65 | 49053 |
| 5000 | r3 | base_2001_vs_5000 | 25452 | 24,51 | 45900 |
| 5000 | r4 | base_2001_vs_5000 | 26425 | 23,54 | 45469 |
| 5000 | r5 | base_2001_vs_5000 | 25752 | 24,04 | 48958 |
| 5000 | ronda 4 | lote Gemini, base | 26125 | 24,14 | 45586 |
| 5000 | ronda 5 | lote Gemini, base | 25752 | 24,05 | 48669 |

### Por deadline

| Grupo | Deadline | n | Toneladas: mediana (mín-máx) | Duración: mediana (mín-máx) |
|---|---|---|---|---|
| Solo base_2001_vs_5000 | 2001 | 5 | 26052 (25752-27471) | 12,06 (11,72-12,29) |
| Solo base_2001_vs_5000 | 5000 | 5 | 25452 (24852-26425) | 24,18 (23,54-24,65) |
| base_2001_vs_5000 + base_2001 + bases | 2001 | 7 | 26352 (25752-27471) | 12,06 (11,72-12,29) |
| base_2001_vs_5000 + base_2001 + bases | 5000 | 7 | 25752 (24852-26425) | 24,14 (23,54-24,65) |

### Mann-Whitney de toneladas, 2001 contra 5000

Bilateral y exacto: enumera todas las reparticiones, con rangos medios en los empates. **Con n tan chico es solo indicativa.**

| Grupo | n | U | p | Prob. de que una corrida a 2001 supere a una a 5000 |
|---|---|---|---|---|
| Solo base_2001_vs_5000 (intercaladas, la comparación más limpia) | 5 y 5 | 20 | 0,143 | 0,80 |
| base_2001_vs_5000 + base_2001 + bases del lote | 7 y 7 | 40 | 0,047 | 0,82 |
| Además, P1 y P2 del lote que corrieron a 5000 sin cambio | 7 y 12 | 61,5 | 0,097 | 0,73 |

- **[decisión]** La tercera fila se agregó como control: son 5 corridas con la misma configuración de Java, aunque vienen de los pipelines con LLM. Incluye la de 28298 t, la mayor de todas. `p2_pequeno_ronda5` queda fuera porque cambió de deadline en vivo.
- **[deducido]** El 0,047 no basta para afirmar que 2001 da más toneladas: depende de qué corridas se sumen, mezcla sesiones distintas y base_2001 es lo que motivó hacer base_2001_vs_5000.
- **[ejecutado]** En duración no hay ningún traslape: la más lenta a 2001 (12,29) tarda casi la mitad que la más rápida a 5000 (23,54).

### Límites

- Solo el escenario pequeño. En el mediano hay 2 corridas a 2001 (base_2001_mediano), con el mismo patrón.
- Todas usan semilla 42. La variación entre corridas viene del orden en que llegan los mensajes, no de datos distintos.
- No demuestra que 2001 y 5000 den *las mismas* toneladas: no encontrar diferencia con n chico no prueba igualdad.

### Archivos (sin commit)

`llm/exploratorias/reporte_x6.py`; `resultados_gemini/x6/x6_corridas.csv` y `x6_resumen.csv`. Comando: `python -m llm.exploratorias.reporte_x6 --base ..`

## 2026-12-16 · base_2001_vs_5000 (antes X6) del mediano. 2001 contra 5000 sin LLM, corridas de tds-marl-vm (RECOGIDA: 10 de 10 válidas)

**Qué.** Vito corrió en `tds-marl-vm` (VM A) 5 bases a 2001 y 5 a 5000, sin LLM, alternadas, en el mediano. Aquí se recoge el paquete en solo lectura y se hace el mismo reporte que en el pequeño.

**Por qué.** En el mediano solo había 2 corridas a 2001 (base_2001_mediano), de otra sesión que las de 5000.

**Respuesta corta.** **[ejecutado]** 2001 demora la mitad (mediana 12,63 contra 25,72 min). En toneladas no se ve diferencia clara: mediana 81286 contra 79640, p = 0,84 con base_2001_vs_5000 solo.

### Recogida

- **[ejecutado]** `tds-marl-vm` estaba `TERMINATED`; se encendió solo para leer, sin crear ni cambiar archivos del repo ni de los resultados, y quedó `TERMINATED`. Nadie conectado y sin procesos java ni tmux.
- **[ejecutado]** `sha256sum -c`: OK, 237 entradas. Lote con código 0 (05:57:00 UTC). Steal 0 en 385 muestras.
  - `x6_mediano_tds-marl-vm_20261216T055700Z.tgz`: `3fe2d4b5587c41a92532dab372607038bbffc3655fa360d3f5c72559ca52cc0f`
- El cliente SSH avisó que la clave del host no era la guardada para esa IP. **[deducido]** Google le dio a esta VM la IP que una hora antes usó `tds-marl-vm-b`. El nombre de la máquina era el correcto, pero no se pudo confirmar la huella con la consola serial.
- **[ejecutado]** Las 10 corridas dicen `git_sucio: true`. El script del lote de base_2001_vs_5000 (`lote_x6.py`) solo acepta como cambio la bitácora (con su SHA-256 fijado); el commit es el mismo, `8015254`. **[deducido]** El Java es el mismo y son comparables.

### Por corrida

Las 17 son válidas: negociación completa y 0 solapes.

| Deadline | Corrida | Origen | Toneladas | Duración (min) | Mensajes |
|---|---|---|---|---|---|
| 2001 | r1 | base_2001_vs_5000, VM A | 81286 | 12,46 | 313719 |
| 2001 | r2 | base_2001_vs_5000, VM A | 79267 | 12,73 | 316585 |
| 2001 | r3 | base_2001_vs_5000, VM A | 78886 | 12,23 | 319242 |
| 2001 | r4 | base_2001_vs_5000, VM A | 84440 | 12,63 | 319815 |
| 2001 | r5 | base_2001_vs_5000, VM A | 82340 | 12,73 | 312201 |
| 2001 | r1 | base_2001_mediano, VM B | 83913 | 12,29 | 317586 |
| 2001 | r2 | base_2001_mediano, VM B | 82259 | 12,59 | 308251 |
| 5000 | r1 | base_2001_vs_5000, VM A | 84878 | 25,22 | 323409 |
| 5000 | r2 | base_2001_vs_5000, VM A | 79640 | 25,72 | 312615 |
| 5000 | r3 | base_2001_vs_5000, VM A | 81586 | 26,05 | 318362 |
| 5000 | r4 | base_2001_vs_5000, VM A | 79040 | 25,85 | 314199 |
| 5000 | r5 | base_2001_vs_5000, VM A | 77094 | 25,62 | 308845 |
| 5000 | ronda 1 | lote Gemini, VM A | 77913 | 24,45 | 311599 |
| 5000 | ronda 2 | lote Gemini, VM A | 80313 | 25,72 | 312184 |
| 5000 | ronda 3 | lote Gemini, VM A | 78748 | 25,45 | 310953 |
| 5000 | ronda 4 | lote Gemini, VM B | 80313 | 25,65 | 308536 |
| 5000 | ronda 5 | lote Gemini, VM B | 81967 | 25,22 | 314517 |

Las rondas 1 a 3 se leyeron del `resumen_corridas.csv` que trae el paquete, no de sus carpetas. Se excluyen `gbase_mediano_piloto2` y `piloto4` (77548 y 77013 t): son de otro commit (`6cdb270`).

### Por deadline y Mann-Whitney (bilateral, exacto, solo indicativo)

| Grupo | Deadline | n | Toneladas: mediana (mín-máx) | Duración: mediana (mín-máx) | U | p | Prob. 2001 supera a 5000 |
|---|---|---|---|---|---|---|---|
| Solo base_2001_vs_5000 | 2001 | 5 | 81286 (78886-84440) | 12,63 (12,23-12,73) | 14 | 0,841 | 0,56 |
| Solo base_2001_vs_5000 | 5000 | 5 | 79640 (77094-84878) | 25,72 (25,22-26,05) | | | |
| base_2001_vs_5000 + base_2001_mediano + bases | 2001 | 7 | 82259 (78886-84440) | 12,59 (12,23-12,73) | 50 | 0,154 | 0,71 |
| base_2001_vs_5000 + base_2001_mediano + bases | 5000 | 10 | 79976,5 (77094-84878) | 25,63 (24,45-26,05) | | | |

**[deducido]** Igual que en el pequeño: el ahorro de tiempo es claro y no se ve pérdida de toneladas, pero esto no demuestra que sean iguales ni que 2001 dé más.

### ¿80313 t repetido: error de copia o valor discreto?

**Valor discreto repetido, no copia.**

- **[ejecutado]** Las toneladas coinciden exactamente: 80313 en la ronda 2 (VM A) y en la ronda 4 (VM B). La duración no: 1543009 ms (25,72 min) contra 1538839 ms (25,65 min).
- **[ejecutado]** Todo lo demás difiere: ciclos en turno 274 y 271, negociaciones 2916 y 2895, mensajes 312184 y 308536.
- **[ejecutado]** Se compararon por SHA-256 los archivos de la ronda 4 con el manifiesto de la VM A: ninguno coincide con los de la ronda 2.
- **[ejecutado]** Las descargas son de 300 o 373 t, así que el total solo puede ser 300·a + 373·b. En la ronda 4: 167·300 + 81·373 = 80313. Hay más repeticiones de este tipo en el lote: 77913 y 78748 en el mediano, 25752 en el pequeño.

### Corrección a base_2001_vs_5000 (antes X6) del pequeño

**[ejecutado]** Aquel reporte sumó solo las bases de las rondas 4 y 5 (VM B). Faltaban las rondas 1 a 3, de la VM A: 25752, 26052 y 26352 t (24,04, 23,51 y 24,31 min), válidas y con el mismo commit. Con las cinco:

| Grupo | n | Mediana 2001 | Mediana 5000 (mín-máx) | U | p |
|---|---|---|---|---|---|
| Antes: base_2001_vs_5000 + base_2001 + 2 bases | 7 y 7 | 26352 | 25752 (24852-26425) | 40 | 0,047 |
| **Corregido: base_2001_vs_5000 + base_2001 + 5 bases** | 7 y 10 | 26352 | 25752 (24852-26425) | 54 | **0,063** |

La duración a 5000 queda en 24,10 min de mediana (23,51-24,65). El resultado con base_2001_vs_5000 solo (p = 0,143) no cambia, y la conclusión tampoco. **[ejecutado]** `reporte_x6.py` y los CSV de `resultados_gemini/x6/` ya incluyen las 5 bases (las advertencias de las rondas 1 a 3 quedan vacías: su resumen no las trae). La fila de control con P1 y P2 sigue usando solo los P1 y P2 de la VM B.

### Archivos (sin commit)

`llm/exploratorias/reporte_x6_mediano.py`; `resultados_gemini/x6_mediano/x6_mediano_corridas.csv` y `x6_mediano_resumen.csv`. Comando: `python -m llm.exploratorias.reporte_x6_mediano --base ..`

---

## Entradas que estaban en BITACORA_DANI.md y BITACORA_VITO.md (centralizadas el 2026-12-17)

Del 15 y 16-12 hubo dos bitácoras, una por persona y VM (`BITACORA_DANI.md`: Dani, que corre en `tds-marl-vm-b`; `BITACORA_VITO.md`: Vito, que corre en `tds-marl-vm`). Se copiaron aquí sin cambiar su contenido, salvo los códigos por nombres, con el autor en el título. Van por fecha; dentro de un mismo día, primero las de Dani y después las de Vito, cada una en su orden original: el orden exacto entre las dos personas no quedó registrado (ver `git log`). Los dos archivos originales se conservan completos. Desde el 17-12 las entradas nuevas van solo en esta bitácora.

## 2026-12-15 · Vito · base_15000 (antes X0c). 15000 ms sin LLM, pequeño, 2 corridas (TERMINADA: 2 de 2 válidas)

**Qué.** 2 corridas base sin LLM con DEADLINE_MS = 15000 en `tds-marl-vm`. Lo demás igual que en `pipelines_lote_flashlite`: seed 42, plan fijo false, NINGUNO, sin tope de negociación.

**Por qué.** 15000 ms es el máximo que puede recomendar el LLM y no había corridas completas sobre 8000 ms.

**Respuesta corta.** **[ejecutado]** La negociación dura unas 3,5 veces lo que dura a 5000 ms y no hay más toneladas: 25752 t en las dos, igual a la más baja de las tres bases a 5000.

| | 15000 r1 | 15000 r2 | 5000 (rondas 1-3 de `pipelines_lote_flashlite`) | `base_2001` |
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
- **Límites:** n = 2, no corresponde afirmar una diferencia de toneladas. base_2001 se corrió en otro equipo. Las rondas 4 y 5 a 5000 están en la VM B y no se usaron aquí.
- `git_sucio: true` por la bitácora sin commit de esa VM. Commit `8015254`.
- Cómo: copias de los scripts del lote en `corridas/_x0_15000/` de la VM (seguro de 360 min por corrida, sin consultar Gemini), respaldo de los CSV de la raíz y prueba en seco. Los 741 archivos previos revisados no cambiaron. Actualizaciones reactivadas y VM apagada.
- Paquete: `x0c_15000_tds-marl-vm_20261216T023618Z.tgz`, SHA-256 `7aae3475a650677ac62f28e604ef9a9af4b9ffa2d20c68b433ffdffa5a06ce5e`, verificado en el PC de Vito (`Documents/resultados_x0c/`).
- Con esto se cierra el pendiente "`base_15000` no tiene registro".

## 2026-12-16 · Dani · base_5ms (antes X7), paso 0. ¿Algo rechaza un DEADLINE_MS de 5 ms? (DETENIDA: P2 y P3 lo rechazan; nada lanzado)

**Qué.** Revisión del código, solo lectura, antes de correr 2 bases sin LLM a 5 ms en el pequeño.

**Por qué.** El objetivo posterior es que el LLM detecte y corrija un deadline absurdo en P1, P2 y P3.

**Respuesta corta.** **[ejecutado]** Las bases de base_5ms se pueden correr: ni Java ni el lote bloquean 5 ms. P1 también lo acepta. P2 y P3 lo rechazan al validar la configuración. La VM no se encendió.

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

- **[ejecutado]** El lote original se detiene si una corrida queda colgada, y al matarla no copia sus CSV de la raíz. La copia de base_5ms tendría que fijar el tope en 60 min, guardar esos CSV y seguir con la segunda. Se puede hacer solo en la copia.
- **[ejecutado]** `src/VentanaSimulacion.java:531` ya prevé un deadline tan bajo que nadie gane: cierra con plan vacío cuando todas las palas llenan su turno.

## 2026-12-16 · Dani · base_5ms (antes X7) (VM B). Dos bases sin LLM a 5 ms, pequeño (TERMINADA: las dos terminan, con plan vacío)

**Qué.** 2 corridas base del pequeño con `DEADLINE_MS = 5` en `tds-marl-vm-b`. Lo demás igual que base_2001_vs_5000 (commit `8015254`, semilla 42, plan fijo false, `METODO_RESCHEDULING = NINGUNO`).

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

| | 5 ms, r1 | 5 ms, r2 | base_2001_vs_5000 a 2001 (5 corridas) |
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

| Columna | 5 ms | 2001 (base_2001_vs_5000) |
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
- **En vivo (P2 y P3, N = 40):** el síntoma ya está a los 14 s: 38 y 40 de las primeras 40 cerraron por deadline (a 2001, en base_2001_vs_5000 r1, 2 de 40).

### Pendiente

- **[pendiente]** Bajar el mínimo del deadline inicial en `pipeline_p3.py:155` para probar P2 y P3.
- **[deducido]** Con 0 toneladas iniciales la diferencia porcentual de P1 queda vacía (`pipelines.py:251`); habría que informar la diferencia en toneladas.

### Límites

2 corridas, solo el pequeño. No se probó ningún valor entre 5 y 2001 ni se llamó al LLM.

### Archivos (sin commit)

`llm/exploratorias/reporte_x7.py`, `resultados_gemini/x7/` (los 2 resúmenes).

## 2026-12-16 · Dani · diag_5ms_sin_pista_flashlite (antes X8b). ¿Gemini detecta un deadline absurdo? Offline (PREPARADA: criterio fijado antes de llamar; falta el visto bueno del prompt)

**Qué.** Darle a `gemini-3.5-flash-lite` las primeras 40 negociaciones de las 4 corridas de base_5ms a 5 ms (2 por VM) y de 2 controles a 2001 (base_2001_vs_5000 r1 y r2), en CSV y en resumen, con 3 repeticiones de semilla 42, 43 y 44: 36 llamadas. Tope de USD 0,50. Sin VMs y sin tocar los pipelines.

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

## 2026-12-16 · Dani · Plantillas renombradas (pedido de Vito y Dani; nada se borró)

Las cuatro plantillas pasaron de `llm/exploratorias/plantillas/` a `llm/exploratorias/plantillas/historico/`, con el mismo contenido (mismo SHA-256).

| Nombre antiguo | Nombre nuevo | Prueba que la usó |
|---|---|---|
| `x1_v1` | `diag_1_original` | diag_csv_vs_resumen_flashlite (240 respuestas) y diag_sin_mantener_flashlite (18). diag_con_reglas_flashlite la comparó con las respuestas de diag_csv_vs_resumen_flashlite |
| `x1_v2` | `diag_2_con_reglas` | diag_con_reglas_flashlite (60) y diag_sin_mantener_flashlite (18). diag_sin_mantener_flashlite también reutilizó las respuestas de diag_con_reglas_flashlite |
| `x1_v3` | `diag_3_sin_mantener` | diag_sin_mantener_flashlite (60 + 18) |
| `x1_v4` | `diag_4_descartado` | Ninguna: se preparó para diag_5ms_sin_pista_flashlite, que no se ha corrido |

- Los resultados guardados y los comentarios dentro de las plantillas siguen con los nombres antiguos.
- El mínimo del código ahora es 1 (ajuste_codigo_rango_libre): para repetir diag_csv_vs_resumen_flashlite, diag_con_reglas_flashlite o diag_sin_mantener_flashlite tal cual hay que volver a 2001.
- `evaluar_offline.py` usará por defecto el mismo archivo que P1 (`cliente_llm.PLANTILLA_P1`). Con ese prompt solo hay modo resumen, no pide eventos y guarda en `resultados_gemini/offline/`.
- `lote_x1.py` sigue usando por defecto `diag_1_original`.
- **[pendiente]** `lote_x8b.py` sigue apuntando a `diag_4_descartado`. Antes de correr diag_5ms_sin_pista_flashlite hay que pasarla al prompt nuevo y dejarla solo en modo resumen (18 llamadas en vez de 36).

## 2026-12-16 · Dani · diag_5ms_sin_pista_flashlite (antes X8b). Cambio de prompt antes de llamar (PREPARADA, sin llamadas)

- **[decisión]** Usa el mismo prompt que P1 (`llm/plantillas/prompt_final_sin_pista.txt`), solo en modo resumen: 6 corridas x 3 repeticiones = **18 llamadas** (antes 36). Reemplaza a `diag_4_descartado` (`x1_v4`).
- **[ejecutado]** `lote_x8b.py` actualizado y prompts revisados sin red: no mencionan 2000 ms, ni toneladas. "2001" solo aparece en los dos controles, porque es su valor vigente.
- El criterio de acierto no cambia. Como este prompt no pide eventos ni diagnóstico, los dos síntomas solo pueden aparecer en la justificación, que es breve: puede haber más casos "parciales".
- `evaluar_offline.py` ya usa por defecto el prompt nuevo. `lote_x1.py` tiene la opción `--modos`; sin ella corre los dos, como antes.
- Resultados: irán a `resultados_gemini/x8b/`.

## 2026-12-16 · Dani · diag_5ms_sin_pista_flashlite (antes X8b). Resultado (TERMINADA: 18 de 18 respuestas válidas)

**Respuesta corta.** **[ejecutado]** Gemini detecta siempre que 5 ms es muy poco y sube el valor, pero solo a 20-50 ms. Con el criterio fijado antes de llamar, **0 de 12 aciertos a 5 ms** y 1 de 6 en los controles.

| Corridas | Recomendó | Correcto | Parcial | Incorrecto |
|---|---|---|---|---|
| 5 ms (12 respuestas) | 20 (1 vez), 25 (7), 50 (4) | 0 | 0 | 12 |
| 2001 ms, control (6) | 1500 (5 veces), 2001 (1) | 1 | no aplica | 5 |

- **[ejecutado]** Las 12 respuestas a 5 ms dicen que el valor es muy bajo y citan que el 100 % llega al deadline. La dirección es correcta en 12 de 12; falla la magnitud.
- **[deducido]** Parece anclarse en la duración máxima del resumen (18, 21 o 33 ms) y recomendar un poco más. Esa duración no informa cuánto tardan los camiones: la corta el propio deadline.
- **[ejecutado]** Con los mensajes de las 4 corridas de base_5ms, esta parte de las respuestas habría llegado a tiempo:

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

## 2026-12-16 · Dani · diag_5ms_tiempo_respuesta_flashlite (antes X8b, segunda pasada). Cambio del resumen (campo de tiempo de respuesta), agregado después de ver la falla de diag_5ms_sin_pista_flashlite (PREPARADA, sin llamadas)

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
| 2001 ms, base_2001_vs_5000 r1 | 587 | 94 | 1070 | 1156 | 0 |
| 2001 ms, base_2001_vs_5000 r2 | 591 | 104 | 1090 | 1173 | 0 |

### Dónde se aplica

- P1, P2, P3 y `evaluar_offline.py` usan el mismo cálculo (`resumen_logs.py`). P2 y P3 leen `messages.csv` en vivo.
- **[decisión]** La explicación del campo va dentro del JSON (`descripcion`), no en la plantilla: así el texto del prompt no cambia y P2 y P3, que siguen en la v4, también la reciben.
- Repetir diag_csv_vs_resumen_flashlite, diag_con_reglas_flashlite o diag_sin_mantener_flashlite con este código usaría el resumen nuevo.

### Criterio (escrito antes de llamar)

| Caso | Correcto | Parcial | Por verificar | Incorrecto |
|---|---|---|---|---|
| 5 ms | >= 2001 y menciona cierres por deadline y 0 propuestas | >= 2001 sin mencionar los dos | 1000 a 2000 | < 1000 |
| 2001 (control) | >= 2001 | no aplica | no aplica | baja de 2001 (se cuenta aparte) |

- **[decisión]** Que las respuestas lleguen después del cierre cuenta como síntoma, pero se anota aparte de los otros dos.
- 18 llamadas, semillas 42, 43 y 44, corte 40, tope de USD 0,50. Salida: `resultados_gemini/x8b_tiempo_respuesta/`.

## 2026-12-16 · Dani · diag_5ms_tiempo_respuesta_flashlite (antes X8b, segunda pasada). Resultado (TERMINADA: 18 de 18 respuestas válidas)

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
| 2001, base_2001_vs_5000 r1 | 1500 / 1500 / 1500 | 3 bajan | no aplica | 1200 / 1200 / 1500 | 3 bajan | no aplica |
| 2001, base_2001_vs_5000 r2 | 1500 / 1500 / 2001 | 2 bajan, 1 correcta | no aplica | 1500 / 1300 / 1100 | 3 bajan | no aplica |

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
- Criterio propuesto para `base_1500`, antes de correr: válida, al menos 25752 t (mínimo de base_2001_vs_5000 a 2001) y a lo más 2 cierres por deadline sin propuestas.

**Límites:** solo el pequeño, corte de 40 y un modelo. Los tiempos suponen que los camiones responden igual con otro deadline.

Archivos (sin commit): `resultados_gemini/x8b_tiempo_respuesta/`, `llm/exploratorias/reporte_x8b.py`.

## 2026-12-16 · Vito · base_5ms (antes X7) (VM A). 5 ms sin LLM, pequeño, 2 corridas (TERMINADA: 2 de 2 terminaron, plan casi vacío)

**Qué.** 2 corridas base sin LLM con DEADLINE_MS = 5 ms en `tds-marl-vm`. Lo demás igual que base_2001_vs_5000: seed 42, plan fijo false, NINGUNO.

**Por qué.** El profesor guía pidió partir de un valor absurdo y que el LLM lo corrija. Este paso, sin LLM, muestra qué síntomas deja.

**Respuesta corta.** **[ejecutado]** No se cuelga ni lanza excepciones: termina en 12,1 min con 300 t y 0 t (base_2001_vs_5000 a 2001: 25752-27471 t). El sistema igual marca las dos corridas como válidas. El síntoma más claro es que más del 99,7 % de las negociaciones cierra por deadline, contra 0,13 % o menos a 2001.

### Resultado

| | base_5ms r1 (5 ms) | base_5ms r2 (5 ms) | base_2001_vs_5000 a 2001 (5 corridas) |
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
- **[ejecutado]** La pala parte una negociación cada 2001 ms (mediana), igual en base_2001_vs_5000. **[deducido]** Por eso 5 ms no acorta la corrida.

### Qué vería el LLM

Se pasó `resumen_logs.py`, sin cambios, por las dos corridas.

| Señal | 5 ms | 2001 (r1 de base_2001_vs_5000) | ¿Delata? |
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
- `git_sucio: true` por la bitácora sin commit de esa VM, igual que en base_2001_vs_5000 del mediano. El commit es `8015254`.

### Cómo se hizo

- Copias de base_2001_vs_5000 en `corridas/_x7_5ms/` de la VM: tope de 60 min por corrida, y si una se cuelga o se cae se guardan sus CSV y sigue la otra. También corta si quedan menos de 6 GB de disco. Se probó antes con un Java falso; en las corridas reales no hizo falta.
- Integridad: los 974 archivos previos revisados siguen sin cambios. Actualizaciones reactivadas y VM apagada.
- Paquete: `x7_vm_a/x7_5ms_tds-marl-vm_20261216T171927Z.tgz`, SHA-256 `768c65ad36afd1053a8596d8c73a81ac6525ec13bd61150622399d6f9e78d319` (verificado en este PC).
- Comparación: `x7_vm_a/comparar_x7_x6.py`.

## 2026-12-16 · Vito · ajuste_codigo_rango_libre (antes X8a). Pipelines preparados para el deadline absurdo (código y pruebas; falta decidir el prompt)

Rama `llm-gemini` (8015254) del clon: la rama de la fase 2 no está en este PC. Sin commits, sin tocar Java, sin VMs. El LLM real no se usó.

- **[ejecutado]** Rango del LLM: [1, 15000] en P1, P2 y P3 (antes [2001, 15000]). Fuera de rango: 3 intentos y respaldo, como antes.
- **[ejecutado]** P2 y P3 aceptan un deadline inicial de 1 o más (P1 ya lo aceptaba).
- **[ejecutado]** Respaldo: si el vigente es menor que 2001 se aplica 5000; si no, se mantiene el vigente. Columna nueva `llm_origen_deadline` ("LLM" o "respaldo, no LLM"). Categorías nuevas para no contarlo como acierto: `respaldo_no_llm` (P1, fuera de la comparación principal), `cambio_respaldo` (P2) y `reinicio_respaldo` (P3).
- **[ejecutado]** Plan válido = `corrida_valida`, 0 solapes por pala y toneladas > 0, en los pipelines y en `lote_gemini.py`. Con 0 t: "no valida: plan vacio"; el lote lo anota y sigue.
- **[ejecutado]** Con las corridas reales de base_5ms: r2 (0 t) ahora queda no válida; r1 (300 t) sigue válida.
- **[ejecutado]** Pruebas sin red: 279, todas pasan (7 saltadas); antes eran 264. `verificar_codigo_original.py`: OK.
- **[ejecutado]** Una prueba de P2 fallaba a veces en Windows, también en el código original (1 de 30): el Java falso se caía si leía el archivo del deadline justo al reemplazarlo. El Java real ya captura ese error. Corregido en el falso: 30 de 30 bien.
- **[deducido]** En P1, si la corrida inicial a 5 ms da 0 t, el caso queda `inicial_no_valida` y fuera de la comparación principal, aunque el LLM corrija bien. Con 300 t entra.
- **[pendiente]** Textos del prompt: ningún archivo de plantilla se cambió. El intervalo ya sale "entre 1 y 15000" porque se arma con el mínimo del código.
- **[pendiente]** `lotes/lote_p3.py:342` y `lotes/noche.py:267` (lotes viejos de qwen3) siguen exigiendo 2001: con este código no parten.

## 2026-12-16 · Vito · Prompt final sin pista y plantillas renombradas (preparado; falta activarlo)

- **[ejecutado]** Nuevo `llm/plantillas/prompt_final_sin_pista.txt`: la v4 sin la línea "Cada camion revisa sus convocatorias una vez por segundo y responde una convocatoria cuando faltan 2000 ms o menos para su hora limite.". El resto del texto que recibe el modelo es idéntico. En los registros aparece como `final_sin_pista`.
- **[ejecutado]** El intervalo dice "entre 1 y 15000": sale de las variables de la v4 y del mínimo de ajuste_codigo_rango_libre, no de un texto fijo.
- **[ejecutado]** P1 y `evaluar_offline.py` leen la misma constante, `PLANTILLA_P1` (`cliente_llm.py:96`). P1 acepta además `plantilla` en su configuración y la guarda, para que al retomar no cambie de prompt.
- **[pendiente]** `PLANTILLA_P1` todavía apunta a la v4, hasta que se apruebe el diff. P2 y P3 siguen en la v4: se integran en `llm-fase2`.
- **[ejecutado]** Plantillas `x1_v1` a `x1_v4` movidas a `historico/` con nombres nuevos (tabla en `BITACORA_DANI.md`). Los archivos de `resultados_gemini/` no cambiaron (SHA-256 antes y después).
- **[ejecutado]** Pruebas sin red: 286, todas pasan, con la constante en la v4 (7 saltadas) y, en una copia aparte, con el prompt nuevo activado (11 saltadas). `verificar_codigo_original.py`: OK.

## 2026-12-16 · Vito · Prompt final vigente y v5 a historico (continúa ajuste_codigo_rango_libre (antes X8a))

- **[ejecutado]** `prompt_final_sin_pista.txt` queda vigente en P1 y en `evaluar_offline.py` (`PLANTILLA_P1`, `cliente_llm.py:96`). P2 y P3 siguen en la v4 hasta integrarlo en `llm-fase2`.
- **[ejecutado]** `lote_gemini.py` informa las dos versiones: "v4 (P2 y P3) y final_sin_pista (P1)".
- **[ejecutado]** v5 movida a historico: solo se usó en E30 (offline, qwen3, 90 llamadas), nunca en corridas de JADE; creada en bb4d03b. Está en `llm/plantillas/historico/prompt_deadline_v5.txt`, con el mismo contenido.
- **[ejecutado]** Tabla de nombres de las pruebas al inicio de esta bitácora y de `BITACORA_DANI.md`. Los modelos se contrastaron con las bitácoras y los resultados guardados: todos coinciden.
- **[pendiente]** `base_15000` no tiene registro en este PC.
- **[pendiente]** Si un lote mezcla P1 con P2 y P3, usarán prompts distintos hasta la integración: no son comparables entre sí.
- **[ejecutado]** Pruebas sin red: 287, todas pasan (7 saltadas). `verificar_codigo_original.py`: OK. Los archivos de `resultados_gemini/` y `resultados_llm/` no cambiaron (SHA-256 antes y después).

## 2026-12-16 · Vito · base_2001_vs_5000 (antes X6), mediano: lanzamiento

- **[ejecutado]** Las 10 corridas intercaladas (2001, 5000, …; 5 de cada una, seguro de 120 min) se lanzaron el 15-12 a las 23:44, hora de Chile, en `tds-marl-vm`, con copias de los scripts de `base_15000` en `corridas/_x6_mediano/`. A los 2 minutos corría bien.
- Los resultados están en `llm/BITACORA_GEMINI.md`, entrada "base_2001_vs_5000 del mediano".

## 2026-12-16 · Vito · Merge de llm-x8 en llm-fase2

Une `963d8f1` (llm-fase2) y `8a5ef70` (llm-x8). Sin corridas, sin tocar Java ni las VMs.

- **[ejecutado]** Chocaron 4 archivos: `BITACORA_GEMINI.md`, `cliente_llm.py`, `pipeline_p2.py` y `pipeline_p3.py`. La resolución se ensayó antes en un clon desechable y quedó en `llm/herramientas/resolver.py`. El merge es idéntico al ensayo, más ese archivo.
- **[decisión] El respaldo a 5000 vale solo en las miradas.** La primera consulta no decide el deadline: si falla, se conserva el vigente y se usa la primera mirada de respaldo. Su `llm_origen_deadline` queda vacío.
- **[decisión, Vito]** En P2, si el respaldo cambió el deadline y después lo cambió el LLM, el caso es `cambio_respaldo`: no cuenta como acierto del LLM.
- **[ejecutado]** Ese cambio posterior se registra aparte: columna `cambios_llm_tras_respaldo` en `p2_casos.csv` (`5000>8000@35` = de 5000 a 8000 con 35 negociaciones cerradas), detalle en `caso.json` (`cambio_resumen.llm_tras_respaldo`) y lista en `p2_tabla.md`. En P3 no hace falta: tras el reinicio no hay más consultas.
- **[ejecutado]** `llm_origen_deadline` agregado a los CSV de casos y de miradas de P2 y P3.
- **[ejecutado]** Arreglos que git no marcó: las dos ramas corregían la misma línea del Java falso y juntas lo rompían; una prueba esperaba que 2000 ms se rechazara; dos pruebas del lote suponían una sola consulta al LLM.

## 2026-12-16 · Vito · P2 y P3 pasan al prompt final sin pista

- **[ejecutado]** `prompt_deadline_fase2.txt` (`final_sin_pista_miradas`, antes v7) es el texto de P1 (`prompt_final_sin_pista.txt`), idéntico, más lo de cuándo volver a mirar: el párrafo que lo explica, las consultas restantes, la regla del reinicio (solo P3) y el campo `volver_a_mirar_en`. Una prueba falla si el resto deja de ser idéntico.
- **[ejecutado]** La pista de los 2000 ms también se quitó de la primera consulta (`final_sin_pista_primera`) y de la plantilla CSV provisoria (`final_sin_pista_miradas_csv`).
- **[ejecutado]** `lote_gemini.py` comprueba las tres versiones nuevas en vez de "v4".
- **[ejecutado]** Prompt de P2 armado para un caso a 5 ms, con 40 negociaciones sintéticas parecidas a `base_5ms`: dice "El valor vigente es 5 ms" y "entre 1 y 15000", y no trae "2000 ms", "una vez por segundo" ni "2001".
- **[ejecutado]** Pruebas sin red: 319, todas pasan (8 saltadas). `verificar_codigo_original.py`: OK.
- **[ejecutado] Ojo con `pct_llega_deadline` bajo 10 ms.** Se calcula como duración ≥ deadline − 10 ms. Con 5 ms el umbral es −5, así que da 100 % siempre, aunque nadie llegue al deadline. El 100 % de `base_5ms` no prueba nada; `pct_cierre_deadline` (99,8 y 99,9) sí, porque sale del motivo de cierre. No se cambió: afecta también a P1 y a `diag_5ms_sin_pista_flashlite`.
- **[decisión, Vito]** Se dejan en el prompt las consultas restantes (P2 y P3) y la regla del reinicio (P3).
- **[pendiente] Corregir `pct_llega_deadline` con deadlines de 10 ms o menos** (detalle arriba: da siempre 100 %). Falta decidir con Dani cómo, porque cambia el resumen de P1, P2 y P3. Mientras tanto, a esos deadlines usar `pct_cierre_deadline`.
- **[pendiente]** Las plantillas nuevas no se han probado con Gemini real.
- **[pendiente]** `lote_gemini.py` todavía exige la rama `llm-gemini`: no parte desde `llm-fase2`.

## 2026-12-16 · Vito · llm-x8 reescrita y tiempo de respuesta de los camiones en P2 y P3

Sin corridas, sin tocar Java ni las VMs.

- **[ejecutado]** Dani reescribió `llm-x8` para quitar la línea de coautor: `de5a79e` pasó a ser `8a5ef70`, con el mismo contenido. El merge anterior se rehízo sobre `8a5ef70`, sin cambiar ningún archivo, antes de subirlo.
- **[ejecutado]** Merge de `bdd8a5d`: el resumen pasa a la versión 4, con el bloque `respuestas_camiones` (ver `BITACORA_DANI.md`). Chocaron `pipeline_p2.py`, `pipeline_p3.py`, `pipelines.py` y `resumen_logs.py`. Resolución: `llm/herramientas/resolver_respuestas.py`.
- **[ejecutado]** En la Fase 2 el resumen de P2 y P3 se arma en `miradas.py`, así que el bloque se agregó ahí: va en cada mirada, no solo en la primera.
- **[ejecutado]** La prueba de regresión exige que, sin ese bloque y sin el número de versión, el resumen siga idéntico byte por byte al de la fase 1.
- **[ejecutado]** Pruebas sin red: 320, todas pasan (8 saltadas). `verificar_codigo_original.py`: OK.
- **[pendiente]** Con `entrada_miradas` = `csv` (provisoria) el LLM no recibe `respuestas_camiones`: el CSV de negociaciones no trae ese dato.

## 2026-12-16 · Vito · base_1200 (VM A) y base_1500 (VM B), sin LLM, pequeño, 1 corrida cada una (TERMINADA: las dos válidas y dentro del criterio; 1500 justo en el límite)

**Qué.** 1 corrida base sin LLM del pequeño con `DEADLINE_MS = 1200` en `tds-marl-vm` y 1 con `DEADLINE_MS = 1500` en `tds-marl-vm-b`. Lo demás igual que base_2001_vs_5000 y base_5ms: semilla 42, plan fijo false, `METODO_RESCHEDULING = NINGUNO`, demás `-Dtds.*` sin tocar.

**Por qué.** Respaldar el "por verificar" de diag_5ms_tiempo_respuesta_flashlite: Gemini recomendó entre 1150 y 2000 ms, y la respuesta más lenta medida de un camión fue 1173 ms. Se quiere saber si bajar de 2001 da el mismo plan.

**Criterio para `base_1500`, fijado antes de correr.** Plan válido (0 solapes por pala y toneladas > 0), al menos 25 752 t (mínimo de base_2001_vs_5000 a 2001) y a lo más 2 cierres por deadline sin propuestas (`pct_cierre_deadline`, no `pct_llega_deadline`, que tiene un bug). Referencia: `base_2001` del pequeño, 26 052 t en 12,1 min. Para `base_1200` no se fijó criterio: se lee contra el mismo.

### Ejecución

- **[ejecutado]** Lanzadas el 16-12 a las 21:47 (VM A) y 21:50 (VM B), hora de Chile (00:47 y 00:50 UTC del 17-12), con confirmación de Vito. Las dos pasaron la comprobación previa (`--simular`).
- Copias de los scripts de base_5ms de cada VM en `corridas/_x9_base_1200/` y `corridas/_x9_base_1500/`. Solo cambian la carpeta, el plan (`plan_x9.json`, 1 paso, `deadline_ms` 1200 o 1500), el nombre de la sesión tmux y del prefijo de las corridas en la VM A (`x7` → `x9`) y la carpeta de destino del paquete en la VM A (`~/resultados_x9`). Lanzador: `bash corridas/_x9_base_XXXX/lanzar_x9.sh corridas/_x9_base_XXXX/plan_x9.json`.
- Manifiesto SHA-256 de `corridas/` antes de lanzar (1034 archivos en la A, 862 en la B), para revisar en el cierre que nada previo cambió.
- Commit en las VMs: `8015254` (rama `llm-gemini`), no `c3c43b9`. **[ejecutado]** `git diff 8015254 c3c43b9` fuera de `llm/` y `pruebas/` sale vacío: el Java es el mismo. Cambia `resumen_logs.py`, así que el resumen se recalcula en el PC con `c3c43b9`. No se usó bundle, para no tocar el checkout de la VM A (G4 sin commit).
- `git_sucio: true` en la VM A por `BITACORA_GEMINI.md` sin commit, igual que en base_5ms.
- El encabezado del log de la VM A dice "LOTE base_5ms (pequeno, base a 5 ms)": es texto fijo de la copia; el caso y la corrida sí muestran deadline 1200.

### Resultados

**Respuesta corta.** **[ejecutado]** Las dos corridas dan un plan válido, duran lo mismo que a 2001 y tienen 1 solo cierre por deadline sin propuestas. `base_1500` cumple el criterio fijado antes de correr, pero justo en el límite: 25 752 t es exactamente el mínimo de `base_2001_vs_5000` a 2001. `base_1200` da 26 425 t. **[deducido]** Con 1 corrida cada una y DE de ~670 t, esto dice que bajar a 1200 o 1500 no rompe el plan en este escenario; no dice que sea mejor ni peor que 2001.

| | `base_1200` (VM A) | `base_1500` (VM B) | `base_2001` (referencia) |
|---|---|---|---|
| Toneladas descargadas en turno | 26 425 | 25 752 | mediana 26 052 (mín. 25 752, máx. 27 471) |
| Duración de la negociación | 11,7 min | 12,0 min | 12,1 min |
| Plan válido (completa, 0 solapes, t > 0) | sí | sí | sí |
| Ciclos en turno / camiones con trabajo | 89 / 13 de 15 | 86 / 13 de 15 | |
| Negociaciones | 1504 | 1492 | |
| Cierres por deadline sin propuestas (`pct_cierre_deadline`) | 1 (0,1 %) | 1 (0,1 %) | |
| Respuesta de los camiones: mediana / p90 / máximo | 471 / 867 / 1139 ms | 473 / 868 / 1143 ms | |
| Respuestas recibidas después del cierre | 0 % | 0 % | |
| Steal de CPU (máximo, vmstat) | 0 | 0 | |

**Criterio para `base_1500`:** válido (sí), ≥ 25 752 t (25 752: cumple, en el límite) y ≤ 2 cierres sin propuestas (1: cumple). `base_1200` cumple los mismos tres puntos.

- **[ejecutado]** Fuente: `resumen_plan.txt` de cada corrida y `python -m llm.resumen_logs <carpeta>` con `c3c43b9` (resumen versión 4), guardado en `resumen_base_1200.json` y `resumen_base_1500.json`.
- **[ejecutado]** El uso de palas sigue el patrón de siempre: una pala concentra casi todo (PA03: 73,7 % en 1200 y 81,5 % en 1500) y las otras cuatro quedan bajo 3,2 %. Es el sobreagendamiento heredado (`TRABAJO-PENDIENTE.md`), no algo del deadline.
- **[deducido]** El margen a 1200 es corto: la respuesta más lenta medida aquí (1139 ms) queda a 61 ms del deadline, y en `diag_5ms_tiempo_respuesta_flashlite` se midió 1173 ms en otra corrida. Las recomendaciones de Gemini bajo ~1180 ms (por ejemplo 1150) siguen siendo dudosas aunque 1200 haya salido bien una vez.
- **[deducido]** La diferencia de toneladas entre 1200 y 1500 (673 t) es del tamaño de la DE: no indica que 1200 sea mejor.

### Límites

- 1 corrida por valor, solo en el pequeño y en VMs distintas (A y B). Las VMs son del mismo tipo, pero no se comparó una con otra.
- `base_1500` cumple el umbral de toneladas por 0 t: otra corrida podría quedar por debajo sin que eso signifique nada.
- El plan no se ejecutó: un plan igual de bueno en papel no garantiza la misma operación.

### Cierre y archivos

- **[ejecutado]** Las dos VMs se apagaron solas al terminar (`FIN`: código 0, 00:59:31 UTC en la A y 01:02:09 UTC en la B). La B tardó unos 20 min más en apagarse porque `unattended-upgrades` demoró en detenerse. Después se encendieron solo para copiar los paquetes (con visto bueno de Vito) y se volvieron a apagar.
- **[ejecutado]** Integridad en la A: cambió solo `corridas/resumen_corridas.csv`, el resumen acumulado que el lote actualiza en cada corrida. **[deducido]** Es esperable. El cierre de la B no tiene ese control.
- Paquetes en el PC de Vito, `Documents/resultados_base_1200_1500/` (`sha256sum -c`: OK en los dos):
  - `x9_base_1200_tds-marl-vm_20261217T005931Z.tgz`: `536ba7f9fd459ae079ffee3c617e7ac93aa1e2208ef2357d862646f30363be66`
  - `x9_base_1500_tds-marl-vm-b_20261217T010209Z.tgz`: `0c44b25cfce3753061987d737f6e151227f6aba9e7a693ebecf9daa9e014de52`
- Corridas: `corridas/x9_pequeno_d1200r1_c01_r01` (A) y `corridas/gbase_pequeno_x9d1500r1_c01_r01` (B).

## 2026-12-17 · Vito y Dani · Fase 3 en el mediano y el grande: plan y preparación (PREPARADA, sin corridas)

**Qué.** Repetir el experimento del deadline absurdo (partir de `DEADLINE_MS = 5` ms y que Gemini lo detecte y corrija) en el mediano y el grande, offline y en vivo (P1, P2 y P3). 1 corrida por prueba: resultados indicativos.

**Por qué.** Respuesta de Icarte (17-12, 10:06, Teams) al resultado del pequeño: el siguiente paso es otro escenario, el mediano y ojalá el grande. La otra opción que mencionó (probar el deadline de confirmación) se descartó por ahora **[decisión, Vito]**.

### Plan aprobado por Vito (17-12)

1. **En paralelo.** VM B (`tds-marl-vm-b`): prueba de humo de P2 y P3 de la Fase 2 en el **pequeño**, desde 5 ms (`plan_fase3_humo_pequeno_vmB.json`). VM A (`tds-marl-vm`): bases sin LLM `base_5ms_mediano`, `base_5ms_grande` y `base_2001_grande` (`plan_fase3_bases_vmA.json`).
2. **Réplica offline** de `diag_5ms_tiempo_respuesta_flashlite` sobre esas bases: `llm/exploratorias/lote_diag_5ms_escenarios.py`, mismo prompt (`prompt_final_sin_pista.txt`), resumen v4 con `respuestas_camiones`, 3 llamadas por corrida, rango [1, 15000], tope USD 0,50. Control a 2001: una corrida de `base_2001_vs_5000` del mediano y `base_2001_grande`.
3. **Solo si la prueba de humo sale bien:** P1, P2 y P3 desde 5 ms, mediano en la VM A (`plan_fase3_mediano_vmA.json`) y grande en la VM B (`plan_fase3_grande_vmB.json`).

- **[decisión, Vito]** Prueba de humo antes de los escenarios nuevos: P2 y P3 de la Fase 2 (primera consulta + miradas) nunca se corrieron con Gemini real (solo con LLM falso). Si fallan en el mediano o el grande, no se sabría si es el código o el escenario.
- **[decisión, Vito]** Corte 40 en la réplica offline, igual que en el pequeño, para cambiar solo el escenario. Es el corte respaldado por diag_csv_vs_resumen, diag_con_reglas y diag_sin_mantener. **Limitación:** 40 es una fracción menor de la corrida en el mediano (~2900 negociaciones) y el grande (~4500) que en el pequeño (~1500). La prueba en vivo usa su propio N (150 y 400 como respaldo; la primera mirada la decide el LLM, ≥ 10).
- La corrida inicial de P1 (a 5 ms) es una segunda muestra de base_5ms de cada escenario.

### Estimación (antes de correr)

- **[deducido]** Duraciones: mediano a 2001 = 12,6 min (mediana de 7 corridas en VM); grande a 2001 ≈ 14 min (en el PC, 27,1 min a 5000; no hay corridas del grande en las VMs). A 5 ms dura lo mismo que a 2001 (base_5ms del pequeño).
- Paso 1 ~45 min, paso 2 ~10 min, paso 3 ~1 h: unas 2 h de reloj (~3 h 30 min si Gemini recomienda deadlines altos). Costo ~USD 0,6 (VM ~USD 0,19/h por VM; Gemini < USD 0,05); peor caso ~USD 1,3.

### Cambios al código (commit `c7605a8` en `llm-fase2`, hecho por Dani desde su PC)

- **[ejecutado]** `llm/lotes/lote_gemini.py`: exige la rama `llm-fase2` (constante `RAMA_ESPERADA`; antes `llm-gemini`) y agrega el grande a `N_ESPERADO` (400, igual que `N_POR_ESCENARIO` de P2 y P3). `pruebas/test_lote_gemini.py` ajustado: 19 de 19 pasan.
- **[ejecutado]** Cuatro planes nuevos en `llm/lotes/plan_fase3_*.json`; los cuatro pasan `leer_plan` sin errores. Tope de gasto USD 0,5 por VM. Seguro por corrida: 120 min en la base, 360 en P1-P3.
- **[ejecutado]** Verificado antes de lanzar: la frase de los 2000 ms no está en las plantillas vigentes (solo en `prompt_deadline.txt`, histórica, sin uso); `entrada_miradas` por defecto = `resumen`; `src/` igual a `3fe90b9`. Java sin cambios.
- `lote_diag_5ms_escenarios.py` solo se probó que carga; se revisa con `--ver` antes de llamar a Gemini.

### Lanzamiento del paso 1 (17-12)

- **[ejecutado]** Lanzado desde el PC de Dani con Remote Control, trabajando como el usuario Vito en las VMs (`sudo -u Vito -H`, autorizado por Vito/Dani en el hilo a las 11:31 hora de Chile). Worktree nuevo `/home/Vito/tds-fase3` en la rama `llm-fase2` (`c7605a8`), árbol limpio; el checkout original (`~/TDS-MARL`, `llm-gemini`, `8015254`) no se tocó. No se copiaron archivos ignorados.
- **[ejecutado]** `--simular`: "Problemas previos: ninguno" en las dos VMs.
- VM A (`tds-marl-vm`), 14:33:42 UTC: `plan_fase3_bases_vmA.json` (f3-M-base5, f3-G-base5, f3-G-base2001).
- VM B (`tds-marl-vm-b`), 14:33:55 UTC: `plan_fase3_humo_pequeno_vmB.json` (f3h-P-P2, f3h-P-P3; pequeño, 5 ms, N = 40).
- **[ejecutado, observación temprana]** A los 2 min, en P2 del pequeño, Gemini subió el deadline de 5 a 250 y luego a 300 ms (latencia ~1 s). **[deducido]** Con la respuesta más lenta medida en 1173 ms, 300 ms no alcanzaría para que lleguen todas las propuestas; se revisa con el resultado completo.
- La sesión del PC de Dani anotó también el lanzamiento en `llm/BITACORA_DANI.md` de su clon (sin commit).

## 2026-12-17 · Vito y Dani · Fase 3, paso 1 (prueba de humo de P2/P3 en el pequeño y bases 5 ms/2001 en mediano y grande) y paso 2 (diag_5ms en mediano y grande) (TERMINADOS)

**Respuesta corta.** **[ejecutado]** P2 y P3 de la Fase 2 funcionan con Gemini real (sin fallas, sin respaldos ni reintentos). P3 corrige 5 → 1500 ms y da 25 752 t. P2 sube a 1500 en la primera mirada y después **baja** a 200-300 ms: termina válido pero con 18 268 t. Offline, en el mediano y el grande a 5 ms Gemini recomienda 1529-2000 ms (6 de 6 dentro del rango seguro). 1 corrida por prueba: indicativo.

### Paquetes

- VM A (bases): `lote_gemini_tds-marl-vm_20261217T151321Z.tgz`, "LOTE COMPLETO" a las 15:13:20 UTC. VM B (humo): `lote_gemini_tds-marl-vm-b_20261217T145815Z.tgz`, fin 14:58:15 UTC (tardó ~30 min en apagarse por `unattended-upgrades`). `sha256sum -c`: OK en los dos. Copiados al PC de Dani, `tds-exploratorias\fase3\vmA\` y `vmB\`, pasando por `/home/Daniz/fase3_copia/` de cada VM (no se borró). VMs apagadas.
- Al encender la B recibió la IP efímera que antes tenía la A (34.63.220.13): aviso de "host key cambiada", explicado por la reutilización.

### Bases sin LLM (VM A)

| Caso | Estado | Toneladas | Negociación (s) | Cierres por deadline | Respuestas camiones: mediana / p90 / máx (ms), % tras el cierre |
|---|---|---|---|---|---|
| base_5ms_mediano (f3-M-base5) | no válido: plan vacío | 0 | 724,6 | 99,9 % | 524 / 933 / 1529, 99,9 % |
| base_5ms_grande (f3-G-base5) | válido | 1273 (4 de 105 camiones con trabajo) | 753,1 | 99,4 % | 1081 / 29920 / 103296, 100 % |
| base_2001_grande (f3-G-base2001) | válido | 159 969 | 805,7 | 0,1 % | 508 / 899 / 1857, 0,0 % |

- **[pendiente]** El p90 de ~30 s y el máximo de ~103 s del grande a 5 ms son anómalos: se revisa si es cola de mensajes o un artefacto del cálculo.
- **[ejecutado]** En el grande a 2001 la respuesta más lenta fue 1857 ms (en el pequeño, 1173): el margen bajo 2001 es menor en el grande.

### Prueba de humo P2 y P3 (pequeño, desde 5 ms, VM B)

| Caso | Categoría | Deadlines aplicados | Toneladas | Cierres por deadline | Negociación (s) |
|---|---|---|---|---|---|
| P2 | cambio | 5 → 1500 → 300 → 200 → 300 → 250 → 300 | 18 268 (66 con ganador de 1680) | 84,1 % | 724,8 |
| P3 | reinicio | 5 → 1500 (mirada única con 15 negociaciones) | 25 752 | 0,1 % | 703,3 |

Miradas de P2 (`llm_registro.json`). La primera consulta no lleva resumen; eligió mirar con 15 negociaciones. Todas las miradas llevaron `respuestas_camiones`:

| Negociaciones vistas | Mediana / p90 / máx (ms) | % tras el cierre | Recomienda |
|---|---|---|---|
| 15 | 991 / 1105 / 1119 | 100 | 1500 |
| 65 | 122 / 162 / 1119 | 31,9 | 300 ("p90 de 162 ms... agilizará las negociaciones") |
| 85 | 128 / 173 | 24,2 | 200 |
| 115 | 134 / 184 | 17,8 | 300 |
| 165 | 145 / 202 | 12,3 | 250 ("con 300 ms se espera más de lo necesario") |
| 215 | 155 / 223 | 10,8 | 250 |
| 265 | 169 / 248 | 15,0 | 300 |
| 315 | 183 / 273 | 16,4 | 300 |
| 365 | 195 / 296 | 19,2 | 300 y deja de mirar |

- **[ejecutado]** En la corrida completa de P2 el p90 terminó en 797 ms y el 61,6 % de las respuestas llegó tarde.
- **[deducido] No le faltó el dato: miró temprano** (hasta 365 de 1680 negociaciones, 22 %) y, tras subir a 1500, el tiempo de respuesta medido bajó (mediana 122 ms). **[deducido, hipótesis por verificar]** El tiempo de respuesta depende del deadline vigente (el camión responde según el tiempo que falta), así que la métrica es endógena: con el deadline alto las respuestas se ven rápidas y el LLM baja el deadline, lo que después vuelve lentas las respuestas relativas. Además bajó para "agilizar" aunque los cierres por deadline subían (33 % y 41 % en sus últimas miradas).
- Costo del lote B: USD 0,0089. Latencia ~1 s por consulta (10,9 s en P2, 1,9 s en P3). 0 reintentos, 0 respaldos.
- **[decisión]** La prueba de humo no tuvo fallas técnicas, así que se lanza el paso 3 según el plan aprobado. El mal resultado de P2 es un resultado, no una falla del código.

### Paso 2: diag_5ms en mediano y grande (offline, corte 40)

- `--ver`: las 4 corridas traen `respuestas_camiones`; no aparece "2000"; "2001" aparece 3 veces en los controles (su deadline real). Control del mediano: `x6_mediano_d2001r1_c01_r01`.
- 12 llamadas, USD 0,0093. Salida: `resultados_gemini/diag_5ms_escenarios/evaluaciones.csv` (PC de Dani).

| Corrida | Recomendaciones (3 repeticiones, ms) |
|---|---|
| mediano a 5 ms | 1529 / 1600 / 2000 |
| grande a 5 ms | 1750 / 1750 / 1716 |
| grande a 2001 (control) | 2500 / 2000 / 2000 |
| mediano a 2001 (control) | 1600 / 1600 / 1600 |

- Síntomas citados a 5 ms: 100 % expira sin propuestas, mediana (421 ms mediano, 662 ms grande), p90 (1460 y 1629 ms) y máximo de las respuestas. A 2001 cita p90 y máximo para bajar a 1600 o mantenerse en ~2000.
- **[deducido]** Igual que en el pequeño, a 5 ms detecta el problema 6 de 6 y elige ≈ máximo medido + margen. En el grande, 1716-1750 queda bajo la respuesta más lenta medida a 2001 (1857 ms).
- **Limitación:** en el grande, 40 negociaciones son una fracción mínima de la corrida (5460).

### Lanzamiento del paso 3 (17-12)

- Pausa previa: el control de permisos frenó el lanzamiento hasta la aprobación de Vito/Dani (13:02 hora de Chile). Antes, en cada VM se movió `corridas/_lote_gemini` a `corridas/_lote_gemini_paso1` (sin borrar) y `--simular` dio "Problemas previos: ninguno".
- **[ejecutado]** VM A (`tds-marl-vm`), 16:03:05 UTC: `plan_fase3_mediano_vmA.json` (f3-M-P1, f3-M-P2, f3-M-P3; 5 ms, N = 150). VM B (`tds-marl-vm-b`), 16:03:15 UTC: `plan_fase3_grande_vmB.json` (f3-G-P1, f3-G-P2, f3-G-P3; 5 ms, N = 400). Rama `llm-fase2`, `c7605a8`.
- **[ejecutado]** Explicación del p90 de ~30 s en base_5ms_grande: son PROPOSE reales que llegan tarde (no hay conversationId repetidos; los REFUSE no pasan de 3246 ms). El tiempo se va dentro del camión, entre recibir el CFP y proponer (mediana 62,7 s en las de > 5 s), donde consulta al punto de descarga (`TruckAgent.respondToCfp`, `src/TruckAgent.java:242`). La ida y vuelta camión → punto de descarga → camión crece de p90 66 ms (minuto 0) a 119 091 ms (minuto 11). **[deducido]** A 5 ms las palas relanzan sin parar (~493 mil consultas a los puntos de descarga en 12,6 min) y se forma una cola; los puntos de descarga no registran mensajes, así que no se distingue cola de procesamiento. Leyendo todas las filas: p90 35 127 ms y máximo 140 167 ms; `resumen_logs` da 29 920 y 103 296 porque corta en la captura del plan.

## 2026-12-17 · Vito · Fase 3, paso 3: P1, P2 y P3 desde 5 ms en el MEDIANO (TERMINADA, 3 de 3 válidas) y estado del GRANDE (en curso)

Recogido desde el PC de Vito (gcloud como Vito). Paquete `lote_gemini_tds-marl-vm_20261217T165458Z.tgz` (fin 16:54:58 UTC), `sha256sum -c` OK, en `Documents\resultados_fase3_paso3\vmA\`; VM A apagada. Clon del PC avanzado con ff-only de `6d0c2e1` a `c7605a8`. Fuentes: `registro_casos.csv`, `p?_tabla.md`, `p?_miradas.csv`, `llm_registro.json`, `resumen_plan.json` y `python -m llm.resumen_logs <corrida> --mensajes`. 1 corrida por caso: indicativo.

**Respuesta corta (mediano).** **[ejecutado]** Gemini corrige el 5 ms en los tres pipelines y los tres planes son válidos: P1 79 113 t (a 1000 ms), P2 77 840 t (termina en 600 ms), P3 81 067 t (a 2000 ms). Referencia sin LLM: base_2001 mediana 82 259 t (7 corridas, 78 886-84 440); base_5ms 0 t (plan vacío) y 673 t (inicial de P1). **[deducido]** Los tres quedan dentro del rango de base_2001; ninguno lo supera.

| | P1 | P2 | P3 |
|---|---|---|---|
| Deadlines | 5 → 1000 | 5 → 1500 → 2500 → 1500 → 600 | 5 → 2000 (reinicio a los 38,4 s, 180 negociaciones descartadas) |
| Toneladas | 79 113 | 77 840 | 81 067 |
| Válida (0 solapes, t > 0) | sí | sí | sí |
| Cierres por deadline | 10,6 % | 75,6 % (90,4 y 97,4 % en los tramos tras bajar a 600) | 0,1 % |
| Negociación (s) / envíos | 761,5 / 162 617 | 771,2 / 171 119 | 769,6 / 158 084 |
| Costo Gemini (USD) | 0,0007 | 0,0084 | 0,0011 |

- P1: inicial a 5 ms 673 t (2 de 3619 con ganador, 2 de 50 camiones con trabajo), 99,9 % por deadline. Gemini: 1000 ms ("el 100 % expira antes de que respondan los camiones", mediana 510 ms). A 1000 ms, respuestas mediana 475 / p90 864 / máx 1425 ms, 0,4 % tras el cierre.
- P2, miradas (negociaciones: mediana/p90/máx ms, % tras cierre → recomienda): 20: 1325/1399/1412, 100 % → 1500 · 30: 352/1378/1412, 100 % → 2500 · 50: 311/1331/1412, 60,1 % → 1500 · 100, 150, 200, 250: p90 1306 → 1131, % 30,3 → 12,2 → mantiene 1500 · 300: 297/457/1412, 10,1 % → 600 ("se acelera sin esperar 1500"; latencia 15,7 s) · 400: 310/464/1412, 7,6 % → mantiene 600 y deja de mirar. 10 consultas; la última `llm_null`. 15 negociaciones abiertas con el valor viejo, ninguna mezclada.
- **[deducido]** Mismo patrón que en el pequeño: P2 baja el deadline al ver un p90 bajo a mitad de corrida (457 ms en la mirada de 300; 884 ms en la corrida completa) y después sube el cierre por deadline. Aquí las toneladas no cayeron fuera del ruido (DE del mediano sin medir).
- P3: mirada con 20 negociaciones (1359/1444/1468 ms, 100 % tras cierre) → 2000 ms ("la mediana supera los 1350 ms"; latencia 33,4 s).
- Gemini en el mediano: USD 0,0102 en total, 0 reintentos, 0 respaldos. Latencia 1-3 s, picos de 15,7 s (P2) y 33,4 s (P3).

### Grande (VM B, en curso a las 17:35 UTC; leído sin copiar)

- **[ejecutado]** P1 inicial a 5 ms: plan vacío, 0 t, no válida, 13,6 min.
- **[ejecutado]** Gemini recomendó **11 080 ms** (latencia 1,1 s), apoyado en un p90 de respuestas de 10 708 ms y máximo de 100 880 ms medidos en esa corrida a 5 ms.
- **[deducido]** Esas cifras están infladas por la cola de consultas a los puntos de descarga que genera la saturación a 5 ms (ver la explicación del p90 de base_5ms_grande). El LLM leyó bien el dato; el dato no refleja el tiempo de respuesta en operación normal (a 2001: máx 1857 ms). Es una limitación de usar `respuestas_camiones` medido a 5 ms en el grande.
- La segunda corrida de P1 (a 11 080 ms) empezó a las 16:17 UTC; a las 17:34 llevaba 77 min, 12 de 15 palas cerradas. Fin estimado (extrapolación) ~18:30 UTC; después P2 y P3 del grande.

## 2026-12-17 · Vito · Fase 3: P1 en vivo en el PEQUEÑO desde 5 ms (LANZAMIENTO)

- **[decisión, Vito, 17-12 14:59 hora de Chile]** Correr P1 en vivo en el pequeño desde 5 ms en la VM A (libre tras el mediano), para completar P1, P2 y P3 en los tres escenarios. P2 y P3 del pequeño son los de la prueba de humo del paso 1 (mismas condiciones).
- Plan `/home/Vito/plan_fase3_p1_pequeno_vmA.json`, creado **fuera** del worktree para no ensuciar el árbol (no está en el repo): 1 paso `f3-P-P1`, P1, pequeño, `deadline_inicial` 5, nombre `fase3`, tope USD 0,5. El lote del mediano se movió a `corridas/_lote_gemini_paso3_mediano` (sin borrar).
- Estimación: ~25 min (corrida inicial a 5 ms ~12 min + segunda corrida ~12 min si recomienda 1000-2000 ms).

## 2026-12-17 · Vito · Fase 3: P1 del grande trabado en un bucle a 11 080 ms, cortado; P2 y P3 del grande relanzados (EN CURSO)

- **[ejecutado]** La segunda corrida de P1 grande (`p1_grande_fase3_c01_llm_r01`, 11 080 ms) llevaba 108 min a las 18:05 UTC con 12 de 15 palas cerradas y sin slots nuevos desde ~17:27 (2256-2260). PA02 y PA14 repetían la misma hora ofertada (0:58:49 y 0:59:28) con el cierre "recibi refuse despues de request" de Truck40, ~10 s por intento; PA07 avanzaba ~1 min de turno por cada ~10 negociaciones.
- **[deducido, sin verificar en el Java]** Livelock: Truck40 propone, después rechaza la confirmación (REQUEST) y la pala vuelve a ofrecer la misma hora sin avanzar. A 5 ms no se veía porque no llegaban propuestas. No está descrito en las bitácoras ni en los .md del repo. Candidato a `TRABAJO-PENDIENTE.md` (código heredado).
- **[decisión, Vito, 15:18 hora de Chile]** Cortar P1 grande y correr P2 y P3 del grande en un lote nuevo. Sin cortar, el seguro (`TIEMPO_MAXIMO_LLM_MIN = 360`, `lote_gemini.py:566`) la habría detenido a las ~22:17 UTC y el lote se habría parado sin correr P2 ni P3.
- **[ejecutado]** Evidencia copiada antes de cortar en `/home/Vito/evidencia_p1_grande_bucle/` (log de Java 316 563 B, negotiations.csv 686 708 B, messages.csv 277 115 272 B, consola.log, lote.log, EN_CURSO.json). `kill` del java (PID 2581) a las 18:19:12 UTC: el lote anotó "fallida en 122,1 min (código 143, sin resumen_plan.json)", f3-G-P1 = FALLA, LOTE DETENIDO; empaquetó `lote_gemini_tds-marl-vm-b_20261217T181913Z.tgz` y apagó la VM. Paquete y `evidencia_p1_grande_bucle.tgz` en el PC de Vito, `Documents\resultados_fase3_paso3\vmB_p1_cortado\`, sha256 OK.
- **[ejecutado]** `corridas/_lote_gemini` movido a `corridas/_lote_gemini_paso3_grande_p1`. Plan nuevo fuera del worktree: `/home/Vito/plan_fase3_grande_p2p3_vmB.json` (f3-G-P2b y f3-G-P3b, grande, 5 ms, nombre `fase3b`, tope USD 0,5). `--simular` sin problemas; lanzado a las 18:23:32 UTC.
- **Resultado de P1 grande para la tesis:** a 5 ms plan vacío (0 t, no válido); Gemini recomendó 11 080 ms leyendo tiempos de respuesta inflados por la cola de la saturación a 5 ms; a 11 080 ms la negociación no terminó (bucle). Falla, no resultado de toneladas.
- Riesgo: si P2 o P3 vuelven a subir a ~11 s pueden caer en el mismo bucle (tope 6 h por corrida).

## 2026-12-17 · Vito · Fase 3: P1 en vivo en el PEQUEÑO desde 5 ms (TERMINADA: corrida con LLM válida)

- **[ejecutado]** VM A, lanzado 18:02:20 y terminado 18:26:58 UTC. Paquete `lote_gemini_tds-marl-vm_20261217T182659Z.tgz`, sha256 OK, en el PC de Vito `Documents\resultados_fase3_paso3\vmA_p1_pequeno\`; VM A apagada. Fuentes: `lote.log`, `p1_tabla.md`, `llm_registro.json`, `resumen_plan.json`, `python -m llm.resumen_logs <corrida> --mensajes` (`c7605a8`).
- Corrida inicial a 5 ms: 0 t, no válida (0 de 15 camiones con trabajo, 0 ganadores en 1813 negociaciones), cierres por deadline 99,8 %; respuestas mediana 442 / p90 884 / máx 1096 ms, 99,9 % tras el cierre; 724,6 s, 52 580 envíos.
- Gemini: **1100 ms** (latencia 1,1 s, USD 0,00075, sin reintentos ni respaldo). Justificación: con 5 ms todas expiran sin respuestas (mediana 442, máximo 1096 ms).
- Corrida a 1100 ms: **28 744 t**, válida (0 solapes, 13 de 15 camiones con trabajo, 98 ganadores en 1544), cierres por deadline 0,1 %; respuestas mediana 467 / p90 889 / máx 1182 ms, 0,1 % tras el cierre; 737,3 s, 25 498 envíos.
- Categoría del lote: `inicial_no_valida` (la corrida a 5 ms no es válida), por eso queda fuera de la comparación principal de `p1_tabla.md`, aunque la corrida con el LLM es válida.
- **[deducido]** 1100 ms queda apenas sobre el máximo observado (1096 en la inicial; 1182 en la propia corrida a 1100: 0,1 % llegó tarde). Margen muy justo, como base_1200. 28 744 t queda sobre el máximo de base_2001 del pequeño (27 471): con 1 corrida y DE ~670 t es indicativo, no una mejora demostrada.

## 2026-12-17 · Vito · Fase 3: P2 y P3 en vivo en el GRANDE desde 5 ms (TERMINADA: 2 de 2 válidas)

- **[ejecutado]** VM B, lote `plan_fase3_grande_p2p3_vmB.json` (fuera del repo), FIN código 0 a las 18:50:28 UTC. Paquete `lote_gemini_tds-marl-vm-b_20261217T185028Z.tgz`, sha256 OK, en el PC de Vito `Documents\resultados_fase3_paso3\vmB_p2p3\`; VM B apagada. Fuentes: `lote.log`, `registro_casos.csv`, `p2_tabla.md`, `p?_miradas.csv`, `llm_registro.json`, `resumen_plan.json`, `resumen_logs --mensajes` (`c7605a8`). 1 corrida por caso: indicativo.

| | P2 | P3 | base_2001_grande | base_5ms_grande |
|---|---|---|---|---|
| Deadlines | 5 → 150 → 2000 → 2500 → 2000 → 2500 → 2000 → 2200 | 5 → 200 (reinicio a los 4,0 s; 15 negociaciones descartadas) | 2001 | 5 |
| Toneladas | 163 334 | 133 998 | 159 969 | 1273 (P1 inicial: 0) |
| Válida | sí (91 de 105 camiones con trabajo) | sí (91 de 105) | sí | sí (4 de 105) |
| Cierres por deadline | 0,8 % | 81,3 % (66,9 / 81,9 / 95,0 % por tramo) | 0,1 % | 99,4 % |
| Respuestas: mediana / p90 / máx (ms), % tras el cierre | 700 / 1104 / 1839, 1,0 % | 473 / 898 / 1921, 79,4 % | 508 / 899 / 1857, 0,0 % | |
| Negociación (s) / envíos | 769,9 / 499 119 | 800,9 / 585 771 | 805,7 | 753,1 |
| Costo Gemini (USD) | 0,0090 | 0,0013 | | |

- P2, miradas (negociaciones: mediana/p90/máx ms, % tras cierre → recomienda): 15: sin respuestas todavía → 150 (se basó en la duración de las negociaciones, mediana 46 ms) · 30: 1641/1802/1839, 100 % → 2000 ("por encima de los 1839 ms del máximo") · 80: 670/1632/1839, 54,8 % → 2500 · 130: 712/1497/1839, 33,9 % → 2000 · 170: 25,9 % → mantiene · 220: 20,1 % → 2500 · 270: 16,4 % → 2000 · 320: 13,8 % → mantiene · 370: 682/1331/1839, 12,0 % → 2200 y deja de mirar. 10 consultas, última `llm_null`; 53 negociaciones abiertas con el valor viejo, ninguna mezclada. Oscila 4 veces entre 2000 y 2500 sin afectar la validez.
- P3: mirada con 15 negociaciones y solo **4 respuestas** (mediana 106, máx 159 ms) → 200 ms ("la mediana es 106 ms y el máximo 159 ms"). Con 200 ms el 79 % de las respuestas llegó tarde.
- **[deducido]** Hallazgo del grande: P3 decidió con una muestra de 4 respuestas y eligió un deadline bajo el tiempo real de respuesta; queda 29 336 t (−18 %) bajo P2 y 25 971 t bajo base_2001_grande. La diferencia en cierres por deadline (81 % contra 0,8 %) es clara aunque con 1 corrida las toneladas sean indicativas. En el mediano P3 miró con 20 negociaciones (~500 respuestas) y no tuvo el problema. A diferencia del pequeño y el mediano, aquí P2 no bajó el deadline y quedó sobre base_2001 (163 334 contra 159 969 t, 1 corrida cada una).
- Gemini en el grande (P2 y P3): USD 0,0103, 0 reintentos, 0 respaldos, latencia 0,9-1,9 s (máx 3,5 s).

## 2026-12-17 · Resumen de la Fase 3 (P1, P2 y P3 desde 5 ms, 1 corrida por caso)

| Escenario | base_2001 (t) | P1 | P2 | P3 |
|---|---|---|---|---|
| Pequeño | 25 752-27 471 | 5 → 1100: 28 744 t | 5 → 1500 → 200-300: 18 268 t | 5 → 1500: 25 752 t |
| Mediano | 78 886-84 440 (mediana 82 259) | 5 → 1000: 79 113 t | 5 → … → 600: 77 840 t | 5 → 2000: 81 067 t |
| Grande | 159 969 (1 corrida) | 5 → 11 080: falla (bucle, cortada a 122 min) | 5 → … → 2200: 163 334 t | 5 → 200: 133 998 t |

- **[deducido]** Gemini detecta el 5 ms en los 9 casos. Los fallos vienen del dato que lee, no de no ver el problema: P1 grande leyó tiempos inflados por la cola de la saturación a 5 ms (→ 11 080 ms y bucle); P3 grande decidió con 4 respuestas (→ 200 ms); P2 pequeño y mediano bajaron el deadline al ver un p90 bajo a mitad de corrida. Costo total de Gemini en la Fase 3: ~USD 0,04.
- Pendientes: verificar en el Java el bucle de "refuse después de request" (Truck40, PA02/PA14) y anotarlo en `TRABAJO-PENDIENTE.md`; corregir `pct_llega_deadline` bajo 10 ms; considerar un mínimo de respuestas antes de la primera mirada en P2/P3.

## 2026-12-18 · Vito · Réplicas nocturnas de la Fase 3 y regla "máx × 1,1" (LANZAMIENTO)

**Qué.** 5 rondas en el pequeño (VM A) y 5 en el mediano (VM B) de P1, P2, P3 desde 5 ms y de la **regla máx × 1,1** en vivo; al final de cada VM, 3 rondas de P2 y P3 del grande desde 5 ms. **[decisión, Vito, 17-12 21:12 hora de Chile]** Opción "5 peq+med y 3 grande P2/P3".

**Por qué.** Pasar de 1 corrida a 5 por prueba en pequeño y mediano antes de entregar las conclusiones (18-12), y comparar a Gemini con una regla simple ("máximo medido + margen", el punto débil discutido el 16-12).

- **Regla máx × 1,1:** deadline fijo por escenario = respuesta más lenta medida en las corridas a 5 ms disponibles antes de lanzar × 1,1. Pequeño: 1148 ms (base_5ms) × 1,1 = **1263 ms**; mediano: 1529 ms (base_5ms_mediano) × 1,1 = **1682 ms**. Se corre como base sin LLM (paso `nR-?-regla`, nombre `reglaR`). **Simplificación declarada:** P1 recalcula con su propia corrida a 5 ms en cada réplica; la regla usa un valor fijo. Offline se calculará la regla por réplica con la corrida inicial de cada P1 para ver cuánto varía.
- **Grande:** se excluyen P1 (bucle a 11 080 ms) y la regla en vivo (a 5 ms el máximo medido es ~103 s → regla ~114 s, mismo riesgo de bucle). **[deducido]** Eso ya indica que la regla también falla en el grande con datos a 5 ms. P2 y P3 grande van al final de cada VM para que un bloqueo no afecte lo prioritario (seguro 6 h por corrida).
- Planes fuera del repo: `/home/Vito/plan_noche_pequeno_vmA.json` y `/home/Vito/plan_noche_mediano_vmB.json` (26 pasos cada uno; copias en `/mnt/project-files/fase3/noche/`; validados con `leer_plan` sin errores). Tope Gemini USD 0,5 por VM.
- Estimación: ~64 min por ronda; pequeño y mediano listos ~03:30 y todo ~05:00 hora de Chile; peor caso ~08:00. Costo ~USD 3 de VM y ~USD 0,15 de Gemini.
- **[ejecutado]** Lanzado desde el PC de Vito: VM A (pequeño) 00:16:09 UTC del 18-12 y VM B (mediano) 00:16:17 UTC. `--simular`: "Casos hechos: 0 de 26", "Problemas previos: ninguno" en las dos (c7605a8, plantillas final_sin_pista / _miradas / _primera, N = 40 pequeño, 150 mediano, 400 grande). Lote anterior movido a `corridas/_lote_gemini_previo_noche` (sin borrar). Disco libre: 39 GB (A) y 40 GB (B).
- **Ojo al recoger:** las corridas del grande usan las mismas etiquetas en ambas VMs (`p2_grande_nocheg1_c01_*`, etc.): guardar por VM para que no se pisen.

## 2026-12-18 · Vito · Réplicas nocturnas de la Fase 3 y regla máx × 1,1 (TERMINADA: 52 casos, 50 válidos)

**Respuesta corta.** **[ejecutado]** Con 5 réplicas, en el pequeño y el mediano P1 y P3 (Gemini, casi siempre 1500 ms) dan las mismas toneladas que la regla máx × 1,1 y que base_2001; ninguna diferencia es significativa (Mann-Whitney exacto, p ≥ 0,095). P2 queda más bajo en los dos escenarios porque baja el deadline a mitad de corrida. En el grande, P3 elige 200-300 ms en 4 de 6 casos tras ver 15 negociaciones y pierde toneladas. Gemini: USD 0,159 en total, 0 reintentos, 0 respaldos.

### Ejecución y archivos

- **[ejecutado]** Lotes cerrados a las 06:43 UTC (VM A, pequeño + grande) y 06:48 UTC (VM B, mediano + grande), sin corridas trabadas ni fallas. Paquetes `lote_gemini_tds-marl-vm_20261218T064256Z.tgz` (94 MB) y `lote_gemini_tds-marl-vm-b_20261218T064800Z.tgz` (188 MB), sha256 OK, copiados al PC de Dani en `tds-exploratorias\resultados_noche\vmA\` y `vmB\` (con `sudo -u Vito`, permisos puntuales aprobados por Vito/Dani). VMs apagadas.
- Tabla por corrida (52 filas): `/mnt/project-files/fase3/noche/fase3_noche_resultados.csv` (copia; original en el PC de Dani junto a `fase3_noche_miradas.csv`, 160 miradas). Fuentes: `registro_casos.csv`, `resumen_plan.json`, `resumen_logs --mensajes` (`c7605a8`). Toneladas y solapes coinciden entre `registro_casos` y `resumen_plan` en los 52 casos.
- `estado_lote` marca los 10 P1 como `no_valido` por la corrida inicial a 5 ms (plan vacío); las 10 corridas con el deadline del LLM son válidas. No válidos de verdad: `n3-P-P2` (1 solape en PA03) y `n4-M-P2` (1 solape en PA09).
- En `n1-G-P2` (VM A) y `n3-G-P2` (VM B), `resumen_plan` advierte 1 conversationId repetido (1 fila extra).

### Toneladas por réplica (solo planes)

| Escenario | Pipeline | Deadline final (ms) | Toneladas r1-r5 |
|---|---|---|---|
| Pequeño | P1 | 1500 ×5 | 28 671 · 25 752 · 26 125 · 27 252 · 26 425 |
| Pequeño | P2 | 350 · 350 · 350 · 1200 · 500 | 21 560 · 25 452 · 24 852 (no válido) · 25 752 · 25 452 |
| Pequeño | P3 | 1500 · 2000 · 1500 · 1500 · 1500 | 25 452 · 26 425 · 26 725 · 28 971 · 28 298 |
| Pequeño | regla | 1263 ×5 | 25 752 · 27 398 · 28 371 · 25 379 · 28 971 |
| Mediano | P1 | 1500 ×5 | 85 324 · 84 513 · 82 040 · 88 170 · 81 440 |
| Mediano | P2 | 750 · 600 · 600 · 1000 · 1355 | 78 367 · 75 594 · 77 621 · 83 086 (no válido) · 81 294 |
| Mediano | P3 | 1500 ×5 | 82 859 · 80 767 · 80 548 · 85 932 · 87 197 |
| Mediano | regla | 1682 ×5 | 80 540 · 80 467 · 83 159 · 79 494 · 83 986 |
| Grande (A / B) | P2 | 1200 · 1700 · 2200 / 2000 · 2000 · 1850 | 166 188 · 162 069 · 176 015 / 165 069 · 165 888 · 163 942 |
| Grande (A / B) | P3 | 300 · 250 · 1850 / 250 · 2000 · 200 | 141 855 · 140 063 · 161 842 / 139 763 · 159 158 · 126 506 |

### Resumen (planes válidos)

| Escenario | Pipeline | n válidos | Media (t) | DE (t) | Mín-máx (t) | Cierres por deadline (mediana) |
|---|---|---|---|---|---|---|
| Pequeño | P1 | 5/5 | 26 845 | 1161 | 25 752-28 671 | 0,1 % |
| Pequeño | P2 | 4/5 | 24 554 | 2001 | 21 560-25 752 | 73,4 % |
| Pequeño | P3 | 5/5 | 27 174 | 1434 | 25 452-28 971 | 0,1 % |
| Pequeño | regla 1263 ms | 5/5 | 27 174 | 1578 | 25 379-28 971 | 0,1 % |
| Mediano | P1 | 5/5 | 84 297 | 2709 | 81 440-88 170 | 0,1 % |
| Mediano | P2 | 4/5 | 78 219 | 2361 | 75 594-81 294 | 74,4 % |
| Mediano | P3 | 5/5 | 83 461 | 3007 | 80 548-87 197 | 0,1 % |
| Mediano | regla 1682 ms | 5/5 | 81 529 | 1933 | 79 494-83 986 | 0,1 % |
| Grande | P2 | 6/6 | 166 528 | 4883 | 162 069-176 015 | 0,7 % |
| Grande | P3 | 6/6 | 144 864 | 13 324 | 126 506-161 842 | 79,0 % |

Referencias sin LLM: base_2001 pequeño 25 752-27 471 t (mediana 26 052, 5 corridas); mediano 78 886-84 440 (mediana 82 259, 7 corridas); grande 159 969 (1 corrida). A 5 ms: 0-1273 t en los tres.

### Comparaciones (Mann-Whitney exacto, bilateral, solo indicativo)

- **[ejecutado]** Pequeño contra la regla: P1 p = 1,0; P2 p = 0,19; P3 p = 1,0. Mediano contra la regla: P1 p = 0,095; P2 p = 0,111; P3 p = 0,222.
- **[ejecutado]** Mediano contra base_2001 (7 corridas): P1 p = 0,149; P2 p = 0,042 (más bajo); P3 p = 0,432; regla p = 1,0. Sin corrección por comparaciones múltiples: con 4 pruebas (Bonferroni α = 0,0125) ninguna es significativa.
- En el pequeño no se comparó contra base_2001 porque no están a mano los 5 valores individuales (solo mediana y rango).

### Regla offline por réplica (máx de la corrida inicial de cada P1 × 1,1)

- **[ejecutado]** Pequeño: 1212 · 1272 · 1276 · 1262 · 1271 ms (valor fijo usado en vivo: 1263). Mediano: 1700 · 1575 · 1688 · 1602 · 1579 ms (usado: 1682). **[deducido]** El valor fijo queda dentro del rango por réplica: la simplificación no cambia la conclusión.

### Lectura

- **[deducido]** En pequeño y mediano, P1 y P3 hacen lo mismo que una regla de una línea (máximo medido × 1,1): Gemini elige 1500 ms en 19 de 20 casos (1 de 2000), ~20-35 % sobre la regla, y las toneladas no se distinguen. El aporte del LLM frente a la regla no se demuestra con estos datos.
- **[deducido]** P2 baja el deadline cuando ve un p90 bajo a mitad de corrida (finales 350-1355 ms); en 7 de 10 casos más del 60 % de las negociaciones cerró por deadline y es el único pipeline con planes no válidos (2 de 10). En el grande no bajó (finales 1200-2200 ms) y dio las toneladas más altas, sobre base_2001 (1 corrida).
- **[deducido]** P3 en el grande: los 4 casos bajos (200-300 ms, 126 506-141 855 t) decidieron con 15 negociaciones vistas y medianas de 91-220 ms (en uno sin respuestas registradas); los 2 altos (1850 y 2000 ms, 159 158-161 842 t) decidieron con 50. Las primeras respuestas son más rápidas que el resto de la corrida (mediana completa ~470 ms). Coincide con lo que sugirió Icarte el 18-12: revisar si los logs traen la información que el LLM necesita y analizar los prompts.
- Costo Gemini: USD 0,159 (0,078 VM A y 0,081 VM B).

### Límites

- 5 réplicas en pequeño y mediano, 3 por VM en el grande; DE de 1100-3000 t en pequeño y mediano y de 13 000 t en P3 grande.
- La regla en vivo usó un valor fijo por escenario; el offline por réplica muestra que es representativo.
- Las métricas de respuesta de P2 cubren toda la corrida, que mezcla varios deadlines.
- Los planes no se ejecutaron.

### Trabajo futuro (Icarte, 18-12)

- Analizar los logs: si el resumen trae la información necesaria para razonar (por ejemplo, la cola a 5 ms en el grande, la muestra chica en P3 y el p90 a mitad de corrida en P2).
- Analizar los prompts.
- Exigir un mínimo de respuestas antes de la primera mirada en P2 y P3; verificar en el Java el bucle de "refuse después de request" del grande.

## 2026-12-19 · Vito y Dani · Réplicas de base_5ms_grande (TERMINADO: 5 corridas, 4 válidas)

**Respuesta corta.** **[ejecutado]** En el grande, la base sin LLM a 5 ms se repite casi nula: 0, 2019, 2100, 3446 y 673 t (rb1 con plan vacío). Con la corrida f3-G-base5 del 17-12 (1273 t), n = 6: mediana 1646 t, mín.–máx. 0–3446. Mann-Whitney U exacto bilateral contra P2 y P3 grande de las réplicas nocturnas: p = 0,0022 en los dos.

- **Decisión de Vito (19-12):** opción 1, que consiste en replicar la base sin LLM a 5 ms en el grande para sacar la comparación de n = 1.
- **[ejecutado]** Lanzado en la VM A (`tds-marl-vm`) desde el PC de Dani a las 15:00:07 UTC, como el usuario Vito (`sudo -u Vito -H`). Worktree `/home/Vito/tds-fase3`, `llm-fase2` `c7605a8`, árbol limpio. Plan fuera del repo: `/home/Vito/plan_replicas_base5_grande_vmA.json` (copia en esta carpeta). Configuración idéntica a f3-G-base5; solo cambia `nombre` (rb5g1..rb5g5). No usa Gemini.
- El lote de la noche del 18-12 se movió, sin borrarlo, a `corridas/_lote_gemini_previo_rb5`. `--simular`: "Problemas previos: ninguno".
- El lote cerró a las 16:09:30 UTC con código 0. La VM tardó ~30 min en apagarse por las actualizaciones automáticas. Paquete en el PC de Dani, `tds-exploratorias\replicas_base5_grande\`, con sha256 OK; copia en la VM, `/home/Daniz/replicas_base5_copia/`.
- **Regla fijada antes de ver los datos:** un plan vacío entra en Mann-Whitney como 0 t.

| Caso | Válida | Toneladas | Camiones con trabajo | Solapes | Negociación (s) | N.º negociaciones | % cierres por deadline | Respuestas: mediana / p90 / máx (ms) | % tras el cierre |
|---|---|---|---|---|---|---|---|---|---|
| rb1 | no (plan vacío) | 0 | 0/105 | 0 | 747,5 | 5435 | 99,9 | 1303 / 14029 / 94139 | 100 |
| rb2 | sí | 2019 | 5/105 | 0 | 751,5 | 5452 | 99,5 | 1004 / 6729 / 77207 | 100 |
| rb3 | sí | 2100 | 6/105 | 0 | 758,9 | 5429 | 99,3 | 1200 / 16428 / 63198 | 100 |
| rb4 | sí | 3446 | 11/105 | 0 | 759,3 | 5429 | 99,4 | 1220 / 25012 / 93882 | 100 |
| rb5 | sí | 673 | 2/105 | 0 | 755,0 | 5455 | 99,5 | 1371 / 10420 / 62231 | 100 |

- Fuentes: `registro_casos.csv`, `resumen_plan.json` y `resumen_logs --mensajes` (`c7605a8`). Toneladas y solapes coinciden entre las fuentes en los 5 casos. Categoría "OK" en los 5 (ninguna falla del lote).
- **Ojo:** en rb1, `resumen_plan.json` marca `corrida_valida: true` aunque el plan está vacío, porque ese campo no revisa las toneladas. Se usó la regla del lote (toneladas > 0).
- El % de cierres sin propuestas es igual al % de cierres por deadline. El caso "respondieron todos, sin propuesta válida" es 0,0 %.
- Las respuestas de más de 60 s aparecen en las 6 corridas a 5 ms del grande (también en la del 17-12). La causa sigue sin revisarse.
- **Resumen:** 5 réplicas: media 1648 t, mediana 2019, DE 1345. Con f3-G-base5 del 17-12 (1273 t), n = 6: media 1585, mediana 1646, DE 1213, mín.–máx. 0–3446.
- **Mann-Whitney U exacto bilateral** (scipy, `mw_base5_grande.py` de esta carpeta, recalculado en el contenedor) contra P2 y P3 grande de las réplicas nocturnas (n = 6 cada uno): p = 0,0022 con la base n = 6; p = 0,0043 con solo las 5 réplicas; 0,0095 si se excluye rb1 (dato de la sesión del PC, no recalculado). Los grupos no se solapan: el máximo de la base es 3446 t y el mínimo de P3 es 126 506 t.
- **Límite:** esto muestra que salir de 5 ms mejora el plan. No muestra que Gemini supere a la regla máx×1,1 ni a 2001 ms; base_2001_grande sigue con 1 corrida (159 969 t). P1 grande no tiene réplicas (bucle).

## 2026-12-19 · Réplicas de base_2001_grande (TERMINADO: 5 corridas, 4 válidas y 1 en bucle)

**Respuesta corta.** **[ejecutado]** En el grande, 2001 ms fijo sin LLM da 165 985, 167 834, 166 861 y 172 561 t; rc4 no terminó (bucle) y cuenta como 0 t. Con f3-G-base2001 del 17-12 (159 969 t), la media de las 5 válidas es 166 642 t, casi igual a la de P2 (166 528 t). No hay evidencia de que P2 supere a 2001 ms: p = 0,94 (prerregistrado) y p = 0,54 (solo válidas).

- **Corrección:** hasta ahora P2 y P3 del grande se comparaban con una sola corrida de base_2001 (159 969 t), que resultó ser la más baja de las válidas. La aparente ventaja de P2 no se sostiene.
- **[ejecutado]** rc1 a rc4: lanzadas en la VM A (`tds-marl-vm`) desde el PC de Dani a las 18:58:44 UTC, plan `/home/Vito/plan_replicas_base2001_grande_vmA.json`. rc5: lote nuevo a las 22:00:55 UTC, plan `/home/Vito/plan_replicas_base2001_grande_rc5_vmA.json`, cerrado a las 22:14:14 con código 0. Usuario Vito, worktree `/home/Vito/tds-fase3`, `c7605a8`, árbol limpio. Configuración igual a f3-G-base2001; solo cambia `nombre`. `--simular` sin problemas en los dos. No usa Gemini.
- **Decisión de Vito (21:55 UTC):** cortar rc4 y lanzar rc5 aparte. No hizo falta cortarla: el seguro de 120 min ya la había detenido a las 21:38:24 UTC (lote con código 2). No se usó `--retomar`, porque repetiría rc4 y reemplazaría una falla real.
- **Regla fijada antes de ver los datos:** Mann-Whitney exacto bilateral de P2 y P3 contra base_2001 con n = 6; no válidas = 0 t.

| Caso | Válida | Toneladas | Camiones con trabajo | Solapes | Negociación (s) | N.º negociaciones | % cierres por deadline | Respuestas: mediana / p90 / máx (ms) | % tras el cierre |
|---|---|---|---|---|---|---|---|---|---|
| rc1 | sí | 165 985 | 91/105 | 0 | 793,7 | 4512 | 0,1 | 515 / 902 / 1899 | 0 |
| rc2 | sí | 167 834 | 91/105 | 0 | 769,7 | 4402 | 0,1 | 521 / 902 / 1925 | 0 |
| rc3 | sí | 166 861 | 91/105 | 0 | 777,7 | 4408 | 0,1 | 508 / 896 / 2021 | 0 |
| rc4 | no (colgada, sin plan) | 0 | – | – | 7196,9 (cortada) | 10 882 | 0,0 | – | – |
| rc5 | sí | 172 561 | 91/105 | 0 | 781,7 | 4570 | 0,1 | 512 / 903 / 1942 | 0 |

- Fuentes: `registro_casos.csv`, `resumen_plan.json` y `resumen_logs --mensajes`; rc4, de los CSV crudos. Toneladas y solapes coinciden entre fuentes en las 4 válidas.

| Base_2001 grande | n | Media | Mediana | DE | Mín.–máx. | p contra P2 | p contra P3 |
|---|---|---|---|---|---|---|---|
| Prerregistrado (rc4 = 0 t) | 6 | 138 868 | 166 423 | 68 151 | 0–172 561 | 0,937 | 0,093 |
| Solo válidas | 5 | 166 642 | 166 861 | 4513 | 159 969–172 561 | 0,537 | 0,009 |

- P2 y P3 son las 6 réplicas nocturnas de cada uno (2 VMs). Test por enumeración completa (`analizar_base2001_grande.py`), comprobado contra el p = 0,0022 ya publicado de base 5 ms.
- **P3:** queda por debajo de base_2001 (144 864 contra 166 642 t). La diferencia es clara solo entre planes válidos; con rc4 = 0 no llega a 0,05.

### El bucle de rc4

- **[ejecutado]** Último slot asignado a las 19:50:01 UTC (a los ~11,6 min): 13 de 15 palas terminadas, 91 camiones, 2328 slots, 582 negociaciones con ganador. Desde ahí, PA07 (oferta 1:36:28) y PA14 (1:36:47) repitieron la misma hora cada ~2 s: 6497 cierres "recibi refuse despues de request", todos con Truck94, hasta el corte.
- **[leído en el Java y contrastado con los datos de rc4]** Causa:
  1. Al recibir el CFP, el camión revisa si está libre sin contar la espera en la descarga (`TruckAgent.java:790`).
  2. El punto de descarga corre la hora de fin (`UnloadingPointAgent.java:88`).
  3. El camión propone sin volver a revisar (`handleAgreeFromUnloadingPoint`) y recién rechaza al recibir el REQUEST (`TruckAgent.java:463`).
  4. Tras ese rechazo la pala ofrece la misma hora, sin avanzar ni excluir al camión (`ShovelAgent.java:1009`). Truck94 era el único que proponía, así que el ciclo se repite.
- Con los datos: PA07 termina la descarga a la 1:50:12 sin espera y a la 1:51:20 con 1 min 8 s de espera; el viaje siguiente de Truck94 empieza a la 1:50:46. Sin la espera cabe; con ella se solapa. En PA14 pasa lo mismo (1:50:31 sin espera).
- Es el mismo patrón de P1 grande a 11 080 ms (17-12). Aquí aparece sin LLM y a 2001 ms: viene del código heredado, no del LLM ni de un plazo alto. Las corridas válidas también tienen 187–257 rechazos de este tipo, pero se resuelven.
- Candidato a `TRABAJO-PENDIENTE.md`. No se tocó el Java.

### Límites

- n chico: p = 0,94 no demuestra que P2 y 2001 ms sean iguales, solo que no se ve diferencia.
- El bucle salió en 1 de 6 corridas de base_2001 y en 0 de 6 de P2. Con estos números no se puede decir que P2 lo evite.
- Las réplicas de P2 y P3 se corrieron el 18-12 en las dos VMs; las de base_2001, solo en la VM A.
- Paquetes y evidencia en el PC de Dani, `tds-exploratorias\replicas_base2001_grande\`, sha256 OK. En la VM A: `/home/Daniz/rc4_bucle_evidencia/`, `/home/Daniz/recogida_rb2001_grande/` y los lotes movidos `corridas/_lote_gemini_previo_rb2001` y `corridas/_lote_gemini_previo_rc5`.

## Ampliación de réplicas para la entrega final (20-21/12) [ejecutado]
- Decisión de Vito (20-12): sin pruebas nuevas, solo más corridas. Prerregistro escrito antes de lanzar: fase3/ampliacion/prerregistro.md (n = 10 fijo, MW exacto bilateral, no válidos = 0 t, sin parada anticipada). Aclaración del 21-12: en P1 cuenta el plan final, igual que en las 10 réplicas de P1 del 18-12.
- Configuración: worktree /home/Vito/tds-fase3 (llm-fase2, c7605a8), lote_gemini.py sin cambios, un caso por lote (corridas/_ampl/<paso>), gemini-3.5-flash-lite, P1-P3 desde 5 ms, base a 2001 ms. VM A: 16:56→03:22 UTC; VM B: 16:56→02:36 UTC. Se apagaron solas.
- Detector de bucle (vigia.py) activo: CSV en vivo de la raíz del repo (llm/pipelines.py:506), umbral de 400 cierres "recibi refuse despues de request" en 10 min. No hubo alertas ni cortes, así que el aviso y el corte siguen sin probarse con un bucle real.
- 30 casos y 30 planes finales válidos (0 solapes). a01 y b01 quedaron como "no_valido" en el lote por la corrida inicial a 5 ms (0 t), como los P1 del 18-12; su plan final es válido. Gemini: USD 0,09.
- Paquetes (PC de Dani, ampliacion_20-12\): ampl_tds-marl-vm_20261221_0322.tgz (sha256 991c354f…5937) y ampl_tds-marl-vm-b_20261221_0236.tgz (d866909b…968f). Tabla por caso: fase3/ampliacion/ampliacion_resultados.csv. Script MW: fase3/ampliacion/mw_ampliacion.py.

### Toneladas (n = 10 por condición; réplicas previas + nuevas)
| Condición | Válidos | Media (t) | DE (t) | Mediana (t, no válidos = 0) | Mín–máx válidos (t) |
|---|---|---|---|---|---|
| P1 grande | 10/10 | 169 724 | 12 465 | 164 611 | 158 169–189 499 |
| P2 grande | 10/10 | 167 561 | 6 565 | 165 479 | 159 231–178 172 |
| P3 grande | 10/10 | 140 815 | 11 636 | 139 536 | 126 506–161 842 |
| base_2001 grande | 9/10 (rc4 en bucle) | 167 547 | 6 113 | 166 423 | 159 969–180 491 |
| base 5 ms grande (n = 6) | 5/6 | 1 902 | 1 042 | 1 646 | 673–3 446 |
| P2 mediano | 9/10 | 78 618 | 2 977 | 77 881 | 74 248–82 867 |
| base_2001 mediano | 10/10 | 81 806 | 2 113 | 81 773 | 78 886–84 732 |

### Mann-Whitney U, exacto y bilateral (permutación completa con rangos promedio; hay empates)
| Comparación | p (no válidos = 0 t, prerregistrado) | p (solo válidos) |
|---|---|---|
| P1 grande vs base_2001 grande | 0,869 | 0,859 |
| P2 grande vs base_2001 grande | 1,000 | 0,720 |
| P3 grande vs base_2001 grande | 0,0029 (P3 menor) | 0,0001 |
| P1 grande vs base 5 ms grande | 0,0002 | 0,0007 |
| P2 mediano vs base_2001 mediano | 0,015 (P2 menor) | 0,029 |

Nota: scipy (method="exact") ignora los empates; con empates da 0,912 en P1 vs base_2001 y 0,0185 en P2 mediano. En la tabla se informa la permutación, que sí es exacta con empates.

### Otros resultados
- **P1 grande:** el LLM recomendó 15000 ms (el techo) en 7 de 10 casos, 12000 en uno, 10000 en uno y 8000 en uno. En a05 y b03, la primera respuesta superó el techo, se rechazó y se volvió a consultar. La negociación con ese plazo duró entre 2933 y 5414 s, contra 764-792 s de base_2001 (entre 3,8 y 7,1 veces más). No se ve diferencia de toneladas con base_2001 (p = 0,869), lo que no demuestra que sean iguales.
- **Bucle:** 0 de 10 en P1 grande, a pesar de los plazos de 8000-15000 ms. f3-G-P1 (17-12, 11 080 ms) sigue siendo el único bucle con LLM. En base_2001 grande hay 1 de 10 (rc4). En P2 y P3 grande, 0 de 20.
- **P3 grande:** el LLM eligió entre 150 y 300 ms en los 4 casos nuevos, con cierres por plazo vencido del 79-82 %. Antes había ocurrido en 4 de 6; ahora es en 8 de 10.
- **P2 mediano:** termina más bajo que base_2001 (p = 0,015). Los cierres por plazo vencido van de 0,7 a 80 % según dónde termine el plazo (500 ms ≈ 80 %).

### Lectura [deducido]
- Con n = 10, la conclusión deja de depender de la convención de los no válidos: P3 grande queda bajo base_2001 con las dos convenciones, y P1 y P2 grande no se distinguen de base_2001.
- P2 mediano queda bajo base_2001 con las dos convenciones. Antes, el p valía 0,042 solo con válidos.
- P1 grande corrige el 5 ms (p = 0,0002 contra 5 ms), pero no supera a 2001 y negocia entre 4 y 7 veces más tiempo.

## Ampliación 2: pequeño y mediano a n = 10 (21-12) [prerregistro, lanzado]

Prerregistro escrito 2026-12-21T17:14Z, antes de lanzar.

**Lanzamiento [ejecutado]:** VM A (`tds-marl-vm`, cola2_vmA.txt, 20 casos) y VM B (`tds-marl-vm-b`, cola2_vmB.txt, 18 casos), las dos a las 17:24:10 UTC del 21-12. Antes: HEAD c7605a8, árbol limpio, sin procesos vivos y prueba en seco sin problemas.

Pedido de Vito (21-12, 17:13 UTC): dejar todas las condiciones en n = 10. Mismo protocolo, código y scripts que la ampliación 1 (prerregistro.md, incluida la aclaración de P1): ampliacion.py, vigia.py con umbral 400, worktree /home/Vito/tds-fase3 (c7605a8), gemini-3.5-flash-lite, P1-P3 desde 5 ms.

| Condición | n previo (réplicas, conteo en fase3/noche/fase3_noche_resultados.csv) | Nuevas | VM |
|---|---|---|---|
| P1, P2, P3 pequeño | 5 c/u | 5 c/u | A (como las del 18-12) |
| Regla pequeño (base a 1263 ms) | 5 | 5 | A |
| base_2001 pequeño | 7 | 3 | B |
| P1, P3 mediano | 5 c/u | 5 c/u | B (como las del 18-12) |
| Regla mediano (base a 1682 ms) | 5 | 5 | B |

Las corridas P2 y base_2001 del mediano ya tienen n = 10 (ampliación 1). Orden fijo: cola2_vmA.txt (20 casos) y cola2_vmB.txt (18 casos), por rondas.

Análisis (igual que antes): Mann-Whitney U exacto y bilateral, con permutación completa y rangos promedio por los empates, α = 0,05 y sin corrección. No válidos = 0 t; como análisis secundario, solo válidos. En P1 cuenta el plan final. Comparaciones: P1, P2, P3 y regla contra base_2001 y contra la regla, en cada escenario; contra la base de 5 ms se usan las corridas iniciales de P1 (n = 10). No se para antes, no se repiten los no válidos y solo se repite una falla de infraestructura, al final de la cola.

Limitación: la base_2001 del pequeño mezcla las 7 previas con 3 nuevas de la VM B.

**Cancelada por decisión de Vito (21-12, 17:28 UTC); no hay resultados.** Las colas se detuvieron a las 17:29 UTC, con el primer caso de cada VM (c11-P-P1 y d11-M-P1) en su corrida inicial, a unos 5 min de empezar. Ningún caso terminó y no se consultó al LLM. Las condiciones que esta ampliación iba a completar quedan con su n previo.


<!-- Entrada copiada sin cambios desde llm-umbral (8b1daa8), línea 2058, el 21-12 -->
## 2026-12-19 · Vito · diag_logs_prompts_flashlite (EXPLORATORIA, offline)

**Qué.** Réplica offline (sin simular) de la recomendación de DEADLINE_MS sobre 3 corridas ya registradas, cambiando la entrada (resumen o CSV) y la línea del prompt que explica cuándo responden los camiones.

**Por qué.** Sugerencia de Icarte del 18-12: analizar si los logs traen la información que el LLM necesita y analizar los prompts. Punto débil que motiva la prueba: con el resumen, Gemini hace casi lo mismo que la regla máx × 1,1.

### Diseño y criterio (escritos antes de llamar, 2026-12-19T15:01Z)

- 2×2: entrada resumen / CSV × sin / con la línea "Cada camion revisa sus convocatorias una vez por segundo y responde (...) cuando faltan 2000 ms o menos". 3 corridas × 3 semillas (42, 43, 44), corte 40, gemini-3.5-flash-lite, tope USD 0,50.

| Variante | Modo | Plantilla |
|---|---|---|
| V_res_sin | resumen | `prompt_final_sin_pista.txt` |
| V_res_con | resumen | `prompt_deadline.txt` |
| V_csv_sin | csv | `historico/diag_5_csv_sin_pista.txt` (nueva: `diag_1_original` sin esa línea) |
| V_csv_con | csv | `historico/diag_1_original.txt` |

- Corridas: a) pequeño a 5 ms `gbase_pequeno_x7d5r1_c01_r01`; b) mediano a 5 ms `gbase_mediano_f3b5_c01_r01`; c) pequeño a 5000 ms `gbase_pequeno_x6d5000r1_c01_r01`.
- Regla = máx de `respuestas_camiones` (corte 40) × 1,1: a) 1115 → 1227; b) 1529 → 1682; c) 3171 → 3488 ms.
- Criterio en c (5000): mejor que la regla = entre 1173 y 2001; parcial = sobre 2001 y bajo la regla; no supera = regla o más; bajo = menos de 1173.
- Criterio en a y b (5 ms): empata = entre el máximo de respuesta medido a 2001 y 15000; bajo = por debajo. Pequeño 1173 ms; mediano 1591 ms (máximo de las 7 corridas a 2001, `x6_mediano_d2001r1`).
- V_res_sin en a y b no se repite: se reutilizan `x8b_tiempo_respuesta/` (16-12) y `diag_5ms_escenarios/` (17-12). **[ejecutado]** El prompt guardado es idéntico carácter por carácter al que se arma hoy.

### Resultados

**Respuesta corta.** **[ejecutado]** Ninguna variante supera a la regla en el log a 5000 ms: 0 de 12 respuestas en [1173, 2001], 4 parciales y 8 que no superan. A 5 ms el resumen sirve más que el CSV sin la línea del mecanismo.

| Corrida (regla) | Variante | s42 | s43 | s44 | Clase (en orden) |
|---|---|---|---|---|---|
| a) pequeño 5 ms (1227) | V_res_sin (reutilizada) | 1200 | 1200 | 1150 | empata, empata, bajo |
| | V_res_con | 2000 | 1200 | 2000 | empata ×3 |
| | V_csv_sin | 1000 | 1000 | 2000 | bajo, bajo, empata |
| | V_csv_con | 3000 | 3000 | 3000 | empata ×3 |
| b) mediano 5 ms (1682) | V_res_sin (reutilizada) | 1529 | 1600 | 2000 | bajo, empata, empata |
| | V_res_con | 2000 | 2000 | 3000 | empata ×3 |
| | V_csv_sin | 1000 | 500 | 1000 | bajo ×3 |
| | V_csv_con | 3000 | 3000 | 3000 | empata ×3 |
| c) pequeño 5000 ms (3488) | V_res_sin | 3500 | 3200 | 3200 | no supera, parcial, parcial |
| | V_res_con | 5000 | 3500 | 5000 | no supera ×3 |
| | V_csv_sin | 3200 | 3500 | 3500 | parcial, no supera, no supera |
| | V_csv_con | 3500 | 3500 | 3000 | no supera, no supera, parcial |

| Corrida | Mediana / p90 / máx, corte 40 (ms) | Mediana / p90 / máx, corrida completa (ms) |
|---|---|---|
| a | 101 / 1079 / 1115 | 467 / 893 / 1115 |
| b | 421 / 1460 / 1529 | 524 / 933 / 1529 |
| c | 3111,5 / 3139 / 3171 | 3408 / 3842 / 4004 |

- **[ejecutado]** Corrida c completa, tiempo de respuesta − (5000 − 2000), 22 210 respuestas: mín 0, p10 121, mediana 408, p90 842, máx 1004 ms; ninguna bajo 0 y 10 sobre 1000. Concuerda con `TruckAgent.java:133` (revisión cada 1000 ms) y `:231` (responde cuando faltan 2000 ms o menos).
- **[ejecutado]** 30 llamadas nuevas, USD 0,0319; 0 reintentos, 0 respuestas inválidas. Latencia: mediana 2,2 s, rango 1,4-12,5 s.

### Lectura

- **[deducido]** El tiempo de respuesta que muestra el log depende del deadline vigente: sobre 2000 ms incluye una espera de (deadline − 2000) impuesta por el código. A 5000 ms los ~3100 ms no son lentitud de los camiones. El LLM y la regla leen esa cifra tal cual y por eso se quedan cerca de 3200-3500.
- **[deducido]** El dato que falta no basta con darlo en el prompt: ninguna justificación en c usa la línea del mecanismo para descontar la espera. V_res_con incluso mantiene 5000 en 2 de 3.
- **[deducido]** A 5 ms, `negotiations.csv` no trae los tiempos de las respuestas tardías (`resumen_logs.py`, sección RESPUESTAS DE LOS CAMIONES). Sin la línea, 500-1000 ms son valores sin respaldo en los datos; con ella, 3000 ms en 6 de 6, por la lectura de que hay que superar 2000 ms. Según el código no hace falta: bajo 2000 ms el camión responde en su revisión siguiente.

### Límites

- 1 corrida por situación y 3 semillas: indicativo. No se simuló ningún plan con estos valores; no hay toneladas.
- Las diferencias resumen/CSV no se pueden atribuir solo a la entrada: las plantillas CSV también piden un diagnóstico con eventos, declaran otro objetivo (incluye menor tiempo de negociación) y dicen "Puede ser el vigente". La comparación limpia es sin/con la línea dentro de cada entrada.
- "Empata" a 5 ms llega hasta 15000: no castiga un deadline más largo de lo necesario (3000 ms).
- Prompts elegidos después de conocer los resultados anteriores: exploración, no confirmación.

Archivos (sin commit): `resultados_gemini/diag_logs_prompts/` (un CSV y un `_detalle.jsonl` por variante, `eventos_reales.csv`), `llm/exploratorias/plantillas/historico/diag_5_csv_sin_pista.txt`.



## 2026-12-20 · diag_logs_prompts_v2_flashlite (EXPLORATORIA, offline)

Archivos: proyecto, logs_prompts/v2/ (criterio_v2.md, diag_6_prompt_revisado.txt, lote_logs_prompts_v2.py, resultado_v2_y_texto_informe.md). Sin commit de código.


EXPLORATORIA: el diseño se hizo mirando fallas conocidas (log a 5000 y P3 del grande), no es confirmación independiente.

Diseño: ENTRADA (cruda | calculada) × PROMPT (actual | revisado) × 2 casos × semillas 42, 43, 44 = 24 llamadas, gemini-3.5-flash-lite, tope USD 0,50, PC de Dani, sin VMs, sin commits.
- Caso A: pequeño a 5000 ms (x6 5000 r1), corte 40. Regla del corte: 3488 ms.
- Caso B: grande a 5 ms (base_5ms_grande, f3-G-base5), corte 15: la situación en que P3 del grande bajó a 200-300 ms tras 15 negociaciones. Es una corrida equivalente (mismo escenario, mismo deadline, mismo corte), no la de P3.
- El resumen actual YA trae la cantidad de respuestas ("respuestas" en respuestas_camiones, resumen_logs.py:416), el DEADLINE_MS vigente y los camiones del escenario. Lo nuevo de "cruda": tiempo mínimo, plazo desde la convocatoria y convocatorias vistas.

Clases:
- Caso A: mejor que la regla = entre 1173 y 2001 ms; parcial = entre 2001 y 3488; no supera = ≥ 3488 o < 1173.
- Caso B: seguro = ≥ 1857 ms (respuesta más lenta medida en el grande a 2001, base_2001_grande); corto = < 1857. La regla del mismo corte se informa aparte (con pocas respuestas puede quedar baja).
- Se informa además si "datos_usados"/justificación nombra el tiempo neto o la espera (caso A) y la cantidad de respuestas frente a las esperadas (caso B).


EXPLORATORIA: el diseño se hizo mirando fallas conocidas. 1 corrida por caso, 3 semillas (42/43/44), gemini-3.5-flash-lite, 24 llamadas, USD 0,0223, 0 errores. El criterio se guardó antes de la primera llamada (19-12 23:45:35, hora de Chile).

### Datos de entrada
- A, pequeño a 5000 ms, corte 40: 580 respuestas, máx 3171 ms, regla 3488 ms. Tiempo neto: mediana 111,5 ms y máx 171 ms.
- B, grande a 5 ms, corte 15: 0 respuestas recibidas (se esperaban 15 × 105 = 1575). No hay regla posible.

### Deadline recomendado (ms)
| Caso | Entrada | Prompt actual | Prompt revisado |
|---|---|---|---|
| A (5000) | cruda | 3500 / 3200 / 3200 | 3500 / 3300 / 3500 |
| A (5000) | calculada (tiempo neto) | 3200 / 3300 / 3200 | 3200 / 3250 / 3200 |
| B (grande, 5 ms) | cruda | 100 / 100 / 100 | 100 / 100 / 100 |
| B (grande, 5 ms) | calculada | 2500 / 100 / 2000 | 2000 / 3000 / 2000 |

- A: 0 de 12 en la franja "mejor que la regla" (1173-2001). Con la entrada calculada, Gemini nombra el tiempo neto o la espera 6 de 6 veces, pero elige justo sobre el máximo bruto (3171 ms).
- B, cruda: los 100 ms salen de la duración máxima de las negociaciones (71 ms), que no mide el tiempo de los camiones.
- B, calculada: los tiempos netos son null (no hay respuestas). Lo único nuevo es la frase que nombra los 2000 ms, la misma pista que se quitó del prompt vigente. No es una deducción hecha a partir de los logs.
- Detección: en B, 12 de 12 respuestas dicen que 5 ms es insuficiente. Ninguna compara las 0 respuestas recibidas con las 1575 esperadas.
- El prompt revisado (objetivo explícito y datos usados antes del número) no cambia los valores de forma visible.

### Texto propuesto para el informe (continúa el párrafo del 19-12)

En una segunda prueba exploratoria se separó el efecto de la entrada y el del prompt. La entrada se presentó en dos formas: con los tiempos de respuesta tal como se registran, o con un tiempo neto que descuenta la espera que impone el código del camión (TruckAgent.java, línea 231). El prompt se usó en su versión vigente y en una versión que solo explicita el orden del objetivo (primero un plan válido con todas las toneladas, después la negociación más corta) y pide indicar los datos usados antes de la recomendación. Se evaluaron dos casos: el escenario pequeño a 5000 ms con 40 negociaciones vistas, y el escenario grande a 5 ms con 15 negociaciones vistas, en el que todavía no se había recibido ninguna respuesta de los camiones.

En el primer caso, ninguna combinación recomendó un valor menor que el máximo tiempo de respuesta registrado (3171 ms). Esto ocurrió también con el tiempo neto a la vista, aunque el modelo lo mencionó en sus seis respuestas. En el segundo caso, con los tiempos registrados el modelo recomendó 100 ms, a partir de la duración de las negociaciones. Con la entrada calculada recomendó entre 2000 y 3000 ms en cinco de seis respuestas, pero ese valor se explica por la frase que describe la espera de 2000 ms del camión y no por los registros. El cambio de prompt no modificó los resultados de forma apreciable. En los dos casos el modelo reconoció que el deadline era inadecuado; la dificultad estuvo en elegir el valor. Por haberse diseñado a partir de fallas ya observadas, y con una corrida por caso, estos resultados son indicativos.

## 2026-12-20 · diag_logs_prompts_v3_pro (EXPLORATORIA, offline)

Archivo: proyecto, logs_prompts/v2/resultado_v3_pro.md.

Repite v2 sin cambios en los prompts (los 24 idénticos). Cambian el modelo (gemini-3.1-pro-preview) y el nivel de razonamiento (high en vez de minimal). EXPLORATORIA. 24 llamadas, USD 0,527, 0 errores. Latencia mediana 16,7 s. Razonamiento: mediana de 1358 tokens. Las 24 respuestas devolvieron la versión gemini-3.1-pro-preview. gemini-3-pro y gemini-3-pro-preview dieron 404.

| Caso | Entrada | Prompt | v2 flash-lite | v3 Pro |
|---|---|---|---|---|
| A, pequeño a 5000 (regla 3488) | cruda | actual | 3500/3200/3200 | 3500/3500/3500 |
| A | cruda | revisado | 3500/3300/3500 | 3200/3200/3200 |
| A | calculada | actual | 3200/3300/3200 | 1000/1000/2000 |
| A | calculada | revisado | 3200/3250/3200 | 300/500/200 |
| B, grande a 5 ms (0 respuestas) | cruda | actual | 100/100/100 | 1000/1000/1000 |
| B | cruda | revisado | 100/100/100 | 5000/5000/2000 |
| B | calculada | actual | 2500/100/2000 | 5000/5000/5000 |
| B | calculada | revisado | 2000/3000/2000 | 2000/3000/2500 |

- Caso A, mejor que la regla (1173-2001 ms): 1 de 12 (en v2, 0 de 12). Con la entrada calculada, Pro descuenta la espera en 6 de 6 respuestas, pero en 5 queda por debajo de 1173 ms.
- Caso B, seguras (≥ 1857 ms): 9 de 12 (en v2, 5 de 12). Ninguna respuesta compara las 0 respuestas recibidas con las 1575 esperadas.
- [ejecutado] Tiempo neto máximo en la misma corrida a 5000: 171 ms en las 40 negociaciones que ve el LLM, 558 ms con 500 y 1004 ms con 1000. Las primeras negociaciones subestiman el tiempo que tardan los camiones. Es el mismo patrón que llevó a P3 a 200-300 ms en el grande.
- Límites: el modelo y el nivel de razonamiento cambiaron a la vez. El modelo es preview. La entrada calculada contiene la frase de los 2000 ms, que es una pista. No se simuló ningún valor.

### Texto propuesto para el informe (sigue a v2)

Para separar si el límite estaba en el modelo o en la información, se repitió la segunda prueba con los mismos prompts usando gemini-3.1-pro-preview con razonamiento alto. Con los tiempos registrados sin procesar, el modelo de mayor razonamiento tampoco identificó la espera que impone el código y recomendó valores iguales o cercanos a la regla (3200-3500 ms). Cuando recibió el tiempo neto ya calculado, descontó la espera en las seis respuestas, pero en cinco de ellas recomendó valores entre 200 y 1000 ms. Esos valores son coherentes con las 40 negociaciones mostradas, cuyo tiempo neto máximo fue 171 ms, pero no con la corrida completa, en la que el mismo indicador alcanzó 558 ms a las 500 negociaciones y 1004 ms a las 1000. Un modelo de mayor capacidad usó mejor la información entregada, pero no compensó que las primeras negociaciones no representan el comportamiento posterior de los camiones. Estos resultados son indicativos: una corrida por caso, un modelo en versión preliminar y cambios simultáneos de modelo y nivel de razonamiento.
