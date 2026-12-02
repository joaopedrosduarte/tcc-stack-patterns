# Experimento — padrões de estruturação de stack em IaC

Duas implementações **do mesmo cluster EKS na AWS**, cada uma segundo um
padrão de stack de Morris. O conjunto de recursos é idêntico nas duas; o que
muda é em quantas raízes (root modules, cada uma com seu próprio state) esses
recursos estão distribuídos.

| Variante | Padrão | Raízes | Morris, 2ª ed. |
|---|---|---|---|
| **A** | Monolithic Stack — **antipadrão** | 1 | p. 56 |
| **B** | Micro Stack — **baseline publicado** | 4 | p. 62 |

O baseline divide a infraestrutura de **um único sistema** (o cluster) em
stacks por camada — `vpc`, `iam`, `eks`, `helm` —, o que corresponde ao Micro
Stack. A classificação é nossa: o artigo e o repositório só dizem "modular".

*Service Stack* e *Application Group Stack* ficaram de fora: ambos pressupõem
várias aplicações, e o artefato é um cluster só. Uma variante B intermediária
(2 raízes, `foundation` + `platform`) existiu até 2026-10-22 e foi removida por
ser apenas um Micro Stack de granularidade menor, não um padrão distinto — está
no histórico do git caso volte a ser útil.

## Procedência do baseline

A variante B é o repositório **`SrivenkateswaraReddy/aws-modules-eks`**,
licença MIT, clonado sem alteração de conteúdo no commit
`35950a75688e9eb2952589868b5cdb66d6608877` (2025-06-06).

Esse repositório é citado como **referência [20]** em:

> SANKITI, S. R. et al. *Infrastructure-as-Code Framework for Resilient
> Kubernetes on AWS with Terraform*. In: 2025 International Conference on
> Computer and Applications (ICCA). IEEE, 2025.
> DOI: `10.1109/ICCA66035.2025.11430863`

⚠️ Ele **não é declarado como pacote de replicação** pelos autores — é uma
referência bibliográfica comum. E não cobre o artigo inteiro: KMS, WAF e
ArgoCD estão presentes, mas Route 53, multi-região e snapshots EBS não, ou
seja, toda a seção de *disaster recovery* do artigo (de onde sai o RTO de 6
min) não tem código correspondente.

## Como as variantes foram derivadas

A é obtida de B por **fusão** de raízes, nunca por reescrita. A fusão é
feita pelo script `tools/build_variants.py`, que é determinístico e
re-executável:

```bash
python3 tools/build_variants.py     # regenera A a partir de B
python3 tools/measure_structure.py  # métricas estruturais, offline
```

Ao fundir as raízes, cada `data.terraform_remote_state.X.outputs.Y`
desaparece e vira referência direta ao recurso. O mapa `REMOTE_STATE_REFS` no
script enumera esses **10 pontos de integração** do baseline — ele é, em si,
a medida de acoplamento entre stacks.

## Seis correções aplicadas ao baseline

Sem as duas primeiras o artefato publicado **não valida**; as outras quatro
existem para que ele rode fora da conta do autor original. Todas estão
implementadas em
`patch_baseline()` e nenhuma altera o conjunto de recursos, logo nenhuma
afeta a comparação entre as variantes.

1. **`aws_lb_controller_policy.json` estava ausente.** O código faz
   `file("${path.module}/aws_lb_controller_policy.json")`, mas o arquivo não é
   versionado no repositório original. A causa raiz é o próprio
   `helm/.gitignore` do baseline, cuja linha `*.json` engole o arquivo — ele
   nunca chegou a ser commitado. Usamos a policy canônica publicada pela AWS em
   `kubernetes-sigs/aws-load-balancer-controller`, guardada em `vendor/`, e
   abrimos exceção para ela no `.gitignore`.
2. **`helm >= 2.9` resolve para a série 3.x**, que substituiu o bloco
   `kubernetes { }` pelo atributo `kubernetes = { }`. O código usa a sintaxe
   antiga, então o provider foi fixado em `~> 2.17`.
3. **O bucket de state do autor original estava fixo no código**
   (`my-aws-terraform-s3-backend-vicky`) dentro dos blocos
   `terraform_remote_state`. Virou `var.state_bucket`. As chaves
   (`modules/<x>/terraform.tfstate`) foram preservadas como no original.
4. **O `dev.tfvars` trazia um ARN de certificado ACM da conta do autor.**
   Esvaziado — o código já trata `certificate_arn == ""` como ausência de
   TLS, então é o comportamento neutro.
