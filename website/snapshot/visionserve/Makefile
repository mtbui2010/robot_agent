
























MODEL  ?= rf-detr
IMAGE  ?= test/testdata/sample.jpg
# Local only by default, like `visionserve serve`; ADDR=:11435 listens on all interfaces.
ADDR   ?= 127.0.0.1:11435
MODELS ?= ./models
# Idle auto-unload override for `make serve` (seconds): 0 = never unload (models stay
# resident — no slow reload after an idle pause), -1 = use each manifest's value.
IDLE   ?= -1
# Use the GPU (CUDA EP) by default; falls back to CPU automatically if no CUDA-enabled
# ORT lib is found. Override with `make run GPU=0` to force CPU.
GPU    ?= 1



















































ensure-ort: ## Make sure libonnxruntime.so exists (downloads the CPU build to ~/.cache/visionserve/ort if not)
	@p="$(ORT_DYLIB_PATH)"; if [ -n "$$p" ] && [ -e "$$p" ]; then exit 0; fi; bash scripts/ensure-ort.sh ensure >/dev/null

# Pull MODEL when its weights are not "ready" in `list` (pull itself skips files already present).
# AUTO_PULL=0 turns it off (then a missing model fails in `run` with the usual message).
AUTO_PULL ?= 1
ensure-model: build ## Download $(MODEL) if its weights are missing (run does this; AUTO_PULL=0 to skip)
	@if [ "$(AUTO_PULL)" != "1" ]; then exit 0; fi; \
	if $(BIN_DIR)/$(BINARY) list --models "$(MODELS)" | awk -v m="$(MODEL)" '$$1==m && $$NF=="ready" {f=1} END {exit !f}'; then :; \
	else echo "ensure-model: weights of '$(MODEL)' missing -> pull" >&2; $(BIN_DIR)/$(BINARY) pull "$(MODEL)" --models "$(MODELS)"; fi

serve: terminate install build ensure-ort ensure-model ## Start the HTTP server: make serve [ADDR=127.0.0.1:11435] [GPU=0] [IDLE=0]
	@bash -c 'if [ "$(GPU)" = "1" ] && source scripts/gpu-env.sh; then :; else export ORT_DYLIB_PATH="$(ORT_DYLIB_PATH)"; fi; \
		"$(BIN_DIR)/$(BINARY)" serve --models "$(MODELS)" --addr "$(ADDR)" --idle-unload-seconds "$(IDLE)"'

list: build ## List models in the registry (+ pullable models)
	$(BIN_DIR)/$(BINARY) list --models $(MODELS)

ps: build ## Show models loaded in a running server: make ps [ADDR=:11435]
	$(BIN_DIR)/$(BINARY) ps --addr $(ADDR)

rm: build ## Unload a model from a running server: make rm MODEL=rf-detr [ADDR=:11435]
	$(BIN_DIR)/$(BINARY) rm $(MODEL) --addr $(ADDR)

pull: build ## Download a model from HuggingFace: make pull MODEL=rf-detr [MODELS=./models]
	$(BIN_DIR)/$(BINARY) pull $(MODEL) --models $(MODELS)

terminate: ## Kill any process listening on :11435 (make terminate [ADDR=:11435])
	@port=$$(echo "$(ADDR)" | sed 's/.*://'); \
	pids=$$(lsof -ti tcp:$$port 2>/dev/null || true); \
	if [ -z "$$pids" ]; then \
		echo "terminate: no process listening on :$$port" >&2; \
	else \
		echo "terminate: killing PID(s) $$pids on :$$port" >&2; \
		kill $$pids; \
	fi
