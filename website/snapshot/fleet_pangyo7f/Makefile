



































isaac-world:
	$(MUJOCO_WORLD_STOP)
	$(ISAAC_WORLD) run-world
	for i in $$(seq 300); do $(BRAINS) world-up --fleet-dir . && break; sleep 1; done
isaac-world-stop:
	$(ISAAC_WORLD) stop-world
else ifneq ($(filter world mujoco,$(SIM)),)
ISAAC_WORLD_STOP = $(MAKE) -C $(ROBOT_BODY_DIR) IN=box SIM= WORLD=$(CURDIR)/worlds/five_robots_7f/world_isaac.yaml stop-world
ifndef RUN_VERDICT_WRAP
run: isaac-world-clear
endif
stop: mujoco-world-stop
.PHONY: isaac-world-clear mujoco-world-stop
# "-": a machine without the box has no Isaac world to stop
isaac-world-clear:
	-$(ISAAC_WORLD_STOP)
mujoco-world-stop:
	$(MUJOCO_WORLD_STOP)
endif
