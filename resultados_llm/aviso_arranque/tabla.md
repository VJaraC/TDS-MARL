# Aviso de "arranque" en la plantilla: v4 contra v5

Modelo qwen3:4b-instruct-2507-q4_K_M, temperatura 0, semilla 42, 3 repeticiones. Corte N = 40 / 150 / 400 (pequeño / mediano / grande) con motivo "en_curso" y sin bloque `plan`, como lo vería P3; y corrida completa (100 %), como P1. Valores: mediana de las repeticiones por corrida; entre corridas, mediana [mín.–máx.]. Deadline vigente: 5.000 ms. Generado por `llm/prueba_aviso_arranque.py` (bitácora E30).

## Conclusión, en simple

**Qué se probó.** En P3 el LLM recibe el resumen de solo las primeras negociaciones (N = 40 / 150 / 400). Esas tasas son muy distintas de las del final: "llega al deadline" está entre 27 y 64 %, y al final queda en 1–5 %. La v5 de la plantilla agrega un aviso: cuando el resumen está "en curso", esas tasas suelen ser mayores que al final. Se comparó con la v4 en las 15 corridas base, en N y al 100 %, con 3 repeticiones. En total fueron 180 llamadas a qwen3, todas válidas al primer intento.

**1. El modelo no usa el aviso** (ejecutado; justificaciones leídas a mano)
- Ninguna de las 45 justificaciones de la v5 en N dice que el resumen es parcial o del comienzo.
- Las que citan "llega al deadline" leen el 27–64 % como el estado actual del sistema. Ejemplo (pequeño r04): "reduciendo el porcentaje de negociaciones que llegan al deadline (actualmente 40%)".

**2. En N, la recomendación casi no cambia** (ejecutado)

| Escenario | Recomendado en N con v4 | Recomendado en N con v5 | Corridas que suben respecto de 5.000 (v4 → v5) |
|---|---|---|---|
| Pequeño | 8.000 ms | 8.000 ms | 4 → 5 de 5 |
| Mediano | 4.000 ms | 4.000 ms | 0 → 0 de 5 |
| Grande | 4.000 ms | 7.000 ms | 1 → 3 de 5 |

- El aviso no hace que el modelo suba menos el deadline. En grande, incluso lo sube más seguido.

**3. El control falló: el aviso cambia la respuesta aunque no aplique** (ejecutado)
- Con la corrida completa el aviso no aplica, así que la v4 y la v5 deberían dar lo mismo. Pero difieren en **28 de 45** pares (corrida, repetición), en 10 de 15 corridas. En 9 de ellas cambian las 3 repeticiones.
  - En pequeño, la v5 baja de 8.000 a 3.000–4.000 ms.
  - En grande, la v5 sube de 3.000–4.000 a 8.000 ms.
- Como referencia de cuánto varía el modelo por sí solo: la **misma v4** al 100 % dio valores distintos a los de E24 en 4 de 15 corridas, y en solo una de ellas cambiaron las 3 repeticiones. El cambio de la v5 es mucho mayor y sistemático.

**Qué significa** (deducido)
- La recomendación de qwen3 depende más de cómo está escrito el prompt que de los datos: una frase que no debería aplicar cambia el sentido de la recomendación.
- El razonamiento tampoco es consistente. Con la misma señal, "llega al deadline" alto, propone subir el deadline en pequeño y bajarlo en mediano y grande.
- Avisar del arranque con una frase **no resuelve** el problema de disparar en N. Si P3 usa la opción A, habría que mostrarle al LLM otra cosa, no solo agregar el aviso.
- **La v5 no resultó mejor.** No reemplaza a la v4, salvo que el usuario decida otra cosa.
- No se sabe si alguna de estas recomendaciones daría un plan mejor: para eso hay que correr JADE.

## Por escenario

