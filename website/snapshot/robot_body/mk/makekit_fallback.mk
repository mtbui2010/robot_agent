# Used only when makekit is missing or too old (see the Makefile): every old command works as it did before makekit;
# only the goals that exist through makekit alone (status, logs, check) say what is wrong.
help: ## show this list (the first line of the Makefile)
	@sed -n '1p' Makefile
install: _app_install
run: _app_run
terminate: _app_terminate
test:
	$(TEST_CMD)
ci: test
status logs check:
	@echo "$@: $(MAKEKIT_PROBLEM)"; exit 1
