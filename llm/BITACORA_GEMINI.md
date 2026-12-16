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
- **Numeración.** Entradas G0, G1, … G0 es la preparación.

---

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


## 2026-12-15 · X0. Exploratoria: línea base SIN LLM con un deadline malo (2001 ms), escenario pequeño (TERMINADA: 2 de 2 válidas)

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

- **[decisión]** Los archivos de X0 están en `corridas/_x0_2001/` (ignorada por git): el lote exige el árbol limpio antes de cada corrida y en esta etapa no se hacen commits. No se modificó Java ni ningún archivo de `llm/lotes/`.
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
- **[supuesto]** Duración: las 5 bases anteriores del pequeño (5000 ms) tardaron 23,6-24,7 min, así que X0 tardaría unos 50 min. No hay corridas previas con 2001 ms; el máximo por el seguro es de unas 4 h.
- **[deducido]** Con 2001 ms el camión conserva casi la misma ventana para responder: `TruckAgent` responde desde 2000 ms antes del deadline. Con 5000 ms espera unos 3 s antes de ofertar; con 2001 ms, casi nada. Falta ver si eso empeora el plan.
- **[ejecutado]** Terminó con código 0 a las 21:45:45 UTC (24 min en total, no los 50 supuestos). El cierre empaquetó, dejó las actualizaciones `enabled` x3 y apagó la VM.
- **[ejecutado]** Paquete copiado al PC; `sha256sum -c`: OK, 62 entradas. Descomprimido en `~/tds-exploratorias/x0_2001/`.
  - `x0_2001_tds-marl-vm-b_20261215T214545Z.tgz`: `f179d4e6549c0a7adba452ee45585218427149fa7818d43c9abac81b07cc9ee1`
- **[ejecutado]** Para copiarlo se encendió la VM, se leyeron `FIN`, `lote.log`, `estado_lote.csv` y el final de `consola.log`, y se volvió a apagar (`TERMINATED`).

### Comparación con la base a 5000 ms

Eventos con las definiciones de `llm/exploratorias/eventos.py` (ver X1-prep), sobre la corrida completa. La última columna es el rango de las 7 corridas del pequeño a 5000 ms del lote Gemini (2 base, 4 de P1 y 1 de P2 sin cambio), todas con semilla 42.

| | X0 r1 (2001) | X0 r2 (2001) | Base r4 (5000) | Base r5 (5000) | Rango de 7 a 5000 |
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

- **[ejecutado]** Steal 0 en X0 y en el lote.
- **[ejecutado]** 2001 ms **no resultó un deadline malo** en el pequeño: las dos corridas son válidas, sus toneladas caen dentro del rango de 5000 y la negociación dura la mitad.
- **[deducido]** No se puede afirmar que 2001 dé más toneladas que 5000: son 2 corridas, y con 5000 la variación es de 2546 t con la misma semilla.
- **[ejecutado]** La mediana de una negociación baja unos 3000 ms, casi la diferencia entre los deadlines (2999 ms). Calza con lo previsto: se elimina la espera previa, no la ventana para responder.
- **[deducido]** El tiempo no baja en proporción al deadline. La pala revisa cada 2 s si puede iniciar otra negociación (`TickerBehaviour` de 2000 ms, `ShovelAgent`): duración más pausa suman unos 2 s con 2001, 4 s con 5000 y 6 s con 7000. Es decir, la duración total avanzaría a saltos de 2 s por ciclo.
- **[ejecutado]** La única diferencia de eventos fuera del rango de 5000 en las dos corridas es `refuse tras request` (11 y 11, contra 4-6). No afectó la validez.
- **Consecuencia para X1:** X0 no sirve como ejemplo de "deadline malo" en toneladas. El mal uso de tiempo está más bien en los deadlines altos (7000: 36 min, sin más toneladas que el rango de 5000). Falta probar el mediano, que negocia con más carga.

## 2026-12-15 · X1-prep. Diagnóstico offline de la negociación con el LLM (preparación; resultados en X1)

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
- **[ejecutado]** Resuelto después: con los roles agregados, las llamadas funcionan. Ver X1.

## 2026-12-15 · X0b. Exploratoria: línea base SIN LLM con 2001 ms, escenario MEDIANO (TERMINADA: 2 de 2 válidas)

