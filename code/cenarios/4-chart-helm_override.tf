# Cenario 4 — bump de minor do chart do AWS Load Balancer Controller
# (1.13.2 -> 1.14.1). A policy IAM e identica nas duas versoes.
#
# A atualizacao de CRDs que a v2.14 recomenda nao e feita: e externa ao
# Terraform e nenhuma funcionalidade nova e usada. Nao rodar `kubectl apply`
# das CRDs durante a coleta, ou a comparacao entre variantes fica enviesada.
resource "helm_release" "aws_load_balancer_controller" {
  version = "1.14.1"
}
