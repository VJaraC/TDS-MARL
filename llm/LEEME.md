# Piezas comunes del componente LLM: manual de uso

Este paquete tiene las piezas que usarán los tres pipelines que recomiendan
`DEADLINE_MS` con un LLM: **P1** post-hoc, **P2** ajuste en curso y **P3**
reinicio, y los pipelines **P1** y **P3** (P2 todavía no existe).

| Pieza | Archivo | Para qué |
|---|---|---|
| 1. Resumen de logs | `llm/resumen_logs.py` | Resumir el registro de negociaciones (completo o en vivo) en un JSON chico para el LLM. |
| 2. Disparador | `llm/disparador.py`, `llm/calibrar_disparador.py` | Reglas que deciden cuándo consultar al LLM, monitor en vivo y calibración sobre corridas hechas. |
| 3. Cliente LLM | `llm/cliente_llm.py`, `llm/medicion_costo.py` | Pedir la recomendación a Ollama, validarla, registrarla y medir su costo computacional. |
| 4. LLM falso | `llm/cliente_llm.py` (`LLMFalso`) | Mismo resultado y registro que el cliente real, sin modelo: para pruebas y para la línea base "regla simple". |
| Plantillas | `llm/plantillas/` | Texto del prompt y del reintento (borradores), editables sin tocar el código. |
| Comparar modelos | `llm/comparar_modelos.py` | Correr varios modelos candidatos sobre los resúmenes de corridas hechas, para elegir cuál usar. |
| Pipeline P1 | `llm/pipeline_p1.py`, `llm/pipelines.py` | Corrida inicial → LLM → corrida con el deadline recomendado → comparar. `pipelines.py` tiene las piezas que comparten los pipelines. |
| Pipeline P3 | `llm/pipeline_p3.py`, `llm/pipelines.py` (`LanzadorJadeVivo`) | Corrida vigilada en vivo → al cerrar N negociaciones, LLM → si cambia el deadline, detener y relanzar desde cero. |
| Pipeline P2 | `llm/pipeline_p2.py`, `src/DeadlineEnVivo.java` | Igual que P3 hasta el LLM → si cambia el deadline, se aplica en vivo, sin detener la corrida, a las negociaciones que empiezan después. |

El porqué de cada decisión está en `llm/BITACORA.md`. Los resultados de la
calibración y los ejemplos del resumen están en `resultados_llm/`.

## Requisitos

- Python 3 con la biblioteca estándar, como el resto del repositorio. En
  Windows el comando es `python`; en este manual se escribe `python3`.
- `psutil`, opcional: mide CPU y RAM. Sin él esas métricas quedan en `null`.
- `nvidia-smi`, opcional: mide la GPU. Sin él esas métricas quedan en `null`.
- Ollama, solo para el cliente real. Todo lo demás, incluidas las pruebas,
  funciona sin Ollama.
- Los comandos se corren desde la raíz del repositorio.

---

## 1. Resumen de logs (`llm/resumen_logs.py`)

### Línea de comandos

```
python3 -m llm.resumen_logs corridas/<etiqueta>                 # corrida terminada (como P1)
python3 -m llm.resumen_logs corridas/<etiqueta> --fraccion 0.25 # solo el primer 25 % de las negociaciones
python3 -m llm.resumen_logs <prefijo>negotiations.csv --deadline 5000   # un CSV suelto (por ejemplo, en vivo)
```

| Opción | Efecto |
|---|---|
| `--tramos T` | Número de tramos (por defecto 3). |
| `--tolerancia MS` | Tolerancia de "llega al deadline" (por defecto 10). |
| `--ultimas K` | Agrega las últimas K negociaciones (por defecto 0). |
| `--mensajes [RUTA]` | Agrega la carga de comunicación. |
| `--compacto` | JSON en una línea. |
| `--tamano` | Imprime en stderr los caracteres y los tokens estimados. |

### Desde Python

```python
from llm import resumen_logs as rl

# Corrida terminada (P1): lee registros_negociacion/<prefijo>negotiations.csv con el filtro de fase inicial.
resumen = rl.resumir_corrida("corridas/mi_corrida")

# En vivo (P2/P3): lectura incremental del CSV crudo de la raiz del repo.
lector = rl.LectorIncremental("datosShovelTrucksPequenoSinRLnegotiations.csv")
vistas = []
vistas += lector.leer_nuevas()          # llamar cada cierto tiempo; retoma desde el ultimo byte
resumen = rl.resumir(vistas, deadline_ms=5000,
                     escenario={"archivo": "datosShovelTrucksPequeno.owl", "palas": 5, "camiones": 15})

rl.tamano_resumen(resumen)              # {"caracteres": ..., "tokens_estimados": ...}
```

### Cómo lee los archivos

- **Fuente:** el CSV crudo `<prefijo>negotiations.csv`, en vivo en la raíz o
  su copia en `corridas/<etiqueta>/registros_negociacion/`. Tiene las horas en
  epoch ms, así que no depende de la zona horaria.
- **Filtro:** el mismo de `EstadisticasPlanInicial`: `t_sim_ms = -1` y fin ≤
  captura del plan. La captura se calcula sin depender de la zona horaria.
- **Formato inicial:** `negociacion_inicial.csv` también se puede leer, pero
  solo para validar: asume la zona horaria del PC.
- **Lectura incremental:** retoma desde el último byte leído e ignora una
  última línea incompleta. Si el archivo se achica, porque empezó otra
  corrida, vuelve al inicio y lo anota en `avisos`.
- **Orden:** el del archivo, que es el orden de cierre; no se reordena.
  `finNegociacion` puede tener inversiones de hasta 3 ms. Por eso
  `fin_ultima_ms()` es el fin de la última fila, y los minutos son máximo fin
  − mínimo inicio.

### Formato del resumen

Las claves, en este orden:

