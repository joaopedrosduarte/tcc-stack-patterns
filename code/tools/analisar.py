#!/usr/bin/env python3
"""
Analise estatistica da coleta: variante A (Monolithic) x B (Micro Stack).

Le medicoes/cenarios.tsv e, para cada cenario e fase, compara A e B em tres
medidas por repeticao:

  plan_alvo    tempo de plan so da raiz que a mudanca toca (em A, a unica)
  plan_total   soma dos plans da raiz afetada e das raizes a jusante
  apply        soma dos applies da repeticao

Teste: Mann-Whitney bilateral (nao supoe normalidade), com p exato quando nao
ha empates; com empates, aproximacao normal com correcao. Quando a raiz afetada
e a ultima (cenario 4), plan_total e plan_alvo sao a mesma serie nas duas
variantes, e esse teste nao e repetido: sao 22 testes distintos, nao 24. Os
p-valores sao ajustados por Holm sobre os testes distintos. Efeito: correlacao rank-bisserial
(r = 2U/(n1*n2) - 1; positivo = A maior que B) e a diferenca de medianas.
Descritivas como em Regvart et al.: media, mediana, DP, amplitude, assimetria.

Saidas: medicoes/analise/descritivas.tsv e medicoes/analise/testes.tsv.

Uso:  python3 analisar.py
"""

import csv
import math
import pathlib
import statistics as st
from collections import defaultdict
from functools import lru_cache

CODE = pathlib.Path(__file__).resolve().parent.parent
ENTRADA = CODE / "medicoes" / "cenarios.tsv"
SAIDA = CODE / "medicoes" / "analise"

# raiz que cada cenario toca na variante B
ALVO = {"1": "eks", "2": "eks", "3": "eks", "4": "helm"}
CENARIOS = {"3": "regra de SG", "1": "node group", "4": "chart Helm", "2": "tipo de instancia"}
FASES = ("mudanca", "reversao")
MEDIDAS = ("plan_alvo", "plan_total", "apply")


@lru_cache(maxsize=None)
def _arranjos(m: int, n: int, u: int) -> int:
    """Quantas ordenacoes de m + n valores distintos dao estatistica U = u."""
    if u < 0:
        return 0
    if m == 0 or n == 0:
        return 1 if u == 0 else 0
    return _arranjos(m - 1, n, u - n) + _arranjos(m, n - 1, u)


def mann_whitney(x: list[float], y: list[float]) -> tuple[float, float, bool]:
    """U de x, p bilateral e se o p e exato."""
    m, n = len(x), len(y)
    todos = sorted((v, g) for g, vs in ((0, x), (1, y)) for v in vs)
    postos, i = {}, 0
    while i < len(todos):  # postos medios nos empates
        j = i
        while j + 1 < len(todos) and todos[j + 1][0] == todos[i][0]:
            j += 1
        for k in range(i, j + 1):
            postos[k] = (i + j) / 2 + 1
        i = j + 1
    r1 = sum(postos[k] for k, (_, g) in enumerate(todos) if g == 0)
    u = r1 - m * (m + 1) / 2
    empates = len({v for v, _ in todos}) < len(todos)
    if not empates:
        total = math.comb(m + n, m)
        baixo = sum(_arranjos(m, n, k) for k in range(int(u) + 1)) / total
        alto = sum(_arranjos(m, n, k) for k in range(int(u), m * n + 1)) / total
        return u, min(1.0, 2 * min(baixo, alto)), True
    contagem = defaultdict(int)
    for v, _ in todos:
        contagem[v] += 1
    nt = m + n
    var = m * n / 12 * ((nt + 1) - sum(t**3 - t for t in contagem.values()) / (nt * (nt - 1)))
    z = (abs(u - m * n / 2) - 0.5) / math.sqrt(var)
    return u, min(1.0, math.erfc(z / math.sqrt(2))), False


def holm(ps: list[float]) -> list[float]:
    ordem = sorted(range(len(ps)), key=lambda i: ps[i])
    ajust, acum = [0.0] * len(ps), 0.0
    for pos, i in enumerate(ordem):
        acum = max(acum, min(1.0, (len(ps) - pos) * ps[i]))
        ajust[i] = acum
    return ajust


def assimetria(v: list[float]) -> float:
    m, s = st.mean(v), st.stdev(v)
    n = len(v)
    return 0.0 if s == 0 else n / ((n - 1) * (n - 2)) * sum(((x - m) / s) ** 3 for x in v)


