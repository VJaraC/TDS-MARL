#!/bin/bash
# Lanza un lote de la linea Gemini DENTRO de la VM tds-marl-vm (bitacora llm/BITACORA_GEMINI.md, G0).
# Correrlo es decision del usuario.
#
#   bash llm/lotes/lanzar_lote_vm.sh <plan.json>               lanza en tmux y APAGA la VM al terminar
#   bash llm/lotes/lanzar_lote_vm.sh <plan.json> --retomar     sigue un lote cortado desde el primer caso pendiente
#                                                              (los terminados no se repiten; uno a medias se
#                                                              descarta y se repite completo; ver lote_gemini.py)
#   ... --sin-apagar                                           (con cualquiera de los dos) no apaga al terminar
#
# Que hace:
#   1. comprueba el plan con lote_gemini.py --simular (rama, commit, arbol limpio, Java de base_p2, plantilla v4,
#      Gemini responde, DISPLAY, psutil); si algo falla NO lanza (y no apaga);
#   2. abre la sesion tmux "lote" con el lote corriendo bajo Xvfb (Java necesita DISPLAY) y el Python de
#      ~/venv-gemini (google-genai + psutil); la salida queda en corridas/_lote_gemini/consola.log;
#   3. antes del lote DETIENE y DESHABILITA apt-daily.timer, apt-daily-upgrade.timer y unattended-upgrades
#      (actualizaciones automaticas: CPU y disco intermitentes, G0). Si apt-daily o apt-daily-upgrade ya
#      estaban corriendo, espera a que terminen (no se cortan a medias); tras 20 min sin terminar, no lanza;
#   4. el lote valida cada corrida: una NO VALIDA se anota y el lote sigue; ante una falla de infraestructura
#      o de control se DETIENE (codigo != 0); durante todo el lote se
#      registra la CPU cada 30 s (steal incluido) en corridas/_lote_gemini/cpu_vmstat.log y cpu_mpstat.log;
#   5. al terminar, bien o mal: detiene el registro de CPU, escribe corridas/_lote_gemini/FIN (codigo y hora) y
#      llama a cerrar_lote_vm.sh, que EN ESTE ORDEN (G3): a. empaqueta el lote en
#      ~/resultados_lote/lote_gemini_<vm>_<fecha>.tgz con su SHA-256 al lado; b. (sin subida a Cloud Storage:
#      no hay bucket con permiso); c. REACTIVA (enable --now) los tres; d. sudo shutdown -h now (salvo
#      --sin-apagar). Todo queda en consola.log.
# Seguir el lote:  tmux attach -t lote   (salir sin cortarlo: Ctrl-b d)
# Pausar:          touch corridas/_lote_gemini/PAUSAR   (termina el caso en curso; luego se apaga igual)
# Estado:          corridas/_lote_gemini/estado_lote.csv (una fila por caso terminado) y EN_CURSO.json
set -euo pipefail
PLAN="${1:?uso: lanzar_lote_vm.sh <plan.json> [--retomar] [--sin-apagar]}"
shift
APAGAR=1; RETOMAR=""
for a in "$@"; do
  case "$a" in
    --sin-apagar) APAGAR=0 ;;
    --retomar) RETOMAR="--retomar" ;;
    *) echo "opcion desconocida: $a"; exit 1 ;;
  esac
done
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$HOME/venv-gemini/bin/python"
export GOOGLE_CLOUD_PROJECT="project-b8a98070-a144-4d83-80f"
cd "$REPO"
[ -x "$PY" ] || { echo "falta $PY"; exit 1; }
tmux has-session -t lote 2>/dev/null && { echo "ya existe la sesion tmux 'lote'"; exit 1; }
PLAN="$(realpath "$PLAN")"
echo "== comprobacion previa (no corre nada)"
xvfb-run -a "$PY" llm/lotes/lote_gemini.py "$PLAN" --simular $RETOMAR || { echo "NO SE LANZA (ver arriba)"; exit 4; }
mkdir -p corridas/_lote_gemini
rm -f corridas/_lote_gemini/FIN
INTERIOR=corridas/_lote_gemini/interior.sh
cat > "$INTERIOR" <<EOF
#!/bin/bash
cd '$REPO'
export GOOGLE_CLOUD_PROJECT='$GOOGLE_CLOUD_PROJECT'
CONSOLA=corridas/_lote_gemini/consola.log
UNIDADES="apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service"
nota() { echo "\$(date '+%Y-%m-%d %H:%M:%S') [lanzador] \$*" | tee -a "\$CONSOLA"; }
# CPU de la VM durante todo el lote, cada 30 s: vmstat (columna st = steal, % del tiempo) y, si esta, mpstat
# (%steal). Hora de la VM en UTC.
export TZ=UTC
stdbuf -oL vmstat -n -t 30 >> corridas/_lote_gemini/cpu_vmstat.log 2>&1 &
PID_VMSTAT=\$!
PID_MPSTAT=
if command -v mpstat >/dev/null; then stdbuf -oL mpstat 30 >> corridas/_lote_gemini/cpu_mpstat.log 2>&1 & PID_MPSTAT=\$!; fi
nota "registro de CPU (steal) cada 30 s: cpu_vmstat.log (pid \$PID_VMSTAT)\${PID_MPSTAT:+ y cpu_mpstat.log (pid \$PID_MPSTAT)}"
nota "deteniendo y deshabilitando: \$UNIDADES"
sudo systemctl stop \$UNIDADES
sudo systemctl disable \$UNIDADES 2>&1 | tee -a "\$CONSOLA"
espera=0
while systemctl is-active --quiet apt-daily.service || systemctl is-active --quiet apt-daily-upgrade.service; do
  [ \$espera -ge 1200 ] && break
  nota "apt-daily(-upgrade).service en curso: se espera a que termine (\$espera s)"; sleep 30; espera=\$((espera + 30))
done
if systemctl is-active --quiet apt-daily.service || systemctl is-active --quiet apt-daily-upgrade.service; then
  nota "apt sigue corriendo tras 20 min: NO se lanza el lote"; cod=5
else
  nota "estado: \$(systemctl is-enabled \$UNIDADES | tr '\n' ' ')(esperado: disabled x3)"
  xvfb-run -a -s '-screen 0 1280x1024x24' '$PY' llm/lotes/lote_gemini.py '$PLAN' $RETOMAR 2>&1 | tee -a "\$CONSOLA"
  cod=\${PIPESTATUS[0]}
fi
kill \$PID_VMSTAT \$PID_MPSTAT 2>/dev/null
nota "registro de CPU detenido"
echo "codigo \$cod \$(date -u +%Y-%m-%dT%H:%M:%SZ)" > corridas/_lote_gemini/FIN
nota "LOTE TERMINADO con codigo \$cod"
sync
# a. paquete + SHA-256, b. (sin Cloud Storage), c. reactivar actualizaciones, d. apagar
bash llm/lotes/cerrar_lote_vm.sh '$PLAN' $([ $APAGAR = 1 ] || echo --sin-apagar)
# respaldo si el cierre no llego a apagar: reactivar y apagar igual
if [ $APAGAR = 1 ]; then sleep 60; sudo systemctl enable --now \$UNIDADES; sudo shutdown -h now; else exec bash; fi
EOF
tmux new-session -d -s lote "bash '$REPO/$INTERIOR'"
echo "Lote lanzado en tmux (sesion 'lote'). Seguir: tmux attach -t lote. Apagado al final: $([ $APAGAR = 1 ] && echo si || echo no)"
