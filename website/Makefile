# framework_site: the Robot Framework Guide (MkDocs). make help lists the commands; make run opens the site.
# Shared part: makekit (../makekit, docs/new_repo.md). Without it help, test and ci still work (mk/makekit_fallback.mk).
.DEFAULT_GOAL := help
SHELL := /bin/bash
.ONESHELL:
.PHONY: snapshot snapshot-check diagrams build _site_run _site_terminate _site_status _site_check

MAKEKIT_MIN = 0.1.0
PYTHON ?= python3
# 8000 is often taken by another program; this one is free on the owner's machine (change with PORT=<n>)
PORT ?= 8780
HOST := 127.0.0.1
RUN_ROOT := run
PID_FILE := $(RUN_ROOT)/serve.pid
ZENSICAL := .venv/bin/zensical
# kernel start time of a pid: tells our process from a later one that reused the pid
START_STAMP := sh -c 'sed "s/.*) //" /proc/$$1/stat | cut -d" " -f20' --

define HELP_NOTES
make run        = build and serve the site at http://$(HOST):$(PORT)/ (installs Zensical into .venv first if missing)
make terminate  = stop the server this Makefile started
make check      = ask the running server for the home page
make ci         = build with --strict, then check the embedded code ranges
make diagrams   = rebuild every SVG from tools/diagrams/*.json
endef

# what each makekit command does here
INSTALL_CMD = $(PYTHON) -m venv .venv && .venv/bin/python -m pip install -q -r requirements.txt
INSTALL_CHECK = test -x $(ZENSICAL)
PREFLIGHT = command -v $(PYTHON)
TEST_CMD = $(ZENSICAL) build --strict --clean && $(PYTHON) -B tools/check_refs.py docs
REPO_RUN = @$(MAKE) --no-print-directory _site_run
REPO_TERMINATE = @$(MAKE) --no-print-directory _site_terminate
REPO_STATUS = @$(MAKE) --no-print-directory _site_status
REPO_LOGS = tail -n 40 $(RUN_ROOT)/serve.log
REPO_CHECK = @$(MAKE) --no-print-directory _site_check

# find makekit: MAKEKIT_DIR (env or env.local.mk), else the importable package, else ../makekit
-include env.local.mk
include mk/makekit_find.mk
ifeq ($(MAKEKIT_PROBLEM),)
include $(MAKEKIT_DIR)/mk/core.mk
else
include mk/makekit_fallback.mk
endif

# run includes terminate: a second `make run` restarts the server this Makefile started
_site_run: _site_terminate
	mkdir -p $(RUN_ROOT)
	setsid nohup $(ZENSICAL) serve -a $(HOST):$(PORT) > $(RUN_ROOT)/serve.log 2>&1 &
	pid=$$!
	echo "$$pid $$($(START_STAMP) $$pid)" > $(PID_FILE)
	for i in $$(seq 60); do
	  # our own process must still be alive: another program on the same port could answer instead of us
	  if ! kill -0 $$pid 2>/dev/null; then
	    echo "FAILED framework_site: the server exited (is port $(PORT) taken? try PORT=<n>); last log lines:"; tail -n 8 $(RUN_ROOT)/serve.log; rm -f $(PID_FILE); exit 1
	  fi
	  # the page must be ours (its title), not whatever else listens on this port
	  if curl -fsSL http://$(HOST):$(PORT)/ 2>/dev/null | grep -q "Robot Framework Guide"; then
	    echo "RUNNING framework_site: http://$(HOST):$(PORT)/ (pid $$pid, log $(RUN_ROOT)/serve.log)"; exit 0
	  fi
	  sleep 1
	done
	echo "FAILED framework_site: no answer on port $(PORT) after 60 s; last log lines:"; tail -n 15 $(RUN_ROOT)/serve.log; exit 1

_site_terminate:
	@if [ ! -f "$(PID_FILE)" ]; then echo "nothing started by this Makefile"; exit 0; fi
	read pid stamp < "$(PID_FILE)"
	if ! kill -0 $$pid 2>/dev/null; then echo "pid $$pid already gone"
	elif [ "$$($(START_STAMP) $$pid)" != "$$stamp" ]; then echo "pid $$pid is not the process this Makefile started (pid reused): left alone"
	else kill $$pid; echo "stopped pid $$pid"; fi
	rm -f "$(PID_FILE)"

_site_status:
	@if [ -f "$(PID_FILE)" ] && read pid stamp < "$(PID_FILE)" && kill -0 $$pid 2>/dev/null; then
	  echo "framework_site: running, pid $$pid, http://$(HOST):$(PORT)/"
	else echo "framework_site: not running"; exit 1; fi

_site_check:
	@curl -fsSL http://$(HOST):$(PORT)/ 2>/dev/null | grep -q "Robot Framework Guide" && echo "OK framework_site answers on port $(PORT)" || { echo "FAILED framework_site: our page does not answer on port $(PORT)"; exit 1; }

build: ## build the static site into site/
	$(ZENSICAL) build --strict

snapshot: ## copy the embedded code lines of the pages into snapshot/ (run after the code of any repository changes)
	$(PYTHON) -B tools/snapshot.py

snapshot-check: ## list embedded ranges that differ from the repositories on this computer
	$(PYTHON) -B tools/snapshot.py --check

diagrams: ## rebuild every SVG from tools/diagrams/*.json
	bash tools/diagrams/build.sh
