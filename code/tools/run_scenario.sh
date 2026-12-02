#!/usr/bin/env bash
# Executa um cenario de mudanca N vezes sobre uma variante ja provisionada e
# cronometra o plan e o apply da mudanca e da reversao.
#
#   ./run_scenario.sh <a|b> <1|2|3|4> <repeticoes>
#   INICIO=7 ./run_scenario.sh a 2 6                # retoma: repeticoes 7 a 12
#   ./run_scenario.sh <a|b> <1|2|3|4> validate     # offline, sem credenciais
#
# Cenarios (arquivos em cenarios/):
#   1  adicionar um node group                 raiz do cluster
#   2  tipo de instancia t3.medium -> t3.large  raiz do cluster
#   3  regra de security group                 raiz do cluster
#   4  chart do LB Controller 1.13.2 -> 1.14.1  raiz do helm
#
# Cada repeticao copia o arquivo do cenario para a raiz afetada (mudanca) e
# depois o remove (reversao). Em cada fase, a raiz afetada e as que vem depois
# dela na ordem de dependencia recebem `plan -out`; so se o plano tiver
# mudancas ele e aplicado. Assim fica registrado tambem se a mudanca vazou para
# os stacks a jusante. O plano aplicado e exatamente o plano medido.
#
# Variaveis de ambiente: TF_STATE_BUCKET, AWS_REGION, TFVARS (como em
# run_variant.sh) e MEDICOES, o TSV de saida (default: medicoes/cenarios.tsv).
# Para o piloto use MEDICOES=medicoes/piloto.tsv — esses dados servem so para
# fixar N e sao descartados.

set -euo pipefail

VARIANTE="${1:-}"
CENARIO="${2:-}"
REP="${3:-}"
INICIO="${INICIO:-1}"
AWS_REGION="${AWS_REGION:-us-east-2}"
TFVARS="${TFVARS:-dev}"

CODE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$CODE_DIR"
source tools/variantes.sh

uso() { echo "uso: $0 <a|b> <1|2|3|4> <repeticoes|validate>" >&2; exit 2; }

raizes "$VARIANTE" || uso
case "$CENARIO" in
  1) ARQ="1-node-group.tf";              CAMADA=eks ;;
  2) ARQ="2-tipo-instancia_override.tf"; CAMADA=eks ;;
  3) ARQ="3-regra-sg.tf";                CAMADA=eks ;;
  4) ARQ="4-chart-helm_override.tf";     CAMADA=helm ;;
  *) uso ;;
esac
[[ "$REP" == "validate" || "$REP" =~ ^[1-9][0-9]*$ ]] || uso

# raiz afetada: em A, a unica; em B, a camada do cenario
ALVO=0
for i in "${!ROOTS[@]}"; do
  [[ "${ROOTS[i]%%:*}" == */"$CAMADA" ]] && ALVO=$i
done
ROOT_ALVO="${ROOTS[ALVO]%%:*}"
DESTINO="$ROOT_ALVO/cenario-$ARQ"

if [[ -e "$DESTINO" ]]; then
  echo "$DESTINO ja existe — sobra de uma execucao interrompida? Remova e confira o state." >&2
  exit 1
fi
PLANO="$(mktemp "${TMPDIR:-/tmp}/plano.XXXXXX")"
# o arquivo do cenario nunca pode ficar para tras no codigo da variante
trap 'rm -f "$DESTINO" "$PLANO"' EXIT

# --- validate: o cenario compila nesta variante? ---
if [[ "$REP" == "validate" ]]; then
  tf_init "$ROOT_ALVO" "" offline
  cp "cenarios/$ARQ" "$DESTINO"
  ( cd "$ROOT_ALVO" && terraform validate -no-color >/dev/null )
  echo "cenario $CENARIO OK na variante $VARIANTE ($ROOT_ALVO)"
  exit 0
fi

[[ -n "${TF_STATE_BUCKET:-}" ]] || { echo "TF_STATE_BUCKET nao definido" >&2; exit 2; }

MEDICOES="${MEDICOES:-medicoes/cenarios.tsv}"
mkdir -p "$(dirname "$MEDICOES")"
if [[ ! -s "$MEDICOES" ]]; then
  printf 'timestamp\tvariante\tcenario\trepeticao\tfase\traiz\tetapa\tsegundos\tadd\tchange\tdestroy\tafetados\n' > "$MEDICOES"
fi

registrar() { # repeticao fase raiz etapa segundos add change destroy afetados
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$VARIANTE" "$CENARIO" "$@" >> "$MEDICOES"
}

decorrido() { awk -v a="$1" -v b="$(agora)" 'BEGIN { printf "%.3f", b - a }'; }

# Contagem do plano a partir do JSON, nao do texto: substituicoes contam como
# add + destroy, como no resumo do proprio Terraform; leituras de data source
# nao contam como recurso afetado.
CONTA='[.resource_changes[]? | .change.actions] as $a
  | [ ([$a[] | select(index("create"))] | length),
      ([$a[] | select(. == ["update"])] | length),
      ([$a[] | select(index("delete"))] | length),
      ([$a[] | select(. != ["no-op"] and . != ["read"])] | length) ]
  | @tsv'

passo() { # repeticao fase
  local i raiz t0 seg add chg del afe
  for (( i=ALVO; i<${#ROOTS[@]}; i++ )); do
    raiz="${ROOTS[i]%%:*}"
    tf_args "$raiz"
    t0=$(agora)
    ( cd "$raiz" && terraform plan "${ARGS[@]}" -out="$PLANO" >/dev/null )
    seg=$(decorrido "$t0")
    read -r add chg del afe <<< "$( cd "$raiz" && terraform show -json "$PLANO" | jq -r "$CONTA" )"
    registrar "$1" "$2" "$raiz" plan "$seg" "$add" "$chg" "$del" "$afe"
    echo "  [$1 $2] $raiz: plan ${seg}s, $afe recurso(s) afetado(s)"
    if (( afe > 0 )); then
      t0=$(agora)
      ( cd "$raiz" && terraform apply -no-color -input=false "$PLANO" >/dev/null )
      seg=$(decorrido "$t0")
      registrar "$1" "$2" "$raiz" apply "$seg" "" "" "" ""
      echo "  [$1 $2] $raiz: apply ${seg}s"
    fi
  done
}

# --- estado inicial conhecido: nenhuma raiz pode ter mudanca pendente ---
echo "variante $VARIANTE — cenario $CENARIO — $REP repeticao(oes)"
for entry in "${ROOTS[@]}"; do
  raiz="${entry%%:*}"
  tf_init "$raiz" "${entry##*:}"
  tf_args "$raiz"
  set +e
  ( cd "$raiz" && terraform plan "${ARGS[@]}" -detailed-exitcode >/dev/null )
  rc=$?
  set -e
  if [[ $rc -ne 0 ]]; then
    echo "$raiz nao esta limpa (plan rc=$rc) — rode run_variant.sh $VARIANTE apply antes" >&2
    exit 1
  fi
done

for (( r=INICIO; r<INICIO+REP; r++ )); do
  cp "cenarios/$ARQ" "$DESTINO"
  passo "$r" mudanca
  rm -f "$DESTINO"
  passo "$r" reversao
done

echo "medicoes gravadas em $MEDICOES"
