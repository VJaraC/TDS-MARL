# Comparacion de modelos LLM

Modelos: qwen3:4b-instruct-2507-q4_K_M, phi4-mini:3.8b. Corridas: 15, cortes: 1.0, 0.25, 0.05, repeticiones: 3. num_ctx 4096, semilla 42, temperatura 0. Ollama 0.40.21.

Esta tabla NO dice que modelo mejora el plan: solo si es viable, estable y cuanto cuesta.

## Robustez y determinismo

| modelo | % valido 1er intento | reintentos | % respaldo | % determinista |
|---|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | 100.0 | 0.0 | 0.0 | 95.6 |
| phi4-mini:3.8b | 100.0 | 0.0 | 0.0 | 100.0 |

## Sensibilidad (valores propuestos, ms)

| modelo | distintos | min | mediana | max | med. pequeno | med. mediano | med. grande | cambio completo vs cortes |
|---|---|---|---|---|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | 4 | 3000 | 4000 | 8000 | 4000 | 4000 | 4000 | 1000 |
| phi4-mini:3.8b | 2 | 6000 | 6001 | 6001 | 6001 | 6001 | 6001 | 0 |

Mediana de la recomendacion por corte (1 = corrida completa):

| modelo | corte 1 | corte 0.25 | corte 0.05 |
|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | 4000 | 4000 | 4000 |
| phi4-mini:3.8b | 6001 | 6001 | 6001 |

## Costo

| modelo | latencia p50 ms | p95 ms | carga en frio ms | tokens prompt | tokens/s | VRAM modelo MiB | VRAM GPU max MiB | energia J |
|---|---|---|---|---|---|---|---|---|
| qwen3:4b-instruct-2507-q4_K_M | 8063 | 9078.8 | 3563.961 | 1531 | 65 | 3032.9 | 4361.0 | 469.3 |
| phi4-mini:3.8b | 5233.7 | 6068.5 | 4219.647 | 1325 | 72 | 2956.6 | 3771.0 | 231.3 |

Latencia, tokens/s y energia excluyen la primera llamada de cada modelo (carga en frio). La energia es una estimacion de la GPU completa. % determinista: (corrida, corte) con todas las repeticiones iguales; un respaldo cuenta como un valor.