| Escenario | Plantilla | Recomendado en N | Recomendado al 100 % | N − 100 (mediana) | Corridas que suben en N | Justificaciones en N que mencionan el arranque |
|---|---|---|---|---|---|---|
| Pequeño | v4 | 8.000 [4.000–8.000] | 8.000 [8.000–8.000] | 0 | 4 de 5 | 0 de 15 |
| Pequeño | v5 | 8.000 [8.000–8.000] | 4.000 [3.000–4.000] | +4.000 | 5 de 5 | 0 de 15 |
| Mediano | v4 | 4.000 [4.000–4.000] | 4.000 [4.000–8.000] | 0 | 0 de 5 | 0 de 15 |
| Mediano | v5 | 4.000 [4.000–4.000] | 4.000 [4.000–8.000] | 0 | 0 de 5 | 0 de 15 |
| Grande | v4 | 4.000 [4.000–8.000] | 4.000 [3.000–8.000] | 0 | 1 de 5 | 0 de 15 |
| Grande | v5 | 7.000 [4.000–8.000] | 8.000 [8.000–8.000] | -1.000 | 3 de 5 | 0 de 15 |

## Control al 100 % (el aviso no aplica: v4 y v5 deberían dar lo mismo)

**Difieren en 28 de 45 pares** (corrida, repetición):

| Corrida | Repetición | v4 | v5 |
|---|---|---|---|
| base_grande_r02 | 1 | 4.000 | 8.000 |
| base_grande_r02 | 2 | 4.000 | 8.000 |
| base_grande_r02 | 3 | 4.000 | 8.000 |
| base_grande_r03 | 1 | 3.000 | 8.000 |
| base_grande_r03 | 2 | 3.000 | 8.000 |
| base_grande_r03 | 3 | 3.000 | 8.000 |
| base_grande_r04 | 1 | 3.000 | 8.000 |
| base_grande_r04 | 2 | 3.000 | 8.000 |
| base_grande_r04 | 3 | 3.000 | 8.000 |
| base_grande_r05 | 1 | 4.000 | 8.000 |
| base_grande_r05 | 2 | 4.000 | 8.000 |
| base_grande_r05 | 3 | 4.000 | 8.000 |
| base_mediano_r01 | 1 | 8.000 | 4.000 |
| base_pequeno_r01 | 1 | 8.000 | 3.000 |
| base_pequeno_r01 | 2 | 8.000 | 3.000 |
| base_pequeno_r01 | 3 | 8.000 | 3.000 |
| base_pequeno_r02 | 1 | 8.000 | 4.000 |
| base_pequeno_r02 | 2 | 8.000 | 4.000 |
| base_pequeno_r02 | 3 | 8.000 | 4.000 |
| base_pequeno_r03 | 1 | 8.000 | 4.000 |
| base_pequeno_r03 | 2 | 8.000 | 4.000 |
| base_pequeno_r03 | 3 | 8.000 | 4.000 |
| base_pequeno_r04 | 1 | 8.000 | 4.000 |
| base_pequeno_r04 | 2 | 8.000 | 4.000 |
| base_pequeno_r04 | 3 | 8.000 | 4.000 |
| base_pequeno_r05 | 1 | 8.000 | 4.000 |
| base_pequeno_r05 | 2 | 8.000 | 4.000 |
| base_pequeno_r05 | 3 | 8.000 | 4.000 |

## Por corrida

