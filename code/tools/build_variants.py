#!/usr/bin/env python3
"""
Deriva a variante monolitica a partir do baseline `b-micro-stack/`.

O baseline e o artefato publicado por S. R. Reddy (repositorio citado como
referencia [20] em Sankiti et al., ICCA 2025), clonado sem modificacoes.
A variante A e obtida dele por *fusao* de root modules, preservando o
conjunto de recursos. A unica variavel que muda e o padrao de stack:

    A  monolithic-stack  1 root module    (antipadrao, Morris p.56)
    B  micro-stack       4 root modules   (baseline, Morris p.62)

Ao fundir, cada `data.terraform_remote_state.X.outputs.Y` deixa de existir e
vira referencia direta ao recurso. O mapa REMOTE_STATE_REFS abaixo documenta
exatamente esses pontos de integracao — ele e, em si, a medida de acoplamento
entre stacks do baseline.

Uso:  python3 build_variants.py
"""

import pathlib
import re
import shutil

CODE = pathlib.Path(__file__).resolve().parent.parent
BASE = CODE / "b-micro-stack"

# A conta do experimento so opera em us-east-2: contas criadas pelo novo
# cadastro da AWS ficam presas a uma regiao (correcao 5 em patch_baseline).
REGION = "us-east-2"

# AMI de NAT da Amazon, fixada por nome (correcao 6 em patch_baseline). E a
# ultima publicada; a familia esta depreciada desde 2024, mas continua
# lancavel e e a mesma que o baseline pretendia usar.
NAT_AMI_NAME = "amzn-ami-vpc-nat-2018.03.0.20231218.0-x86_64-ebs"

# Pontos de integracao entre stacks no baseline.
# Cada entrada: referencia via remote state -> referencia direta no monolito.
REMOTE_STATE_REFS = {
    # consumidos por eks/
    "data.terraform_remote_state.iam.outputs.eks_cluster_role_arn":
        "aws_iam_role.eks_cluster_role.arn",
    "data.terraform_remote_state.iam.outputs.eks_node_role_arn":
        "aws_iam_role.eks_node_role.arn",
    "data.terraform_remote_state.vpc.outputs.private_subnet_ids":
        "aws_subnet.private[*].id",
    "data.terraform_remote_state.vpc.outputs.vpc_id":
        "aws_vpc.main.id",
    # consumidos por helm/
    "data.terraform_remote_state.eks.outputs.cluster_name":
        "aws_eks_cluster.dev_eks_cluster.name",
    "data.terraform_remote_state.eks.outputs.cluster_endpoint":
        "aws_eks_cluster.dev_eks_cluster.endpoint",
    "data.terraform_remote_state.eks.outputs.cluster_certificate_authority_data":
        "aws_eks_cluster.dev_eks_cluster.certificate_authority[0].data",
    "data.terraform_remote_state.eks.outputs.oidc_provider_arn":
        "aws_iam_openid_connect_provider.eks_oidc.arn",
    "data.terraform_remote_state.eks.outputs.oidc_issuer_url":
        "aws_eks_cluster.dev_eks_cluster.identity[0].oidc[0].issuer",
    "data.terraform_remote_state.vpc.outputs.public_subnet_ids":
        "aws_subnet.public[*].id",
}

HEADER = """# ---------------------------------------------------------------------------
# Derivado automaticamente de b-micro-stack/{origem}
# por tools/build_variants.py — nao editar a mao.
#
# Origem: https://github.com/SrivenkateswaraReddy/aws-modules-eks (MIT)
#         commit 35950a75688e9eb2952589868b5cdb66d6608877
# ---------------------------------------------------------------------------

"""


def deref(text: str) -> str:
    """Troca referencias via remote state por referencias diretas."""
    for remote, direct in REMOTE_STATE_REFS.items():
        text = text.replace(remote, direct)
    return text