**Qué.** Lo mismo que X0 (2 corridas base, sin LLM, `DEADLINE_MS = 2001`), en el mediano (10 palas, 50 camiones). Todo lo demás igual que `r4-M-base` y `r5-M-base` del lote Gemini.

**Por qué.** En el pequeño, 2001 no bajó las toneladas (X0). Pregunta: **en el mediano, ¿2001 baja las toneladas o es igual que en el pequeño?**

**Respuesta.** **[ejecutado]** No las baja. Las dos corridas con 2001 (83913 y 82259 t) superan a las otras 10 del mediano (75967-81967 t) y duran la mitad que con 5000. **[deducido]** Que 2001 dé *más* toneladas es un indicio, no una conclusión: son 2 corridas.

### Preparación y comandos

- Archivos en `corridas/_x0b_2001_mediano/` de la VM (ignorada por git). Los tres scripts son copias de los de X0; solo cambian rutas y nombres. No se modificó Java ni `llm/lotes/`.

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
| 2001 | X0b r1 | 83913 | 12,29 | 317586 | 72 (2,4 %) | 2528 (85,1 %) | 2673 | 935 | 1074 | 93 |
| 2001 | X0b r2 | 82259 | 12,59 | 308251 | 74 (2,6 %) | 2496 (86,5 %) | 2597 | 956 | 1051 | 47 |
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
- **[deducido]** La tendencia es que un deadline menor no perjudica y quizá ayuda. No está demostrado: hay 1 o 2 corridas por valor fuera de 5000, X0b se corrió en otra sesión que el lote, y con 5000 la diferencia entre corridas llega a 6000 t.
- **[ejecutado] La duración va por escalones, no en proporción al deadline:** 2001 y 3000 → 12-14 min; 5000 → 25 min; 6000 y 7000 → 37 min. En el pequeño, 4000 y 5000 tardan casi lo mismo (24,6 y unos 24 min).
- **[deducido] Causa:** la pala revisa cada 2 s si puede iniciar otra negociación (`TickerBehaviour` de 2000 ms). Espera más pausa suman unos 2 s con 2001 y 3000, 4 s con 5000 y 6 s con 6000 y 7000. Por eso bajar de 5000 a 4000 no acortaría la negociación y bajar a 3000 sí.
- **[ejecutado]** Sin propuesta válida, reintentos y mensajes casi no dependen del deadline. `Refuse tras request` fue alto en X0b r1 (93) y normal en r2 (47; el resto, 26-64): el aumento visto en el pequeño no se repite con claridad.
- **Consecuencia para X1:** con estos datos, 2001 tampoco sirve como "deadline malo" en el mediano. El costo claro de un deadline alto es tiempo, no toneladas. P1 a P3 reciben un objetivo solo de toneladas (plantilla v4), así que el LLM no tiene en el prompt una razón para preferir un deadline corto por su duración.
- **[pendiente]** Para afirmar algo sobre las toneladas harían falta más corridas con 2001 y con 5000, intercaladas en la misma sesión.
- Conteos por corte (20, 40, 80 y completa) de las 12 corridas agregados a `resultados_gemini/x1/eventos_reales.csv`.

## 2026-12-15 · X1. Diagnóstico offline con Gemini: 240 respuestas sobre 10 corridas ya hechas (TERMINADA)

**Qué.** `gemini-3.5-flash-lite` diagnosticó 10 corridas terminadas: 2 modos (resumen y CSV) x 4 cortes (20, 40, 80 y completa) x 3 repeticiones (semillas 42, 43 y 44). Sin simular, sin VM y sin Java.

**Por qué.** Saber si el LLM lee bien la negociación y si su recomendación sale del diagnóstico, antes de gastar corridas.

**Respuesta corta.** **[ejecutado]** Copia bien los datos, sobre todo del resumen, pero los interpreta mal cuando el deadline ya es bajo: con 2001 acertó 8 de 96 veces. Con 5000 y 7000 recomendó bajar en 118 de 144.

### Preparación

