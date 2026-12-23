# Fleet pangyo7f: how to run it (one world at a time: every mode uses the same ports)
#   make run SIM=mujoco   one MuJoCo world on the host + the five agents in the box sim_humble;
#                         first stops the Isaac world in the box (isaac-world-clear)
#   make run SIM=isaac OMNI_KIT_ACCEPT_EULA=YES
#                         the Isaac world in the box sim_jazzy; needs a free GPU; stops the host MuJoCo world first
#   make run SIM=procs    one simulator process per robot (each robot repo's own make run)
#   make run CONFIRM_REAL=1   the REAL fleet (only the manager starts)
#   make status | logs | stop SIM=<mode of run> | terminate PORT=8100
#   make list | add | edit ID=x | delete ID=x   change the robots
# Ports: manager 8100; world services 8232..8272; agents 8332..8372 (service port + 100).
# Dashboard: in the robotapp repo run `make run FLEET=1` (FLEET_PORT=8100, FLEET_NAME=fleet).
