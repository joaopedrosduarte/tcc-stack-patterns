# ---------------------------------------------------------------------------
# Derivado automaticamente de b-micro-stack/vpc/vpc-cost-saving.tf
# por tools/build_variants.py — nao editar a mao.
#
# Origem: https://github.com/SrivenkateswaraReddy/aws-modules-eks (MIT)
#         commit 35950a75688e9eb2952589868b5cdb66d6608877
# ---------------------------------------------------------------------------

resource "aws_vpc" "main" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "eks-cost-optimized-vpc"
  }
}

resource "aws_internet_gateway" "igw" {
  vpc_id = aws_vpc.main.id

  tags = {
    Name = "eks-igw"
  }
}

resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.main.id
  cidr_block              = "10.0.${count.index + 1}.0/24"
  availability_zone       = element(["us-east-2a", "us-east-2b"], count.index)
  map_public_ip_on_launch = true

  tags = {
    Name                     = "eks-public-subnet-${count.index + 1}"
    "kubernetes.io/role/elb" = "1"
  }
}

resource "aws_subnet" "private" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.0.${count.index + 11}.0/24"
  availability_zone = element(["us-east-2a", "us-east-2b"], count.index)

  tags = {
    Name                              = "eks-private-subnet-${count.index + 1}"
    "kubernetes.io/role/internal-elb" = "1"
  }
}

# NAT instance to replace expensive NAT Gateway
resource "aws_security_group" "nat_sg" {
  name        = "nat-sg"
  description = "Allow NAT traffic"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["10.0.0.0/16"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_eip" "nat_eip" {
  domain = "vpc"
}

resource "aws_instance" "nat" {
  ami                         = data.aws_ami.nat.id # Amazon Linux 2 NAT AMI (make sure it's updated)
  instance_type               = "t3.nano"
  subnet_id                   = aws_subnet.public[0].id
  source_dest_check           = false
  vpc_security_group_ids      = [aws_security_group.nat_sg.id]
  associate_public_ip_address = true

  tags = {
    Name = "nat-instance"
  }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.igw.id
  }

  tags = {
    Name = "eks-public-rt"
  }
}

resource "aws_route_table" "private" {
  vpc_id = aws_vpc.main.id

  route {
    cidr_block           = "0.0.0.0/0"
    network_interface_id = aws_instance.nat.primary_network_interface_id
  }

  tags = {
    Name = "eks-private-rt"
  }
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table_association" "private" {
  count          = 2
  subnet_id      = aws_subnet.private[count.index].id
  route_table_id = aws_route_table.private.id
}

data "aws_ami" "nat" {
  owners             = ["amazon"]
  include_deprecated = true

  filter {
    name   = "name"
    values = ["amzn-ami-vpc-nat-2018.03.0.20231218.0-x86_64-ebs"]
  }
}