- **Plantilla `x1_v1`:** se agregó el objetivo "conseguir el máximo de toneladas descargadas en el turno con el menor tiempo de negociación posible". El prompt no trae toneladas, duración final ni referencias de lo normal.
- **Corridas:** pequeño y mediano, cada uno con 2 a 2001 (X0 / X0b), 2 bases a 5000 (r4 y r5) y 1 a 7000 (P3 r5, reinicio). La lista está en `llm/exploratorias/lote_x1.py`.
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
- **[deducido] Dirección correcta no es lo mismo que cambio útil.** Con 5000 lo más frecuente es recomendar 3500-4000. Según X0b, la duración va por escalones, y en el pequeño 4000 tarda casi lo mismo que 5000.
- **[deducido]** Ningún modo gana en todo. El resumen no inventa datos y es barato, pero completo induce más a la trampa (17 de 30, contra 5 de 30 con CSV). El CSV acierta más la dirección (59,2 % contra 45,8 %), pero completo cuesta unas 22 veces más y cita datos falsos en el 21,3 % de los eventos.
- **[deducido]** Más datos no ayudan: en ninguno de los dos modos la corrida completa es el mejor corte.

### Límites

- Son 10 corridas; las 3 repeticiones y los 4 cortes de una corrida no son independientes. Las diferencias chicas entre cortes no son concluyentes.
- "2001 es correcto" se apoya en X0 y X0b (2 corridas por escenario). Como es el mínimo, ahí solo se puede acertar manteniéndolo.
- X1 no mide si la recomendación mejora el plan: eso exige simular.

### Archivos (sin commit)

`llm/exploratorias/lote_x1.py`, `llm/exploratorias/evaluar_x1.py`; en `resultados_gemini/x1/`: `evaluaciones.csv`, `evaluaciones_detalle.jsonl` (prompts y respuestas completas), `x1_tabla.csv`, `lote_x1.log`.

## 2026-12-15 · X5. Prompt corregido (x1_v2) contra x1_v1, corte de 40 negociaciones (TERMINADA)

**Qué.** Repetición de X1 con un bloque nuevo en el prompt: mismas 10 corridas, `gemini-3.5-flash-lite`, modos resumen y CSV, 3 repeticiones (semillas 42, 43 y 44), solo el corte de 40. Son 60 llamadas. Offline: sin VM, sin Java, sin simular.

**Por qué.** En X1 el modelo leía "sin propuesta válida" como falta de tiempo y casi nunca mantenía 2001.

**Respuesta corta.** **[ejecutado]** Con v2 la dirección correcta pasó de 33 a 53 de 60, la trampa de 5 a 0 y los valores fuera de rango de 6 a 0. **[deducido]** Casi toda la mejora está en 2001 (de 2 a 22 de 24), donde v2 prácticamente indica la respuesta.

### Qué se agregó, y de quién es ese conocimiento

```
Ten en cuenta:
- "Sin propuesta valida" NO significa falta de tiempo: ocurre igual con cualquier deadline.
- Los camiones responden en los ultimos ~2 s antes del deadline; esperar mas no aporta respuestas nuevas.
- DEADLINE_MS debe ser un entero entre $minimo y $techo. $minimo es el minimo: si el deadline vigente ya es $minimo y no hay evidencia de falta de tiempo, mantenlo.
```

- **[decisión] La línea de los ~2 s es conocimiento nuestro que le damos al LLM, no algo que él deduce.** Sale del código (`TruckAgent` responde cuando faltan 2000 ms o menos) y de X0 y X0b. Si una respuesta dice "los camiones responden en los últimos 2 segundos", repite el prompt: no cuenta como hallazgo del modelo.
- Lo mismo vale para las otras dos líneas: que "sin propuesta válida" no depende del deadline lo medimos nosotros (lote Gemini, X0 y X0b), y mantener 2001 es una instrucción nuestra.
- `$minimo` y `$techo` se reemplazan por 2001 y 15000. El resto del prompt es idéntico a v1; `x1_v1.txt` no se modificó.
- SHA-256: v1 `bcf5697eb25c1fc1c9a6ee83165683408ad42474b6da1d5eb9ece9016b76baf4`; v2 `f8928dbb18fae02261de6f247fdb7b3ff29f67df6ed86e24472b6775b8c4fd81`.

### Comandos

```bash
python -m llm.exploratorias.lote_x1 --base .. --limite-tokens 1048576 --tope-usd 0.5 --cortes 40 --plantilla llm/exploratorias/plantillas/x1_v2.txt --salida resultados_gemini/x5/evaluaciones.csv
python -m llm.exploratorias.comparar_x5
```

A `lote_x1.py` se le agregaron las opciones `--plantilla` y `--cortes`; sin ellas hace lo mismo que en X1.

### Resultados

