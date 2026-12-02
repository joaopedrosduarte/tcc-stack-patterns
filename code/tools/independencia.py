#!/usr/bin/env python3
"""
Diagnostico da independencia das repeticoes, suposta pelo Mann-Whitney.

Para cada serie de 12 repeticoes (variante x cenario x fase x medida, as
mesmas medidas de analisar.py), na ordem em que foram executadas:

  rho     Spearman entre o numero da repeticao e o tempo (tendencia)
  ac1     autocorrelacao de defasagem 1 (repeticoes seguidas parecidas)
  posto1  posto da 1a repeticao (12 = a mais lenta; aquecimento)

Series que repetem outra (plan_total igual ao plan_alvo, como sempre em A e
no cenario 4 de B) ficam com "-": sao 38 series distintas, nao 48.
Os p-valores de rho e ac1 sao bilaterais, por permutacao (20.000
embaralhamentos, semente fixa). Como a ordem dos cenarios e a mesma nas duas
variantes, compara-se tambem A e B repeticao a repeticao: em quantas das 12
posicoes A foi mais lento, e a menor e a maior diferenca A - B.

Saida: medicoes/analise/independencia.tsv.

Uso:  python3 independencia.py
"""

import csv
import random
import statistics as st

from analisar import CENARIOS, FASES, MEDIDAS, SAIDA, carregar, duplicada

EMBARALHAMENTOS = 20_000


def postos(y: list[float]) -> list[float]:
    ordem = sorted(range(len(y)), key=lambda i: y[i])
    r, i = [0.0] * len(y), 0
    while i < len(y):  # postos medios nos empates
        j = i
        while j + 1 < len(y) and y[ordem[j + 1]] == y[ordem[i]]:
            j += 1
        for k in range(i, j + 1):
            r[ordem[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(y: list[float]) -> float:
    return st.correlation(list(range(len(y))), postos(y))


def ac1(y: list[float]) -> float:
    m = st.mean(y)
    return sum((y[i] - m) * (y[i + 1] - m) for i in range(len(y) - 1)) / sum((v - m) ** 2 for v in y)


def p_permutacao(estat, y: list[float], rng: random.Random) -> float:
    obs, z, c = abs(estat(y)), y[:], 0
    for _ in range(EMBARALHAMENTOS):
        rng.shuffle(z)
        c += abs(estat(z)) >= obs - 1e-12
    return (c + 1) / (EMBARALHAMENTOS + 1)


def main() -> None:
    d, rng = carregar(), random.Random(1)
    serie = lambda v, c, f, med: [s for _, s in sorted(d[(v, c, f, med)].items(), key=lambda kv: int(kv[0]))]

    cab = ["cenario", "fase", "medida"]
    for v in "ab":
        cab += [f"rho_{v}", f"p_rho_{v}", f"ac1_{v}", f"p_ac1_{v}", f"posto1_{v}"]
    cab += ["posicoes_a_maior", "dif_min", "dif_max"]
    linhas = []
    for c in CENARIOS:
        for f in FASES:
            for med in MEDIDAS:
                if duplicada(d, c, f, med):
                    continue  # identica a linha do plan_alvo
                l = [c, f, med]
                for v in "ab":
                    y = serie(v, c, f, med)
                    if med == "plan_total" and y == serie(v, c, f, "plan_alvo"):
                        l += ["-"] * 5
                        continue
                    l += [f"{spearman(y):+.2f}", f"{p_permutacao(spearman, y, rng):.4f}",
                          f"{ac1(y):+.2f}", f"{p_permutacao(ac1, y, rng):.4f}", f"{postos(y)[0]:g}"]
                dif = [a - b for a, b in zip(serie("a", c, f, med), serie("b", c, f, med))]
                l += [sum(x > 0 for x in dif), f"{min(dif):.2f}", f"{max(dif):.2f}"]
                linhas.append(l)

    with (SAIDA / "independencia.tsv").open("w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(cab)
        w.writerows(linhas)

    total = rep1_total = 0
    for med in MEDIDAS:
        sub = [dict(zip(cab, l)) for l in linhas if l[2] == med]
        cel = [(s, v) for s in sub for v in "ab" if s[f"rho_{v}"] != "-"]
        conta = lambda k: sum(float(s[f"{k}_{v}"]) < 0.05 for s, v in cel)
        rep1 = sum(float(s[f"posto1_{v}"]) == 12 for s, v in cel)
        total, rep1_total = total + len(cel), rep1_total + rep1
        print(f"{med:10} {len(cel)} series: tendencia {conta('p_rho')}, ac1 {conta('p_ac1')}, "
              f"1a repeticao a mais lenta {rep1}; A > B em todas as 12 posicoes: "
              f"{sum(s['posicoes_a_maior'] == 12 for s in sub)}/{len(sub)}")
    print(f"{total} series distintas; 1a repeticao a mais lenta em {rep1_total}")
    print(f"Tabela em {SAIDA.name}/independencia.tsv")


def _verifica() -> None:
    assert postos([3, 1, 1, 2]) == [4, 1.5, 1.5, 3]
    assert round(spearman([1, 2, 3, 4]), 6) == 1 and round(ac1([1, -1, 1, -1]), 2) == -0.75


if __name__ == "__main__":
    _verifica()
    main()
