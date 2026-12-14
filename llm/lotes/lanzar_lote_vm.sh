#!/bin/bash
# Lanza un lote de la linea Gemini DENTRO de la VM tds-marl-vm (bitacora llm/BITACORA_GEMINI.md, G0).
# PREPARADO, NO LANZADO: correrlo es decision del usuario.
#
#   bash llm/lotes/lanzar_lote_vm.sh <plan.json>               lanza en tmux y APAGA la VM al terminar
#   bash llm/lotes/lanzar_lote_vm.sh <plan.json> --sin-apagar  igual, sin apagar (para revisar a mano)
#
# Que hace:
#   1. comprueba el plan con lote_gemini.py --simular (rama, commit, arbol limpio, Java de base_p2, plantilla v4,
#      Gemini responde, DISPLAY, psutil); si algo falla NO lanza (y no apaga);
#   2. abre la sesion tmux "lote" con el lote corriendo bajo Xvfb (Java necesita DISPLAY) y el Python de
#      ~/venv-gemini (google-genai + psutil); la salida queda en corridas/_lote_gemini/consola.log;
#   3. el lote valida cada corrida y se DETIENE ante la primera falla (codigo != 0);
#   4. al terminar, bien o mal, escribe corridas/_lote_gemini/FIN (codigo y hora) y ejecuta
#      sudo shutdown -h now (salvo --sin-apagar).
# Seguir el lote:  tmux attach -t lote   (salir sin cortarlo: Ctrl-b d)
# Pausar:          touch corridas/_lote_gemini/PAUSAR   (termina el caso en curso; luego se apaga igual)
set -euo pipefail
PLAN="${1:?uso: lanzar_lote_vm.sh <plan.json> [--sin-apagar]}"
APAGAR=1; [ "${2:-}" = "--sin-apagar" ] && APAGAR=0
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$HOME/venv-gemini/bin/python"
export GOOGLE_CLOUD_PROJECT="project-b8a98070-a144-4d83-80f"
cd "$REPO"
[ -x "$PY" ] || { echo "falta $PY"; exit 1; }
tmux has-session -t lote 2>/dev/null && { echo "ya existe la sesion tmux 'lote'"; exit 1; }
PLAN="$(realpath "$PLAN")"
echo "== comprobacion previa (no corre nada)"
xvfb-run -a "$PY" llm/lotes/lote_gemini.py "$PLAN" --simular || { echo "NO SE LANZA (ver arriba)"; exit 4; }
mkdir -p corridas/_lote_gemini
rm -f corridas/_lote_gemini/FIN
INTERIOR=corridas/_lote_gemini/interior.sh
cat > "$INTERIOR" <<EOF
#!/bin/bash
cd '$REPO'
export GOOGLE_CLOUD_PROJECT='$GOOGLE_CLOUD_PROJECT'
xvfb-run -a -s '-screen 0 1280x1024x24' '$PY' llm/lotes/lote_gemini.py '$PLAN' 2>&1 | tee -a corridas/_lote_gemini/consola.log
cod=\${PIPESTATUS[0]}
echo "codigo \$cod \$(date -u +%Y-%m-%dT%H:%M:%SZ)" > corridas/_lote_gemini/FIN
echo "LOTE TERMINADO con codigo \$cod"
sync
if [ $APAGAR = 1 ]; then echo 'apagando la VM'; sudo shutdown -h now; else exec bash; fi
EOF
tmux new-session -d -s lote "bash '$REPO/$INTERIOR'"
echo "Lote lanzado en tmux (sesion 'lote'). Seguir: tmux attach -t lote. Apagado al final: $([ $APAGAR = 1 ] && echo si || echo no)"