5. **A região `us-east-1` estava fixa** em providers, remote states, nomes de
   AZ e defaults de variável. A conta do experimento foi criada pelo novo
   cadastro da AWS, que prende a conta a uma região (`us-east-2`) por meio de
   uma SCP gerenciada pela AWS; toda ocorrência foi trocada (`REGION` no
   script).
6. **A AMI da instância NAT era um ID fixo** (`ami-00a9d4a05375b2763`), que só
   existe numa região — em `us-east-2` ela não existe. Virou um `data
   "aws_ami"` que busca, por nome exato, a última AMI de NAT publicada pela
   Amazon (`amzn-ami-vpc-nat-2018.03.0.20231218.0-x86_64-ebs`). A família está
   depreciada desde 2024, mas continua lançável; fixar o nome mantém a
   derivação determinística. O bloco `data` entra igual nas duas variantes.

## Estado da validação

Os cinco root modules passam em `terraform validate` (Terraform v1.16.6):

```
a-monolithic-stack     OK
b-micro-stack/vpc      OK
b-micro-stack/iam      OK
b-micro-stack/eks      OK
b-micro-stack/helm     OK
```

## Primeira coleta estrutural

Medida com `tools/measure_structure.py`, sem AWS:

| Variante | Raízes | Recursos | Data | `remote_state` | Linhas | Efetivas |
|---|---|---|---|---|---|---|
| A monolithic | 1 | 43 | 8 | 0 | 1314 | 940 |
| B micro | 4 | 43 | 14 | 5 | 2033 | 1045 |

**Recursos por raiz** — o proxy mais direto de *blast radius*, já que uma raiz
é a unidade de `plan` e `apply`:

| Variante | Distribuição | Máximo sob um state |
|---|---|---|
| A | `[43]` | **43** |
| B | `[11, 11, 14, 7]` | **14** |

Os 43 recursos constantes confirmam que a variável independente está isolada:
só o padrão de stack muda.

O trade-off já aparece sem rodar nada na nuvem — do Monolithic para o Micro
Stack, o máximo de recursos sob um mesmo state cai de 43 para 14, enquanto os pontos de
integração sobem de 0 para 5 e as linhas efetivas sobem de 940 para 1045.

### TerraMetrics

As 40 métricas por bloco de Begoug, Chouchen e Ouni (ICPC 2024) vêm de
`tools/run_terrametrics.py`, que baixa o TerraMetrics fixado no commit
`dadfea4` (stilab-ets/terametrics), compila com JDK 11 e Maven baixados para um
diretório de trabalho (checksums conferidos, nada instalado no sistema) e grava
a saída bruta em `medicoes/estaticas/terrametrics/` e os agregados em
`medicoes/estaticas/terrametrics-resumo.tsv`. Duas execuções dão saída
idêntica byte a byte.

Regerada em 2026-11-09, depois das correções 5 e 6 e da remoção do
`data` OIDC na fusão: 127 blocos em A e 143 em B.

O sinal mais claro é a troca de acoplamento: as referências diretas a recursos
caem de 111 (A) para 87 (B) e as referências a data sources sobem de 4 para
29, quase todas `terraform_remote_state`. A soma das referências fica
praticamente igual (176 × 182). As médias por bloco são quase idênticas
(loc 7,40 × 7,31; McCabe 1,006 × 1,005): a diferença está na divisão do
código entre raízes, não no bloco típico. Nas colunas `avg*`, `min*` e de
entropia, a `soma` do TSV não tem significado — use `media` ou `max`.

## Observação sobre a variante A

Numa raiz única, os providers `kubernetes` e `helm` precisam ser configurados a
partir de atributos do cluster EKS criado **nessa mesma raiz**. Isso é uma
fragilidade conhecida e documentada do antipadrão — e é justamente por isso que
a prática recomenda separar a criação do cluster da instalação dos add-ons.
A variante A implementa essa configuração fielmente: a patologia faz parte do
que está sendo medido, não é defeito da transformação.

**Dependência de ordem escondida pela fronteira entre stacks.** `helm/data.tf`
declara um `data "aws_iam_openid_connect_provider"` que nenhum bloco usa. No
Micro Stack ele funciona, porque a raiz `helm` só roda depois que a `eks` criou
o provedor. No primeiro `apply` da variante A (2026-11-03), com tudo numa raiz
só, o Terraform leu esse data source em paralelo com a criação do provedor e
falhou com `not found` — depois de criar os 49 recursos. A fusão passou a
removê-lo, como já fazia com os `terraform_remote_state`. É um exemplo concreto
de acoplamento implícito: a ordem entre stacks garantia uma dependência que o
código nunca declarou.

