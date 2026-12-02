# Cenario 1 — adicionar um node group.
#
# Copiado pelo run_scenario.sh para a raiz que contem o cluster (A: unica raiz;
# B: eks/) e removido na reversao. Role e subnets vem do node group existente,
# o que torna o arquivo identico nas duas variantes: em A elas sao referencias
# diretas e em B vem de terraform_remote_state, mas aqui isso nao aparece.
resource "aws_eks_node_group" "cenario_ondemand" {
  cluster_name    = aws_eks_cluster.dev_eks_cluster.name
  node_group_name = "cenario-ondemand"
  node_role_arn   = aws_eks_node_group.spot[0].node_role_arn
  subnet_ids      = aws_eks_node_group.spot[0].subnet_ids
  capacity_type   = "ON_DEMAND"

  scaling_config {
    desired_size = 1
    max_size     = 1
    min_size     = 1
  }

  launch_template {
    id      = aws_launch_template.eks_nodes.id
    version = aws_launch_template.eks_nodes.latest_version
  }

  tags = var.tags
}
