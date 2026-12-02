#!/usr/bin/env bash
# Coleta principal de uma variante: provisiona, roda os quatro cenarios N vezes
# e destroi — o destroy roda SEMPRE no fim, mesmo se algo falhar, para o
# cluster nunca ficar ligado cobrando.
#
#   ./run_collection.sh <a|b> <N>
#
# Ordem dos cenarios fixa (3, 1, 4, 2), a mesma nas duas variantes. As
# medicoes vao para medicoes/cenarios.tsv (via run_scenario.sh); o tempo de
# provisionamento e de destroy nao e variavel do experimento e vai para LOGDIR.
#
# Variaveis: TF_STATE_BUCKET, AWS_REGION (como em run_variant.sh), LOGDIR,
# onde ficam o log e os TSVs de apply/destroy (default: $TMPDIR/tcc-coleta),
# e para retomar uma coleta interrompida:
#   CENARIOS="2" INICIO=7 ./run_collection.sh a 6   # cenario 2, repeticoes 7-12

set -uo pipefail

VARIANTE="${1:-}"
N="${2:-}"
[[ "$VARIANTE" =~ ^[ab]$ && "$N" =~ ^[1-9][0-9]*$ ]] || { echo "uso: $0 <a|b> <N>" >&2; exit 2; }

CODE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$CODE_DIR"
LOGDIR="${LOGDIR:-${TMPDIR:-/tmp}/tcc-coleta}"
mkdir -p "$LOGDIR"
LOG="$LOGDIR/coleta-$VARIANTE.log"

log() { echo "=== $* $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$LOG"; }

log "variante $VARIANTE, N=$N, $(terraform version | head -1)"
FALHA=0
log "apply"
if MEDICOES="$LOGDIR/apply-$VARIANTE.tsv" ./tools/run_variant.sh "$VARIANTE" apply >> "$LOG" 2>&1; then
  for c in ${CENARIOS:-3 1 4 2}; do
    log "cenario $c"
    ./tools/run_scenario.sh "$VARIANTE" "$c" "$N" >> "$LOG" 2>&1 || { log "FALHOU cenario $c"; FALHA=1; break; }
  done
else
  log "FALHOU apply"; FALHA=1
fi

log "destroy"
MEDICOES="$LOGDIR/destroy-$VARIANTE.tsv" ./tools/run_variant.sh "$VARIANTE" destroy >> "$LOG" 2>&1 \
  || { log "FALHOU destroy — confira a conta, pode haver recurso cobrando"; FALHA=1; }
log "fim (falha=$FALHA)"
exit $FALHA
