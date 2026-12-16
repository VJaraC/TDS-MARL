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
