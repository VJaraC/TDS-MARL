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
