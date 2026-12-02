"""Piezas comunes del componente LLM que recomienda DEADLINE_MS (ver llm/LEEME.md).

  resumen_logs        resumen de los registros de negociacion (P1, P2 y P3)
  disparador          reglas calibrables y monitor en vivo
  calibrar_disparador reproduce corridas hechas y prueba una grilla de reglas
  cliente_llm         cliente Ollama y LLM falso, con registro y costo
  medicion_costo      muestreo de GPU (nvidia-smi) y de CPU/RAM (psutil) durante una llamada

Solo biblioteca estandar (psutil es opcional).
"""
