










# The REAL robot (a run|status|logs goal without SIM) is ROS 2 Jazzy too: the AI Worker is a Jazzy robot (mk/real.mk)
ifeq ($(strip $(SIM)),)
  ifneq ($(filter run status logs,$(MAKECMDGOALS)),)
    ROS_DISTRO ?= jazzy
  endif
endif
-include $(ROBOT_BODY_DIR)/mk/distro.mk
# READ_ROS_ENV (KEY=value -> ROSENV_KEY), ROS_UNKNOWN, PORT_DEFAULT_GOALS, BODY_PORT
-include $(ROBOT_BODY_DIR)/mk/repo.mk
ROS_DISTRO ?= humble
ROS_ENV    := sim/docker/ros/$(ROS_DISTRO).env









# robot: ROBOT names a variant of the family (variants/<ROBOT>.yaml; robot.yaml is the declaration) and its facts live in
# profile/<ROBOT>.yaml (PROFILE_DIR is a variable so tests can point it at a made-up folder). A variant without a profile of
# its own is a skeleton: `make run` refuses it (mk/mujoco.mk declared-robot) and the family's ports come from FAMILY_PROFILE.
# the default robot is the SG2; the Isaac driver is the BG2's, so SIM=issac keeps the BG2 unless ROBOT is named
ROBOT       ?= $(if $(filter issac,$(SIM)),ffw_bg2,ffw_sg2)









# API ports: ONE source, robot_body's registry (docs/ports.md there) read through the robot's profile slot.
# The sim API port follows the sim MODE (mujoco 8211, issac 8212), not the distro; the real robot has 8210.
# Recursive on purpose: SIM is only final after robot.mk; ROBOT_BODY_DIR is set by the Makefile.
PORTS_SHOW = $(or $(call BODY_PORT,--profile $(PORT_PROFILE),$(1),$(2)),$(error cannot read the $(1) port from robot_body ports (ROBOT_BODY_DIR=$(ROBOT_BODY_DIR), profile $(PORT_PROFILE)): set PORT=<n>))
REAL_PORT = $(call PORTS_SHOW,real,)

# run settings: the scene, the API port and the ROS domain id (the scene port and domain come from the release file)
SCENE   ?= workbench_pick_place
# no default for a pure `make terminate`: that goal has NO default port (robot_body mk/robot.mk), the default below is for run|status|logs
# (the ports are positional goals: `make terminate 8211`, so numeric goals do not count either)
ifneq ($(PORT_DEFAULT_GOALS),)
PORT    ?= $(if $(SIM),$(call PORTS_SHOW,api,--mode $(SIM)),$(REAL_PORT))
endif
