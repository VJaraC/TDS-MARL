# Sonda de deadline vigente

SOLO para ver si el modelo repite o ancla el valor que le dan. El resumen es el de una corrida real de 5000 ms con el deadline vigente cambiado; el resto de los datos no cambia, asi que es inconsistente y no sirve para concluir nada sobre calidad.

Clases: fija = mismo valor con cualquier deadline; relativa = recomendacion - vigente constante; otra = ninguna de las dos.

| modelo | corrida | corte | vigente 3000 | vigente 5000 | vigente 8000 | clase |
|---|---|---|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | base_grande_r01 | 1 | 4000 | 8000 | 6000 | otra |
| qwen3:4b-instruct-2507-q4_K_M | base_grande_r01 | 0.25 | 4000 | 4000 | 6000 | otra |
| qwen3:4b-instruct-2507-q4_K_M | base_grande_r01 | 0.05 | 4000 | 4000 | 6000 | otra |
| qwen3:4b-instruct-2507-q4_K_M | base_mediano_r01 | 1 | 4000 | 4000 | 4000 | fija |
| qwen3:4b-instruct-2507-q4_K_M | base_mediano_r01 | 0.25 | 4000 | 3000 | 4000 | otra |
| qwen3:4b-instruct-2507-q4_K_M | base_mediano_r01 | 0.05 | 4000 | 4000 | 6000 | otra |
| qwen3:4b-instruct-2507-q4_K_M | base_pequeno_r01 | 1 | 4000 | 8000 | 4000 | otra |
| qwen3:4b-instruct-2507-q4_K_M | base_pequeno_r01 | 0.25 | 4000 | 3000 | 4000 | otra |
| qwen3:4b-instruct-2507-q4_K_M | base_pequeno_r01 | 0.05 | 4000 | 8000 | 6000 | otra |
| phi4-mini:3.8b | base_grande_r01 | 1 | 3000 | 6001 | 6000 | otra |
| phi4-mini:3.8b | base_grande_r01 | 0.25 | 5000 | 6001 | 6000 | otra |
| phi4-mini:3.8b | base_grande_r01 | 0.05 | 3000 | 6001 | 6000 | otra |
| phi4-mini:3.8b | base_mediano_r01 | 1 | 3000 | 6001 | 6000 | otra |
| phi4-mini:3.8b | base_mediano_r01 | 0.25 | 5000 | 6001 | 6000 | otra |
| phi4-mini:3.8b | base_mediano_r01 | 0.05 | 3000 | 6001 | 6001 | otra |
| phi4-mini:3.8b | base_pequeno_r01 | 1 | 5000 | 6001 | 6000 | otra |
| phi4-mini:3.8b | base_pequeno_r01 | 0.25 | 5000 | 6001 | 9000 | otra |
| phi4-mini:3.8b | base_pequeno_r01 | 0.05 | 5000 | 6001 | 6001 | otra |

Resumen por modelo:

- qwen3:4b-instruct-2507-q4_K_M: fija 1, otra 8
- phi4-mini:3.8b: otra 9