def carregar() -> dict:
    """{(variante, cenario, fase, medida): {repeticao: segundos}}"""
    d = defaultdict(lambda: defaultdict(float))
    for r in csv.DictReader(ENTRADA.open(), delimiter="\t"):
        v, c, f, rep, s = r["variante"], r["cenario"], r["fase"], r["repeticao"], float(r["segundos"])
        if r["etapa"] == "plan":
            d[(v, c, f, "plan_total")][rep] += s
            if v == "a" or r["raiz"].endswith("/" + ALVO[c]):
                d[(v, c, f, "plan_alvo")][rep] += s
        else:
            d[(v, c, f, "apply")][rep] += s
    return d


def duplicada(d: dict, c: str, f: str, med: str) -> bool:
    """plan_total igual ao plan_alvo nas duas variantes (nada a jusante da raiz afetada)."""
    return med == "plan_total" and all(d[(v, c, f, med)] == d[(v, c, f, "plan_alvo")] for v in "ab")


def main() -> None:
    d = carregar()
    SAIDA.mkdir(parents=True, exist_ok=True)

    with (SAIDA / "descritivas.tsv").open("w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["variante", "cenario", "fase", "medida", "n", "media", "mediana", "dp", "min", "max", "assimetria"])
        for c in CENARIOS:
            for f in FASES:
                for med in MEDIDAS:
                    for v in "ab":
                        x = list(d[(v, c, f, med)].values())
                        w.writerow([v, c, f, med, len(x), f"{st.mean(x):.3f}", f"{st.median(x):.3f}",
                                    f"{st.stdev(x):.3f}", f"{min(x):.3f}", f"{max(x):.3f}", f"{assimetria(x):.3f}"])

    linhas = []
    for c in CENARIOS:
        for f in FASES:
            for med in MEDIDAS:
                if duplicada(d, c, f, med):
                    continue  # mesma serie do plan_alvo: testar de novo so infla o Holm
                a = list(d[("a", c, f, med)].values())
                b = list(d[("b", c, f, med)].values())
                u, p, exato = mann_whitney(a, b)
                linhas.append(dict(cenario=c, fase=f, medida=med, n_a=len(a), n_b=len(b),
                                   med_a=st.median(a), med_b=st.median(b), u=u, p=p, exato=exato,
                                   r=2 * u / (len(a) * len(b)) - 1))
    for l, pa in zip(linhas, holm([l["p"] for l in linhas])):
        l["p_holm"] = pa

    with (SAIDA / "testes.tsv").open("w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["cenario", "fase", "medida", "n_a", "n_b", "mediana_a", "mediana_b", "dif_mediana",
                    "U", "p", "p_exato", "p_holm", "r_rank_bisserial"])
        for l in linhas:
            w.writerow([l["cenario"], l["fase"], l["medida"], l["n_a"], l["n_b"], f"{l['med_a']:.3f}",
                        f"{l['med_b']:.3f}", f"{l['med_a'] - l['med_b']:.3f}", f"{l['u']:.1f}",
                        f"{l['p']:.2e}", l["exato"], f"{l['p_holm']:.2e}", f"{l['r']:.3f}"])

    print(f"{'cenario':20} {'fase':9} {'medida':10} {'A':>8} {'B':>8} {'A-B':>7} {'p_holm':>9} {'r':>6}")
    for l in linhas:
        sig = "*" if l["p_holm"] < 0.05 else " "
        print(f"{l['cenario'] + ' ' + CENARIOS[l['cenario']]:20} {l['fase']:9} {l['medida']:10} "
              f"{l['med_a']:8.1f} {l['med_b']:8.1f} {l['med_a'] - l['med_b']:7.1f} {l['p_holm']:9.1e}{sig} {l['r']:6.2f}")
    print(f"\n{len(linhas)} testes; * = p ajustado por Holm < 0,05. Tabelas em {SAIDA.relative_to(CODE)}/")


def _verifica() -> None:
    # separacao total com 3 x 3: U = 0, P(U <= 0) = 1/20, bilateral 0,1
    u, p, exato = mann_whitney([1, 2, 3], [4, 5, 6])
    assert (u, round(p, 6), exato) == (0, 0.1, True)
    # contagens somam C(m+n, m)
    assert sum(_arranjos(4, 5, k) for k in range(21)) == math.comb(9, 4)
    # Holm: [0.01, 0.04, 0.03] -> [0.03, 0.06, 0.06]
    assert [round(x, 4) for x in holm([0.01, 0.04, 0.03])] == [0.03, 0.06, 0.06]


if __name__ == "__main__":
    _verifica()
    main()
