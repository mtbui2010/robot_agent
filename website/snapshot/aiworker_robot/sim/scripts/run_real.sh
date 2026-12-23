















































HOST=${API_HOST:-127.0.0.1}                            # the API; the service is always on loopback
PROBE_HOST=${HOST/0.0.0.0/127.0.0.1}                   # where this script connects to probe the API
SERVICE_URL=http://127.0.0.1:$SERVICE_PORT
MOTION=${AIWORKER_MOTION:-http}
case "$MOTION" in inproc|http) ;; *) echo "AIWORKER_MOTION must be inproc or http, got $MOTION" >&2; exit 1 ;; esac
