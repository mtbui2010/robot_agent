




















MODEL    ?= pi05-libero
PROFILE  ?=
# every interface, so a robot computer reaches the policy; there is no login: HOST=127.0.0.1 closes it to this machine
HOST     ?= 0.0.0.0
# where this machine asks its own server: 0.0.0.0 is a listen address, not one to call
PROBE_HOST = $(if $(filter 0.0.0.0,$(HOST)),127.0.0.1,$(HOST))
PORT     ?= 11450
URL      ?= http://127.0.0.1:$(PORT)
# GPU index; empty = all GPUs (docker) / whatever CUDA picks (local).
GPU      ?=
HF_CACHE ?= $(HOME)/.cache/huggingface
OFFLINE  ?= 0





















SERVE_CMD = $(ENV_BIN)/vlaserve serve --host $(HOST) --port $(PORT) $(MODEL)

# --- makekit (the shared Makefile part, sibling repo ../makekit): run, status, logs, ci come from it; the rest is this file ---
MAKEKIT_MIN   = 0.2.1
MAKEKIT_GOALS = run status logs ci
.DEFAULT_GOAL := help
REPO_RUN      = @$(MAKE) --no-print-directory serve
REPO_STATUS   = @$(MAKE) --no-print-directory _status
REPO_LOGS     = @$(MAKE) --no-print-directory _logs
PYTHON ?= python3
-include env.local.mk
MAKEKIT_FIND := import os, importlib.util as u; s = u.find_spec("makekit"); print(os.path.dirname(os.path.dirname(s.origin)) if s else "")






















































































serve: ensure-env preflight ensure-model terminate install ## Start the server in the background and wait for /health: make serve MODEL=... [GPU=3] [PORT=11450] [HOST=0.0.0.0] [OFFLINE=1] [WAIT=600] [USE_CURRENT=1] [AUTO_PULL=0]
	@mkdir -p $(RUN_DIR)
	@env $(LOCAL_ENV) nohup $(SERVE_CMD) > $(LOG_FILE) 2>&1 & echo $$! > $(PID_FILE)
	@echo "serve: starting $(MODEL) on $(HOST):$(PORT) (log $(LOG_FILE))"
	@pid=$$(cat $(PID_FILE)); n=0; \
	while [ $(WAIT) -gt 0 ] && ! curl -sf http://$(PROBE_HOST):$(PORT)/health >/dev/null; do \
		kill -0 $$pid 2>/dev/null || { echo "serve: the server stopped; last log lines:" >&2; tail -n 15 $(LOG_FILE) >&2; rm -f $(PID_FILE); exit 1; }; \
		n=$$((n+1)); [ $$n -le $(WAIT) ] || { echo "serve: no /health after $(WAIT) s (still loading? make logs); stop it with make terminate" >&2; exit 1; }; \
		sleep 1; done; \
	echo "serve: running at http://$(HOST):$(PORT) (pid $$pid); stop it with: make terminate PORT=$(PORT)"