def strip_data_blocks(text: str, kind: str, name: str = '[^"]+') -> str:
    """Remove os blocos `data "<kind>" "<name>" { ... }`."""
    out, i = [], 0
    pattern = re.compile(rf'^data\s+"{kind}"\s+"{name}"\s*\{{', re.M)
    while True:
        m = pattern.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i:m.start()])
        depth, j = 0, m.end() - 1
        while j < len(text):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    j += 1
                    break
            j += 1
        i = j
    return "".join(out)


def read(rel: str) -> str:
    return (BASE / rel).read_text()


def emit(target: pathlib.Path, name: str, origem: str, body: str) -> None:
    target.mkdir(parents=True, exist_ok=True)
    (target / name).write_text(HEADER.format(origem=origem) + body.lstrip("\n"))


# ---------------------------------------------------------------------------
# Blocos do baseline reaproveitados pela variante A
#
# IMPORTANTE: estes valores sao carregados por load(), chamado DEPOIS de
# patch_baseline(). Ler os arquivos no nivel do modulo tornaria a derivacao
# dependente de o baseline ja ter sido corrigido ou nao, e a segunda execucao
# produziria resultado diferente da primeira.
# ---------------------------------------------------------------------------

RE_VAR_HEAD = re.compile(r'^variable\s+"([^"]+)"\s*\{', re.M)


def merge_variables(*parts: str, drop: tuple[str, ...] = ()) -> str:
    """Concatena arquivos de variaveis mantendo so a PRIMEIRA declaracao de
    cada nome.

    `tags` e declarada em vpc/, iam/ e eks/, e `state_bucket` em eks/ e helm/
    depois do patch. A deduplicacao acontece aqui, na fusao, e nao na leitura,
    para que uma variante futura que funda so parte das raizes receba as
    declaracoes de que precisa.
    """
    seen: set[str] = set()
    out: list[str] = []
    for text in parts:
        pos = 0
        while True:
            m = RE_VAR_HEAD.search(text, pos)
            if not m:
                out.append(text[pos:])
                break
            out.append(text[pos:m.start()])
            depth, j = 0, m.end() - 1
            while j < len(text):
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        j += 1
                        break
                j += 1
            bloco, nome = text[m.start():j], m.group(1)
            if nome not in seen and nome not in drop:
                seen.add(nome)
                out.append(bloco)
            pos = j
        out.append("\n")
    return "".join(out)


S: dict = {}


def load() -> None:
    """Carrega o baseline ja corrigido para dentro de S, sem deduplicar."""
    S.update(
        VPC_BODY=read("vpc/vpc-cost-saving.tf"),
        IAM_BODY=read("iam/main.tf"),
        EKS_BODY=deref(read("eks/main.tf")),
        HELM_BODY=deref(read("helm/alb-nginx.tf")),
        # Alem dos remote states, sai o data source que le o provedor OIDC.
        # Ele nao e referenciado em lugar nenhum; no baseline funciona porque
        # a raiz helm roda depois da eks, que cria o provedor. Numa raiz unica
        # nao ha essa ordem: o Terraform le o data source em paralelo com a
        # criacao do provedor e o apply falha com "not found".
        HELM_DATA=deref(strip_data_blocks(
            strip_data_blocks(read("helm/data.tf"), "terraform_remote_state"),
            "aws_iam_openid_connect_provider", "eks")),
        VPC_VARS=read("vpc/variables.tf"),
        IAM_VARS=read("iam/variables.tf"),
        EKS_VARS=read("eks/variables.tf"),
        HELM_VARS=read("helm/variables.tf"),
        VPC_OUT=read("vpc/vpc-cost-saving-outputs.tf"),
        IAM_OUT=read("iam/outputs.tf"),
        EKS_OUT=read("eks/outputs.tf"),
        HELM_OUT=read("helm/output.tf"),
    )

PROVIDERS_MERGED = '''terraform {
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
  region = "%s"
}
''' % REGION

