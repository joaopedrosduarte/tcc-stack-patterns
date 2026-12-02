#!/usr/bin/env python3
"""
Metricas estruturais das variantes. Roda offline, sem AWS e sem custo.

Conta, por variante: root modules, recursos, data sources, variaveis, outputs,
linhas de HCL (totais e efetivas, descontando comentarios e linhas em branco)
e pontos de integracao entre stacks (`terraform_remote_state`).

A contagem de linhas efetivas importa porque o artefato publicado carrega
bastante codigo comentado — `vpc/main.tf` tem 108 de 122 linhas comentadas e
`helm/main.tf`, 446 de 481.

Uso:  python3 measure_structure.py
"""

import pathlib
import re

CODE = pathlib.Path(__file__).resolve().parent.parent

VARIANTS = {
    "A  monolithic-stack": ["a-monolithic-stack"],
    "B  micro-stack": ["b-micro-stack/vpc", "b-micro-stack/iam",
                       "b-micro-stack/eks", "b-micro-stack/helm"],
}

RE_RESOURCE = re.compile(r'^resource\s+"', re.M)
RE_DATA = re.compile(r'^data\s+"', re.M)
RE_REMOTE = re.compile(r'^data\s+"terraform_remote_state"', re.M)
RE_VAR = re.compile(r'^variable\s+"', re.M)
RE_OUTPUT = re.compile(r'^output\s+"', re.M)


def measure(root: pathlib.Path) -> dict:
    m = dict(resources=0, data=0, remote=0, variables=0, outputs=0,
             lines=0, effective=0, files=0)
    for f in sorted(root.glob("*.tf")):
        src = f.read_text(errors="ignore")
        m["files"] += 1
        m["resources"] += len(RE_RESOURCE.findall(src))
        m["data"] += len(RE_DATA.findall(src))
        m["remote"] += len(RE_REMOTE.findall(src))
        m["variables"] += len(RE_VAR.findall(src))
        m["outputs"] += len(RE_OUTPUT.findall(src))
        for line in src.split("\n"):
            m["lines"] += 1
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith("//"):
                m["effective"] += 1
    return m


def main() -> None:
    hdr = (f"{'variante':22} {'raizes':>6} {'rec':>4} {'data':>5} {'rstate':>7} "
           f"{'vars':>5} {'out':>4} {'linhas':>7} {'efetivas':>9}")
    print(hdr)
    print("-" * len(hdr))
    for name, roots in VARIANTS.items():
        tot = dict(resources=0, data=0, remote=0, variables=0,
                   outputs=0, lines=0, effective=0)
        for r in roots:
            m = measure(CODE / r)
            for k in tot:
                tot[k] += m[k]
        print(f"{name:22} {len(roots):>6} {tot['resources']:>4} {tot['data']:>5} "
              f"{tot['remote']:>7} {tot['variables']:>5} {tot['outputs']:>4} "
              f"{tot['lines']:>7} {tot['effective']:>9}")

    print()
    print("por raiz (recursos sob um mesmo state):")
    for name, roots in VARIANTS.items():
        sizes = [measure(CODE / r)["resources"] for r in roots]
        print(f"  {name:22} {sizes}  max={max(sizes)}")


if __name__ == "__main__":
    main()
