# Cenario 2 — alterar o tipo de instancia dos nos (t3.medium -> t3.large).
#
# Arquivo de override do Terraform (sufixo _override.tf): sobrescreve so o
# atributo abaixo do launch template existente. A nova versao do template
# dispara a substituicao gradual dos nos do node group.
resource "aws_launch_template" "eks_nodes" {
  instance_type = "t3.large"
}