# Numa raiz unica os providers kubernetes/helm precisam ser configurados a
# partir do proprio cluster criado nesta mesma raiz. Isso e exatamente a
# fragilidade que o antipadrao Monolithic Stack expoe, e esta documentada no
# README — nao e um defeito da transformacao.
K8S_PROVIDERS_INLINE = '''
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
'''


def build_a() -> None:
    """Variante A — Monolithic Stack: tudo numa unica raiz.

    Sem nenhum `terraform_remote_state`, logo sem `state_bucket`.
    """
    t = CODE / "a-monolithic-stack"
    if t.exists():
        shutil.rmtree(t)
    emit(t, "providers.tf", "*/providers.tf", PROVIDERS_MERGED + K8S_PROVIDERS_INLINE)
    emit(t, "vpc.tf", "vpc/vpc-cost-saving.tf", S["VPC_BODY"])
    emit(t, "iam.tf", "iam/main.tf", S["IAM_BODY"])
    emit(t, "eks.tf", "eks/main.tf", S["EKS_BODY"])
    emit(t, "helm.tf", "helm/alb-nginx.tf", S["HELM_BODY"])
    emit(t, "data.tf", "helm/data.tf", S["HELM_DATA"])
    # `state_bucket` so existe para alimentar blocos terraform_remote_state,
    # que nao existem no monolito — logo e descartada aqui.
    emit(t, "variables.tf", "*/variables.tf",
         merge_variables(S["VPC_VARS"], S["IAM_VARS"], S["EKS_VARS"], S["HELM_VARS"],
                         drop=("state_bucket",)))
    emit(t, "outputs.tf", "*/outputs.tf",
         S["VPC_OUT"] + "\n" + S["IAM_OUT"] + "\n" + S["EKS_OUT"] + "\n" + S["HELM_OUT"])
    shutil.copy(BASE / "eks/userdata.sh", t / "userdata.sh")
    (t / "variables").mkdir(exist_ok=True)
    shutil.copy(BASE / "eks/variables/dev.tfvars", t / "variables/dev.tfvars")


POLICY = CODE / "vendor" / "aws_lb_controller_policy.json"


