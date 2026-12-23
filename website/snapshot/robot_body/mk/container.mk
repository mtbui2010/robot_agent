





























# ----- what is mounted: the same for every worktree, so a worktree needs no recreate -----
# the repo's MAIN checkout (a worktree's git dir lies in it), else this folder
BOX_GIT_DIR := $(shell git -C "$(CURDIR)" rev-parse --path-format=absolute --git-common-dir 2>/dev/null)
BOX_ROBOT_DIR ?= $(if $(filter %/.git,$(BOX_GIT_DIR)),$(patsubst %/.git,%,$(BOX_GIT_DIR)),$(CURDIR))
BOX_WORKDIR ?= $(patsubst %/,%,$(dir $(BOX_ROBOT_DIR)))
# ro (default): the parent read only, the robot's main checkout writable on top. rw: the parent
# is writable (container.sh), so it is the one mount and the checkout inside it needs no mount
BOX_WORKDIR_MODE ?= ro
BOX_REPO_MOUNT = /workdir/$(notdir $(BOX_ROBOT_DIR)):$(BOX_ROBOT_DIR)
BOX_REPO_IN_PARENT = $(and $(filter rw,$(BOX_WORKDIR_MODE)),$(filter $(BOX_WORKDIR)/%,$(BOX_ROBOT_DIR)))
SIM_MOUNTS ?= /workdir:$(BOX_WORKDIR)$(if $(BOX_REPO_IN_PARENT),, $(BOX_REPO_MOUNT))

# ----- the code of this run: chosen per exec, never at creation -----
BOX_CODE ?= robot_body robot_agent embodiplan
BOX_DIR_robot_body = $(or $(ROBOT_BODY_DIR),$(BOX_MK_BODY))
BOX_DIR_robot_agent = $(or $(ROBOT_AGENT_DIR),$(BOX_WORKDIR)/robot_agent)
BOX_DIR_embodiplan = $(or $(EMBODIPLAN_DIR),$(BOX_WORKDIR)/embodiplan)
# the host folder of a sibling repo of BOX_CODE
box_dir = $(or $(BOX_DIR_$(1)),$(BOX_WORKDIR)/$(1))
# a host folder as the container sees it (one outside BOX_WORKDIR is refused by container.sh)
in_box = $(patsubst $(BOX_WORKDIR)/%,/workdir/%,$(abspath $(1)))
box_empty :=
box_space := $(box_empty) $(box_empty)
box_path = $(subst $(box_space),:,$(strip $(1)))
BOX_CHECKOUT_IN = $(call in_box,$(CURDIR))
BOX_REPO_IN = /workdir/$(notdir $(BOX_ROBOT_DIR))
BOX_BODY_IN = $(call in_box,$(call box_dir,robot_body))
BOX_FOLDERS = $(CURDIR) $(foreach name,$(BOX_CODE),$(call box_dir,$(name)))
BOX_PYTHONPATH = $(call box_path,$(foreach folder,$(BOX_FOLDERS),$(call in_box,$(folder))))
# the one of a plain `docker exec`: the main checkouts, whatever this run chose






# container has the host's network, so it reaches the display; the cookie is in the mounted workdir (sim_flow.mk)
SIM_VIEW_WORDS = $(if $(and $(filter 1,$(VIEW)),$(strip $(SIM))), -e VIEW=1 -e DISPLAY \
  -e XAUTHORITY=/workdir/.robot_body_view/xauthority -e MUJOCO_GL=$(or $(MUJOCO_GL),egl))
ISSAC_BODY_IN_CONTAINER ?= $(BOX_BODY_IN)

# ----- the declaration -----
BOX_ROBOT ?= $(RUN_ROBOT)
BOX_VENV ?= $(BOX_ROBOT)_venv
BOX_BASE ?=
BOX_PREBUILT ?=
BOX_APT ?=
BOX_PIP ?=
BOX_SETUP ?=
BOX_DEVICES ?=
BOX_DATA ?=
