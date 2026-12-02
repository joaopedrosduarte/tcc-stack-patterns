#!/usr/bin/env python3
"""
Metricas TerraMetrics (Begoug, Chouchen & Ouni, ICPC 2024) das variantes.
Roda offline, sem AWS e sem custo.

Baixa a versao fixada do TerraMetrics, compila com JDK 11 + Maven (baixados
para um diretorio de trabalho, com checksum conferido; nada e instalado no
sistema), roda sobre cada raiz e grava:

  medicoes/estaticas/terrametrics/<variante>/<raiz>.json   saida bruta
  medicoes/estaticas/terrametrics-resumo.tsv               agregados

O TerraMetrics mede por bloco de topo (resource, variable, output...). So os
*.tf do nivel da raiz sao analisados: o modo diretorio da ferramenta desce
recursivamente e pegaria `.terraform/modules/`, entao cada raiz e copiada para
um diretorio de staging antes. Codigo comentado nao vira bloco (o parser trata
comentario como trivia); um arquivo todo comentado sai com zero blocos.

No JSON bruto, o unico ajuste e trocar o caminho absoluto do staging pelo
caminho relativo a code/ e ordenar os arquivos por nome.

No TSV, cada linha e (variante, raiz, metrica). raiz = "*" agrega todos os
blocos de todas as raizes da variante. soma/media/max sao sobre os blocos;
para metricas que ja sao medias por bloco (avg*, min*, *Entropy*) so media e
max fazem sentido. max_soma_raiz = maior soma entre as raizes da variante.

Uso:  python3 run_terrametrics.py
      TM_WORK=/outro/dir python3 run_terrametrics.py   (default: $TMPDIR)
      JAVA_HOME=... MVN=... para usar um JDK/Maven ja existentes
"""

import hashlib
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

CODE = pathlib.Path(__file__).resolve().parent.parent
OUT = CODE / "medicoes" / "estaticas"

REPO = "https://github.com/stilab-ets/terametrics.git"
COMMIT = "dadfea44f0019ad17ba486f1c6a977aa75218447"  # main em 2024-02-08

JDK_URL = ("https://github.com/adoptium/temurin11-binaries/releases/download/"
           "jdk-11.0.32.1%2B1/OpenJDK11U-jdk_{}_hotspot_11.0.32.1_1.tar.gz")
JDK_SHA256 = {  # api.adoptium.net, release jdk-11.0.32.1+1
    "aarch64_mac": "c487a1c3a56588b3a32d0d07cdd526bf3d401c4b8422be772ca178bfcd647f3f",
    "x64_linux": "5c3f68887c325d36d852ba534303e1f5f1f5cae7d6cc1e951d73e0d8e98a058d",
}
MVN_URL = ("https://archive.apache.org/dist/maven/maven-3/3.9.16/binaries/"
           "apache-maven-3.9.16-bin.tar.gz")
MVN_SHA512 = ("831a8591fe20c8243b1dbe7d71e3244f31d1665b0804b2e825e38cbbe5ce0caf"
              "b8338851f90780735568773e0a6cd07bbec107cda0b896b008b861075358b6f6")

VARIANTS = {
    "a": ["a-monolithic-stack"],
    "b": ["b-micro-stack/vpc", "b-micro-stack/iam",
          "b-micro-stack/eks", "b-micro-stack/helm"],
}

# nao sao metricas: identificam o bloco ou sua posicao no arquivo
META = {"block", "block_id", "block_name", "block_identifiers",
        "impacted_block_type", "start_block", "end_block"}

# cabecalho de bloco de topo, para conferir se o parser nao perdeu nenhum
RE_TOP = re.compile(r'^[a-z_]+(\s+("[^"]*"|[A-Za-z_][\w-]*))*\s*\{', re.M)
RE_COMMENT = re.compile(r'^\s*/\*.*?\*/|^\s*(#|//)[^\n]*', re.S | re.M)


def fetch(url: str, dest: pathlib.Path, algo: str, digest: str) -> pathlib.Path:
    if not dest.exists():
        print(f"baixando {url}")
        urllib.request.urlretrieve(url, dest)
    if hashlib.new(algo, dest.read_bytes()).hexdigest() != digest:
        dest.unlink()
        raise SystemExit(f"checksum {algo} nao confere: {url}")
    return dest


def untar(archive: pathlib.Path, into: pathlib.Path) -> pathlib.Path:
    if not into.exists():
        with tarfile.open(archive) as t:
            t.extractall(into, filter="tar")
    return into


def toolchain(work: pathlib.Path) -> tuple[str, str]:
    if os.environ.get("JAVA_HOME") and os.environ.get("MVN"):
        return os.environ["JAVA_HOME"], os.environ["MVN"]
    arch = {"arm64": "aarch64", "aarch64": "aarch64", "x86_64": "x64"}[platform.machine()]
    key = f"{arch}_{'mac' if platform.system() == 'Darwin' else 'linux'}"
    if key not in JDK_SHA256:
        raise SystemExit(f"sem JDK fixado para {key}: defina JAVA_HOME e MVN")
    jdk = untar(fetch(JDK_URL.format(key), work / "jdk.tar.gz", "sha256", JDK_SHA256[key]),
                work / "jdk")
    mvn = untar(fetch(MVN_URL, work / "mvn.tar.gz", "sha512", MVN_SHA512), work / "mvn")
    home = next(jdk.glob("jdk-*/Contents/Home"), None) or next(jdk.glob("jdk-*"))
    return str(home), str(next(mvn.glob("apache-maven-*")) / "bin" / "mvn")


