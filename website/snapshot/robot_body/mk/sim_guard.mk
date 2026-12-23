





# shell command for the "not running" branch: docker itself must answer (permission, daemon), else the
# sim may well be running; say docker's own words and end 1
DOCKER_ANSWERS = said=$$($(DOCKER) ps -q 2>&1 >/dev/null) || { echo "Docker does not answer, so whether\
 $(SIM_CONTAINER) runs is not known: $$said" >&2; exit 1; }
# $(call SIM_GUARDED,<action>,<message when the container is not running>): one shell line, so it works with or without .ONESHELL
SIM_GUARDED = if $(IS_RUNNING); then $(SCENE_CALL) $(1); else $(DOCKER_ANSWERS); echo "$(2)"; fi
