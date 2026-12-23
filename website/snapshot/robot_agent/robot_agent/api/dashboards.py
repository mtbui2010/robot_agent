

















# What stays open to every page and address: stopping, and the sockets that only send data to the viewer.
OPEN_ROUTES = (
    ('POST', r'/robot/estop'),
    ('POST', r'/agent/cancel'),
    ('POST', r'/runs/[^/]+/cancel'),
    ('POST', r'/runs/[^/]+/pause'),       # only holds a running run between two steps; resume stays guarded
    (WEBSOCKET, r'/ws/events'),
    (WEBSOCKET, r'/ws/camera/.+'),
)
