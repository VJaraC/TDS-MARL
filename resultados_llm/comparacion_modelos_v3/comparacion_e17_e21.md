# Ronda corta (E21, plantilla v3) frente a la comparación de E17 (plantilla v1)

| | |
|---|---|
| **Modelos** | `qwen3:4b-instruct-2507-q4_K_M` y `phi4-mini:3.8b` (mismos digests en las dos rondas) |
| **E17** | Plantilla v1 (sin objetivo) y resumen v1 |
| **E21** | Plantilla v3 (objetivo: toneladas descargadas en el turno; definiciones de `pct_llega_deadline` y `pct_sin_propuestas`) y resumen v2 (bloque `plan` en el corte al 100 %) |
| **Entradas, iguales en las dos** | 15 corridas base × cortes 100 %, 25 % y 5 % × 3 repeticiones = 135 llamadas por modelo |
| **Configuración** | Temperatura 0, semilla 42, `num_ctx` 4096, Ollama 0.40.21 |

**Diferencia de condiciones:** en E21 la GPU en reposo tenía 728 MiB ocupados y 11–12 % de uso (en E17, ~600 MiB y 0 %), porque quedaron abiertas dos terminales y la herramienta de recortes (`llm/BITACORA.md`, E21).

**Esta tabla no dice qué modelo mejora el plan.** La elección es del usuario.

## Robustez, repetición y valores

| | qwen3 E17 | qwen3 E21 | phi4-mini E17 | phi4-mini E21 |
|---|---|---|---|---|
| JSON válido y en [2001, 15000] al 1er intento | 100 % | 100 % | 100 % | 100 % |
| Reintentos / respaldo | 0 / 0 % | 0 / 0 % | 0 / 0 % | 0 / 0 % |
| Mismo valor en las 3 repeticiones | 100 % | **95,6 %** (2 de 45 entradas) | 95,6 % | **100 %** |
| Valores propuestos (veces) | 4000 (123), 6000 (12) | 4000 (74), 8000 (32), 3000 (26), 6000 (3) | 6001 (93), 3000 (31), 6000 (11) | 6001 (129), 6000 (6) |
| Valores distintos | 2 | **4** | 3 | **2** |
| Dirección respecto de 5000 | baja casi siempre | baja 100 veces, sube 35 | sube 104, baja 31 | sube siempre |
| ¿Cambia por escenario? | casi no (6000 solo en cortes al 5 %) | sí: el pequeño al 25 % da siempre 3000 y al 5 % casi siempre 8000; el grande al 100 % mezcla 3000, 4000 y 8000 | sí (el grande baja a 3000) | **no** (6001 en los tres escenarios) |

## Uso del resumen y lectura de las definiciones

| | qwen3 E17 | qwen3 E21 | phi4-mini E17 | phi4-mini E21 |
|---|---|---|---|---|
| Corte al 100 %: menciona toneladas o validez del plan (conteo automático, 45 llamadas) | 0 | **27** (toneladas 14, validez 20, solapes 2) | 0 | **0** |
| Menciona "sin propuestas" (135 llamadas) | 1 | **103** | 0 | 0 |
| Lee `pct_llega_deadline` como "se excedió" ("exced", "superan el tiempo", 135 llamadas) | 19 | **5** | 57 | **0** |
| Revisión manual, `pct_llega_deadline` (muestra de E21) | — | 2 correctas, 1 incorrecta, 2 ambiguas, 9 no lo menciona (de 14) | — | **10 correctas**, 2 ambiguas (de 12) |
| Revisión manual, `pct_sin_propuestas` (muestra de E21) | — | **9 incorrectas** (lo trata como falta de tiempo), 5 no lo menciona | — | 12 no lo menciona |
| Número incoherente en la justificación ("aumentar 1 ms" y propone 6001) | 0 | 0 | 15 | **53** |

## Costo

| | qwen3 E17 | qwen3 E21 | phi4-mini E17 | phi4-mini E21 |
|---|---|---|---|---|
| Latencia p50 / p95, sin la 1ª llamada | 7,8 / 8,7 s | 8,1 / 9,1 s | 5,3 / 6,0 s | 5,2 / 6,1 s |
| 1ª llamada, en frío (latencia; carga) | 14,1 s; 3,9 s | 14,2 s; 3,6 s | 26,4 s; 4,3 s | 12,2 s; 4,2 s |
| Tokens del prompt, reales (mediana; rango) | 1.387 | 1.531 (1.341–1.763) | 1.198 | 1.325 (1.179–1.510) |
| Tokens generados (mediana) | 126 | 128 | 39 | 42 |
| VRAM del modelo / máxima de la GPU | 3.033 / 3.805 MiB | 3.033 / 4.361 MiB | 2.957 / 3.721 MiB | 2.957 / 3.771 MiB |
| Energía de la GPU por llamada (estimación) | 461 J | 469 J | 219 J | 231 J |

## Sonda de deadline vigente (54 llamadas, aparte)

Sirve **solo para ver anclaje**, no para concluir nada sobre calidad. Se usó la corrida `r01` de cada escenario × 3 cortes, cambiando solo el deadline vigente; el resto del resumen es el de la corrida de 5000, así que los datos son inconsistentes.

| Deadline vigente | qwen3 propone | phi4-mini propone |
|---|---|---|
| 3000 | 4000 en los 9 casos | 3000 (4) o 5000 (5) |
| 5000 (control) | 3000, 4000 u 8000, según el resumen; coincide con la ronda principal | 6001 en los 9 casos |
| 8000 | 6000 (5) o 4000 (4) | 6000 (6), 6001 (2) o 9000 (1) |
| Clases | fija 1, relativa 0, otra 8 | fija 0, relativa 0, otra 9 |

Ninguno copia el valor vigente ni le suma una diferencia fija. El control de 5000 coincide con la repetición 1 de la ronda principal en los 18 casos.

Detalle: `sonda_tabla.md` en `comparacion_modelos_v3_sonda/`. La lectura de estos datos está en `llm/BITACORA.md`, E21.

**Nota (E24, 2026-12-07):** el usuario revisó las etiquetas marcadas. Con su criterio, la línea base de qwen3 queda en 7 de 14 "sin propuestas" incorrectas (antes 9), 2 ambiguas, 1 "llega al deadline" incorrecta por magnitud (no por concepto) y 9 de 14 con error de causa. Detalle en `llm/BITACORA.md`, E24, y en `revision_manual.csv`.

**Corrección (E24, 2026-12-07):** el conteo "menciona toneladas o validez" (27; toneladas 14) se hizo sobre `respuestas.csv`, que corta cada justificación a 300 caracteres. Con el texto completo de los registros, qwen3 en E21 da **34 de 45** (toneladas 23). E17 y phi4-mini siguen en 0.
