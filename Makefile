SHELL := /bin/bash
ROOT  := $(shell pwd)

# ── Target environment ───────────────────────────────────────────────────────
# robot_agent is a LIBRARY: it is nearly always installed into the env of a
# robot that depends on it, not into one of its own. So unlike a robot package
# this defaults to whatever python is active, and creates nothing.
#
#   make install                        -> the python on PATH right now
#   make install PYTHON=/path/bin/python-> that exact interpreter
#   make install CONDA_ENV=ragent       -> a dedicated conda env (created)
#
# `conda activate` does not work in make's non-interactive shell, so the target
# interpreter is always called by absolute path.
CONDA_ENV ?=
PYTHON    ?=
FORCE     ?= 0
CONDA_BASE := $(shell conda info --base 2>/dev/null)
CONDA_BIN  := $(shell command -v mamba 2>/dev/null || command -v conda 2>/dev/null)
# Python version for a NEWLY created env. ROS 2 ships C extensions built for one
# CPython, and robot_agent.connect imports rclpy alongside them, so match the
# distro when it is present.
ROS_DISTRO ?= humble
ROS_PY_VER := $(shell ls -d /opt/ros/$(ROS_DISTRO)/lib/python3.* 2>/dev/null | head -1 | sed 's|.*/python||')
PYTHON_VERSION ?= $(if $(ROS_PY_VER),$(ROS_PY_VER),3.10)

ifneq ($(CONDA_ENV),)
  ENV_PREFIX := $(if $(CONDA_BASE),$(CONDA_BASE)/envs/$(CONDA_ENV),)
  ENV_PY     := $(if $(ENV_PREFIX),$(ENV_PREFIX)/bin/python,)
else
  ENV_PY     := $(if $(PYTHON),$(PYTHON),$(shell command -v python3 2>/dev/null))
  ENV_PREFIX := $(shell $(ENV_PY) -c 'import sys; print(sys.prefix)' 2>/dev/null)
endif
ENV_PIP = $(ENV_PY) -m pip

# Where `make robot` looks for the cookiecutter, and where new robots land.
# abspath so the printed destination is readable rather than '<root>/../name'.
TEMPLATE_DIR ?= $(abspath $(ROOT)/../robot_template)
ROBOTS_DIR   ?= $(abspath $(ROOT)/..)

# `make robot` options, as variables rather than raw flags in ARGS.
#   RESET_SITES=1  wipe the source's device endpoints (fork targets new hardware)
#   BLANK_CONFIGS=1 empty configs/tasks.py too (no hardware numbers at all)
#   PORT=8005      default agent port for the new robot
#   FORCE=1        overwrite an existing destination
RESET_SITES   ?= 0
BLANK_CONFIGS ?= 0
PORT          ?=
_ROBOT_FLAGS = $(if $(filter 1,$(RESET_SITES)),--reset-sites,) \
               $(if $(filter 1,$(BLANK_CONFIGS)),--blank-configs,) \
               $(if $(PORT),--port $(PORT),) \
               $(if $(filter 1,$(FORCE)),--force,)

# Extras: net (transports), llm (backends), voice (TTS). `all` is everything
# except grace, whose embodiplan is a local path package rather than a PyPI one.
EXTRAS ?= all
# The GRACE/SAGE planner checkout installed by `make install-dev`.
EMBODIPLAN_DIR ?= $(abspath $(ROOT)/../embodiplan)

.PHONY: install install-dev robot test test-smoke lint-core ci clean helpbuild-openpi-train build-lerobot-train up-openpi-train up-lerobot-train down-openpi-train down-lerobot-train _require-train-dirs _require-py _require-import

