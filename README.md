# Uma avaliação experimental de padrões de stack em Infraestrutura como Código

Trabalho de Conclusão de Curso em Ciência da Computação, CESAR School (Recife, 2026).
Autor: João Pedro Duarte de Souza. Orientador: Marcelo Arcoverde.

O trabalho compara, num experimento controlado, dois padrões de *stack* descritos por Kief Morris, o **Monolithic Stack** e o **Micro Stack**, aplicados a um mesmo *cluster* Kubernetes (EKS) na AWS, implementado em Terraform. Mede-se o tempo de `plan` e de `apply` de quatro operações de mudança, repetidas 12 vezes em cada padrão, e as diferenças na estrutura do código.

**Texto completo:** [`TCC_Joao_Pedro_Duarte_de_Souza.pdf`](TCC_Joao_Pedro_Duarte_de_Souza.pdf) (o mesmo arquivo gerado em `latex/main.pdf`)

## Conteúdo

| Pasta | O que tem |
|---|---|
| [`code/`](code/) | o experimento: as duas variantes, os cenários de mudança, os *scripts* de coleta e análise e as medições. Comece pelo [`code/README.md`](code/README.md) |
| [`code/medicoes/`](code/medicoes/) | dados coletados (`cenarios.tsv`), tabelas da análise estatística e saída do TerraMetrics |
| [`latex/`](latex/) | fonte do texto em LaTeX (abnTeX2) e o PDF compilado |
| [`articles/busca_verificacao.tsv`](articles/busca_verificacao.tsv) | buscas de verificação da revisão da literatura (Quadro 4): bases, termos exatos, data e estudos recuperados |
| [`.github/workflows/`](.github/workflows/) | integração contínua: validação das variantes e regeneração da variante A |

## Reproduzir

- **Análise estatística** (sem AWS): `python3 code/tools/analisar.py` e `python3 code/tools/independencia.py`, a partir de `code/medicoes/cenarios.tsv`.
- **Coleta** (exige uma conta AWS e gera custo): ver `code/README.md`, seção dos *scripts* `run_variant.sh`, `run_scenario.sh` e `run_collection.sh`.
- **Texto:** `make run` dentro de `latex/`, com Docker.

## Origem do código

A variante B parte do repositório [`SrivenkateswaraReddy/aws-modules-eks`](https://github.com/SrivenkateswaraReddy/aws-modules-eks), publicado sob licença MIT (ver `code/b-micro-stack/LICENSE`), com as correções documentadas em `code/README.md`. A variante A é gerada a partir da B por `code/tools/build_variants.py`.

Os artigos consultados na revisão da literatura não estão incluídos, por direitos autorais; as referências completas estão no texto.