**O mesmo vale para o `destroy`.** No primeiro `destroy` da variante A
(2026-11-03), o node group saiu em paralelo com o Ingress. Sem nós, o LB
Controller parou, o finalizer do Ingress nunca foi removido, o token do
cluster expirou (`Unauthorized`) e o ALB criado pelo controller ficou órfão,
segurando IPs públicos que impediram a remoção do Internet Gateway. Foi
preciso limpar à mão o ALB, o target group e os security groups do controller.
No Micro Stack a raiz `helm` cai inteira antes da `eks`, então isso não
acontece. `run_variant.sh` agora impõe essa ordem na variante A: derruba antes
só os objetos Kubernetes (`-target`) e depois o resto.

**Nem o Micro Stack escapa dentro de uma raiz.** No `destroy` da variante B
(2026-11-05), a raiz `helm` — que tem o Ingress, o LB Controller *e a role
IAM do controller* — apagou a role em paralelo com o Ingress. Sem permissão,
o controller não liberou o finalizer, o Ingress ficou preso e o `destroy`
parou na primeira raiz, deixando `eks`, `iam` e `vpc` no ar até a limpeza
manual. A separação em stacks impõe ordem *entre* stacks, não *dentro* deles.

## Dívidas conhecidas, herdadas do baseline

- `vpc/main.tf` tem **108 de 122 linhas comentadas** (versão com NAT Gateway,
  desativada). O que está ativo é `vpc-cost-saving.tf`, que usa uma **instância
  NAT** `t3.nano` — logo o custo/hora não é o de uma arquitetura AWS
  convencional.
- `helm/main.tf` tem **446 de 481 linhas comentadas**.
- `iam/main.tf` nomeia a role de nós com a tag `Name = "tfe_vpc"`, resquício de
  copiar e colar.
- **Todos os nós são spot.** O node group on-demand (`general`) está
  comentado em `eks/main.tf`; o único ativo é `spot`. Interrupções de
  instância spot durante a coleta podem inflar tempos de `apply` — é uma
  ameaça à validade a registrar, e um motivo a mais para medir N vezes.
- O módulo `helm/` declara `aws_iam_policy`, `aws_iam_role` e
  `aws_iam_role_policy_attachment` embora exista um stack `iam/` dedicado — a
  fronteira entre stacks vaza no artefato publicado.

As duas dívidas que impediam rodar em outra conta — o ARN de certificado ACM de
terceiro e o bucket de state fixo no código — foram resolvidas pelas correções
3 e 4 acima.

## Pipelines

Em `.github/workflows/`, na raiz do repositório:

| Workflow | Quando | Precisa de AWS |
|---|---|---|
| `iac-validate.yml` | todo push e PR que toca `code/` | **não** |
| `iac-measure.yml` | todo push e PR que toca `code/` | **não** |
| `iac-plan.yml` | manual (`workflow_dispatch`) | sim |

`iac-validate` roda `terraform fmt -check` e, em matriz pelas duas variantes,
`init -backend=false` e `validate`.

`iac-measure` faz duas coisas: verifica que **regerar A a partir de B não
produz diferença** (se produzir, o job falha — é a garantia de que o código
versionado corresponde ao script) e publica a tabela estrutural no resumo do
job, guardando-a como artefato por 90 dias.

`iac-plan` é manual e aceita variante (`a`/`b`) e operação
(`plan`/`apply`/`destroy`). Precisa dos secrets `AWS_ACCESS_KEY_ID`,
`AWS_SECRET_ACCESS_KEY` e `TF_STATE_BUCKET`. **`destroy` só executa se o campo
de confirmação repetir a letra da variante** — os recursos incluem um cluster
EKS.

Os três workflows do repositório original continuam em
`b-micro-stack/.github/workflows/`, preservados como parte do artefato. O
GitHub os ignora, porque só lê `.github/workflows/` da raiz.

### Rodando local

A lógica fica em `tools/run_variant.sh`, que os workflows apenas chamam — logo
tudo roda igual na sua máquina:

```bash
./tools/run_variant.sh b validate          # sem credenciais

export TF_STATE_BUCKET=meu-bucket-de-state
./tools/run_variant.sh b plan              # percorre vpc → iam → eks → helm
./tools/run_variant.sh b apply
./tools/run_variant.sh b destroy           # ordem inversa
```

O script percorre as raízes na ordem de dependência (invertida no `destroy`),
cronometra cada etapa e grava em `medicoes/variante-<x>.tsv` o tempo e o
resumo do plan (`add`/`change`/`destroy`) — que é o proxy de *blast radius*.

## Cenários de mudança

