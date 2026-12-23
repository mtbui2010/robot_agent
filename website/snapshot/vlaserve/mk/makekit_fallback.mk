# Used only when makekit is missing or too old (see the Makefile): run, status, logs and ci, the four goals this repo takes from makekit
# (MAKEKIT_GOALS). help, install, terminate, check and test are this repo's own targets, so they are not repeated here.
.PHONY: run status logs ci
run: ## start the server (without makekit there is no preflight)
	@echo "NOTE: $(MAKEKIT_PROBLEM): starting without the preflight" >&2
	$(REPO_RUN)
status: ## show what is running
	$(REPO_STATUS)
logs: ## show the logs
	$(REPO_LOGS)
ci: test ## what runs before a commit: the tests
