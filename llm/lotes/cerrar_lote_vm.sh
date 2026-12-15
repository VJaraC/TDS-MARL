#!/bin/bash
# Cierre de un lote de la linea Gemini en la VM (G3, llm/BITACORA_GEMINI.md). Lo llama lanzar_lote_vm.sh al
# terminar el lote, bien o mal, EN ESTE ORDEN:
#   a. empaqueta corridas/_lote_gemini/ y las carpetas de corridas/ de los pasos del plan
#      (lote_gemini.py --listar-corridas) en ~/resultados_lote/lote_gemini_<vm>_<fecha UTC>.tgz y guarda su
#      SHA-256 junto al archivo (<tgz>.sha256, formato de sha256sum); lo comprueba (sha256sum -c y tar -tzf);
#   b. subida a Cloud Storage: NO se hace. El proyecto no tiene buckets y la cuenta de servicio de Compute solo
#      tiene roles/aiplatform.user (revisado el 15-12, G3); la copia queda en el disco de la VM;
#   c. reactiva (enable --now) las actualizaciones automaticas;
#   d. apaga la VM (sudo shutdown -h now).
# Si un paso falla se anota y se sigue con el siguiente: c y d se hacen siempre.
#
#   bash llm/lotes/cerrar_lote_vm.sh <plan.json> [--sin-apagar] [--en-seco]
#     --sin-apagar  hace a, b y c, pero no apaga
#     --en-seco     solo a (y b), sin tocar systemctl ni apagar; el .tgz se deja en ~/resultados_lote/prueba/
# Todo se anota en corridas/_lote_gemini/consola.log (salvo durante el tar) y en <tgz>.log.
PLAN="${1:?uso: cerrar_lote_vm.sh <plan.json> [--sin-apagar] [--en-seco]}"
shift
APAGAR=1; SECO=0
for a in "$@"; do
  case "$a" in
    --sin-apagar) APAGAR=0 ;;
    --en-seco) SECO=1; APAGAR=0 ;;
    *) echo "opcion desconocida: $a"; exit 1 ;;
  esac
done
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$HOME/venv-gemini/bin/python"
export GOOGLE_CLOUD_PROJECT="${GOOGLE_CLOUD_PROJECT:-project-b8a98070-a144-4d83-80f}"   # lo pide leer el plan
cd "$REPO"
UNIDADES="apt-daily.timer apt-daily-upgrade.timer unattended-upgrades.service"
CONSOLA=corridas/_lote_gemini/consola.log
VM="$(hostname -s)"
FECHA="$(date -u +%Y%m%dT%H%M%SZ)"
DESTINO="$HOME/resultados_lote"; [ $SECO = 1 ] && DESTINO="$DESTINO/prueba"
mkdir -p "$DESTINO" corridas/_lote_gemini
TGZ="$DESTINO/lote_gemini_${VM}_${FECHA}.tgz"
REG="$TGZ.log"
nota() { echo "$(date '+%Y-%m-%d %H:%M:%S') [cierre] $*" | tee -a "$REG" >> "$CONSOLA"; echo "[cierre] $*"; }

# a. paquete y SHA-256
LISTA="$DESTINO/.lista_${FECHA}"
if "$PY" llm/lotes/lote_gemini.py "$PLAN" --listar-corridas > "$LISTA" 2>> "$REG"; then
  nota "a. empaquetando corridas/_lote_gemini/ y $(wc -l < "$LISTA") carpeta(s) de corridas/ del plan en $TGZ"
  echo "corridas/_lote_gemini" >> "$LISTA"
  tar -czf "$TGZ" -T "$LISTA" 2>> "$REG"; t=$?
  if [ $t -le 1 ] && [ -s "$TGZ" ]; then
    (cd "$DESTINO" && sha256sum "$(basename "$TGZ")" > "$(basename "$TGZ").sha256")
    if (cd "$DESTINO" && sha256sum -c --quiet "$(basename "$TGZ").sha256") && n=$(tar -tzf "$TGZ" | wc -l); then
      nota "a. OK: $(du -h "$TGZ" | cut -f1), $n entradas, SHA-256 $(cut -d' ' -f1 "$TGZ.sha256") (tar codigo $t)"
    else
      nota "a. FALLA: el .tgz no pasa la comprobacion (sha256sum -c / tar -tzf)"
    fi
  else
    nota "a. FALLA: tar termino con codigo $t"
  fi
else
  nota "a. FALLA: lote_gemini.py --listar-corridas no pudo leer el plan (ver $REG)"
fi
rm -f "$LISTA"

# b. Cloud Storage
nota "b. sin subida a Cloud Storage (no hay bucket y la cuenta de servicio no puede escribir): la copia queda en $DESTINO"

if [ $SECO = 1 ]; then nota "en seco: no se tocan las actualizaciones ni se apaga"; exit 0; fi

# c. actualizaciones automaticas
nota "c. reactivando: $UNIDADES"
sudo systemctl enable --now $UNIDADES >> "$REG" 2>&1
nota "c. estado: $(systemctl is-enabled $UNIDADES | tr '\n' ' ')(esperado: enabled x3)"
sync

# d. apagado
if [ $APAGAR = 1 ]; then nota "d. apagando la VM"; sync; sudo shutdown -h now; else nota "d. sin apagar (--sin-apagar)"; fi
