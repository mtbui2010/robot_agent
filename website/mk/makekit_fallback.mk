# Used only when makekit is missing or too old (see the Makefile): help, test and ci keep working, and so do the commands the repo declares.
# A command the repo declares (INSTALL_CMD, REPO_RUN, ...) runs as usual; one it does not declare says what is wrong with makekit and fails.
.PHONY: help test ci install run terminate status logs check
# $(call fallback_hook,NAME,GOAL): the repo's command stored in variable NAME, or the makekit problem and a failure when it declared none
fallback_hook = $(if $(strip $($(1))),$($(1)),@echo "$(2): $(MAKEKIT_PROBLEM)"; exit 1)
help: ## show this list
	@grep -h -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | sed -E 's/^([a-zA-Z_-]+):.*## (.*)$$/  \1\t\2/'
test: ## the repo's tests
	$(TEST_CMD)
ci: test ## what runs before a commit
install: ## install what the repo needs (INSTALL_CMD)
	$(call fallback_hook,INSTALL_CMD,install)
run: ## start the repo (without makekit the preflight is skipped)
	@$(if $(strip $(REPO_RUN)),echo "NOTE: $(MAKEKIT_PROBLEM): starting without the preflight" >&2)
	$(call fallback_hook,REPO_RUN,run)
terminate: ## stop the repo (REPO_TERMINATE)
	$(call fallback_hook,REPO_TERMINATE,terminate)
status: ## show what is running (REPO_STATUS)
	$(call fallback_hook,REPO_STATUS,status)
logs: ## show the logs (REPO_LOGS)
	$(call fallback_hook,REPO_LOGS,logs)
check: ## one-shot check of the running repo (REPO_CHECK)
	$(call fallback_hook,REPO_CHECK,check)
