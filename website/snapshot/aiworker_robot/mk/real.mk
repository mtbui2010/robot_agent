# The REAL robot (make run|status|logs without SIM): the ROBOTIS AI Worker FFW-SG2, ROS 2 Jazzy, middleware rmw_zenoh_cpp.
# Included by the Makefile before robot_body's mk/robot.mk, which turns the three hooks below into the recipes of run|status|logs.
# What runs, inside the container aiworker_jazzy (host network, so the robot's router 192.168.6.2:7447 is reachable):
#   the robot_agent API      python -m aiworker_robot.serve  on PORT (8210), with the motion service INSIDE it (DISARMED)
#   By default (AIWORKER_MOTION=http): the motion service  python -m aiworker_robot.real  on 127.0.0.1:REAL_SERVICE_PORT (9010),
#   started DISARMED, and the API with AIWORKER_SCENE_URL pointing at it (sim/scripts/run_real.sh)
# `make run` installs and builds nothing and sends no command: the container must already run (make container-up), the robot
# must be up (docs/real_robot.md). Everything is by our pid files (sim/scripts/run_real.sh); `make terminate 8210 9010` also works.










# the values of the real robot: the command line wins, then the release file (jazzy.env, with its source), then the documented default
REAL_SERVICE_PORT ?= 9010
# what the robot's image lacks, and its wheels (robot_body mk/wheels.mk): in the workdir, which our container sees
REAL_DEPS ?= $(CURDIR)/sim/requirements/real_box.txt
REAL_WHEELS ?= $(abspath $(CURDIR)/..)/aiworker_data/wheels
REAL_PROFILE ?= ffw_sg2
REAL_RMW ?= $(or $(ROSENV_REAL_RMW_IMPLEMENTATION),rmw_zenoh_cpp)
REAL_DOMAIN_ID ?= $(or $(ROSENV_REAL_DOMAIN_ID),30)
# what the user gave (command line, environment, env.local.mk): the robot PC changes only the default













































































else
define REAL_RUN
$(REAL_BANNER)
@if $(IS_RUNNING); then :; else $(DOCKER_ANSWERS); echo "container $(SIM_CONTAINER) is not running: make container-up first (make run of the real robot installs nothing)" >&2; exit 1; fi
$(REAL_CALL) stop
$(call SIM_PORT_GUARD,$(PORT) $(REAL_SERVICE_PORT),aiworker real)
$(REAL_CALL) start
endef
define REAL_STATUS
$(REAL_BANNER)
@$(call REAL_GUARDED,status)
endef









define RUN_SPEC_real
$(call RUN_SPEC_API,aiworker,real)
$(if $(REAL_HTTP),$(call RUN_SPEC_SERVICE,scene,http://127.0.0.1:$(REAL_SERVICE_PORT)))
$(call API_REPORT,$(REAL_API_HOST))
note=real robot ($(REAL_PROFILE), $(REAL_RMW), domain $(REAL_DOMAIN_ID), router $(REAL_ZENOH_ENDPOINT)): API on $(REAL_API_HOST), the service starts DISARMED on loopback, motion $(or $(AIWORKER_MOTION),http)
log=$(if $(filter host,$(REAL_RUNNER)),$(CURDIR)/sim/out,$(if $(filter robot,$(REAL_RUNNER)),$(REAL_BOX_OUT),$(SIM_CONTAINER):$(BOX_SIM_OUT)))/real_api_$(PORT).log
stop=$(if $(filter robot,$(REAL_RUNNER)),docker stop $(SIM_CONTAINER),make terminate $(PORT)$(if $(REAL_HTTP), $(REAL_SERVICE_PORT)))
timeout=60
