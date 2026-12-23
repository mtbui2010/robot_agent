





























$(CTL_PREFIX)run: $(CTL_PREFIX)terminate $(CTL_PREFIX)ensure $(CTL_PREFIX)start

$(CTL_PREFIX)terminate:
	@echo "terminate: port $(RUN_PORT) (only a process with $(SIM_MARKER))"
	$(TERMINATE_PREFIX) $(OWNER) terminate --port $(RUN_PORT) --marker '$(SIM_MARKER)' --token-file $(TOKEN_FILE)

$(CTL_PREFIX)ensure:
	@echo "ensure: container $(SIM_CONTAINER) is running (the robot repo brings it up)"
	$(DOCKER) inspect -f '{{.State.Running}}' $(SIM_CONTAINER) | grep -q true

$(CTL_PREFIX)start:
	@echo "start: $(SIM_CMD) in $(SIM_CONTAINER), ROS domain $(ROS_DOMAIN), marker $(SIM_MARKER)"
	@test -n '$(SIM_CMD)' || { echo "SIM_CMD is not set"; exit 1; }
	$(OWNER) newtoken --file $(TOKEN_FILE)
	$(DOCKER) exec -d -e '$(SIM_MARKER)' -e ROBOT_BODY_LAUNCH=$$(cat $(TOKEN_FILE)) -e ROS_DOMAIN_ID=$(ROS_DOMAIN) $(if $(strip $(SIM_RATE)),-e ROBOT_BODY_SIM_RATE=$(strip $(SIM_RATE)) )$(SIM_CONTAINER) $(SIM_CMD)
