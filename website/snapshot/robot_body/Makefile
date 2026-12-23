# make install | make run (includes make terminate) | make terminate | make test | make ci | make new-robot NAME=<n>
-include env.local.mk
PY ?= $(if $(wildcard $(HOME)/miniforge3/envs/sym/bin/python),$(HOME)/miniforge3/envs/sym/bin/python,python3)
RUN_CMD ?=
RUN_ROOT ?= run
PID_FILE := $(RUN_ROOT)/.app.pid
# kernel start time of a pid (field 22 of /proc/PID/stat): tells our process from a later one that reused the pid
START_STAMP := sh -c 'sed "s/.*) //" /proc/$$1/stat | cut -d" " -f20' --
.PHONY: install run terminate test ci help new-robot status logs check _app_install _app_run _app_terminate
























ifeq ($(MAKEKIT_PROBLEM),)
include $(MAKEKIT_DIR)/mk/core.mk
else
# makekit is missing or too old: every old command works as before (mk/makekit_fallback.mk)
include mk/makekit_fallback.mk
endif


































# a new thin robot repo (docs/new_robot.md). Only the make line counts: shells export NAME and DIR
given = $(if $(filter command line,$(origin $(1))),$($(1)))
new-robot: ## a new thin robot repo: make new-robot NAME=<name> [DIR=<parent>] [SLOT=<0..9>] [KIND=mobile] (docs/new_robot.md)
	@name='$(call given,NAME)'
	[ -n "$$name" ] || { echo "usage: make new-robot NAME=<name> [DIR=<parent>] [SLOT=<0..9>] [KIND=mobile]"; exit 2; }
	PYTHONPATH=$(CURDIR) $(PY) -B -m robot_body.newrobot "$$name" \
	  $(if $(call given,DIR),--dir '$(abspath $(call given,DIR))') $(if $(call given,SLOT),--slot '$(call given,SLOT)') $(if $(call given,KIND),--kind '$(call given,KIND)')
