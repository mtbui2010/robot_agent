






































































define SERVE
$(CLI) guard --fleet-dir .
mkdir -p $(RUN_ROOT)
if ss -ltn 2>/dev/null | grep -q ":$(PORT) "; then echo "port $(PORT) is in use: choose another PORT=..."; exit 1; fi
setsid nohup $(PY) -m robot_fleet serve --config fleet.yaml$(if $(wildcard presets.json), --presets presets.json) --host $(HOST) --port $(PORT) > $(RUN_ROOT)/fleet-$(PORT).log 2>&1 & echo $$! > $(RUN_ROOT)/.fleet-$(PORT).pid
sleep 1; kill -0 "$$(cat $(RUN_ROOT)/.fleet-$(PORT).pid)" 2>/dev/null || { tail -n 15 $(RUN_ROOT)/fleet-$(PORT).log; exit 1; }
echo "manager: http://$(HOST):$(PORT) (make terminate PORT=$(PORT))"
endef





























ifndef RUN_VERDICT_WRAP
run:
ifeq ($(SIM),)
	@[ "$(CONFIRM_REAL)" = 1 ] || { echo "refused: this starts the REAL fleet; run again with CONFIRM_REAL=1 (or SIM=procs|mujoco for simulators)"; exit 1; }
else





















status:
	@$(CLI) status --fleet-dir . --port $(PORT) --run-root $(RUN_ROOT)

logs:
	@tail -n 40 -f $(RUN_ROOT)/fleet-$(PORT).log
