















# the guard of several ports, for the flow and for a robot's own target: a port held by a stranger who is
# not to be stopped ends the recipe. $(call SIM_PORT_GUARD,<ports>,<what is not started>)
SIM_PORT_GUARD = @for p in $(1); do $(SIM_PORT_ASK) $$p || { echo "port $$p is held by another process: $(2) not started (that process is left alone)" >&2; exit 1; }; done
