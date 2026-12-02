# ---------------------------------------------------------------------------
# Derivado automaticamente de b-micro-stack/*/providers.tf
# por tools/build_variants.py — nao editar a mao.
#
# Origem: https://github.com/SrivenkateswaraReddy/aws-modules-eks (MIT)
#         commit 35950a75688e9eb2952589868b5cdb66d6608877
# ---------------------------------------------------------------------------

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.94.1"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.17"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "2.37.1"
    }
    tls = {
      source  = "hashicorp/tls"
      version = "4.1.0"
    }
  }
  backend "s3" {}
}

provider "aws" {
  region = "us-east-2"
}

provider "kubernetes" {
  host                   = aws_eks_cluster.dev_eks_cluster.endpoint
  cluster_ca_certificate = base64decode(aws_eks_cluster.dev_eks_cluster.certificate_authority[0].data)
  token                  = data.aws_eks_cluster_auth.cluster.token
}

provider "helm" {
  kubernetes {
    host                   = aws_eks_cluster.dev_eks_cluster.endpoint
    cluster_ca_certificate = base64decode(aws_eks_cluster.dev_eks_cluster.certificate_authority[0].data)
    token                  = data.aws_eks_cluster_auth.cluster.token
  }
}