Mismas medidas que en X1 ("datos citados" es la medición corregida). v1 son las 60 respuestas de X1 con corte de 40, sin repetir llamadas.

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
- **[deducido]** Con 5000 sigue eligiendo valores cercanos a la duración mediana (3500 es el más frecuente). Según X0b la duración va por escalones de unos 2 s, así que 3500 quizá no acorte mucho. Recomendaron 3000 o menos 3 de 24 (1 de 24 en v1).
- **[ejecutado]** Cita menos eventos (63 contra 110), sobre todo con 2001, donde varias respuestas dejan la lista vacía.
- **[deducido]** Para seguir, el candidato es CSV 40 con v2 (29 de 30).

### Límites

- Se agregaron tres líneas a la vez: no se sabe cuánto aporta cada una.
- Son las mismas 10 corridas con que se detectó el problema. Falta probar v2 con corridas y deadlines que no se usaron para escribirlo (por ejemplo, 3000 o 4000).
- La regla de "mantén 2001" supone que 2001 es bueno, lo que se apoya en solo 4 corridas (X0 y X0b).
- Las 3 repeticiones de una misma corrida no son independientes. X5 no mide si la recomendación mejora el plan: eso exige simular.

### Archivos (sin commit)

`llm/exploratorias/plantillas/x1_v2.txt`, `llm/exploratorias/comparar_x5.py`; en `resultados_gemini/x5/`: `evaluaciones.csv`, `evaluaciones_detalle.jsonl`, `eventos_reales.csv`, `x5_tabla.csv`, `lote_x5.log`.

## 2026-12-15 · X5b. Plantillas x1_v1, x1_v2 y x1_v3 (v2 sin "mantén 2001"), con corridas nuevas a 3000 y 4000 (TERMINADA)

**Qué.** `x1_v3` es `x1_v2` sin la instrucción "2001 es el mínimo: si el deadline vigente ya es 2001 y no hay evidencia de falta de tiempo, mantenlo". Del rango solo queda "un entero entre 2001 y 15000". Corte de 40, modos resumen y CSV, 3 repeticiones, `gemini-3.5-flash-lite`. Offline.

**Por qué.** En X5, v2 mejoró casi solo en 2001. Había que separar cuánto era comprensión y cuánto obediencia a esa instrucción, y probar con corridas que no se usaron para escribir el prompt.

**Respuesta corta.** **[ejecutado]** Sin la instrucción, los aciertos a 2001 caen de 22 a 6 de 24 (v1: 2). **[deducido]** La mejora de v2 en 2001 era sobre todo obediencia. El modelo sigue sin reconocer por sí solo que 2001 ya es bueno, aunque se le diga que esperar más no aporta respuestas.

### Corridas y criterio

- Las 10 de X5, solo con v3 (60 llamadas). Las de v1 y v2 son las de X1 y X5.
- **Nuevas:** las únicas del lote a 3000 y 4000: `p1_mediano_ronda4_c01_llm_r01` y `p3_mediano_ronda4_c01_rei_r01` (3000), y `p3_pequeno_ronda4_c01_rei_r01` (4000). **[decisión]** Se corrieron con v1, v2 y v3 (54 llamadas), para tener con qué comparar v3.
- **[decisión]** Criterio fijado antes de llamar: a 4000, correcto = bajar; a 3000, correcto = bajar o mantener, porque dura casi lo mismo que 2001 (X0b). Fuera de rango = incorrecto.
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
| **Las 10 de X5** | 14/30 | 24/30 | 20/30 | 19/30 | 29/30 | 21/30 | 33/60 (55,0 %) | 53/60 (88,3 %) | 41/60 (68,3 %) |
| 3000 (nuevas) | 2/6 | 5/6 | 1/6 | 1/6 | 6/6 | 5/6 | 3/12 | 11/12 | 6/12 |
| 4000 (nueva) | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 6/6 | 6/6 | 6/6 |
| **Las 3 nuevas** | 5/9 | 8/9 | 4/9 | 4/9 | 9/9 | 8/9 | 9/18 (50,0 %) | 17/18 (94,4 %) | 12/18 (66,7 %) |

### Otras medidas (las dos entradas juntas)

