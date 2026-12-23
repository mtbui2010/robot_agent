


















INFO_PATH = "/fleet/dashboards"
# stopping, and the events socket (it only sends; anything a viewer writes is ignored)
OPEN_ROUTES = (("POST", r"/fleet/stop"), ("POST", r"/fleet/estop"), (WEBSOCKET, r"/ws/fleet"))
OPEN_ROUTES_EXACT = frozenset(OPEN_ROUTES)        # the same, as plain paths
# editing the robot list is the manager's configuration: only its own computer, whatever the page or the list says
LOCAL_ONLY = (("PUT", r"/fleet/robots/.*"), ("DELETE", r"/fleet/robots/.*"))