| Clave | Contenido |
|---|---|
| `version_resumen`, `fuente` | Versión del formato (hoy 4: 2 agregó `plan`, 3 renombró `pct_sin_propuestas`, 4 agregó `respuestas_camiones`) y fuente (`crudo` o `inicial`). |
| `deadline_ms` | Deadline vigente. |
| `escenario` | Archivo, palas y camiones. |
| `parametros_negociacion` | Los 9 parámetros y su `origen` (`null` en vivo). |
| `motivo_fin_negociacion` | El de `resumen_plan.json`, o `"en_curso"`. |
| `plan` | Versión 2. Copia, sin calcular nada, cuatro cifras del plan terminado de `resumen_plan.json`: `toneladas_descargadas_en_turno` (la métrica principal de la tesis), `ciclos_planificados_en_turno`, `solapes_total` y `corrida_valida`. Solo con el registro completo (P1); en vivo (P2/P3) y en los cortes vale `null`. Se pasa con `resumir(..., plan=rl.bloque_plan(resumen_plan))`. |
| `cobertura` | Negociaciones vistas y minutos transcurridos. |
| `totales` | Los indicadores de la tabla siguiente, más `por_motivo` (conteos). |
| `tramos` | T tramos de igual tamaño en el orden del archivo, con 7 indicadores. |
| `por_pala` | Negociaciones, % con ganador y % que llega al deadline. |
| `mensajes` | Filas SEND por performative (`null` si está apagado). |
| `ultimas_filas` | Las últimas K negociaciones. |
| `historial_deadline` | **Solo si el deadline cambió durante la corrida** (P2, `resumir(..., cambios=...)`): `[{de_ms, a_ms, negociaciones_cerradas}]`. En ese caso `pct_llega_deadline` compara cada negociación con el deadline con que empezó. Con un solo deadline la clave no aparece y el resumen es idéntico al de antes (`pruebas/test_regresion_resumen.py`). |

Indicadores, sobre las negociaciones vistas, con porcentajes de 1 decimal:

| Indicador | Definición |
|---|---|
| `pct_con_ganador` | Motivo `recibi inform. ganador acepto`. |
| `pct_todos_responden_sin_propuesta_valida` | Motivo exacto `No hubieron propuestas` (barrido normal, no un fallo). Hasta la versión 2 del resumen se llamaba `pct_sin_propuestas` (cambio de nombre en la versión 3, E24). |
| `pct_cierre_deadline` | Motivo `deadline cumplido. No hubieron propuestas`. |
| `pct_llega_deadline` | Duración ≥ `deadline_ms` − tolerancia. |
| `pct_disconfirm` | Motivo `recibi Disconfirm`. **Incluye DISCONFIRM espurios del código original** (el camión se compara consigo mismo o con CFPs que aún no procesó; hallazgo H19, verificado: cerca de la mitad en el escenario pequeño). |
| `pct_refuse_tras_request`, `pct_sin_compatibles` | Los otros dos motivos de cierre. |
| `duracion_mediana_ms`, `duracion_maxima_ms` | Columna `duracion`. No es el indicador central: depende casi solo del deadline (H30). |
| `propuestas_promedio` | Columna `proposesRecibidas`. |

`resumen_plan.json` cuenta en `negociaciones_sin_propuestas` la suma de "sin
propuestas" y "cerradas por deadline", porque usa `contains`.

Mensajes: con `--mensajes`, o con `LectorMensajes`. Cuenta las filas SEND de
`messages.csv` por performative, igual que `envios_por_tipo`. En el
escenario grande tarda ~1,4 s.

---

## 2. Disparador (`llm/disparador.py`)

Las reglas usan solo el contenido de los registros; **ninguna usa el reloj**.
Se evalúan después de **cada** negociación, así que el momento del disparo no
depende de cada cuánto se lea el archivo.

| Regla | Parámetros | Se cumple cuando |
|---|---|---|
| `cada_n` | `n` | Se vieron n, 2n, 3n… negociaciones (control). |
| `tasa_llega_deadline` | `ventana`, `umbral`, `deadline_ms`, `tolerancia_ms` = 10 | La fracción de las últimas `ventana` negociaciones que llegan al deadline es > `umbral`. |
| `tasa_cierre_deadline` | `ventana`, `umbral` | Ídem, con cierres por deadline. |
| `tasa_sin_ganador` | `ventana`, `umbral` | Ídem, con negociaciones sin ganador. |
| `tasa_disconfirm` | `ventana`, `umbral` | Ídem, con DISCONFIRM (incluye los espurios de H19). |
| `combinacion` | `operador` (`"y"` / `"o"`), `reglas` | Se cumplen todas o alguna de las reglas internas. |

- **Umbral:** se escribe como fracción (0.10 = 10 %) y la comparación es
  estricta (`>`). Las reglas de ventana se evalúan solo con la ventana llena.
- **Parámetros comunes:**
  - `calentamiento` (K): no se evalúa antes de ver K negociaciones; la
    primera evaluación es en la negociación `max(calentamiento, ventana)`;
  - `max_disparos`: por defecto 1; `null` = sin límite;
  - `espera`: negociaciones mínimas entre disparos.
- **En una `combinacion`:** los parámetros comunes van en la combinación, no
  en las reglas internas.

```python
from llm import disparador as dp

regla = dp.crear_regla({"regla": "tasa_llega_deadline", "ventana": 50, "umbral": 0.10,
                        "calentamiento": 30, "max_disparos": 1}, deadline_ms=5000)   # o el texto JSON
disparos = dp.reproducir(regla, negociaciones)   # sobre una lista ya leida
# cada disparo: {"regla", "numero", "n_vistas", "fin_ultima_ms", "motivo", "valores"}
```

**Regla nueva:** se hace una subclase de `dp.ReglaVentana` (definir
`es_evento(neg)`) o de `dp.Regla` (definir `_observar` y `condicion`), y se
registra con `dp.registrar_regla("nombre", Clase)`.

### Monitor en vivo

```python
m = dp.MonitorEnVivo("datosShovelTrucksPequenoSinRLnegotiations.csv", regla, intervalo_s=5,
                     al_disparar=lambda d: print(d["n_vistas"], d["motivo"]))
m.iniciar()      # hilo aparte; m.detener() para terminar. m.revisar() hace una sola lectura.
```

Cada disparo trae además:
- `negociaciones`: las vistas hasta la fila que disparó;
- `negociaciones_leidas` y `filas_leidas`: lo leído al detectarlo;
- `hora_deteccion_ms`: hora del PC, solo informativa.

El monitor **no detiene ni modifica la corrida**. Desde la línea de comandos:

```
python3 -m llm.disparador datosShovelTrucksPequenoSinRLnegotiations.csv --regla "{\"regla\": \"cada_n\", \"n\": 100}" --deadline 5000
```

(`--intervalo S`, `--hasta S`; `--regla` también acepta la ruta de un `.json`.)

### Calibración (`llm/calibrar_disparador.py`)

Reproduce las corridas hechas como si fueran en vivo y prueba una grilla de
reglas:

```
python3 -m llm.calibrar_disparador --corridas "<carpeta con base_*>" --salida resultados_llm/calibracion [--grilla grilla.json]
```

- **La grilla** es una lista de configuraciones de `crear_regla`. Cada una
  puede llevar la clave opcional `"escenarios": ["pequeno"]` para aplicarse
  solo a esos escenarios.