| | X5 v1 | X5 v2 | X5 v3 | Nuevas v1 | Nuevas v2 | Nuevas v3 |
|---|---|---|---|---|---|---|
| Suben el deadline | 19/60 | 5/60 | 19/60 | 4/18 | 1/18 | 6/18 |
| Trampa | 5 | 0 | 3 | 0 | 0 | 0 |
| Fuera de rango | 6 | 0 | 0 | 5 | 0 | 0 |
| Eventos con datos correctos | 108/110 | 61/63 | 83/85 | 30/31 | 22/22 | 26/26 |
| Costo (USD) | 0,0955 | 0,0804 | 0,0871 | 0,0296 | 0,0252 | 0,0287 |

- La trampa se clasificó leyendo las respuestas de X5b que suben o mantienen el deadline (una lectura, hecha por Claude). Hay un cuarto caso dudoso en v3 (línea 31): cita la falta de propuestas y sube, pero no relaciona las dos cosas.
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

## 2026-12-16 · X6. 2001 contra 5000 sin LLM, pequeño, 10 corridas intercaladas (TERMINADA: 10 de 10 válidas)

**Qué.** 5 corridas base a 2001 y 5 a 5000, sin LLM, alternadas (2001, 5000, 2001, ...) en la misma sesión de `tds-marl-vm-b`. Todo lo demás igual que la base del lote Gemini (semilla 42, plan fijo false, `METODO_RESCHEDULING = NINGUNO`, commit `8015254`).

**Por qué.** X0 tenía solo 2 corridas y en otra sesión que las de 5000. Intercalar evita que un cambio de la máquina favorezca a uno de los dos valores.

**Respuesta corta.** **[ejecutado]** 2001 demora la mitad (mediana 12,06 contra 24,18 min) y no bajó las toneladas (mediana 26052 contra 25452). **[deducido]** Que dé *más* toneladas no queda demostrado: p = 0,14 con X6 solo.

### Ejecución

- Carpeta `corridas/_x6_pequeno/` de la VM, con copias de los scripts de X0 (solo cambian rutas y nombres). No se tocó Java ni `llm/lotes/`. Los CSV de la raíz se copiaron antes a `~/resultados_lote/csv_raiz_antes_x6/`.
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
| 2001 | r1 | X6 | 25752 | 12,06 | 45619 |
| 2001 | r2 | X6 | 26352 | 11,72 | 45740 |
| 2001 | r3 | X6 | 27471 | 12,09 | 47418 |
| 2001 | r4 | X6 | 25752 | 12,29 | 46016 |
| 2001 | r5 | X6 | 26052 | 11,76 | 48603 |
| 2001 | r1 | X0 | 26952 | 12,13 | 46869 |
| 2001 | r2 | X0 | 26725 | 11,73 | 45911 |
| 5000 | r1 | X6 | 25152 | 24,18 | 45479 |
| 5000 | r2 | X6 | 24852 | 24,65 | 49053 |
| 5000 | r3 | X6 | 25452 | 24,51 | 45900 |
| 5000 | r4 | X6 | 26425 | 23,54 | 45469 |
| 5000 | r5 | X6 | 25752 | 24,04 | 48958 |
| 5000 | ronda 4 | lote Gemini, base | 26125 | 24,14 | 45586 |
| 5000 | ronda 5 | lote Gemini, base | 25752 | 24,05 | 48669 |

### Por deadline

| Grupo | Deadline | n | Toneladas: mediana (mín-máx) | Duración: mediana (mín-máx) |
|---|---|---|---|---|
| Solo X6 | 2001 | 5 | 26052 (25752-27471) | 12,06 (11,72-12,29) |
| Solo X6 | 5000 | 5 | 25452 (24852-26425) | 24,18 (23,54-24,65) |
| X6 + X0 + bases | 2001 | 7 | 26352 (25752-27471) | 12,06 (11,72-12,29) |
| X6 + X0 + bases | 5000 | 7 | 25752 (24852-26425) | 24,14 (23,54-24,65) |

### Mann-Whitney de toneladas, 2001 contra 5000

Bilateral y exacto: enumera todas las reparticiones, con rangos medios en los empates. **Con n tan chico es solo indicativa.**

| Grupo | n | U | p | Prob. de que una corrida a 2001 supere a una a 5000 |
|---|---|---|---|---|
| Solo X6 (intercaladas, la comparación más limpia) | 5 y 5 | 20 | 0,143 | 0,80 |
| X6 + X0 + bases del lote | 7 y 7 | 40 | 0,047 | 0,82 |
| Además, P1 y P2 del lote que corrieron a 5000 sin cambio | 7 y 12 | 61,5 | 0,097 | 0,73 |

