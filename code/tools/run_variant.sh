#!/usr/bin/env bash
# Executa uma operacao Terraform sobre todas as raizes de uma variante, na
# ordem correta de dependencia, e cronometra cada etapa.
#
#   ./run_variant.sh <a|b> <validate|plan|apply|destroy>
#
# Variaveis de ambiente:
#   TF_STATE_BUCKET   bucket S3 do backend  (obrigatorio, exceto em validate)
#   AWS_REGION        regiao                (default: us-east-2)
#   TFVARS            nome do tfvars        (default: dev)
#   MEDICOES          arquivo TSV de saida  (default: medicoes/<variante>.tsv)
#
# `validate` nao usa backend nem credenciais: roda em qualquer lugar.

set -euo pipefail

VARIANTE="${1:-}"
ACAO="${2:-validate}"
AWS_REGION="${AWS_REGION:-us-east-2}"
TFVARS="${TFVARS:-dev}"

CODE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$CODE_DIR"
source tools/variantes.sh

raizes "$VARIANTE" || { echo "uso: $0 <a|b> <validate|plan|apply|destroy>" >&2; exit 2; }

case "$ACAO" in
  validate|plan|apply|destroy) ;;
  *) echo "acao invalida: $ACAO" >&2; exit 2 ;;
esac

if [[ "$ACAO" != "validate" && -z "${TF_STATE_BUCKET:-}" ]]; then
  echo "TF_STATE_BUCKET nao definido — necessario para '$ACAO'" >&2
  exit 2
fi

MEDICOES="${MEDICOES:-medicoes/variante-${VARIANTE}.tsv}"
mkdir -p "$(dirname "$MEDICOES")"
if [[ ! -s "$MEDICOES" ]]; then
  printf 'timestamp\tvariante\traiz\tacao\tsegundos\tadd\tchange\tdestroy\n' > "$MEDICOES"
fi

# destroy percorre na ordem inversa
if [[ "$ACAO" == "destroy" ]]; then
  for (( i=${#ROOTS[@]}-1 ; i>=0 ; i-- )); do REV+=("${ROOTS[i]}"); done
  ROOTS=("${REV[@]}")
fi

registrar() { # raiz acao segundos add change destroy
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$VARIANTE" "$1" "$2" "$3" "$4" "$5" "$6" \
    >> "$MEDICOES"
}

echo "variante $VARIANTE — acao $ACAO — ${#ROOTS[@]} raiz(es)"
echo

for entry in "${ROOTS[@]}"; do
  ROOT="${entry%%:*}"
  KEY="${entry##*:}"
  echo "========== $ROOT"

  if [[ "$ACAO" == "validate" ]]; then tf_init "$ROOT" "$KEY" offline; else tf_init "$ROOT" "$KEY"; fi
  tf_args "$ROOT"

  case "$ACAO" in
    validate)
      INICIO=$(date +%s)
      ( cd "$ROOT" && terraform validate -no-color >/dev/null )
      registrar "$ROOT" validate "$(( $(date +%s) - INICIO ))" "" "" ""
      echo "  validate OK"
      ;;

    plan)
      INICIO=$(date +%s)
      set +e
      SAIDA="$( cd "$ROOT" && terraform plan "${ARGS[@]}" -detailed-exitcode 2>&1 )"
      RC=$?
      set -e
      FIM=$(( $(date +%s) - INICIO ))
      # rc 0 = sem mudancas, 2 = ha mudancas, 1 = erro
      if [[ $RC -eq 1 ]]; then
        echo "$SAIDA" | tail -25
        registrar "$ROOT" plan "$FIM" erro erro erro
        exit 1
      fi
      RESUMO="$(echo "$SAIDA" | grep -E '^Plan: ' | tail -1 || true)"
      ADD=$(  echo "$RESUMO" | sed -n 's/^Plan: \([0-9]*\) to add.*/\1/p')
      CHG=$(  echo "$RESUMO" | sed -n 's/.*\([0-9]*\) to change.*/\1/p')
      DEL=$(  echo "$RESUMO" | sed -n 's/.*\([0-9]*\) to destroy.*/\1/p')
      registrar "$ROOT" plan "$FIM" "${ADD:-0}" "${CHG:-0}" "${DEL:-0}"
      echo "  plan ${FIM}s — ${RESUMO:-sem mudancas}"
      ;;

    apply|destroy)
      INICIO=$(date +%s)
      # Numa raiz que tem cluster e objetos Kubernetes juntos (variante A),
      # nada no codigo obriga o Terraform a derrubar o Kubernetes antes dos
      # nos: o node group sai em paralelo, o LB Controller morre, o finalizer
      # do Ingress nunca e removido, o ALB fica orfao e o Internet Gateway nao
      # sai. No Micro Stack a raiz helm cai inteira antes da eks. Aqui a mesma
      # ordem e imposta destruindo antes so os objetos Kubernetes.
      # Sem `grep -q` abaixo: com pipefail, ele sai na primeira linha, o
      # terraform leva SIGPIPE e a condicao da falso — foi por isso que esta
      # etapa nao rodou nas coletas de 03 e 04/11.
      if [[ "$ACAO" == "destroy" ]]; then
        K8S=( $( cd "$ROOT" && terraform state list 2>/dev/null | grep -E '^(helm_release|kubernetes_)' || true ) )
        if (( ${#K8S[@]} )) && ( cd "$ROOT" && terraform state list | grep '^aws_eks_node_group\.' >/dev/null ); then
          echo "  derrubando antes os objetos Kubernetes: ${K8S[*]}"
          # Ate 3 tentativas: na coleta de 2026-11-03 a conexao com o cluster
          # caiu no meio desta etapa, e o ALB do Ingress ficou orfao de novo.
          for t in 1 2 3; do
            ( cd "$ROOT" && terraform destroy "${ARGS[@]}" -auto-approve "${K8S[@]/#/-target=}" ) && break
            echo "  tentativa $t falhou"
            (( t < 3 )) || exit 1
            sleep ${TCC_SLEEP:-30}
          done
        fi
      fi
      ( cd "$ROOT" && terraform "$ACAO" "${ARGS[@]}" -auto-approve )
      registrar "$ROOT" "$ACAO" "$(( $(date +%s) - INICIO ))" "" "" ""
      echo "  $ACAO concluido em $(( $(date +%s) - INICIO ))s"
      ;;
  esac
  echo
done

echo "medicoes gravadas em $MEDICOES"
