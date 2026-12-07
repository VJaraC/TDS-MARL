# Comparacion de modelos LLM

Modelos: qwen2.5:3b, llama3.2:3b, qwen3:4b-instruct-2507-q4_K_M, phi4-mini:3.8b. Corridas: 15, cortes: 1.0, 0.25, 0.05, repeticiones: 3. num_ctx 4096, semilla 42, temperatura 0. Ollama 0.40.21.

Esta tabla NO dice que modelo mejora el plan: solo si es viable, estable y cuanto cuesta.

## Robustez y determinismo

| modelo | % valido 1er intento | reintentos | % respaldo | % determinista |
|---|---|---|---|---|
| qwen2.5:3b | 100.0 | 0.0 | 0.0 | 80.0 |
| llama3.2:3b | 100.0 | 0.0 | 0.0 | 88.9 |
| qwen3:4b-instruct-2507-q4_K_M | 100.0 | 0.0 | 0.0 | 100.0 |
| phi4-mini:3.8b | 100.0 | 0.0 | 0.0 | 95.6 |

## Sensibilidad (valores propuestos, ms)

| modelo | distintos | min | mediana | max | med. pequeno | med. mediano | med. grande | cambio completo vs cortes |
|---|---|---|---|---|---|---|---|---|
| qwen2.5:3b | 4 | 4000 | 5001 | 7500 | 4000 | 5001 | 7500 | 2499.5 |
| llama3.2:3b | 2 | 3000 | 4000 | 4000 | 4000 | 4000 | 4000 | 0 |
| qwen3:4b-instruct-2507-q4_K_M | 2 | 4000 | 4000 | 6000 | 4000 | 4000 | 4000 | 0 |
| phi4-mini:3.8b | 3 | 3000 | 6001 | 6001 | 6001 | 6001 | 3000 | 0 |

Mediana de la recomendacion por corte (1 = corrida completa):

| modelo | corte 1 | corte 0.25 | corte 0.05 |
|---|---|---|---|
| qwen2.5:3b | 7500 | 5000 | 5000 |
| llama3.2:3b | 4000 | 4000 | 4000 |
| qwen3:4b-instruct-2507-q4_K_M | 4000 | 4000 | 4000 |
| phi4-mini:3.8b | 6001 | 6001 | 6001 |

## Costo

| modelo | latencia p50 ms | p95 ms | carga en frio ms | tokens prompt | tokens/s | VRAM modelo MiB | VRAM GPU max MiB | energia J |
|---|---|---|---|---|---|---|---|---|
| qwen2.5:3b | 5503.6 | 6600.4 | 2124.071 | 1408 | 92.4 | 2063.3 | 2817.0 | 274.2 |
| llama3.2:3b | 5469.3 | 6289.8 | 32575.04 | 1313 | 85.9 | 2442.4 | 3212.0 | 245.1 |
| qwen3:4b-instruct-2507-q4_K_M | 7765.4 | 8735.1 | 3930.437 | 1387 | 67.3 | 3032.9 | 3805.0 | 460.9 |
| phi4-mini:3.8b | 5255.7 | 5998 | 4256.247 | 1198 | 72.8 | 2956.6 | 3721.0 | 219.4 |

Latencia, tokens/s y energia excluyen la primera llamada de cada modelo (carga en frio). La energia es una estimacion de la GPU completa. % determinista: (corrida, corte) con todas las repeticiones iguales; un respaldo cuenta como un valor.
