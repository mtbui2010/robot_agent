










# --- the names: image and container (one family, one name per release) ---
# one name: SIM_CONTAINER (the shared flow's hook); AIWORKER_SIM_CONTAINER is its older spelling.
# A typed one is kept by the printed stop line (SIM_STOP_ALSO, robot_body mk/sim_flow.mk)
SIM_CONTAINER          ?= $(or $(AIWORKER_SIM_CONTAINER),aiworker_$(ROS_DISTRO))
# resolved once: the two names would refer to each other
SIM_CONTAINER          := $(SIM_CONTAINER)
AIWORKER_SIM_CONTAINER ?= $(SIM_CONTAINER)
IMAGE                  ?= aiworker:$(ROS_DISTRO)
SIM_STOP_ALSO           = AIWORKER_SIM_CONTAINER

# --- what the shared image and venvs get ---
BOX_APT         = sim/docker/ros/common.apt sim/docker/ros/$(ROS_DISTRO).apt
BOX_VENV        = aiworker_venv
BOX_VENV_mujoco = mujoco_venv
BOX_PIP         = sim/requirements/robot.txt
BOX_PIP_mujoco  = sim/requirements/mujoco.txt







BOX_ENV  = MUJOCO_GL=egl RMW_IMPLEMENTATION=$(or $(ROSENV_RMW_IMPLEMENTATION),rmw_fastrtps_cpp) \


# sizes said before a build or an install (on disk; Isaac's: robot_body's pins)
SIM_IMAGE_SIZE ?= about 3 GB
SIM_SIZE_mujoco ?= about 0.5 GB (aiworker_venv and mujoco_venv)