def patch_baseline() -> list[str]:
    """Duas correcoes minimas sem as quais o artefato publicado nao valida.

    Ambas sao desvios declarados em relacao ao repositorio original e estao
    registradas no README. Nenhuma delas altera o conjunto de recursos, logo
    nenhuma afeta a comparacao entre as variantes.
    """
    done = []

    # (1) o repositorio referencia aws_lb_controller_policy.json mas nao o
    #     versiona. Usamos a policy canonica publicada pela AWS.
    #     A causa raiz e o proprio .gitignore do baseline: a linha `*.json`
    #     engole o arquivo, entao ele nunca foi versionado. Alem de copiar a
    #     policy, abrimos excecao para ela — sem isso o arquivo some de novo
    #     no proximo clone e o `validate` quebra so na CI.
    dest = BASE / "helm" / "aws_lb_controller_policy.json"
    if not dest.exists():
        shutil.copy(POLICY, dest)
        done.append("helm/aws_lb_controller_policy.json adicionado (ausente no original)")

    gi = BASE / "helm" / ".gitignore"
    gsrc = gi.read_text()
    if "!aws_lb_controller_policy.json" not in gsrc:
        gi.write_text(gsrc.rstrip("\n") + "\n!aws_lb_controller_policy.json\n")
        done.append("helm/.gitignore: excecao para a policy (a linha `*.json` a engolia)")

    # (2) `helm >= 2.9` resolve para a serie 3.x, que trocou o bloco
    #     `kubernetes { }` pelo atributo `kubernetes = { }`. O codigo usa a
    #     sintaxe antiga, entao o provider e fixado na serie 2.
    prov = BASE / "helm" / "providers.tf"
    src = prov.read_text()
    if 'version = ">= 2.9"' in src:
        prov.write_text(src.replace('version = ">= 2.9"', 'version = "~> 2.17"'))
        done.append("helm/providers.tf: provider helm fixado em ~> 2.17")

    # (3) o bucket de state do autor original esta fixo no codigo dentro dos
    #     blocos terraform_remote_state. Vira variavel para o experimento
    #     poder rodar em outra conta. As chaves (`modules/<x>/...`) sao
    #     preservadas como no original.
    BUCKET_LIT = '"my-aws-terraform-s3-backend-vicky"'
    VAR_DECL = ('variable "state_bucket" {\n'
                '  description = "Bucket S3 onde ficam os states dos demais stacks"\n'
                '  type        = string\n'
                '}\n\n')
    for mod in ("eks", "helm"):
        data_f = BASE / mod / "data.tf"
        src = data_f.read_text()
        if BUCKET_LIT in src:
            data_f.write_text(src.replace(BUCKET_LIT, "var.state_bucket"))
            vars_f = BASE / mod / "variables.tf"
            vsrc = vars_f.read_text()
            if 'variable "state_bucket"' not in vsrc:
                vars_f.write_text(VAR_DECL + vsrc)
            done.append(f"{mod}/: bucket de state parametrizado em var.state_bucket")

    # (4) o tfvars traz um ARN de certificado ACM da conta do autor original.
    #     O codigo ja trata `certificate_arn == ""`, entao esvaziar e o
    #     comportamento neutro.
    tfvars = BASE / "helm" / "variables" / "dev.tfvars"
    tsrc = tfvars.read_text()
    if "arn:aws:acm:" in tsrc:
        tfvars.write_text(re.sub(r'certificate_arn\s*=\s*"arn:aws:acm:[^"]*"',
                                 'certificate_arn = ""', tsrc))
        done.append("helm/variables/dev.tfvars: ARN de certificado ACM de terceiro removido")

    # (5) a regiao us-east-1 esta fixa em providers, remote states, nomes de
    #     AZ e defaults de variavel. A conta do experimento so opera em
    #     REGION, entao toda ocorrencia e trocada.
    for tf in sorted(BASE.glob("*/*.tf")):
        src = tf.read_text()
        if "us-east-1" in src:
            tf.write_text(src.replace("us-east-1", REGION))
            done.append(f"{tf.relative_to(BASE)}: regiao us-east-1 -> {REGION}")

    # (6) a instancia NAT usa um ID de AMI fixo, que so existe numa regiao
    #     (e nao existe em us-east-2). Vira busca pela AMI de NAT da Amazon,
    #     fixada por nome para que a derivacao continue deterministica.
    nat = BASE / "vpc" / "vpc-cost-saving.tf"
    src = nat.read_text()
    AMI_LIT = 'ami                         = "ami-00a9d4a05375b2763"'
    if AMI_LIT in src:
        src = src.replace(AMI_LIT, 'ami                         = data.aws_ami.nat.id')
        src += f'''
data "aws_ami" "nat" {{
  owners             = ["amazon"]
  include_deprecated = true

  filter {{
    name   = "name"
    values = ["{NAT_AMI_NAME}"]
  }}
}}
'''
        nat.write_text(src)
        done.append("vpc/vpc-cost-saving.tf: AMI da NAT buscada por nome, nao por ID fixo")

    return done


def copy_policy_into_variants() -> None:
    shutil.copy(POLICY, CODE / "a-monolithic-stack" / "aws_lb_controller_policy.json")


if __name__ == "__main__":
    for line in patch_baseline():
        print(f"baseline corrigido: {line}")
    load()  # sempre depois de patch_baseline()
    build_a()
    copy_policy_into_variants()
    print("variante A -> a-monolithic-stack/")
    print(f"pontos de integracao eliminados na fusao: {len(REMOTE_STATE_REFS)}")
