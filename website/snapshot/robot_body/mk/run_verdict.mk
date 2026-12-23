













# wrap only one run goal on its own, from outside the tool (ROBOT_RUN_SPEC marks the inner make)
RUN_VERDICT_WRAP :=
ifeq ($(words $(MAKECMDGOALS)) $(filter $(RUN_VERDICT_GOALS),$(MAKECMDGOALS)),1 $(MAKECMDGOALS))
  ifeq ($(ROBOT_RUN_SPEC)$(RUN_VERDICT_DRY)$(filter 0,$(RUN_VERDICT)),)
    # a machine without this python (a fresh install) runs as before, without the verdict line
    RUN_VERDICT_WRAP := $(if $(shell command -v $(RUN_VERDICT_PY) 2>/dev/null),1)
  endif
endif








$(MAKECMDGOALS):
	@exec env PYTHONPATH="$(RUN_VERDICT_BODY)$${PYTHONPATH:+:$$PYTHONPATH}" $(RUN_VERDICT_PY) -m robot_body.ports.verdict \
	  --robot $(RUN_ROBOT) --mode $(RUN_VERDICT_MODE) --log "$(RUN_VERDICT_LOG_DIR)/last-$@-$(RUN_VERDICT_MODE).log" \
	  -- $(MAKE) --no-print-directory -f "$(RUN_VERDICT_MAKEFILE)" $@
