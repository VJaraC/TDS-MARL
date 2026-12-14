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