- **La grilla por defecto** (`grilla_por_defecto()`) explora la fase inicial
  de cada escenario con 379 combinaciones. Ver su docstring y la bitácora.
- **Salidas:**
  - `calibracion.csv`;
  - `calibracion_detalle.csv`;
  - `fase_inicial.csv`: dónde termina la fase de DISCONFIRM y de "llega al
    deadline" en cada corrida;
  - `calibracion_tabla.md`;
  - `grilla.json`.

**La calibración no elige el criterio:** solo muestra cuándo se dispararía
cada regla.

---

## 3 y 4. Cliente LLM y LLM falso (`llm/cliente_llm.py`)

```python
from llm import cliente_llm as cl

cliente = cl.ClienteOllama("nombre-del-modelo", url="http://localhost:11434", semilla=42, keep_alive="5m",
                           timeout_s=120, techo_ms=15000, tope_negociacion_min=None,  # el de configuracion.json
                           ruta_registro="corridas/mi_corrida/llm_registro.json", pid_java=None)
r = cliente.recomendar(resumen, deadline_actual=5000, contexto={"pipeline": "P2", "n_vistas": 120})
r["llm_deadline_aplicado_ms"]     # el valor a usar (el recomendado o, si fallo, el actual)

falso = cl.LLMFalso(valor=6000)                                   # valor fijo
falso = cl.LLMFalso(funcion=lambda resumen, deadline: deadline)   # o calculado (regla simple: por definir)
falso = cl.LLMFalso(valor=6000, latencia_s=0.5, fallas=["json_invalido", None])   # simular errores
```

### Pedido a Ollama

`POST /api/chat` con estos campos (verificados en docs.ollama.com):

| Campo | Valor |
|---|---|
| `stream` | `false` |
| `format` | Esquema JSON `{deadline_ms: integer, justificacion: string}` |
| `options.temperature` | 0 |
| `options.seed` | Configurable (por defecto 42) |
| `keep_alive` | Configurable (por defecto `"5m"`) |
| `options.num_ctx` | Configurable (por defecto 4096; `num_ctx=None` no lo envía). Se fija para no depender del valor por defecto del servidor. |

La versión del servidor sale de `/api/version`, el digest del modelo de
`/api/tags` y la VRAM del modelo de `/api/ps`. Estas consultas quedan fuera de
la latencia medida.

### Validación

- `deadline_ms` debe ser un **entero** en **[1, techo]** (antes del
  2026-12-16, desde 2001). El mínimo es fijo. El techo es configurable y vale 15000 por defecto.
- Si la respuesta es JSON inválido o queda fuera del intervalo, se reintenta
  agregando al prompt el motivo del rechazo. Son **3 intentos en total**.
- Si los 3 fallan se usa el **respaldo**: se mantiene el deadline actual, o
  5000 si es menor que 2001
  (`llm_uso_respaldo`, `llm_motivo_respaldo`).
- Avisos que no rechazan el valor (`llm_avisos`):
  - valor sobre 8000 ms, porque la reserva de descarga dura 8 s;
  - techo ≥ 17000 con el tope de la negociación activo (H6).

**Cuándo volver a mirar (Fase 2, solo P2 y P3).** Con `recomendar(..., mirada=...,
respaldo_mirada=N)` la respuesta trae además `volver_a_mirar_en`:

| `mirada` | Respuesta válida | Respaldo tras 3 intentos |
|---|---|---|
| `cl.PRIMERA` (antes de lanzar) | `volver_a_mirar_en` entero ≥ 10; `null` no vale | `respaldo_mirada` |
| `cl.SIGUIENTE` | `deadline_ms` como siempre y `volver_a_mirar_en` entero ≥ 10 o `null` (no mirar más) | deadline vigente y `respaldo_mirada` |

Si uno de los dos valores no sirve, se rechaza la respuesta completa. Sin
`mirada` (P1) no cambia nada. El registro agrega `llm_mirada`,
`llm_volver_a_mirar_en` (lo que dijo el modelo) y
`llm_volver_a_mirar_aplicado` (lo que se usa).

### Registro

`llm_registro.json` es `{"version": 1, "llamadas": [...]}` y se reescribe
completo después de cada llamada. Cada llamada guarda:

| Grupo | Campos |
|---|---|
| Modelo | `llm_modelo`, `llm_modelo_digest`, `llm_ollama_version`, `llm_temperatura`, `llm_semilla` |
| Resultado | `llm_recomendacion` (lo propuesto, si fue válido), `llm_deadline_aplicado_ms`, `llm_justificacion` |
| Tiempos | `llm_latencia_ms`: desde que se arma el prompt hasta que la respuesta queda validada |
| Intentos | `llm_intentos`: prompt, respuesta cruda, error y métricas de Ollama de cada uno |
| Plantilla | `llm_plantilla_version`: versión que declara la primera línea de la plantilla (`# BORRADOR v4 …` → `"v4"`), o `null` si no declara ninguna; `llm_prompt` guarda el texto completo |
| Costo | `llm_costo`: GPU, GPU en reposo, CPU y RAM |
| Marcas | `marcas_tiempo` en epoch ms, para combinarlas con el tiempo de cada pipeline |

Los nombres `llm_modelo`, `llm_recomendacion` y `llm_latencia_ms` son los que
ya reserva `configuracion.json`.

### Costo computacional (`llm/medicion_costo.py`)

- **GPU:** un proceso `nvidia-smi -lms 200` durante la llamada. Registra VRAM,
  uso y potencia (máximo y promedio) y una **estimación** de la energía de la
  GPU completa (integral por la regla del trapecio). Antes de la llamada mide
  1 s en reposo; ese valor se registra aparte y no se resta.
- **CPU y RAM:** con `psutil`, suma los procesos cuyo nombre empieza por
  `ollama`; también mide el proceso Java si se entrega `pid_java`.
- **`LLMFalso` no mide costo por defecto** (`medir_costo=False`); se puede
  activar.

### Línea de comandos

```
python3 -m llm.cliente_llm probar --corrida corridas/<etiqueta> --modelo <modelo> [--fraccion 0.25] [--registro r.json]
python3 -m llm.cliente_llm probar --corrida corridas/<etiqueta> --falso 6000 --sin-costo
python3 -m llm.cliente_llm agregar --salida costo.csv r1.json r2.json ...
```

`agregar` entrega n, media, mediana, p95 y máximo por modelo de la latencia,
los tokens, la VRAM, la energía y los reintentos.

---

## Comparar modelos (`llm/comparar_modelos.py`)

Sirve para elegir el modelo. Corre cada modelo candidato sobre los resúmenes
de las corridas (completas y cortadas al 25 % y al 5 %), con varias
repeticiones, y guarda el registro de cada llamada. El corte al 5 % se parece
a lo que el LLM verá en P2 y P3, porque las reglas calibradas se disparan
entre el 0,7 % y el 7,5 % de la corrida.