help:
	@echo "robot_agent -- generic robot runtime (FastAPI + skills + connect layer)"
	@echo ""
	@echo "Setup:"
	@echo "  make install                          Editable-install into the ACTIVE python"
	@echo "  make install CONDA_ENV=<name>         ... into a conda env (created if missing)"
	@echo "  make install PYTHON=<path>            ... into that exact interpreter"
	@echo "  make install EXTRAS=net,llm           ... only these extras (default: all)"
	@echo "  make install-dev                      Also install embodiplan + cookiecutter"
	@echo ""
	@echo "Robots:"
	@echo "  make robot NAME=<pkg> FROM=<src_pkg>  Fork an existing robot package"
	@echo "  make robot NAME=<pkg>                 Generate a fresh one from robot_template"
	@echo "  make robot NAME=<pkg> FROM=<src> RESET_SITES=1 PORT=8005"
	@echo "                                        (a fork keeps the source's devices by default)"
	@echo ""
	@echo "  make test                             Unit + golden tests (pytest, no ROS / LLM / network)"
	@echo "  make test-smoke                       Import smoke check of the installed package"
	@echo "  make lint-core                        Fail on robot-specific names in core/interact/contract"
	@echo "  make ci                               lint-core, then test (run before every commit; ~100 s)"
	@echo "  make clean                            Remove __pycache__ and *.egg-info"
	@echo ""
	@echo "Training images (docker, see docs/training_images.md; ~10 GB each, 15-20 min):"
	@echo "  make build-openpi-train               $(TRAIN_IMAGE):openpi   (JAX, openpi pi0 / pi0.5)"
	@echo "  make build-lerobot-train              $(TRAIN_IMAGE):lerobot  (PyTorch, LeRobot policies)"
	@echo "  make up-openpi-train DATA=.. RUNS=..  A long-lived container openpi-train (also up-lerobot-train; down-... removes it)"
	@echo "  docker/vla-train openpi run RUN.yaml  init / run / resume / status / stop inside it"
	@echo ""
	@echo "Target python : $(ENV_PY)"
	@echo "Overridables  : CONDA_ENV=$(CONDA_ENV)  EXTRAS=$(EXTRAS)  ROBOTS_DIR=$(ROBOTS_DIR)"

# ── Training images ──────────────────────────────────────────────────────────
# One image per policy family, robot-agnostic (docs/training_images.md). The revisions are build args of the Dockerfiles; a tag with the version
# (what the image holds) and a short tag (the latest build of the family) are both set.
#   make build-openpi-train                     TRAIN_IMAGE=myrepo/vla-train   DOCKER_BUILD_ARGS="--no-cache"
TRAIN_IMAGE       ?= vla-train
OPENPI_REV        ?= 215abfb217dbac7d5f1273282331b9b1866c0479
LEROBOT_VERSION   ?= 0.6.1
TORCH_CUDA        ?= cu128
DOCKER_BUILD_ARGS ?=

build-openpi-train:
	docker build $(DOCKER_BUILD_ARGS) -f docker/openpi-train.Dockerfile --build-arg OPENPI_REV=$(OPENPI_REV) \
	    -t $(TRAIN_IMAGE):openpi-$(shell echo $(OPENPI_REV) | cut -c1-7) -t $(TRAIN_IMAGE):openpi docker

build-lerobot-train:
	docker build $(DOCKER_BUILD_ARGS) -f docker/lerobot-train.Dockerfile --build-arg LEROBOT_VERSION=$(LEROBOT_VERSION) --build-arg TORCH_CUDA=$(TORCH_CUDA) \
	    -t $(TRAIN_IMAGE):lerobot-$(LEROBOT_VERSION)-$(TORCH_CUDA) -t $(TRAIN_IMAGE):lerobot docker

# The long-lived containers: `docker exec <family>-train vla-train init|run|resume|status|stop` (or docker/vla-train <family> ...).
# RAM is capped when the container is created (change TRAIN_MEM and run `up-` again: checkpoints and data are mounted, nothing is lost).
#   make up-openpi-train DATA=/path/datasets RUNS=/path/runs CODE=/path/project_code
# TRAIN_CACHE: a named volume (default) or a bind-mounted folder for the downloaded weights (use a folder when your user id is not 1000).
TRAIN_MEM   ?= 44g
TRAIN_SHM   ?= 8g
TRAIN_CACHE ?= vla-cache
DATA ?=
RUNS ?=
CODE ?=
TRAIN_RUN_ARGS ?=     # more `docker run` flags, e.g. another mount: -v /path/openpi_cache:/cache/openpi

