# qwen3: E21 (plantilla v3, resumen v2) → E24 (plantilla v4, resumen v3)

Mismas 45 entradas (15 corridas base × cortes 1, 0,25 y 0,05) × 3 repeticiones, temperatura 0, semilla 42, `num_ctx` 4096. Lo único que cambia es el nombre de `pct_sin_propuestas` (ahora `pct_todos_responden_sin_propuesta_valida`) y la frase "No indica falta de tiempo…". **Nombre y definición cambian juntos: una mejora no se puede atribuir a uno solo** (`llm/BITACORA.md`, E24).

| | E21 | E24 |
|---|---|---|
| Válido al 1er intento | 135 de 135 | 135 de 135 |
| Mismo valor en las 3 repeticiones | 43 de 45 | 42 de 45 |
| Valores propuestos (veces) | 3000 (26), 4000 (74), 6000 (3), 8000 (32) | 3000 (9), 4000 (94), 8000 (32) |
| Baja / sube el deadline | 100 / 35 | 103 / 32 |
| Corte 100 %: menciona toneladas, ciclos, solapes o "válid" (método de E21) ** | 34 de 45 | 45 de 45 |
| Corte 100 %: cuenta estricta (toneladas, ciclos, solapes, superposiciones, validez del plan) | 37 de 45 | 44 de 45 |
| Corte 100 %: dice "tonelad" / cifra exacta | 23 / 0 | 25 / 0 |
| Dice "sin propuestas" (método de E21) | 103 de 135 | 0 de 135 |
| Menciona el indicador (nombre viejo, nuevo o "rechaz") * | 103 de 135 | 73 de 135 |
| …y habla de tiempo en la misma justificación * | 30 | 27 |
| Error de causa ("reducir el deadline → responden antes") * | 91 de 135 | 85 de 135 |
| Cita el nombre nuevo literal | 0 | 14 |
| "exced", "superan el tiempo", "se pasa" (método de E21) | 5 | 7 |
| Latencia p50 / p95 | 8,1 / 9,1 s | 8,0 / 9,2 s |
| Tokens reales del prompt: mediana (mín–máx) | 1531 (1341–1763) | 1587 (1397–1819) |
| VRAM máxima de la GPU / del modelo | 4361.0 / 3032.9 MiB | 3738.0 / 3032.9 MiB |
| Energía GPU por llamada (mediana) | 469.3 J | 498.1 J |

\* Conteos automáticos con expresiones regulares (expresiones en `llm/BITACORA.md`, E24; textos completos de los registros, no los 300 caracteres de `respuestas.csv`): son aproximados. La medida fiable es la revisión manual (`revision_manual_e24.csv`).

\*\* En E24 "válid" se infla: el nombre nuevo y su definición dicen "propuesta valida", y el modelo lo repite. Para comparar el uso del objetivo conviene la cuenta estricta y la de "tonelad".

## Valores por escenario y corte

| Escenario | Corte | E21 | E24 |
|---|---|---|---|
| pequeno | 1.0 | 3000 (5), 4000 (6), 8000 (4) | 4000 (1), 8000 (14) |
| pequeno | 0.25 | 3000 (15) | 3000 (3), 4000 (9), 8000 (3) |
| pequeno | 0.05 | 4000 (3), 8000 (12) | 4000 (3), 8000 (12) |
| mediano | 1.0 | 4000 (11), 8000 (4) | 4000 (15) |
| mediano | 0.25 | 3000 (3), 4000 (6), 8000 (6) | 4000 (15) |
| mediano | 0.05 | 4000 (15) | 4000 (15) |
| grande | 1.0 | 3000 (3), 4000 (6), 8000 (6) | 3000 (6), 4000 (6), 8000 (3) |
| grande | 0.25 | 4000 (15) | 4000 (15) |
| grande | 0.05 | 4000 (12), 6000 (3) | 4000 (15) |

## No deterministas

- E21: base_mediano_r01 1.0 ['4000', '4000', '8000']; base_pequeno_r01 1.0 ['8000', '3000', '3000']
- E24: base_grande_r03 1.0 ['4000', '3000', '3000']; base_grande_r05 1.0 ['3000', '4000', '4000']; base_pequeno_r01 1.0 ['4000', '8000', '8000']

## Revisión manual: las mismas 14 entradas de E21 (repetición 1)

Criterio del usuario (E24). E21 con las etiquetas confirmadas y recalculadas; E24 etiquetado por mí con el mismo criterio. Detalle fila por fila en `revision_manual_e24.csv` (5 filas marcadas para que el usuario confirme: 1, 2, 7, 8 y 14).

| Etiqueta | E21 | E24 |
|---|---|---|
| "Sin propuestas" incorrecta (lo atribuye al tiempo o a responder antes) | 7 | 7 |
| "Sin propuestas" ambigua (solo supone que más plazo da propuestas válidas) | 2 | 3 |
| "Sin propuestas" no lo menciona | 5 | 4 |
| Error de causa ("reducir el deadline → responden a tiempo") | 9 | 10 |
| "Llega al deadline" correcta | 2 | 4 |
| "Llega al deadline" incorrecta (magnitud / concepto) | 1 / 0 | 1 / 0 |
| "Llega al deadline" ambigua | 2 | 8 |
| "Llega al deadline" no lo menciona | 9 | 1 |
| Corte 100 %: dice "tonelad" (5 entradas) | 2 | 2 |

**Lectura.** Con el nombre y la frase nuevos, qwen3 cita la definición con sus palabras ("todos los camiones responden sin propuesta valida"), pero en 7 de 14 sigue concluyendo que es un problema de tiempo: ahora dice "el tiempo es demasiado largo" o "el tiempo es crítico" en vez de "más tiempo para que respondan". La cifra de incorrectas no bajó (7 → 7). Nombre y definición cambiaron juntos: no se puede atribuir a uno solo.

