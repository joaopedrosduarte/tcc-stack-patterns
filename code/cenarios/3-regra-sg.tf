# Cenario 3 — acrescentar uma regra de security group aos nos.
#
# 192.0.2.0/24 e o TEST-NET-1 (RFC 5737), reservado para documentacao: a regra
# nao libera trafego real.
resource "aws_security_group_rule" "cenario_https_teste" {
  description       = "Cenario 3 do experimento"
  type              = "ingress"
  from_port         = 443
  to_port           = 443
  protocol          = "tcp"
  cidr_blocks       = ["192.0.2.0/24"]
  security_group_id = aws_security_group.eks_node_sg.id
}
