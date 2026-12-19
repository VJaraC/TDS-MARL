#!/usr/bin/env python3
"""Corre todas las pruebas automaticas (unos 40 s, no levanta JADE).

  1. verificar_codigo_original.py: el codigo original de la simulacion y del
     scheduling no cambio (si falla, no sigue).
  2. test_estadisticas: calculos de EstadisticasPlanInicial con datos de
     resultado conocido, y validacion de parametros en Java.
  3. test_correr_lote: validacion del JSON, comandos y lotes completos con un
     java falso (OK, NO VALIDA, plan vacio, fallida, colgada, saltada,
     detener, Ctrl+C, retomar, --simular).
  4. test_interfaz: la ventana de lotes (se salta si no hay tkinter o pantalla).
  5. test_llm: piezas comunes del componente LLM (llm/), con datos sinteticos;
     las pruebas con corridas reales se saltan si TDS_CORRIDAS no apunta a la
     carpeta de las corridas base.
  6. test_pipelines: pipelines con LLM (llm/pipelines.py, P1) con un java falso y
     el LLM falso (no levanta JADE ni usa Ollama).
  7. test_fase2: P2 y P3 cuando el LLM decide cuando volver a mirar.
  8. test_regresion_resumen: con un solo deadline el resumen sale identico al
     guardado (mas corridas reales si se define TDS_REGRESION_CORRIDAS).

Uso (desde cualquier carpeta):  python3 pruebas/correr_pruebas.py   (en Windows: python)
"""
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def main():
    for flujo in (sys.stdout, sys.stderr):          # consola de Windows: no caerse por un caracter
        try:
            flujo.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    print("=== 1. Codigo original intacto ===", flush=True)
    if not (REPO / ".git").exists():
        # El release (zip para Windows) no es un repositorio git: no hay contra que comparar.
        print("Omitida: solo aplica en el repositorio de desarrollo (aqui no hay historial git).")
    else:
        r = subprocess.run([sys.executable, str(REPO / "pruebas" / "verificar_codigo_original.py")])
        if r.returncode != 0:
            print("\nFALLA la verificacion del codigo original: no se corren las demas pruebas.")
            return 1
    sys.path.insert(0, str(REPO))
    ok = True
    for n, modulo in enumerate(("test_estadisticas", "test_correr_lote", "test_interfaz", "test_llm",
                                      "test_pipelines", "test_fase2", "test_regresion_resumen", "test_umbral"), 2):
        print("\n=== %d. %s ===" % (n, modulo), flush=True)
        if n >= 5 and not (REPO / "pruebas" / (modulo + ".py")).exists():
            # El release (empaquetar_release.py) no incluye llm/ ni sus pruebas.
            print("Omitida: llm/ y sus pruebas no vienen en el release.")
            continue
        suite = unittest.defaultTestLoader.loadTestsFromName("pruebas." + modulo)
        ok &= unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful()
    print("\n" + ("TODAS LAS PRUEBAS PASARON." if ok else "HAY PRUEBAS QUE FALLARON (ver arriba)."))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