- **[decisión]** La tercera fila se agregó como control: son 5 corridas con la misma configuración de Java, aunque vienen de los pipelines con LLM. Incluye la de 28298 t, la mayor de todas. `p2_pequeno_ronda5` queda fuera porque cambió de deadline en vivo.
- **[deducido]** El 0,047 no basta para afirmar que 2001 da más toneladas: depende de qué corridas se sumen, mezcla sesiones distintas y X0 es lo que motivó hacer X6.
- **[ejecutado]** En duración no hay ningún traslape: la más lenta a 2001 (12,29) tarda casi la mitad que la más rápida a 5000 (23,54).

### Límites

- Solo el escenario pequeño. En el mediano hay 2 corridas a 2001 (X0b), con el mismo patrón.
- Todas usan semilla 42. La variación entre corridas viene del orden en que llegan los mensajes, no de datos distintos.
- No demuestra que 2001 y 5000 den *las mismas* toneladas: no encontrar diferencia con n chico no prueba igualdad.

### Archivos (sin commit)

`llm/exploratorias/reporte_x6.py`; `resultados_gemini/x6/x6_corridas.csv` y `x6_resumen.csv`. Comando: `python -m llm.exploratorias.reporte_x6 --base ..`

## 2026-12-16 · X6 del mediano. 2001 contra 5000 sin LLM, corridas de tds-marl-vm (RECOGIDA: 10 de 10 válidas)

**Qué.** Vito corrió en `tds-marl-vm` (VM A) 5 bases a 2001 y 5 a 5000, sin LLM, alternadas, en el mediano. Aquí se recoge el paquete en solo lectura y se hace el mismo reporte que en el pequeño.

**Por qué.** En el mediano solo había 2 corridas a 2001 (X0b), de otra sesión que las de 5000.

**Respuesta corta.** **[ejecutado]** 2001 demora la mitad (mediana 12,63 contra 25,72 min). En toneladas no se ve diferencia clara: mediana 81286 contra 79640, p = 0,84 con X6 solo.

### Recogida

- **[ejecutado]** `tds-marl-vm` estaba `TERMINATED`; se encendió solo para leer, sin crear ni cambiar archivos del repo ni de los resultados, y quedó `TERMINATED`. Nadie conectado y sin procesos java ni tmux.
- **[ejecutado]** `sha256sum -c`: OK, 237 entradas. Lote con código 0 (05:57:00 UTC). Steal 0 en 385 muestras.
  - `x6_mediano_tds-marl-vm_20261216T055700Z.tgz`: `3fe2d4b5587c41a92532dab372607038bbffc3655fa360d3f5c72559ca52cc0f`
- El cliente SSH avisó que la clave del host no era la guardada para esa IP. **[deducido]** Google le dio a esta VM la IP que una hora antes usó `tds-marl-vm-b`. El nombre de la máquina era el correcto, pero no se pudo confirmar la huella con la consola serial.
- **[ejecutado]** Las 10 corridas dicen `git_sucio: true`. El script del lote de X6 (`lote_x6.py`) solo acepta como cambio la bitácora (con su SHA-256 fijado); el commit es el mismo, `8015254`. **[deducido]** El Java es el mismo y son comparables.

### Por corrida

Las 17 son válidas: negociación completa y 0 solapes.

| Deadline | Corrida | Origen | Toneladas | Duración (min) | Mensajes |
|---|---|---|---|---|---|
| 2001 | r1 | X6, VM A | 81286 | 12,46 | 313719 |
| 2001 | r2 | X6, VM A | 79267 | 12,73 | 316585 |
| 2001 | r3 | X6, VM A | 78886 | 12,23 | 319242 |
| 2001 | r4 | X6, VM A | 84440 | 12,63 | 319815 |
| 2001 | r5 | X6, VM A | 82340 | 12,73 | 312201 |
| 2001 | r1 | X0b, VM B | 83913 | 12,29 | 317586 |
| 2001 | r2 | X0b, VM B | 82259 | 12,59 | 308251 |
| 5000 | r1 | X6, VM A | 84878 | 25,22 | 323409 |
| 5000 | r2 | X6, VM A | 79640 | 25,72 | 312615 |
| 5000 | r3 | X6, VM A | 81586 | 26,05 | 318362 |
| 5000 | r4 | X6, VM A | 79040 | 25,85 | 314199 |
| 5000 | r5 | X6, VM A | 77094 | 25,62 | 308845 |
| 5000 | ronda 1 | lote Gemini, VM A | 77913 | 24,45 | 311599 |
| 5000 | ronda 2 | lote Gemini, VM A | 80313 | 25,72 | 312184 |
| 5000 | ronda 3 | lote Gemini, VM A | 78748 | 25,45 | 310953 |
| 5000 | ronda 4 | lote Gemini, VM B | 80313 | 25,65 | 308536 |
| 5000 | ronda 5 | lote Gemini, VM B | 81967 | 25,22 | 314517 |

