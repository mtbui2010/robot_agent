











































# which sim: SIM if given, else SIM_DEFAULT for a sim-* goal, else none (= the real robot)
SIM_SEL := $(strip $(SIM))
ifeq ($(SIM_SEL),)
  SIM_SEL := $(if $(filter $(SIM_GOALS),$(MAKECMDGOALS)),$(SIM_DEFAULT))
endif
override SIM := $(SIM_SEL)

# a SIM that is not a valid mode stops for ANY goal (also `make help SIM=x`), before the container branch is chosen
# (except `make terminate`: it ignores SIM, so a stray SIM=x does not block it)
TERMINATE_ONLY := $(and $(MAKECMDGOALS),$(filter $(TERMINATE_GOALS),$(MAKECMDGOALS)))
ifneq ($(and $(SIM),$(if $(TERMINATE_ONLY),,yes)),)
  ifeq ($(filter $(SIM),$(SIM_MODES)),)
    $(error unknown SIM=$(SIM): valid: $(SIM_MODES)$(if $(filter isaac isaaclab,$(SIM)), (spelled issac in this repo)))
  endif
endif









































sim: run
























# a mode of the shared flow (below), or one with its own targets (run-<mode> ...) written by the robot repo
run: run-$(SIM)
status: status-$(SIM)
logs: logs-$(SIM)
