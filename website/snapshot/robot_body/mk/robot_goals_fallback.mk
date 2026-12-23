# help / test / ci of a robot repo that asked for makekit (MAKEKIT_MIN) when makekit is missing or too old: robot.mk includes this
# instead of makekit's core.mk. Same words as makekit's goals (HELP_NOTES, TEST_CMD, CI_EXTRA), so the repo works as it did without makekit.
# Only the goals the repo takes (MAKEKIT_GOALS, default help test ci) are defined here, as in core.mk.
ifneq ($(filter help,$(MAKEKIT_GOALS)),)
.PHONY: help
help: ## show this list
ifneq ($(strip $(HELP_NOTES)),)
	@printf '%s\n' "$$MAKEKIT_HELP_NOTES"