**Antes de correrlo:**
1. Descarga los modelos: `ollama pull <modelo>`.
2. Cierra lo que use la GPU (juegos, capturadora, navegador con video): se
   mide la VRAM y la energía de la GPU completa.

```
python3 -m llm.comparar_modelos --corridas "<carpeta con base_*>" --salida resultados_llm/comparacion_modelos
python3 -m llm.comparar_modelos --corridas "<carpeta>" --salida <otra carpeta> --falso 6000 --repeticiones 1   # ensayo sin Ollama
```

**Opciones:**

| Opción | Por defecto |
|---|---|
| `--modelos a,b,c` | La lista corta: `qwen2.5:3b`, `llama3.2:3b`, `qwen3:4b-instruct-2507-q4_K_M`, `phi4-mini:3.8b` |
| `--repeticiones` | 3 |
| `--fracciones` | `1,0.25,0.05` (1 = corrida completa) |
| `--num-ctx` | 4096 |
| `--semilla` | 42 |
| `--linea-base` | 1 s de GPU en reposo antes de cada llamada |
| `--sin-costo` | Desactiva la medición de costo |
| `--url` | `http://localhost:11434` |
| `--registros <carpeta>` | Dónde guardar los registros completos (por defecto `<salida>/registros`). Para no subirlos a git: `resultados_llm/registros_locales/...`, ignorada en `.gitignore`. La carpeta debe estar vacía. |
| `--sonda-deadlines 3000,5000,8000` | **Sonda de anclaje** (ver abajo). Sin esta opción no hay sonda. |

**Comportamiento:**
- Comprueba que Ollama responda y que los modelos estén descargados.
- Antes de cada modelo saca de la memoria los que estén cargados, para que la
  VRAM medida sea solo la de ese modelo y la primera llamada mida la carga en
  frío.
- Se niega a escribir en una carpeta de salida que no esté vacía.
- Con la línea base de 1 s, cada llamada dura al menos 1 s.
- Con 4 modelos, 45 resúmenes (15 corridas × 3 cortes) y 3 repeticiones son
  540 llamadas: unos 25 a 60 minutos, según el modelo (estimación).

**Sonda de deadline vigente (`--sonda-deadlines`):**
- **Qué hace:** duplica cada resumen cambiando solo el deadline vigente en
  tres lugares: `resumen["deadline_ms"]`,
  `parametros_negociacion.deadline_ms` y `$deadline_actual`.
- **Por qué es inconsistente:** el resto del resumen (duraciones,
  `pct_llega_deadline`, el bloque `plan`) sigue siendo el de la corrida real.
  Sirve **solo** para ver si el modelo copia el valor o le suma una
  diferencia fija.
- **Salida:** escribe `sonda_tabla.md`, con las clases fija, relativa, otra
  o con respaldo. Debe ir en una carpeta de salida propia, separada de la
  ronda principal.

**Salidas:**

| Archivo | Contenido |
|---|---|
| `respuestas.csv` | Una fila por llamada, con `deadline_vigente` y `sonda`. |
| `resumen_modelos.csv` y `comparacion_tabla.md` | Por modelo: % válido al primer intento, reintentos, % de respaldo, % determinista, valores propuestos (distintos, rango, mediana por escenario y por corte, cambio entre la corrida completa y los cortes), latencia p50 y p95, carga en frío, tokens, tokens/s, VRAM y energía. |
| `costo.csv` | La agregación de `agregar_registros()`. |
| `parametros.json` | Los parámetros del ensayo. |
| `registros/<modelo>.json` | El registro completo de cada llamada. |

La comparación dice qué modelo es **viable, estable y barato**. **No dice cuál
mejora el plan**: para eso hacen falta los pipelines. La primera comparación
se hizo con la v1 de la plantilla, que no tenía objetivo.

## Plantillas del prompt (`llm/plantillas/`)

- **`prompt_final_sin_pista.txt`** (`final_sin_pista`, 2026-12-16): la vigente
  de P1. Es la v4 sin la línea que decía cómo responden los camiones.
- **`prompt_deadline.txt`** (BORRADOR v4, 2026-12-07): la de la fase 1, ya no
  vigente. Las líneas que empiezan con `#` no se envían.
  Variables: `$deadline_actual`, `$minimo`, `$techo`, `$tolerancia_ms` y
  `$resumen_json`. `$tolerancia_ms` debe coincidir con la del resumen
  (`ClienteLLM(tolerancia_ms=...)`, por defecto 10).
- **`prompt_deadline_fase2.txt`** (`final_sin_pista_miradas`): el texto de P1,
  idéntico, más la instrucción de cuándo volver a mirar y las consultas que
  quedan. Con `entrada_miradas` = `csv` se
  usa `prompt_deadline_fase2_csv.txt` (provisoria). La usan P2 y P3.
- **`prompt_primera_mirada.txt`** (`final_sin_pista_primera`): la primera consulta de P2 y P3, antes
  de lanzar la corrida. Solo pide cuándo mirar.
- **`reintento_deadline.txt`**: el texto que se agrega en cada reintento.
- **Objetivo** (definido por el usuario el 2026-12-07). Va en un párrafo
  propio: "Objetivo: un mejor plan es el que transporta mas toneladas a
  destino dentro del turno de 6 horas. Un plan en que una pala tiene dos
  cargas superpuestas no es valido." La métrica es
  `toneladas_descargadas_en_turno`; los solapes son condición de validez, no
  objetivo.