def build(work: pathlib.Path, java_home: str, mvn: str) -> pathlib.Path:
    src = work / "terametrics"  # codigo de terceiro: so e lido pelo Maven
    if not src.exists():
        subprocess.run(["git", "clone", "-q", REPO, str(src)], check=True)
    subprocess.run(["git", "-C", str(src), "checkout", "-q", COMMIT], check=True)
    jar = src / "target" / "terraform_metrics-1.0-SNAPSHOT-jar-with-dependencies.jar"
    if not jar.exists():
        env = dict(os.environ, JAVA_HOME=java_home)
        subprocess.run([mvn, "-B", "-q", f"-Dmaven.repo.local={work / 'm2'}",
                        "-DskipTests", "-f", str(src / "pom.xml"), "package"],
                       check=True, cwd=work, env=env)
    return jar


def top_blocks(tf: pathlib.Path) -> int:
    return len(RE_TOP.findall(RE_COMMENT.sub("", tf.read_text())))


def analyze(work: pathlib.Path, java: str, jar: pathlib.Path, variant: str, root: str) -> dict:
    name = root.split("/")[-1]
    stage = work / "stage" / variant / name
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    tfs = sorted((CODE / root).glob("*.tf"))
    for tf in tfs:
        shutil.copy(tf, stage)
    target = work / "out" / f"{variant}-{name}.json"
    target.parent.mkdir(exist_ok=True)
    target.unlink(missing_ok=True)
    r = subprocess.run([java, "-jar", str(jar), "-l", "--repo", str(stage),
                        "--target", str(target), "--project", name],
                       capture_output=True, text=True, cwd=work)
    # a ferramenta engole excecoes: so stack trace no stderr denuncia falha de parse
    if "Exception" in r.stderr or not target.exists():
        raise SystemExit(f"TerraMetrics falhou em {root}:\n{r.stderr}")
    raw = json.loads(target.read_text())
    for f in raw["data"]:
        f["file"] = f"{root}/{pathlib.Path(f['file']).name}"
        expected = top_blocks(CODE / f["file"])
        if expected != len(f["blocks"]):
            raise SystemExit(f"{f['file']}: {len(f['blocks'])} blocos, esperado {expected}")
    raw["data"].sort(key=lambda f: f["file"])
    assert len(raw["data"]) == len(tfs), root
    dest = OUT / "terrametrics" / variant / f"{name}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(raw, indent=1, sort_keys=True) + "\n")
    return raw


def aggregate(blocks: list[dict]) -> dict:
    metrics = sorted({k for b in blocks for k in b} - META)
    agg = {}
    for m in metrics:
        vals = [b[m] for b in blocks if isinstance(b.get(m), (int, float))]
        agg[m] = (len(vals), sum(vals), sum(vals) / len(vals) if vals else 0,
                  max(vals, default=0))
    return agg


def fmt(x) -> str:
    return f"{x:.4f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


def main() -> None:
    work = pathlib.Path(os.environ.get("TM_WORK") or
                        pathlib.Path(tempfile.gettempdir()) / f"terrametrics-{COMMIT[:7]}")
    work.mkdir(parents=True, exist_ok=True)
    java_home, mvn = toolchain(work)
    jar = build(work, java_home, mvn)
    java = str(pathlib.Path(java_home) / "bin" / "java")

    rows = ["variante\traiz\tmetrica\tblocos\tsoma\tmedia\tmax\tmax_soma_raiz"]
    for variant, roots in VARIANTS.items():
        per_root = {}
        for root in roots:
            raw = analyze(work, java, jar, variant, root)
            per_root[root.split("/")[-1]] = [b for f in raw["data"] for b in f["blocks"]]
        aggs = {name: aggregate(bl) for name, bl in per_root.items()}
        total = aggregate([b for bl in per_root.values() for b in bl])
        for m, (n, s, avg, mx) in total.items():
            top = max(a[m][1] for a in aggs.values() if m in a)
            rows.append("\t".join([variant, "*", m] + [fmt(v) for v in (n, s, avg, mx, top)]))
        for name, agg in aggs.items():
            for m, (n, s, avg, mx) in agg.items():
                rows.append("\t".join([variant, name, m] + [fmt(v) for v in (n, s, avg, mx, s)]))
        print(f"variante {variant}: " + ", ".join(f"{k}={len(v)} blocos" for k, v in per_root.items()))
    (OUT / "terrametrics-resumo.tsv").write_text("\n".join(rows) + "\n")
    print(f"gravado em {OUT / 'terrametrics-resumo.tsv'}")


if __name__ == "__main__":
    main()
