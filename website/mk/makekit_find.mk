# Where makekit is and whether it is new enough (makekit docs/design.md "Find order", "Version check"). Definitions only.
# A repo that wants makekit sets MAKEKIT_MIN (and may set MAKEKIT_DIR) and includes this file; without MAKEKIT_MIN
# nothing is looked up and nothing is defined, so a repo that does not use makekit prints exactly what it printed before.
# Result: MAKEKIT_DIR, MAKEKIT_HAVE (its VERSION) and MAKEKIT_PROBLEM (empty = fine, else the sentence to print).
ifneq ($(strip $(MAKEKIT_MIN)),)
# the importable Python package `makekit` (PYTHONPATH or an install), else the folder next to this repo
MAKEKIT_FIND := import os, importlib.util as u; s = u.find_spec("makekit"); print(os.path.dirname(os.path.dirname(s.origin)) if s else "")
MAKEKIT_DIR ?= $(or $(shell $(or $(PY),python3) -c '$(MAKEKIT_FIND)' 2>/dev/null),$(abspath $(CURDIR)/../../makekit))
MAKEKIT_HAVE := $(strip $(shell cat $(MAKEKIT_DIR)/VERSION 2>/dev/null))
# the smaller of the two versions (sort -V): the repo's minimum is the smaller one when the makekit is new enough
MAKEKIT_OLDEST := $(firstword $(shell printf '%s\n' $(MAKEKIT_MIN) $(MAKEKIT_HAVE) | sort -V))
MAKEKIT_PROBLEM := $(if $(MAKEKIT_HAVE),$(if $(filter $(MAKEKIT_MIN),$(MAKEKIT_OLDEST)),,makekit $(MAKEKIT_HAVE) is too old (need >= $(MAKEKIT_MIN)): update $(MAKEKIT_DIR)),makekit not found at $(MAKEKIT_DIR): set MAKEKIT_DIR=<folder of makekit> or clone it next to this repo)
endif
