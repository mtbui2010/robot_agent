































SCENE_CODE_ENV = -e AIWORKER_REPO=$(BOX_CHECKOUT_IN) -e ROBOT_BODY_DIR=$(BOX_BODY_IN) -e ROBOT_AGENT_DIR=$(call in_box,$(ROBOT_AGENT_DIR))
# SIM_RATE reaches the sim as ROBOT_BODY_SIM_RATE only when set (robot_body docs/sim_rate.md): unset = the sim's own default
SCENE_RATE_ENV = $(if $(strip $(SIM_RATE)),-e ROBOT_BODY_SIM_RATE=$(strip $(SIM_RATE)))
SCENE_CALL = $(DOCKER) exec $(BOX_EXEC) $(SCENE_CODE_ENV) $(SCENE_RATE_ENV) $(SCENE_ENV) $(SIM_CONTAINER) bash sim/scripts/run_scene.sh
















# the SG2 in MuJoCo on this host (no docker; PY=<a python with mujoco>): the ONE motion service of the real robot on the sim link,
# DISARMED, loopback only, with the scene routes (/scene, /rgbd, /camera/<name>.png). Ctrl-C stops it. docs/commands.md
SG2_PORT ?= 9013
SG2_SCENE ?= sg2/workbench_pick_place
.PHONY: sim-sg2
sim-sg2: ## the SG2 in MuJoCo on this host: the real motion service on --link mujoco (PY=<python with mujoco>, SG2_PORT=9013)
	env PYTHONPATH=$(CURDIR):$(ROBOT_BODY_DIR) $(PY) -m aiworker_robot.real --link mujoco --profile ffw_sg2 --host 127.0.0.1 --port $(SG2_PORT) --scene $(SG2_SCENE)











# hooks of the shared run flow: one action of the scene script, the host ports it serves on, the host download before the
# container step, the warning before the start and the target of `make check` (mounts and setup lists: robot_body)
SIM_CALL_mujoco = $(SCENE_CALL)
SIM_PORTS_mujoco = $(SCENE_PORT) $(PORT)
SIM_PRE_mujoco = $(if $(filter 0,$(FETCH_MODELS)),,fetch-models)
SIM_WARN_mujoco = $(API_UNSEEN_NOTE)





run-mujoco: private SCENE_MOTION = $(RUN_MOTION)
