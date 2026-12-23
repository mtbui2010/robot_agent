



















































# the SG2 in MuJoCo on this host (no docker; PY=<a python with mujoco>): the ONE motion service of the real robot on the sim link,
# DISARMED, loopback only, with the scene routes (/scene, /rgbd, /camera/<name>.png). Ctrl-C stops it. docs/commands.md
SG2_PORT ?= 9013
SG2_SCENE ?= sg2/workbench_pick_place














# hooks of the shared run flow: one action of the scene script, the host ports it serves on, the host download before the
# container step, the warning before the start and the target of `make check` (mounts and setup lists: robot_body)
SIM_CALL_mujoco = $(SCENE_CALL)
SIM_PORTS_mujoco = $(SCENE_PORT) $(PORT)
SIM_PRE_mujoco = $(if $(filter 0,$(FETCH_MODELS)),,fetch-models)
SIM_WARN_mujoco = $(API_UNSEEN_NOTE)