O que se mede não é a criação do cluster, e sim operações de manutenção sobre
ele já provisionado. Cada cenário é um arquivo em `cenarios/` que
`tools/run_scenario.sh` copia para a raiz afetada (mudança) e depois remove
(reversão) — o código das variantes nunca é editado.

| # | Cenário | Arquivo | Raiz em A | Raiz em B |
|---|---|---|---|---|
| 1 | Adicionar um node group on-demand de 1 nó | `1-node-group.tf` | única | `eks` |
| 2 | Tipo de instância t3.medium → t3.large | `2-tipo-instancia_override.tf` | única | `eks` |
| 3 | Regra de SG (443 a partir de 192.0.2.0/24, TEST-NET-1) | `3-regra-sg.tf` | única | `eks` |
| 4 | Chart do LB Controller 1.13.2 → 1.14.1 | `4-chart-helm_override.tf` | única | `helm` |

Os cenários 2 e 4 usam [arquivos de override](https://developer.hashicorp.com/terraform/language/files/override)
do Terraform, que sobrescrevem um único atributo de um recurso existente. O
cenário 1 referencia role e subnets pelo node group existente, então o mesmo
arquivo serve às duas variantes.

```bash
./tools/run_scenario.sh b 1 validate                       # offline
MEDICOES=medicoes/piloto.tsv ./tools/run_scenario.sh a 1 5  # piloto
./tools/run_scenario.sh a 1 12                             # coleta
```

Antes da primeira repetição o script exige que **todas** as raízes da variante
estejam sem mudança pendente (`plan -detailed-exitcode` = 0) — o estado
inicial conhecido do protocolo de Regvart et al. Em cada fase, a raiz afetada
e as que vêm depois dela recebem `plan -out`, contado pelo JSON do plano
(`terraform show -json`), e só os planos com mudança são aplicados — o plano
aplicado é exatamente o medido. Cada linha de `medicoes/cenarios.tsv` traz
repetição, fase (`mudanca`/`reversao`), raiz, etapa (`plan`/`apply`), segundos
com milissegundos e a contagem `add`/`change`/`destroy`/`afetados`.

Os dados do piloto vão para outro arquivo de propósito: servem só para fixar N
e são descartados.

`medicoes/rede.tsv` registra as verificações de rede feitas nas sessões de
coleta: tempo de conexão (`curl -w '%{time_connect}'`) até a região, em ms, e o
IP de saída da VPN quando foi conferido. A primeira linha foi medida depois de
uma troca acidental de rede (repetições 7 e 8 do cenário 2 da variante A,
descartadas) e não descreve a rede das medições válidas.

`medicoes/cloudtrail_ips.tsv` comprova a origem das chamadas a posteriori: chamadas
do Terraform (user agent `Terraform/`) por hora e origem, de 03/11 19:05Z a
05/11 04:30Z, extraídas do histórico do CloudTrail (que só guarda 90 dias). A
origem `vpn` é o IP de saída da VPN; `outra_rede` (IP residencial, omitido) só
aparece após a troca de rede. Consulta usada:

```bash
aws cloudtrail lookup-events --profile tcc --region us-east-2 \
  --lookup-attributes AttributeKey=Username,AttributeValue=main-user \
  --start-time 2026-11-03T19:05:00Z --end-time 2026-11-05T05:00:00Z \
  --query 'Events[].CloudTrailEvent' --output json
# depois: filtrar userAgent contendo "Terraform/" e contar por hora e sourceIPAddress
```

## Estrutura

```
code/
├── a-monolithic-stack/              variante A — 1 raiz (gerada)
├── b-micro-stack/                   variante B — baseline publicado, 4 raízes
├── cenarios/                        os 4 cenários de mudança
├── medicoes/estaticas/              saídas do TerraMetrics
├── tools/
│   ├── analisar.py                  Mann–Whitney, Holm e rank-bisserial
│   ├── build_variants.py            deriva A a partir de B
│   ├── independencia.py             tendência, aquecimento e autocorrelação
│   ├── measure_structure.py         métricas estruturais offline
│   ├── run_variant.sh               plan/apply/destroy da variante inteira
│   ├── run_scenario.sh              cenários de mudança, cronometrados
│   ├── run_terrametrics.py          TerraMetrics nas duas variantes
│   └── variantes.sh                 raízes e init, comuns aos dois .sh
└── vendor/
    └── aws_lb_controller_policy.json
```

Os arquivos sob `a-monolithic-stack/` são
**gerados**. Para alterá-los, mude o script e regenere — cada arquivo carrega
no topo o cabeçalho que indica sua origem.