- **Cambios de la v2 respecto de la v1:**
  - el objetivo;
  - una definición nueva de `pct_llega_deadline` ("la pala espero hasta su
    hora limite porque no recibio respuesta de todos los camiones antes"),
    porque con la v1 varios modelos la leían como "se excedió";
  - la explicación del bloque `plan`.

  El resto del texto es igual. La v1 no tenía objetivo; con ella se hizo la
  comparación de modelos (`llm/BITACORA.md`, E17).
- **Cambio de la v3 respecto de la v2:** solo se agrega, justo después de la
  definición de `pct_llega_deadline` y antes de "tramos", la definición de
  `pct_sin_propuestas`: "porcentaje de negociaciones en que todos los camiones
  respondieron antes de la hora limite y ninguno envio una propuesta valida
  (con hora igual o posterior a la ofrecida por la pala)".
  - Motivo: con la v2, `qwen3` leyó "casi 100 % sin propuestas" como "el plazo
    es demasiado largo" (E19).
  - Respaldo en el código: `ShovelAgent.java:216-236` y `:535-536`
    (`llm/BITACORA.md`, E20).
- **Cambio de la v4 respecto de la v3** (con la versión 3 del resumen):
  - `pct_sin_propuestas` pasa a llamarse
    `pct_todos_responden_sin_propuesta_valida`, en la definición y en el
    resumen (totales y tramos). El cálculo es el mismo.
  - Se agrega después de su definición: "No indica falta de tiempo: en esas
    negociaciones todos los camiones alcanzaron a responder."
  - Motivo: con la v3, `qwen3` lo siguió leyendo como falta de tiempo (E21).
  - El nombre y la definición cambian juntos: si mejora, no se puede atribuir
    a uno solo (`llm/BITACORA.md`, E24).

## Pipeline P1 (`llm/pipeline_p1.py`, piezas comunes en `llm/pipelines.py`)

P1 es post-hoc: corre una simulación completa, le pide al LLM un `DEADLINE_MS`
mirando el resumen y corre otra simulación con ese valor. Siempre usa corridas
**nuevas** (no reutiliza las corridas base). Por cada caso (repetición):

1. corrida inicial con `deadline_inicial` (defecto 5000), **sin tope** de la
   negociación inicial (`tope_negociacion_min` = null) y con
   `USAR_PLAN_INICIAL_FIJO` = false (fijo en Java);
2. resumen de la corrida (`resumen_logs.resumir_corrida`, plantilla vigente);
3. precalentamiento del modelo (medido aparte) y recomendación del LLM: entero
   en [1, `techo_ms`]; si los 3 intentos fallan, **respaldo** = se mantiene
   el deadline inicial, y queda registrado;
4. segunda corrida con el deadline aplicado (aunque sea el mismo, salvo
   `omitir_si_igual` = true);
5. comparación: `toneladas_descargadas_en_turno` (principal); válida =
   `corrida_valida` y 0 solapes por pala.

Una corrida de pequeño con 5000 ms tarda ~25 min; con un deadline mayor tarda
más (con 8000 ms, 49 min): en la verificación (bitácora E27) un caso tomó 74 min.
Una sola corrida a la vez (JADE usa el puerto 1099); conviene cerrar los
programas pesados antes, porque el deadline se mide en tiempo real.

### Uso

```
python -m llm.pipeline_p1 --escenario pequeno --deadline 5000 --repeticiones 1 --nombre prueba --simular
python -m llm.pipeline_p1 --escenario pequeno --deadline 5000 --repeticiones 1 --nombre prueba
python -m llm.pipeline_p1 --config p1.json
python -m llm.pipeline_p1 --retomar corridas/_p1/prueba_20261208_150000
```

- `--simular` muestra las corridas que haría, sin compilar, correr ni llamar
  al LLM.
- `--config`: JSON con cualquiera de estas claves (las opciones de la línea de
  comandos la sobrescriben). Defectos:

  | clave | defecto | |
  |---|---|---|
  | `escenario` | — | obligatorio: `pequeno`, `mediano`, `grande` o un `.owl` |
  | `deadline_inicial` | 5000 | ms |
  | `repeticiones` | 1 | casos (máx. 99) |
  | `nombre` | `prueba` | va en las etiquetas; no puede repetirse |
  | `salida` | `corridas/_p1` | |
  | `modelo` | `qwen3:4b-instruct-2507-q4_K_M` | |
  | `url`, `semilla`, `temperatura`, `keep_alive`, `num_ctx` | Ollama local, 42, 0, `"5m"`, 4096 | |
  | `techo_ms`, `intentos`, `timeout_s` | 15000, 3, 120 | |
  | `precalentar` | true | cargar el modelo antes de cada llamada |
  | `medir_costo` | true | GPU/CPU durante la llamada |
  | `omitir_si_igual` | false | true = no hacer la 2ª corrida si el deadline no cambia |
  | `seguir_si_inicial_no_valida` | true | ver categorías |
  | `tiempo_maximo_por_corrida_min` | 360 | seguro contra corridas colgadas (no es el tope de la negociación) |
  | `compilar` | true | compilar `src/` antes de la primera corrida |

- Desde Python (para conectarlo a la interfaz más adelante):
  `pipeline_p1.ejecutar_p1(config, retomar=None, lanzador=None, fabrica_cliente=None, avisar=print)`.
  Con el cliente por defecto comprueba antes que Ollama tenga el modelo.
- **Retomar:** relanzar con `--retomar <carpeta>`. Los casos terminados se
  saltan; una corrida cuya carpeta `corridas/<etiqueta>/` ya existe se toma
  tal cual; si el LLM ya respondió en ese caso, se usa esa respuesta. Si una
  corrida quedó a medias (Ctrl+C), hay que mover su carpeta para que se repita.
- **Detener** después del caso en curso: crear el archivo `DETENER` en la
  carpeta de P1.

### Salida

`corridas/_p1/<nombre>_<fecha_hora>/` (ignorada por git):

| Archivo | Contenido |
|---|---|
| `p1_config.json` | configuración completa e inicio |
| `caso_cNN/caso.json` | todo el caso: las dos corridas (estado, carpeta, duración, verificación de `configuracion.json`, datos del plan), el resumen, el precalentamiento, el resultado del LLM (modelo, versión de la plantilla, prompt, respuestas crudas, recomendación, respaldo, latencia), la comparación, la categoría y los tiempos |
| `caso_cNN/resumen.json` | el resumen que vio el LLM |
| `caso_cNN/jade_ini/`, `jade_llm/` | registro de `correr_lote` de cada corrida (`lote.json`, logs) |
| `llm_registro.json` | todas las llamadas al LLM (formato de `cliente_llm`) |
| `p1_casos.csv` | una fila por caso |
| `p1_tabla.md` | comparación principal y, aparte, los casos excluidos |

Las corridas quedan en `corridas/p1_<escenario>_<nombre>_cNN_ini_r01/` y
`..._llm_r01/`.

**Categorías** (solo `principal` entra en la comparación principal; las demás
se informan aparte en `p1_tabla.md`):

| Categoría | Cuándo |
|---|---|
| `principal` | las dos corridas válidas y la configuración verificada |
| `inicial_no_valida` | la corrida inicial es NO VÁLIDA o tiene solapes. Con `seguir_si_inicial_no_valida` = true se llama al LLM y se hace la 2ª corrida, pero el caso se excluye |
| `inicial_fallida` | la corrida inicial no dejó `resumen_plan.json`; no se llama al LLM |
| `llm_no_valida` | la corrida con el deadline del LLM no es válida (incluye solapes) |
| `llm_fallida` | la corrida con el deadline del LLM no dejó `resumen_plan.json` |
| `omitida_igual` | `omitir_si_igual` = true y el LLM devolvió el deadline inicial |
| `configuracion_no_verificada` | `configuracion.json` no muestra lo pedido |

### Verificación de la primera corrida real

P1 revisa solo el `configuracion.json` de cada corrida (ver
`pipelines.verificar_configuracion`) y marca el caso como
`configuracion_no_verificada` si algo no calza. En la **primera** corrida real
con P1, revisarlo también a mano en las dos corridas:

1. Abrir `corridas/p1_<escenario>_<nombre>_c01_ini_r01/configuracion.json` y
   `..._llm_r01/configuracion.json`.
2. `deadline_ms`: 5000 (o el `deadline_inicial` pedido) en la inicial, y el
   `llm_deadline_aplicado_ms` de `caso.json` en la segunda.
3. `origen_parametros.deadline_ms` = `"propiedad"` (Java leyó el `-D`).
4. `tope_negociacion_min` = `null` y `origen_parametros.tope_negociacion_min`
   = `"propiedad"` (sin el tope de 90 min).
5. `usar_plan_inicial_fijo` = `false`.
6. En `caso.json`, `inicial.verificacion.ok` y `con_llm.verificacion.ok` = true.

Los campos `llm_*` de `configuracion.json` los escribe Java y quedan en `null`:
el registro del LLM está en `caso.json` (llenarlos es una decisión abierta).

## Pipeline P3 (`llm/pipeline_p3.py`, lanzador en `llm/pipelines.py`)

P3 es "reinicio": vigila una corrida mientras negocia, le pide al LLM un
`DEADLINE_MS` con lo que lleva y, si el valor cambia, la detiene y la relanza
desde cero con el nuevo deadline. Siempre usa corridas **nuevas**. Por cada
caso (repetición):

1. precalentamiento del modelo (antes de lanzar JADE, para que la carga no
   compita con la negociación);
2. corrida con `deadline_inicial` (defecto 5000), **sin tope** de la
   negociación inicial y con `USAR_PLAN_INICIAL_FIJO` = false (fijo en Java);
3. **primera consulta, antes de lanzar JADE**: el LLM elige después de cuántas
   negociaciones cerradas mirar (entero ≥ 10). Si falla los 3 intentos se usa
   `primera_mirada_respaldo`: 40 / 150 / 400 según el escenario (el N fijo de
   la fase 1, bitácora E29);
4. lectura en vivo de `<prefijo>negotiations.csv` (raíz del repo), en el orden
   del archivo y sin reloj. En cada **mirada**, resumen de todas las cerradas
   hasta ahí (`motivo_fin_negociacion` = `en_curso`, sin bloque `plan`). Los
   parámetros salen de la línea `[ConfiguracionCorrida]` del log; palas y
   camiones se cuentan en el `.owl` (si no se puede, tabla fija, anotada en
   `caso.json` como `escenario_resumen.fuente` = `tabla`);
5. el LLM responde, mientras JADE sigue corriendo, el deadline y en cuántas
   negociaciones más volver a mirar (o `null`). Se cuentan desde las que cubre
   el resumen, no desde las que cerraron mientras respondía. Si falla los
   intentos: deadline vigente y se repite el último intervalo;
6. si el deadline aplicado es **igual** al vigente, la corrida sigue y se
   vuelve a mirar cuando se pidió. Se deja de mirar con `null` o al llegar a
   `max_consultas`. Si es **distinto**: se termina la JVM, se espera a que
   1099 y 7778 queden libres, se copian los CSV crudos y se relanza una
   corrida nueva con ese deadline fijo. **Una sola vez**: la corrida
   reiniciada no se mira;
7. el plan de P3 es el de la última corrida: `toneladas_descargadas_en_turno`,
   solapes por pala y validez (`corrida_valida` y 0 solapes).

**`max_consultas`** (defecto 10) cuenta la primera consulta: son 1 + hasta 9
miradas. Los reintentos por respuesta inválida no cuentan. En la última
consulta el deadline se aplica igual. El motivo por el que se dejó de mirar
queda en `caso.json` → `fin_miradas`: `llm_null`, `tope_consultas`,
`reinicio`, `cambio_no_confirmado` (P2), `corrida_termino` o `interrumpido`.
El código común a P2 y P3 está en `llm/miradas.py`.

Para acortar el tramo entre el disparo y la detención (bitácora E34), P3
saca de ese tramo las consultas a Ollama que no son la recomendación:

- los datos del modelo (versión de Ollama, digest) se leen al precalentar,
  antes de lanzar JADE (`tiempos.datos_modelo_ms`);
- la llamada usa `recomendar(..., diferir_cierre=True)`. Los muestreadores
  se detienen igual al terminar la latencia, así que la ventana medida y
  `llm_latencia_ms` no cambian respecto de P1. El resumen del costo, la VRAM
  del modelo (`/api/ps`) y el registro se completan con
  `cliente.cerrar_medicion()`:
  - si hubo reinicio, apenas arranca la JVM de la corrida nueva
    (`al_lanzar` de `LanzadorJadeVivo`);
  - si no, enseguida;
  - el momento queda en `marcas_tiempo.medicion_cierre_epoch_ms`.

En este equipo cada consulta a `http://localhost:11434` tarda ~2 s más que a
`127.0.0.1`: Windows prueba primero `::1` y Ollama escucha solo en IPv4.
Eso también va dentro de `llm_latencia_ms`, igual en P1, E24, E30 y P3. No
se cambió la URL, para no romper la comparación (bitácora E34).

### Uso

```
python -m llm.pipeline_p3 --escenario pequeno --repeticiones 1 --nombre prueba --simular
python -m llm.pipeline_p3 --escenario pequeno --repeticiones 1 --nombre prueba
python -m llm.pipeline_p3 --config p3.json
```

- `--simular` muestra lo que haría, sin compilar, correr ni llamar al LLM.
- Opciones: `--escenario --deadline --max-consultas --repeticiones
  --nombre --modelo --plantilla --salida`.
- `--config`: JSON con estas claves (las opciones las sobrescriben):

  | clave | defecto | |
  |---|---|---|
  | `escenario` | — | obligatorio: `pequeno`, `mediano`, `grande` o un `.owl` |
  | `deadline_inicial` | 5000 | ms |
  | `primera_mirada_respaldo` | null | solo si falla la primera consulta: null = 40 / 150 / 400 según el escenario; entero ≥ 10; obligatorio con un `.owl` propio |
  | `max_consultas` | 10 | tope de consultas por caso, contada la primera; mínimo 2 |
  | `max_reinicios` | 1 | fijo en 1 |
  | `entrada_miradas` | `"resumen"` | qué recibe el LLM en cada mirada: `"resumen"` o `"csv"` (CSV crudo parcial más un JSON corto) |
  | `ventana_csv` | `"todo"` | solo con `"csv"`: desde la primera negociación, o un entero K = las últimas K cerradas |
  | `columnas_csv` | null | solo con `"csv"`: null = las del archivo; o una lista (se puede agregar `deadline_ms`) |
  | `repeticiones`, `nombre`, `salida` | 1, `prueba`, `corridas/_p3` | |
  | `plantilla`, `plantilla_primera` | null | null = `prompt_deadline_fase2.txt` y `prompt_primera_mirada.txt`; o una ruta. Deben pedir `volver_a_mirar_en` |
  | `modelo`, `url`, `semilla`, `temperatura`, `keep_alive`, `num_ctx` | qwen3, Ollama local, 42, 0, `"5m"`, 4096 | |
  | `techo_ms`, `intentos`, `timeout_s` | 15000, 3, 120 | |
  | `precalentar`, `medir_costo` | true, true | |
  | `intervalo_lectura_s` | 1.0 | cada cuánto se lee el CSV (no cambia en qué negociación se mira) |
  | `espera_puertos_s` | 60 | espera máxima a que 1099 y 7778 se liberen |
  | `tiempo_maximo_por_corrida_min`, `compilar` | 360, true | |

- Desde Python: `pipeline_p3.ejecutar_p3(config, lanzador=None,
  fabrica_cliente=None, avisar=print)`. Con el cliente por defecto comprueba
  antes que Ollama tenga el modelo.
- Sin `--retomar`. **Detener** después del caso en curso: crear `DETENER` en
  la carpeta de P3. Ctrl+C termina la JVM y deja el caso como `interrumpido`.
- Antes de lanzar, si 1099 o 7778 ya están ocupados (otro JADE), no lanza
  (`puertos_ocupados`). Si al detener no se liberan en `espera_puertos_s`,
  no relanza y lo informa: no busca un rodeo.

### Salida

`corridas/_p3/<nombre>_<fecha_hora>/` (ignorada por git):

| Archivo | Contenido |
|---|---|
| `p3_config.json` | configuración completa e inicio |
| `caso_cNN/caso.json` | todo el caso: cada corrida (estado, pid, puertos antes y después, verificación de la configuración, datos del plan), la primera consulta (`consulta_inicial`), cada mirada (`disparos`: negociaciones vistas, negociaciones leídas, segundos desde el lanzamiento, resumen, resultado del LLM con modelo, plantilla, prompt, respuestas, recomendación, respaldo y latencia), precalentamiento, lo descartado, plan final, categoría y tiempos |
| `caso_cNN/resumen.json`, `resumen_2.json`, … | el resumen de cada mirada |
| `caso_cNN/jade_ini/`, `jade_rei/` | lote de cada corrida: `experimento.json`, log de Java, `corrida.json` y, si se detuvo, `crudos_detenida/` |
| `llm_registro.json` | todas las llamadas al LLM |
| `p3_casos.csv`, `p3_tabla.md` | una fila por caso. `llm_recomendacion` y `llm_deadline_aplicado_ms` son de la última mirada; intentos, latencia y reintentos suman todas las consultas |
| `p3_miradas.csv` | una fila por consulta al LLM |

Las corridas quedan en `corridas/p3_<escenario>_<nombre>_cNN_ini_r01/` y,
si hubo reinicio, `..._rei_r01/`. La corrida detenida **no** deja carpeta en
`corridas/` (Java la crea al cerrar el plan): sus datos quedan en `jade_ini/`.

**Lo descartado** por el reinicio (`caso.json` → `descartado`): segundos
desde el lanzamiento hasta la detención (incluye la espera del LLM),
segundos hasta el relanzamiento (suma terminar la JVM y esperar los
puertos) y negociaciones que había al detener.

**Verificación de la configuración:** la corrida que terminó se revisa con
su `configuracion.json` (como en P1). La detenida no lo tiene, así que se
revisa con la línea `[ConfiguracionCorrida]` del log: `deadline_ms` y su
origen `propiedad`, y `tope_negociacion` = `sin tope` con origen
`propiedad`. `usar_plan_inicial_fijo` no está en esa línea: es la constante
false de `ParametrosSimulador.java`.

**Categorías:**

| Categoría | Cuándo |
|---|---|
| `reinicio` | el LLM cambió el deadline, se reinició y la última corrida es válida |
| `reinicio_respaldo` | el reinicio lo pidió el respaldo (vigente menor que 2001 → 5000): no cuenta como acierto del LLM |
| `sin_reinicio` | el LLM mantuvo el deadline vigente; la corrida siguió y es válida |
| `sin_reinicio_respaldo` | todas las miradas usaron el respaldo (deadline vigente); la corrida siguió |
| `sin_disparo` | la corrida terminó antes de la primera mirada |
| `inicial_fallida` | la primera corrida no dejó `resumen_plan.json` |
| `reinicio_fallida` | la corrida reiniciada no dejó `resumen_plan.json` |
| `no_valida` | la última corrida es NO VÁLIDA o tiene solapes |
| `configuracion_no_verificada` | `configuracion.json` o el log no muestran lo pedido |
| `puertos_ocupados` | puertos de JADE ocupados antes de lanzar o después de detener |
| `interrumpido` | Ctrl+C |


## Pipeline P2 (`llm/pipeline_p2.py`, Java en `src/DeadlineEnVivo.java`)

P2 es "ajuste en vivo". Es igual que P3 hasta la recomendación (primera
consulta, miradas, resumen `en_curso`, tope de consultas). La diferencia es
que, si el deadline cambia, **no detiene la corrida**: el valor nuevo se aplica
en la misma corrida a las negociaciones que empiezan después, y se sigue
mirando. **Sin tope de cambios** (en la fase 1 era uno, bitácora E36).

Por caso:

1. precalentamiento y datos del modelo, antes de lanzar JADE, como en P3;
2. corrida con `deadline_inicial` (defecto 5000), sin tope y con
   `-Dtds.archivoDeadline=<caso_cNN/deadline_en_vivo.txt>`.
   - `LanzadorJadeVivo` agrega esa opción antes de `-cp`, sin tocar
     `correr_lote`.
   - Con ella, `DeadlineEnVivo` (Java) vigila el archivo cada 200 ms.
3. primera consulta (antes del paso 2) y miradas, como en P3. Después de un
   cambio, el resumen trae `historial_deadline`;
4. si el deadline aplicado es igual al vigente: no se escribe nada ("sin
   cambio");
5. si es distinto:
   - P2 escribe el valor en el archivo de una vez (temporal y renombrar);
   - espera en el log la línea de Java
     `[DeadlineEnVivo] cambio aplicado: deadline_ms 5000 -> 8000 epoch_ms=...`,
     hasta `espera_confirmacion_s`;
   - si no llega: `cambio_no_confirmado` y no se mira más;
   - si la corrida terminó mientras respondía el LLM, el cambio no se aplica y
     queda como `cambio_tarde` (no es una falla de Java);
   - el resumen del costo y el registro del LLM se cierran después de
     escribir, para no atrasar el cambio.
6. al terminar, P2 analiza `messages.csv` (`caso.json` → `analisis_cambio`).
   Cada pala anota el deadline que usa al iniciar cada negociación
   (`ShovelAgent.java:424`). Con eso se registra, por cada cambio (`cambios`):
   - cuántas negociaciones hubo con cada deadline;
   - por pala, la primera con el valor nuevo;
   - las cerradas y las **abiertas** al momento del cambio. Las abiertas
     terminan con el valor viejo: su `replyBy` y su `WakerBehaviour` ya
     quedaron fijos;
   - las que empezaron a menos de `margen_mezcla_ms` del cambio. Entre ellas
     se marcan las **mezcladas**:
     - la pala lee `DEADLINE_MS` tres veces al iniciar (`:412`, `:424` y
       `:461`), y si el cambio cae entre esas lecturas la negociación usa
       dos valores;
     - se detecta cuando la fecha límite del CFP no calza con el valor
       anotado, o cuando cerró por deadline con la duración del otro valor;
     - se acepta, no se corrige (E36).
7. el plan de P2 es el de esa corrida.

**`configuracion.json` de una corrida de P2:**
- `deadline_ms` es el valor **inicial**;
- `deadline_cambios` = `[{de, a, epoch_ms}]`, uno por cambio y en orden
  (siempre presente, `[]` sin cambio).
- P2 verifica las dos claves y que el log traiga la línea
  `[DeadlineEnVivo] vigilando`.
- Ojo: un resumen de la corrida completa con un solo `deadline_ms` mezcla
  varios deadlines. Para analizar, hay que separarla por el deadline anotado de
  cada negociación.

### Uso

```
python -m llm.pipeline_p2 --escenario pequeno --repeticiones 1 --nombre prueba --simular
python -m llm.pipeline_p2 --escenario pequeno --repeticiones 1 --nombre prueba
python -m llm.pipeline_p2 --config p2.json
```

- **Opciones:** `--escenario --deadline --max-consultas --repeticiones --nombre --modelo
  --plantilla --salida --simular`.
- **Claves de `--config`:** las mismas de P3 salvo `max_reinicios`, más:

  | clave | defecto | |
  |---|---|---|
  | `espera_confirmacion_s` | 10 | espera máxima a la línea "cambio aplicado" de Java |
  | `margen_mezcla_ms` | 1000 | ventana alrededor del cambio para revisar mezcladas |

- **Detener, Ctrl+C y puertos ocupados:** como en P3, con `DETENER` en la
  carpeta de P2.

### Salida

`corridas/_p2/<nombre>_<fecha_hora>/` (ignorada por git):
- `p2_config.json`;
- `caso_cNN/caso.json`;
- `caso_cNN/resumen.json`, `resumen_2.json`, … (uno por mirada);
- `caso_cNN/deadline_en_vivo.txt` (solo si hubo cambio);
- `caso_cNN/jade/` (log de Java y `corrida.json`);
- `llm_registro.json`;
- `p2_casos.csv` y `p2_tabla.md` (una fila por caso) y `p2_miradas.csv` (una
  por consulta).

La corrida queda en `corridas/p2_<escenario>_<nombre>_cNN_r01/`.

**Categorías:**

| Categoría | Cuándo |
|---|---|
| `cambio` | el LLM cambió el deadline una o más veces, Java aplicó todos los cambios y la corrida es válida |
| `cambio_respaldo` | algún cambio lo puso el respaldo (vigente menor que 2001 → 5000): no cuenta como acierto del LLM. Si después el LLM hizo otro cambio, queda en `cambios_llm_tras_respaldo` (`5000>8000@35` = de 5000 a 8000 con 35 negociaciones cerradas) |
| `sin_cambio` | el LLM mantuvo el deadline vigente; la corrida siguió y es válida |
| `sin_cambio_respaldo` | todas las miradas usaron el respaldo (deadline vigente) |
| `sin_disparo` | la corrida terminó antes de la primera mirada |
| `fallida` | la corrida no dejó `resumen_plan.json` |
| `cambio_no_confirmado` | se escribió el cambio y Java no lo confirmó en el log |
| `no_valida` | la corrida es NO VÁLIDA o tiene solapes |
| `configuracion_no_verificada` | `configuracion.json` no muestra el deadline inicial o los cambios |
| `puertos_ocupados` | puertos de JADE ocupados antes de lanzar |
| `interrumpido` | Ctrl+C |

## Pruebas

```
python3 pruebas/correr_pruebas.py
```

Las pruebas de estas piezas están en `pruebas/test_llm.py` (paso 5) y las
de los pipelines en `pruebas/test_pipelines.py` (paso 6, con un java falso y
el LLM falso). Las de la Fase 2 están en `pruebas/test_fase2.py` (paso 7) y la
regresión del resumen en `pruebas/test_regresion_resumen.py` (paso 8; con
`TDS_REGRESION_CORRIDAS=<carpeta corridas>` recalcula además los resúmenes
guardados de corridas reales). Ninguna necesita Ollama ni levanta JADE. Las que usan corridas reales se activan con la variable de
entorno `TDS_CORRIDAS`, apuntando a la carpeta de las corridas base. En
PowerShell:

```
$env:TDS_CORRIDAS = "C:\ruta\a\Corridas TDS-MARL"
python pruebas/correr_pruebas.py
```

## Limitaciones conocidas

- **Cliente contra Ollama real:** probado en E16, E17, E21 y E24 (ver la
  bitácora). `think` no se ha probado con un modelo real.
- **No probado durante una corrida real de JADE.** El monitor y la lectura en
  vivo se probaron reproduciendo archivos escritos en trozos.
- **No probado con carga real.** Las métricas de GPU solo se probaron con un
  `nvidia-smi` falso y con la línea base en reposo; las de CPU/RAM, con
  procesos de Python.
- **El release no incluye `llm/`** (`empaquetar_release.py` copia una lista
  fija de archivos). `correr_pruebas.py` omite el paso 5 cuando falta
  `pruebas/test_llm.py` (y el paso 6 cuando falta `pruebas/test_pipelines.py`).