_require-train-dirs:
	@if [ -z "$(DATA)" ] || [ -z "$(RUNS)" ]; then echo "usage: make up-<family>-train DATA=/path/to/datasets RUNS=/path/to/runs [CODE=/path/to/project_code]"; exit 2; fi
	@mkdir -p "$(RUNS)"

define _UP_TRAIN
	-docker rm -f $(1)-train > /dev/null 2>&1
	docker run -d --name $(1)-train --gpus all --memory $(TRAIN_MEM) --memory-swap $(TRAIN_MEM) --shm-size $(TRAIN_SHM) --oom-score-adj 1000 \
	    --user $(shell id -u):$(shell id -g) -e HOME=/tmp -v "$(abspath $(DATA))":/data:ro -v "$(abspath $(RUNS))":/runs -v $(TRAIN_CACHE):/cache \
	    $(if $(CODE),-v "$(abspath $(CODE))":/code:ro,) $(TRAIN_RUN_ARGS) $(TRAIN_IMAGE):$(1) sleep infinity
	@echo "container $(1)-train is up: docker/vla-train $(1) init | run RUN.yaml | resume NAME | status | stop NAME"
endef

up-openpi-train: _require-train-dirs
	$(call _UP_TRAIN,openpi)

up-lerobot-train: _require-train-dirs
	$(call _UP_TRAIN,lerobot)

down-openpi-train:
	docker rm -f openpi-train

down-lerobot-train:
	docker rm -f lerobot-train

# ── Environment ──────────────────────────────────────────────────────────────

