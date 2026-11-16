# Network Doodles lab · Wireless 101, part 2: hands on
# Guide: https://networkdoodles.com/labs/wireless-101-lab/
#
# Tasks are numbered chapter.task, so T=2.1 is chapter 2, task 1. CH=<n> means a whole chapter.
.DEFAULT_GOAL := help
# The dev container keeps its venv outside the repo (VENV is set there); locally it is .venv.
VENV ?= .venv
PY := $(VENV)/bin/python
TOPO := lab/topology.clab.yml
# CapeOS images, pinned: the Beacon line (controller, access point, client) and Bolt (the switch).
CAPEOS := ghcr.io/dkhenderson2
IMAGES := $(CAPEOS)/capeos-beacon:0.0.2 $(CAPEOS)/capeos-ap:0.0.2 $(CAPEOS)/capeos-client:0.0.2 ghcr.io/dkhenderson2/capeos-bolt:0.11.2
HOST := nd-w101host:1
SHARK := nd-shark:1
WIRESHARK := lscr.io/linuxserver/wireshark:4.6.9
NODES := wlc1 sw1 ap1 ap2 c1 c2 c3 web
T ?=
CH ?=
H ?=
AT ?=
NAME ?=
X ?=
FOR ?=

help: ## show this help
	@grep -hE '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

REQS := requirements.txt
REQ_HASH = $(shell python3 -c "import hashlib,sys; print(hashlib.sha256(b''.join(open(f,'rb').read() for f in sys.argv[1:])).hexdigest()[:16])" $(REQS))

setup: ## create the Python venv the checker uses
	@if [ "$$(cat $(VENV)/.ok 2>/dev/null)" = "$(REQ_HASH)" ] && [ -x $(PY) ]; then exit 0; fi; \
	echo "installing the checker's Python packages into $(VENV)"; \
	if command -v uv >/dev/null; then \
	  uv venv -q --allow-existing --python 3.13 $(VENV) && uv pip install -q --python $(PY) -r $(REQS); \
	else \
	  python3 -m venv $(VENV) && $(PY) -m pip install -q -r $(REQS); \
	fi && echo "$(REQ_HASH)" > $(VENV)/.ok

# The dev container's own Docker engine starts alongside the container, so the first commands can beat it.
docker-ready:
	@for i in $$(seq 1 60); do docker info >/dev/null 2>&1 && exit 0; [ $$i = 1 ] && echo "  waiting for Docker to start ..."; sleep 2; done; \
	echo "Docker isn't answering. In the dev container it starts on its own; on a laptop, start Docker Desktop."; exit 1

images: docker-ready ## pull the CapeOS images and build the web server's and tshark's (the dev container does this once)
	@for i in $(IMAGES); do docker image inspect $$i >/dev/null 2>&1 || docker pull -q $$i; done
	@docker build -q -t $(HOST) lab/host >/dev/null && echo "  built $(HOST), the web server"
	@docker build -q -t $(SHARK) lab/shark >/dev/null && echo "  built $(SHARK): tshark, with the lab's air-link dissector"

up: setup docker-ready ## start the network: a controller, a switch, two access points, three clients and web (about two minutes)
	@command -v containerlab >/dev/null || (echo "containerlab isn't installed: it comes with the dev container"; exit 2)
	@$(MAKE) -s images
	@rm -rf lab/.state
	containerlab deploy -t $(TOPO) --reconfigure
	@$(PY) lab/wait.py

down: ## remove the network (your captures and answers stay)
	containerlab destroy -t $(TOPO) --cleanup

reset: ## everything back to how it started (captures and answers stay)
	$(MAKE) up

shell: ## a terminal on a node:  make shell H=wlc1   (the controller and the switch open their CLI)
	@case " $(NODES) " in *" $(H) "*) ;; *) echo "usage: make shell H=<name>   one of: $(NODES)"; exit 2;; esac
	@case "$(H)" in wlc1|sw1) docker exec -it $(H) capeos-cli;; ap1|ap2) echo "  $(H) has no CLI: here's its log (Ctrl+C to stop)"; docker logs -f --tail 40 $(H);; *) docker exec -it $(H) bash 2>/dev/null || docker exec -it $(H) sh;; esac

logs: ## an access point's or a client's own log:  make logs H=ap2
	@docker logs --tail 60 $(H)

status: ## what's running, and where to start  (WAIT=1 waits for the network)
	@$(PY) lab/status.py $(if $(WAIT),--wait)

ports: ## every port you can capture on, and what's at the other end of its cable
	@sudo -n containerlab capture -t $(TOPO) --list 2>/dev/null || containerlab capture -t $(TOPO) --list

capture: ## record traffic:  make capture AT=ap1:eth2 NAME=3.3 X=rejoin-c1   (X=reset-ap1, rejoin-cN, ping-cN; or FOR=30s)
	@test -n "$(AT)" -a -n "$(NAME)" || (echo 'usage: make capture AT=<node:port>[,<node:port>] NAME=<name> [X=<traffic>] [FOR=20s]'; exit 2)
	@$(PY) lab/capture.py --at '$(AT)' --name '$(NAME)' $(if $(X),--x '$(X)') $(if $(FOR),--for '$(FOR)')

# The lab's air-link dissector goes into the browser Wireshark's personal plugins folder, so the air frames
# (802.11 in Ethernet) and the decrypted CAPWAP read the same there as in tshark.
wireshark: docker-ready ## open Wireshark in your browser, with captures/ in its File > Open
	@docker rm -f wireshark >/dev/null 2>&1 || true
	@docker image inspect $(WIRESHARK) >/dev/null 2>&1 || (echo "  pulling Wireshark (about 700 MB, once) ..."; docker pull -q $(WIRESHARK) >/dev/null)
	@mkdir -p captures
	@docker run -d --name wireshark -p 127.0.0.1:3000:3000 --shm-size 1g -e PUID=$$(id -u) -e PGID=$$(id -g) -e TZ=Etc/UTC \
	  -e SUBFOLDER=/wireshark/ -v "$(CURDIR)/captures:/captures" \
	  -v "$(CURDIR)/lab/shark/plugins/capeos-air.lua:/config/.local/lib/wireshark/plugins/capeos-air.lua:ro" $(WIRESHARK) >/dev/null
	@echo "\n  Wireshark is starting: open the Wireshark tab in the lab app (on a laptop, http://localhost:8000)."
	@echo "  Your captures are in /captures. make wireshark-stop closes it.\n"

wireshark-stop: ## close the browser Wireshark
	@docker rm -f wireshark >/dev/null 2>&1 && echo "  Wireshark stopped" || echo "  Wireshark wasn't running"

check: ## verify a task, a chapter or everything:  make check T=1.1 · CH=1 · (nothing)
	@$(PY) checks/check.py $(if $(T),$(T),$(if $(CH),ch$(CH),all))

solve: ## stuck, or skipped a task? do it for you and fill in its answers:  make solve T=1.2
	@test -n "$(T)" || (echo "usage: make solve T=<chapter.task>, e.g. T=1.2"; exit 2)
	@$(PY) lab/solve.py solve $(T)

break: ## set up a challenge's problem:  make break T=1.3   (1.3, 2.3, 3.2 and 4.1)
	@test -n "$(T)" || (echo "usage: make break T=1.3"; exit 2)
	@$(PY) lab/solve.py break $(T)

.PHONY: help setup docker-ready images up down reset shell logs status ports capture wireshark wireshark-stop check solve break
