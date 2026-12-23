# Isaac Lab in the container aiworker_<distro>, in its own venv issac_venv (docs/isaac.md); included by ../Makefile (-include mk/issac.mk), run from the repo root.
# `make run SIM=issac` = the live service (scene server on Isaac + API, as SIM=mujoco); `make check SIM=issac` = the one-shot view.
# Our names are spelled issac (the user's choice); NVIDIA's package, module and docs keep theirs.
#

















































# ----- hooks of robot_body's shared run flow (its docs/run_contract.md); EULA, release, GPU check and size: its mk/isaac.mk
SIM_CALL_issac = $(ISSAC_LIVE_CALL)
SIM_PORTS_issac = $(SCENE_PORT) $(PORT)
SIM_PRE_issac = $(if $(filter 0,$(FETCH_MODELS)),,fetch-models)