# Only creates something when CONDA_ENV was asked for; otherwise it just checks
# that the active interpreter is usable and is not somewhere regrettable.
_require-py:
	@if [ -n "$(CONDA_ENV)" ] && [ ! -x "$(ENV_PY)" ]; then \
		if [ -z "$(CONDA_BIN)" ]; then \
			echo "[robot_agent] conda not found on PATH."; exit 1; \
		fi; \
		echo "[robot_agent] creating conda env '$(CONDA_ENV)' (python $(PYTHON_VERSION)) ..."; \
		$(CONDA_BIN) create -y -p "$(ENV_PREFIX)" --override-channels -c conda-forge python=$(PYTHON_VERSION); \
	fi
	@if [ -z "$(ENV_PY)" ] || [ ! -x "$(ENV_PY)" ]; then \
		echo "[robot_agent] no usable python found ($(if $(PYTHON),PYTHON=$(PYTHON),python3 not on PATH))"; \
		exit 1; \
	fi
	@have=$$($(ENV_PY) -c 'import sys; print("%d.%d" % sys.version_info[:2])'); \
	echo "[robot_agent] target python: $(ENV_PY) (python $$have)"; \
	risky=""; \
	if [ -n "$(CONDA_BASE)" ] && [ "$(ENV_PREFIX)" = "$(CONDA_BASE)" ]; then risky="the conda BASE env"; fi; \
	case "$(ENV_PY)" in /usr/bin/*|/bin/*) risky="the SYSTEM python";; esac; \
	if [ -n "$$risky" ] && [ "$(FORCE)" != "1" ]; then \
		echo ""; \
		echo "  ! $(ENV_PY) is $$risky. Installing there is hard to undo."; \
		echo "    Activate the env you want first, or be explicit:"; \
		echo "        make install CONDA_ENV=<name>"; \
		echo "        make install FORCE=1        # really use $$risky"; \
		exit 1; \
	fi; \
	if [ -n "$(ROS_PY_VER)" ] && [ "$$have" != "$(ROS_PY_VER)" ]; then \
		echo "  ! python $$have does not match ROS $(ROS_DISTRO) (built for $(ROS_PY_VER))."; \
		echo "    rclpy will not import here — fine for pure-HTTP use, not for a robot."; \
	fi

# Targets that only run code (rather than install into the env) need far less:
# just an interpreter that can import the package.
_require-import:
	@if [ -z "$(ENV_PY)" ] || [ ! -x "$(ENV_PY)" ]; then \
		echo "[robot_agent] no usable python found"; exit 1; \
	fi
	@if ! $(ENV_PY) -c 'import robot_agent' >/dev/null 2>&1; then \
		echo "[robot_agent] robot_agent is not importable in $(ENV_PY)"; \
		echo "               run 'make install' first, or activate the env that has it."; \
		exit 1; \
	fi

install: _require-py
	@$(ENV_PIP) install -q --upgrade pip setuptools wheel
	@echo "[robot_agent] pip install -e .[$(EXTRAS)]"
	@$(ENV_PIP) install -e "$(ROOT)[$(EXTRAS)]"
	@$(ENV_PY) -c "import robot_agent.connect, numpy; \
print('[robot_agent] imports OK (numpy %s)' % numpy.__version__)"

# The planner and the robot generator are only needed by developers of the
# stack, not by a robot that merely depends on robot_agent.
install-dev: install
	@if [ -d "$(EMBODIPLAN_DIR)" ]; then \
		echo "[robot_agent] pip install -e $(EMBODIPLAN_DIR) (GRACE/SAGE planner)"; \
		$(ENV_PIP) install -e "$(EMBODIPLAN_DIR)"; \
	else \
		echo "[robot_agent] $(EMBODIPLAN_DIR) not found -- skipping (set EMBODIPLAN_DIR=...)"; \
	fi
	@echo "[robot_agent] pip install cookiecutter (for 'make robot' without FROM)"
	@$(ENV_PIP) install -q cookiecutter

# ── New robots ───────────────────────────────────────────────────────────────

# One entry point for all three situations:
#   FROM given -> fork that package (robot_agent.new_robot)
#   no FROM    -> generate a fresh skeleton from the robot_template cookiecutter
robot: _require-import
	@if [ -z "$(NAME)" ]; then \
		echo "Usage:"; \
		echo "  make robot NAME=<pkg> FROM=<src_pkg>   # fork an existing robot"; \
		echo "  make robot NAME=<pkg>                  # fresh from robot_template"; \
		echo ""; \
		echo "Options (fork only):"; \
		echo "  RESET_SITES=1     wipe the source's device endpoints (new hardware)"; \
		echo "  BLANK_CONFIGS=1   also empty configs/tasks.py (no hardware numbers)"; \
		echo "  PORT=8005         default agent port"; \
		echo "  FORCE=1           overwrite an existing destination"; \
		echo ""; \
		echo "By default a fork KEEPS the source's configs/locations/, so it runs"; \
		echo "as-is against the same hardware. Add RESET_SITES=1 otherwise."; \
		exit 2; \
	fi
	@if [ -e "$(ROBOTS_DIR)/$(NAME)" ] && [ "$(FORCE)" != "1" ]; then \
		echo "[robot_agent] $(ROBOTS_DIR)/$(NAME) already exists (FORCE=1 to overwrite)"; \
		exit 2; \
	fi
	@if [ -n "$(FROM)" ]; then \
		$(ENV_PY) -m robot_agent.new_robot $(NAME) --from $(FROM) \
			--dest "$(ROBOTS_DIR)/$(NAME)" $(_ROBOT_FLAGS) $(ARGS); \
	else \
		if [ ! -d "$(TEMPLATE_DIR)" ]; then \
			echo "[robot_agent] template not found at $(TEMPLATE_DIR)"; \
			echo "               pass TEMPLATE_DIR=<path>, or FROM=<pkg> to fork instead."; \
			exit 1; \
		fi; \
		if ! $(ENV_PY) -c 'import cookiecutter' >/dev/null 2>&1; then \
			echo "[robot_agent] cookiecutter is not installed in $(ENV_PY)"; \
			echo "               run 'make install-dev', or fork instead: make robot NAME=$(NAME) FROM=<pkg>"; \
			exit 1; \
		fi; \
		echo "[robot_agent] cookiecutter $(TEMPLATE_DIR) -> $(ROBOTS_DIR)/$(NAME)"; \
		$(ENV_PY) -m cookiecutter "$(TEMPLATE_DIR)" --no-input --overwrite-if-exists \
			--output-dir "$(ROBOTS_DIR)" \
			project_name="$(NAME)" package_name="$(NAME)" \
			$(if $(PORT),default_port="$(PORT)",) $(ARGS); \
	fi

# ── Checks ───────────────────────────────────────────────────────────────────

# pytest from the source tree (tests/conftest.py puts this checkout first on
# sys.path), so it needs no install: just an interpreter with pytest.
test:
	@if [ -z "$(ENV_PY)" ] || [ ! -x "$(ENV_PY)" ]; then echo "[robot_agent] no usable python found"; exit 1; fi
	@if ! $(ENV_PY) -c "import pytest" >/dev/null 2>&1; then \
		echo "[robot_agent] pytest is not installed in $(ENV_PY)"; \
		echo "               pip install pytest (or .[test]), or make test PYTHON=<python with pytest>"; \
		exit 1; \
	fi
	@cd $(ROOT) && $(ENV_PY) -m pytest -q $(ARGS)

# Robot-specific names that must stay out of the core (CLAUDE.md rule 1): the
# planning loops reach the robot only through its RobotAdapter. Blocking by
# default; LINT_STRICT=0 only reports.
LINT_CORE_PATTERNS ?= grasp_succeed mobile_pose kcare kaair MOBILE_HEIGHT
LINT_CORE_DIRS ?= core interact contract
LINT_STRICT ?= 1
lint-core:
	@$(ENV_PY) $(ROOT)/tools/lint_arch.py || { [ "$(LINT_STRICT)" != "1" ]; }
	@total=0; dirs="$(addprefix $(ROOT)/robot_agent/,$(LINT_CORE_DIRS))"; \
	echo "[robot_agent] robot-specific names in robot_agent/{$(LINT_CORE_DIRS)}:"; \
	for p in $(LINT_CORE_PATTERNS); do \
		n=$$(grep -rIio --include='*.py' "$$p" $$dirs | wc -l); \
		files=$$(grep -rIil --include='*.py' "$$p" $$dirs | sed 's|$(ROOT)/||' | tr '\n' ' '); \
		printf '  %-14s %4d  %s\n' "$$p" "$$n" "$$files"; \
		total=$$((total + n)); \
	done; \
	echo "  total          $$total"; \
	if [ "$(LINT_STRICT)" = "1" ] && [ "$$total" -gt 0 ]; then exit 1; fi

# The one command before a commit: lint-core (fast) then test (~100 s), each once, in this order.
# Prerequisites run left to right in a serial make; .NOTPARALLEL keeps that order under -j.
.NOTPARALLEL: ci
ci: lint-core test
	@echo "[robot_agent] ci passed: lint-core + test"

test-smoke: _require-import
	@$(ENV_PY) -c "\
import importlib, sys; \
mods = ['robot_agent.connect', 'robot_agent.connect.serde', 'robot_agent.connect.helpers', \
        'robot_agent.connect.parallel', 'robot_agent.skill_configs', \
        'robot_agent.new_robot', 'robot_agent.copy_skill', 'robot_agent.new_skill']; \
[importlib.import_module(m) for m in mods]; \
print('[robot_agent] %d modules import OK' % len(mods))"
	@$(ENV_PY) -c "\
from robot_agent.connect.serde import dict2str, str2dict; \
import numpy as np; \
from robot_agent.connect.serde import dict2byte, byte2dict; \
a = np.arange(6).reshape(2,3); \
assert (byte2dict(dict2byte({'x': a}))['x'] == a).all(); \
assert str2dict(dict2str({'a': 1})) == {'a': 1}; \
print('[robot_agent] serde round-trip OK')"

clean:
	find $(ROOT) -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find $(ROOT) -type d -name "*.egg-info"  -exec rm -rf {} + 2>/dev/null || true
	@echo "[robot_agent] cleaned."
