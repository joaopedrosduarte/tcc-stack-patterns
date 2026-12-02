# Compila o TCC dentro de um container, sem instalar TeX no host.
# Uso: make (ajuda) | make run | make force | make clean

IMAGE := tcc-latex
UID   := $(shell id -u)
GID   := $(shell id -g)

# --user mantem o PDF com o dono do host em vez de root. Monta no mesmo
# caminho do host para o SyncTeX do VS Code (PDF <-> fonte) achar os arquivos.
RUN := docker run --rm -v "$(CURDIR)":"$(CURDIR)" -w "$(CURDIR)" --user $(UID):$(GID) $(IMAGE)

.DEFAULT_GOAL := help
.PHONY: help daemon image run watch force clean shell

help:
	@echo "Alvos disponiveis:"
	@echo "  make run     compila main.pdf"
	@echo "  make watch   recompila a cada save (Ctrl+C para parar)"
	@echo "  make force   recompila do zero, ignorando o cache do latexmk"
	@echo "  make image   apenas builda a imagem Docker"
	@echo "  make shell   abre um shell dentro do container (debug)"
	@echo "  make clean   remove os arquivos auxiliares do LaTeX"
	@echo ""
	@echo "Requer Docker rodando. Se o daemon estiver parado: open -a Docker"
	@echo "Alternativa sem Docker (exige TeX Live no host): ./build.sh"

# Falha com mensagem util em vez de despejar o erro cru do socket
daemon:
	@docker info >/dev/null 2>&1 || { \
		echo "Docker nao esta rodando. Suba com: open -a Docker"; \
		exit 1; \
	}

# Builda so se a imagem nao existir: reconstruir do zero depende do mirror do
# tlmgr e pode falhar (2026-11-29), derrubando o build local. Apos mudar o
# Dockerfile, reconstrua a mao: docker build -t tcc-latex .
image: daemon
	@docker image inspect $(IMAGE) >/dev/null 2>&1 || docker build -q -t $(IMAGE) . >/dev/null

run: image
	$(RUN)

# Hot reload: latexmk -pvc fica de olho nos .tex e recompila a cada save.
# -view=none porque nao ha visualizador no container; abra o main.pdf num
# leitor que recarrega sozinho (aba do LaTeX Workshop no VS Code, ou Skim).
# -it e --init para o Ctrl+C chegar ao latexmk e encerrar o container.
watch: image
	docker run --rm -it --init -v "$(CURDIR)":"$(CURDIR)" -w "$(CURDIR)" --user $(UID):$(GID) \
		$(IMAGE) -pvc -view=none main.tex

# -g ignora o cache do latexmk: use quando so o PDF precisa ser regerado
# (por exemplo apos mudar a imagem) e o .tex nao mudou
force: image
	$(RUN) -g main.tex

# Remove os auxiliares e preserva o main.pdf. Roda direto no host, sem
# Docker: apagar arquivos nao precisa de TeX, entao nao ha por que exigir o
# daemon de pe so para limpar. A lista cobre o que o latexmk -c removia,
# mais os auxiliares de glossario/siglas e os .aux dos \include.
AUX := aux bbl blg fdb_latexmk fls idx ilg ind lof log lol lot out toc xdv \
       synctex.gz acn acr alg glg glo gls ist
clean:
	@rm -f $(addprefix main.,$(AUX)) anexos.aux appendix.aux missfont.log
	@echo "auxiliares removidos; main.pdf preservado"

shell: image
	@docker run --rm -it -v "$(CURDIR)":"$(CURDIR)" -w "$(CURDIR)" --user $(UID):$(GID) \
		--entrypoint bash $(IMAGE)