| Corrida | Plantilla | En N | Al 100 % | N − 100 | Sube en N | Repeticiones iguales (N / 100) |
|---|---|---|---|---|---|---|
| base_pequeno_r01 | v4 | 8.000 | 8.000 | 0 | sí | sí / sí |
| base_pequeno_r01 | v5 | 8.000 | 3.000 | +5.000 | sí | sí / sí |
| base_pequeno_r02 | v4 | 8.000 | 8.000 | 0 | sí | sí / sí |
| base_pequeno_r02 | v5 | 8.000 | 4.000 | +4.000 | sí | sí / sí |
| base_pequeno_r03 | v4 | 4.000 | 8.000 | -4.000 | no | sí / sí |
| base_pequeno_r03 | v5 | 8.000 | 4.000 | +4.000 | sí | sí / sí |
| base_pequeno_r04 | v4 | 8.000 | 8.000 | 0 | sí | sí / sí |
| base_pequeno_r04 | v5 | 8.000 | 4.000 | +4.000 | sí | sí / sí |
| base_pequeno_r05 | v4 | 8.000 | 8.000 | 0 | sí | sí / sí |
| base_pequeno_r05 | v5 | 8.000 | 4.000 | +4.000 | sí | sí / sí |
| base_mediano_r01 | v4 | 4.000 | 8.000 | -4.000 | no | sí / sí |
| base_mediano_r01 | v5 | 4.000 | 8.000 | -4.000 | no | sí / no (4000/8000/8000) |
| base_mediano_r02 | v4 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_mediano_r02 | v5 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_mediano_r03 | v4 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_mediano_r03 | v5 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_mediano_r04 | v4 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_mediano_r04 | v5 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_mediano_r05 | v4 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_mediano_r05 | v5 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_grande_r01 | v4 | 8.000 | 8.000 | 0 | sí | sí / sí |
| base_grande_r01 | v5 | 8.000 | 8.000 | 0 | sí | sí / sí |
| base_grande_r02 | v4 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_grande_r02 | v5 | 4.000 | 8.000 | -4.000 | no | sí / sí |
| base_grande_r03 | v4 | 4.000 | 3.000 | +1.000 | no | sí / sí |
| base_grande_r03 | v5 | 7.000 | 8.000 | -1.000 | sí | sí / sí |
| base_grande_r04 | v4 | 4.000 | 3.000 | +1.000 | no | sí / sí |
| base_grande_r04 | v5 | 4.000 | 8.000 | -4.000 | no | sí / sí |
| base_grande_r05 | v4 | 4.000 | 4.000 | 0 | no | sí / sí |
| base_grande_r05 | v5 | 7.000 | 8.000 | -1.000 | sí | sí / sí |

## Justificaciones en N con v5 (ejemplos, texto completo del modelo)

- **base_pequeno_r01, N = 40, recomienda 8.000 ms** (no menciona el arranque): Aumentar el deadline permite que las palas esperen más tiempo para recibir respuestas de los camiones, reduciendo el porcentaje de negociaciones que llegan al límite (pct_llega_deadline disminuye de 40% a menos), lo que mejora la probabilidad de obtener propuestas válidas y evita superposiciones de cargas. El valor de 8000 ms equilibra la eficiencia del plan con la viabilidad de las negociaciones, manteniendo un tiempo razonable dentro de las 6 horas.
- **base_mediano_r01, N = 150, recomienda 4.000 ms** (no menciona el arranque): Reducir el deadline mejora la eficiencia al disminuir el tiempo de espera y aumentar la probabilidad de que los camiones respondan antes de la hora límite, lo que reduce las superposiciones de cargas y mejora el plan inicial. Los datos muestran que el 60% de las negociaciones llegan al deadline con 5000 ms, pero al reducirlo a 4000 ms se puede esperar una mayor tasa de respuestas válidas y una mejor asignación de cargas sin superposiciones.
- **base_grande_r01, N = 400, recomienda 8.000 ms** (no menciona el arranque): Aumentar el deadline permite que las palas obtengan respuestas de más camiones antes de la hora límite, reduciendo el porcentaje de negociaciones que llegan al deadline (actualmente 48.5%), lo que mejora la probabilidad de encontrar camiones con propuestas válidas y evita superposiciones de cargas. El valor de 8000 ms está dentro del rango permitido y equilibra la eficiencia del plan con la viabilidad de las negociaciones.
- **base_pequeno_r02, N = 40, recomienda 8.000 ms** (no menciona el arranque): Aumentar el deadline permite que las palas obtengan respuestas de más camiones antes de la hora límite, reduciendo el porcentaje de negociaciones que llegan al deadline (actualmente 32.5%) y mejorando la probabilidad de encontrar propuestas válidas. El valor de 8000 ms equilibra el tiempo de espera con la eficiencia del plan, ya que en los primeros tramos se observa una alta tasa de disconfirm y falta de respuestas válidas, y se busca evitar superposiciones de cargas.

"Menciona el arranque" se cuenta con palabras clave (`PATRON_ARRANQUE` del script): es aproximado. Las justificaciones completas están en `respuestas.csv`.
