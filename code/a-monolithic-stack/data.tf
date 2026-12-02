# ---------------------------------------------------------------------------
# Derivado automaticamente de b-micro-stack/helm/data.tf
# por tools/build_variants.py — nao editar a mao.
#
# Origem: https://github.com/SrivenkateswaraReddy/aws-modules-eks (MIT)
#         commit 35950a75688e9eb2952589868b5cdb66d6608877
# ---------------------------------------------------------------------------

data "aws_eks_cluster" "cluster" {
  name = aws_eks_cluster.dev_eks_cluster.name
}

data "aws_eks_cluster_auth" "cluster" {
  name = aws_eks_cluster.dev_eks_cluster.name
}



data "aws_caller_identity" "current" {}

data "aws_vpc" "main" {
  id = aws_vpc.main.id
}

data "aws_subnets" "public" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
  filter {
    name   = "tag:kubernetes.io/role/elb"
    values = ["1"]
  }
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
  filter {
    name   = "tag:kubernetes.io/role/internal-elb"
    values = ["1"]
  }
}
