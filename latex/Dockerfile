# Imagem minima para compilar main.tex (TCC abntex2 / CESAR School).
# Parte do TeX Live basic e instala apenas os pacotes exigidos pelo preambulo,
# em vez de baixar o TeX Live completo (~5 GB).
FROM texlive/texlive:latest-basic

# O scheme-basic nao traz xetex nem latexmk; o resto da lista sai do preambulo
# de main.tex/packages.tex e dos \RequirePackage de abntex2/.
#
# xetex, latexmk       -> compilador (fontspec exige XeLaTeX) e wrapper de build
# memoir               -> classe base do abntex2
# tools                -> indentfirst, array, longtable, calc, multicol
# graphics, graphics-def -> graphicx, color, lscape, rotating
# psnfss               -> \usepackage{times} do abntex2-cesarschool
# lm                   -> lmodern.sty (nao existe mais como pacote separado)
# iftex                -> ifpdf.sty e ifxetex.sty (absorvidos pelo iftex)
# l3kernel, l3packages -> base do fontspec
# quotchap ... microtype -> \RequirePackage de abntex2.cls e abntex2-cesarschool.sty
# babel-*              -> french, spanish, english, brazil declarados na classe
# hyphen-*             -> o scheme-basic so traz hifenizacao do ingles; sem
#                         estes o texto em pt-BR sai sem hifenizacao nenhuma e a
#                         justificacao fica visivelmente pior
# glossaries           -> lista de siglas (others/acronimos.tex)
# xpatch, booktabs     -> dependencias do glossaries
# supertabular         -> sem ele o glossary-super.sty nao carrega e o
#                         \setglossarystyle{super} de main.tex falha
# listings, adjustbox, pdfpages, csquotes, chngcntr, rotating, placeins,
# multirow, lastpage, float, lipsum -> usados diretamente em main.tex/packages.tex
#
# `tlmgr path add` refaz os symlinks em /usr/local/bin: a imagem base so linka
# os binarios que vem no basic, entao xelatex e latexmk ficariam fora do PATH.
# `fmtutil-sys` regenera o formato do xelatex para embutir os padroes de
# hifenizacao recem-instalados - eles so valem depois que o formato e refeito.
RUN tlmgr update --self \
 && tlmgr install \
      latexmk \
      xetex \
      makeindex \
      memoir \
      tools \
      graphics \
      graphics-def \
      amsmath \
      psnfss \
      lm \
      iftex \
      l3kernel \
      l3packages \
      fontspec \
      quotchap \
      titlesec \
      xcolor \
      blindtext \
      bookmark \
      breakurl \
      enumitem \
      fancyhdr \
      hyperref \
      relsize \
      setspace \
      textcase \
      pgf \
      url \
      epigraph \
      ltablex \
      microtype \
      babel-portuges \
      babel-english \
      babel-french \
      babel-spanish \
      hyphen-portuguese \
      hyphen-french \
      hyphen-spanish \
      glossaries \
      xpatch \
      booktabs \
      supertabular \
      listings \
      adjustbox \
      pdfpages \
      csquotes \
      chngcntr \
      placeins \
      multirow \
      lastpage \
      float \
      lipsum \
 && tlmgr path add \
 && fmtutil-sys --byfmt xelatex

# main.tex faz \setmainfont{Arial}, que nao existe numa imagem Linux. O repo
# versiona fonts/ARIAL.TTF, mas so a face regular - sem negrito nem italico.
#
# Nao adianta apontar o fontconfig para fonts/ e registrar um substituto (por
# exemplo Liberation Sans) para as faces que faltam: o XeTeX resolve familia
# pelo *name table* interno do arquivo de fonte, nao pela familia que o
# fontconfig reporta. Com alias de fontconfig o fc-match acerta, mas o fontspec
# continua dizendo "Could not resolve font Arial/B" e todo \textbf sai sem peso.
#
# A unica saida e ter os arquivos reais da familia. O ttf-mscorefonts-installer
# (Debian contrib) baixa Arial Regular/Bold/Italic/Bold Italic sob a EULA da
# Microsoft, o que reproduz exatamente o resultado do build no macOS.
# Contrapartida: o build da imagem depende de rede para o SourceForge.
RUN . /etc/os-release \
 && echo "deb http://deb.debian.org/debian $VERSION_CODENAME contrib" \
      > /etc/apt/sources.list.d/contrib.list \
 && apt-get update \
 && echo "ttf-mscorefonts-installer ttf-mscorefonts-installer/accepted-mscorefonts-eula select true" \
      | debconf-set-selections \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y ttf-mscorefonts-installer \
 && fc-cache -f \
 && rm -rf /var/lib/apt/lists/*

# O container roda com o UID do host (para o PDF nao sair como root), entao
# $HOME padrao fica sem permissao de escrita. Aponta os caches para /tmp.
ENV HOME=/tmp
ENV TEXMFVAR=/tmp/texmf-var
ENV XDG_CACHE_HOME=/tmp/.cache

# Mesmo TEXINPUTS de build.sh: o abntex2 e vendorizado em ./abntex2, e o `//`
# faz o TeX buscar recursivamente. Os dois-pontos finais preservam os
# caminhos padrao. BST/BIB apontam para la por causa do abntex2-alf.bst.
ENV TEXINPUTS=./abntex2//:
ENV BSTINPUTS=./abntex2//:
ENV BIBINPUTS=./abntex2//:

WORKDIR /tcc
# -synctex=1 mantem o sync editor <-> PDF, igual ao build.sh
ENTRYPOINT ["latexmk", "-xelatex", "-synctex=1", "-interaction=nonstopmode"]
CMD ["main.tex"]
