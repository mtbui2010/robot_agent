











ENV_NAME = "ROBOT_BODY_SIM_RATE"  # the make word SIM_RATE reaches the sim under this name
DEFAULT_SIM_RATE = 2.0  # a sim with no word; a real link is always 1
# above this the physics thread, the cameras and the controllers cannot keep their rates in step
MAX_SIM_RATE = 10.0
KINDS = ("sim", "real")
DIGITS = 2  # of the rates shown in /health
