# ---------------------------------------------------------------------------
# Derivado automaticamente de b-micro-stack/*/outputs.tf
# por tools/build_variants.py — nao editar a mao.
#
# Origem: https://github.com/SrivenkateswaraReddy/aws-modules-eks (MIT)
#         commit 35950a75688e9eb2952589868b5cdb66d6608877
# ---------------------------------------------------------------------------

output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.main.id
}

output "public_subnet_ids" {
  description = "IDs of the public subnets"
  value       = aws_subnet.public[*].id
}

output "private_subnet_ids" {
  description = "IDs of the private subnets"
  value       = aws_subnet.private[*].id
}

output "internet_gateway_id" {
  description = "ID of the Internet Gateway"
  value       = aws_internet_gateway.igw.id
}

output "nat_instance_id" {
  description = "ID of the NAT instance"
  value       = aws_instance.nat.id
}

output "nat_instance_eni" {
  description = "Primary network interface ID of the NAT instance"
  value       = aws_instance.nat.primary_network_interface_id
}

output "public_route_table_id" {
  description = "ID of the public route table"
  value       = aws_route_table.public.id
}

output "private_route_table_id" {
  description = "ID of the private route table"
  value       = aws_route_table.private.id
}

output "vpc_cidr_block" {
  description = "The CIDR block of the VPC"
  value       = aws_vpc.main.cidr_block
}

output "eks_cluster_role_arn" {
  description = "The ARN of the EKS Cluster IAM role"
  value       = aws_iam_role.eks_cluster_role.arn
}

output "eks_cluster_role_name" {
  description = "The name of the EKS Cluster IAM role"
  value       = aws_iam_role.eks_cluster_role.name
}

output "eks_cluster_policy_attachment_id" {
  description = "The ID of the policy attachment for the EKS Cluster role"
  value       = aws_iam_role_policy_attachment.eks_cluster_policy.id
}

output "eks_node_role_arn" {
  description = "The ARN of the EKS Node IAM role"
  value       = aws_iam_role.eks_node_role.arn
}

output "eks_node_role_name" {
  description = "The name of the EKS Node IAM role"
  value       = aws_iam_role.eks_node_role.name
}

output "node_worker_policy_attachment_id" {
  description = "The ID of the policy attachment for the EKS Node role (Worker Policy)"
  value       = aws_iam_role_policy_attachment.eks_worker_node_policy.id
}

output "node_cni_policy_attachment_id" {
  description = "The ID of the policy attachment for the EKS Node role (CNI Policy)"
  value       = aws_iam_role_policy_attachment.eks_cni_policy.id
}

output "node_ecr_policy_attachment_id" {
  description = "The ID of the policy attachment for the EKS Node role (ECR ReadOnly Policy)"
  value       = aws_iam_role_policy_attachment.eks_container_registry_policy.id
}

output "eks_block_storage_policy_attachment_id" {
  description = "The ID of the policy attachment for the EKS Cluster role (Block Storage Policy)"
  value       = aws_iam_role_policy_attachment.eks_block_storage_policy.id
}

output "eks_compute_policy_attachment_id" {
  description = "The ID of the policy attachment for the EKS Cluster role (Compute Policy)"
  value       = aws_iam_role_policy_attachment.eks_compute_policy.id
}

output "eks_load_balancing_policy_attachment_id" {
  description = "The ID of the policy attachment for the EKS Cluster role (Load Balancing Policy)"
  value       = aws_iam_role_policy_attachment.eks_load_balancing_policy.id
}

output "eks_networking_policy_attachment_id" {
  description = "The ID of the policy attachment for the EKS Cluster role (Networking Policy)"
  value       = aws_iam_role_policy_attachment.eks_networking_policy.id
}


# Outputs
output "cluster_name" {
  description = "EKS cluster Name"
  value       = aws_eks_cluster.dev_eks_cluster.name
}
output "cluster_id" {
  description = "EKS cluster ID"
  value       = aws_eks_cluster.dev_eks_cluster.id
}

output "cluster_arn" {
  description = "EKS cluster ARN"
  value       = aws_eks_cluster.dev_eks_cluster.arn
}

output "cluster_endpoint" {
  description = "EKS cluster endpoint"
  value       = aws_eks_cluster.dev_eks_cluster.endpoint
}

output "cluster_version" {
  description = "EKS cluster Kubernetes version"
  value       = aws_eks_cluster.dev_eks_cluster.version
}

output "cluster_security_group_id" {
  description = "Security group ID attached to the EKS cluster"
  value       = aws_security_group.eks_cluster_sg.id
}

output "node_security_group_id" {
  description = "Security group ID attached to the EKS nodes"
  value       = aws_security_group.eks_node_sg.id
}

output "oidc_issuer_url" {
  description = "The URL on the EKS cluster OIDC Issuer"
  value       = aws_eks_cluster.dev_eks_cluster.identity[0].oidc[0].issuer
}

output "oidc_provider_arn" {
  description = "The ARN of the OIDC Provider for EKS"
  value       = aws_iam_openid_connect_provider.eks_oidc.arn
}

output "cluster_certificate_authority_data" {
  description = "Base64 encoded certificate data required to communicate with the cluster"
  value       = aws_eks_cluster.dev_eks_cluster.certificate_authority[0].data
}

output "node_groups" {
  description = "EKS node groups"
  value       = aws_eks_node_group.spot[*].node_group_name
}

# output "node_groups" {
#   description = "EKS node groups"
#   value       = aws_eks_node_group.main[*].node_group_name
# }

#0 odic endpoints
# output "cluster_oidc_provider_arn" {
#   description = "OIDC provider ARN for the EKS cluster"
#   value       = aws_iam_openid_connect_provider.oidc.arn
# }

# output "cluster_oidc_issuer_url" {
#   description = "OIDC issuer URL for the EKS cluster"
#   value       = aws_iam_openid_connect_provider.oidc.url
# }

# outputs.tf
output "alb_dns_name" {
  description = "DNS name of the ALB"
  value       = "Check AWS Console for ALB DNS name or run: kubectl get ingress nginx-alb-ingress -n ingress-nginx"
}

output "nginx_controller_service" {
  description = "NGINX Ingress Controller service details"
  value       = "kubectl get svc -n ingress-nginx"
}

output "load_balancer_controller_status" {
  description = "AWS Load Balancer Controller status"
  value       = "kubectl get deployment -n kube-system aws-load-balancer-controller"
}

output "demo_app_url" {
  description = "Demo application URL"
  value       = var.domain_name != "" ? "https://${var.domain_name}/demo" : "Access via ALB DNS name + /demo"
}

output "kubectl_commands" {
  description = "Useful kubectl commands"
  value = {
    "check_alb_ingress"    = "kubectl get ingress nginx-alb-ingress -n ingress-nginx"
    "check_nginx_pods"     = "kubectl get pods -n ingress-nginx"
    "check_alb_controller" = "kubectl get pods -n kube-system -l app.kubernetes.io/name=aws-load-balancer-controller"
    "get_alb_address"      = "kubectl get ingress nginx-alb-ingress -n ingress-nginx -o jsonpath='{.status.loadBalancer.ingress[0].hostname}'"
  }
}