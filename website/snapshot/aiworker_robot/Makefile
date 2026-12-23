










# `make run` ends with RUNNING or FAILED: robot_body's mk/run_verdict.mk runs `run` again under its verdict tool (docs/commands.md)
RUN_ROBOT = aiworker
RUN_VERDICT_MODE = $(or $(strip $(SIM)),$(if $(filter sim,$(MAKECMDGOALS)),mujoco,real))
# the Isaac one-shot (`make check SIM=issac`) ends with a verdict line too: it returns before the view is up
RUN_VERDICT_GOALS = run sim $(if $(filter issac,$(SIM)),check)
-include $(ROBOT_BODY_DIR)/mk/run_verdict.mk
ifndef RUN_VERDICT_WRAP
include mk/common.mk
# the container family aiworker_<distro> (image, compose, venvs under /venv; docs/containers.md); needs the variables of common.mk
include mk/container.mk

















# what robot.mk needs: the sims and their hooks (mk/<mode>.mk); the real robot has no launcher yet
SIM_DEFAULT = mujoco
# the real robot (run|status|logs without SIM): its hooks REAL_RUN / REAL_STATUS / REAL_LOGS are mk/real.mk (REAL_TERMINATE is
# unused: terminate is by PORT). REAL_API_PORT is the real robot's API port (8210 of slot 1), as on the other robots.
REAL_API_PORT = $(REAL_PORT)

include mk/mujoco.mk
# after mujoco.mk: it reads the API and code-folder variables of that file; before robot.mk, which reads the hooks
include mk/real.mk
# the Isaac sim lives in its own file; ISSAC_MK is a variable so a test can point it at a missing file
ISSAC_MK ?= mk/issac.mk





















# robot.mk goes after the mode files: it makes run|terminate|status|logs|check of the flow modes from their hooks
-include $(ROBOT_BODY_MK)
help: ## show this list
	@echo "make run|status|logs = the REAL robot FFW-SG2 (container aiworker_jazzy, rmw_zenoh_cpp, API 8210, motion service 9010, starts DISARMED; docs/real_robot.md); the simulator: SIM=mujoco|issac or make sim|sim-status|sim-logs"
	@echo "make terminate <port> = stop whatever listens on TCP port <n> (real 8210, mujoco 8211, issac 8212, scene 9011 humble / 9012 jazzy); a port is required (PORT=<n> also works), SIM is ignored, ANY process on that port is stopped, not only ours"
	@echo "  make run SIM=<mode> starts two servers: stop both with make terminate-<mode>; it installs what is missing first (AUTO_INSTALL=0 only checks)"
	@echo "make check [SIM=mujoco|issac] = the one-shot test of that sim (no SIM = mujoco); SIM=issac picks ROS_DISTRO=jazzy by itself"
	@echo "make <target> [SIM=mujoco|issac] [ROS_DISTRO=humble|jazzy] [ROBOT=...] [SCENE=...] [PORT=...] [ROS_ID=...]"
	@echo "defaults: SIM=mujoco only with make sim*/SIM=; ROS_DISTRO=humble (the real robot: jazzy); ROBOT=ffw_sg2 (the SG2; ROBOT=ffw_bg2 selects the BG2; SIM=issac keeps the BG2); SG2 and BG2 share ports 8210/9010/8211/9012 and two ROS domains (the sim's rclpy nodes 40+slot = 41 for slot 1; the container/scene domain comes from the ports reader, 51 humble / 52 jazzy for slot 1), never run both"
	@echo "API port (PORT): real 8210, SIM=mujoco 8211, SIM=issac 8212 (same for humble and jazzy); scene port 9011 humble / 9012 jazzy"
	@echo "quickest sim: make sim (MuJoCo; stop: make terminate-mujoco). No SIM = the REAL robot (starts DISARMED)."
	@echo ""
	@echo "shared by every robot (robot_body; docs/makefile.md, docs/shadow.md):"
	@echo "  SIM=<mode>       run|status|logs in that simulator; no SIM = the REAL robot (its REAL_* commands)"
	@echo "  VIEW=1           with SIM=<mode>: open the sim window (needs DISPLAY; a real robot ignores it)"
	@echo "  SHADOW=mujoco    real robot: also run a MuJoCo shadow that follows it (with SIM=mujoco: a test setup)"
	@echo "  SHADOW_GUARD=1   the shadow refuses a command that ends in self-collision; 0 = only a warning"
	@echo "  RECON=1          the shadow also checks the surroundings (spheres, point cloud); needs SHADOW"
	@echo "  RECON_MODE=warn  warn = log only | block = refuse the command"
	@echo "  make terminate <port>...   stop whatever listens on those ports (with SHADOW=mujoco: the shadow too)"













test: ## unit tests (no docker, no ROS)
ifeq ($(BOX_WIRING),)
	$(TEST_CMD)
endif
