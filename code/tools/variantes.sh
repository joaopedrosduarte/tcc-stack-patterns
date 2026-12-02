# Definicoes comuns a run_variant.sh e run_scenario.sh. Usar com `source`.
#
# Espera, ja definidas: TFVARS e, fora do modo offline, TF_STATE_BUCKET e
# AWS_REGION.

# raizes <variante> — preenche ROOTS com "raiz:chave-do-state", em ordem de
# dependencia.
raizes() {
  case "$1" in
    a) ROOTS=(
         "a-monolithic-stack:variante-a/terraform.tfstate"
       ) ;;
    b) ROOTS=(
         "b-micro-stack/vpc:modules/vpc/terraform.tfstate"
         "b-micro-stack/iam:modules/iam/terraform.tfstate"
         "b-micro-stack/eks:modules/eks/terraform.tfstate"
         "b-micro-stack/helm:modules/helm/terraform.tfstate"
       ) ;;
    *) return 1 ;;
  esac
}

# tf_init <raiz> <chave> [offline]
tf_init() {
  if [[ "${3:-}" == "offline" ]]; then
    ( cd "$1" && terraform init -backend=false -input=false -no-color >/dev/null )
  else
    ( cd "$1" && terraform init -input=false -no-color -reconfigure \
        -backend-config="bucket=$TF_STATE_BUCKET" \
        -backend-config="key=$2" \
        -backend-config="region=$AWS_REGION" >/dev/null )
  fi
}

# tf_args <raiz> — preenche ARGS com os argumentos comuns de plan/apply.
tf_args() {
  ARGS=(-no-color -input=false)
  [[ -f "$1/variables/${TFVARS}.tfvars" ]] && ARGS+=(-var-file="variables/${TFVARS}.tfvars")
  if grep -qs 'variable "state_bucket"' "$1"/*.tf; then
    ARGS+=(-var="state_bucket=${TF_STATE_BUCKET:-}")
  fi
  return 0
}

# agora — epoch em segundos com milissegundos (o bash 3.2 do macOS nao tem
# EPOCHREALTIME, e o `date` do macOS nao tem %N).
agora() { perl -MTime::HiRes=time -e 'printf "%.3f\n", time'; }