Las rondas 1 a 3 se leyeron del `resumen_corridas.csv` que trae el paquete, no de sus carpetas. Se excluyen `gbase_mediano_piloto2` y `piloto4` (77548 y 77013 t): son de otro commit (`6cdb270`).

### Por deadline y Mann-Whitney (bilateral, exacto, solo indicativo)

| Grupo | Deadline | n | Toneladas: mediana (mín-máx) | Duración: mediana (mín-máx) | U | p | Prob. 2001 supera a 5000 |
|---|---|---|---|---|---|---|---|
| Solo X6 | 2001 | 5 | 81286 (78886-84440) | 12,63 (12,23-12,73) | 14 | 0,841 | 0,56 |
| Solo X6 | 5000 | 5 | 79640 (77094-84878) | 25,72 (25,22-26,05) | | | |
| X6 + X0b + bases | 2001 | 7 | 82259 (78886-84440) | 12,59 (12,23-12,73) | 50 | 0,154 | 0,71 |
| X6 + X0b + bases | 5000 | 10 | 79976,5 (77094-84878) | 25,63 (24,45-26,05) | | | |

**[deducido]** Igual que en el pequeño: el ahorro de tiempo es claro y no se ve pérdida de toneladas, pero esto no demuestra que sean iguales ni que 2001 dé más.

### ¿80313 t repetido: error de copia o valor discreto?

**Valor discreto repetido, no copia.**

- **[ejecutado]** Las toneladas coinciden exactamente: 80313 en la ronda 2 (VM A) y en la ronda 4 (VM B). La duración no: 1543009 ms (25,72 min) contra 1538839 ms (25,65 min).
- **[ejecutado]** Todo lo demás difiere: ciclos en turno 274 y 271, negociaciones 2916 y 2895, mensajes 312184 y 308536.
- **[ejecutado]** Se compararon por SHA-256 los archivos de la ronda 4 con el manifiesto de la VM A: ninguno coincide con los de la ronda 2.
- **[ejecutado]** Las descargas son de 300 o 373 t, así que el total solo puede ser 300·a + 373·b. En la ronda 4: 167·300 + 81·373 = 80313. Hay más repeticiones de este tipo en el lote: 77913 y 78748 en el mediano, 25752 en el pequeño.

### Corrección a X6 del pequeño

**[ejecutado]** Aquel reporte sumó solo las bases de las rondas 4 y 5 (VM B). Faltaban las rondas 1 a 3, de la VM A: 25752, 26052 y 26352 t (24,04, 23,51 y 24,31 min), válidas y con el mismo commit. Con las cinco:

| Grupo | n | Mediana 2001 | Mediana 5000 (mín-máx) | U | p |
|---|---|---|---|---|---|
| Antes: X6 + X0 + 2 bases | 7 y 7 | 26352 | 25752 (24852-26425) | 40 | 0,047 |
| **Corregido: X6 + X0 + 5 bases** | 7 y 10 | 26352 | 25752 (24852-26425) | 54 | **0,063** |

La duración a 5000 queda en 24,10 min de mediana (23,51-24,65). El resultado con X6 solo (p = 0,143) no cambia, y la conclusión tampoco. **[ejecutado]** `reporte_x6.py` y los CSV de `resultados_gemini/x6/` ya incluyen las 5 bases (las advertencias de las rondas 1 a 3 quedan vacías: su resumen no las trae). La fila de control con P1 y P2 sigue usando solo los P1 y P2 de la VM B.

### Archivos (sin commit)

`llm/exploratorias/reporte_x6_mediano.py`; `resultados_gemini/x6_mediano/x6_mediano_corridas.csv` y `x6_mediano_resumen.csv`. Comando: `python -m llm.exploratorias.reporte_x6_mediano --base ..`
