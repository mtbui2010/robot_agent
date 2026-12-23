











check-robot: ## robot card: is anything missing or unexplained? (REFERENCE=<repo> adds a comparison)
	@rc=0; $(CARD_TOOL) check "$(CURDIR)" $(CARD_VARIANT) || rc=$$?; \
	$(if $(REFERENCE),$(CARD_TOOL) compare "$(CURDIR)" "$(abspath $(REFERENCE))" $(CARD_VARIANT) || rc=$$?;) \
	exit $$rc
