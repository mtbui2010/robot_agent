






#   status PORT        read-only: running (our pid + the HTTP code of the page) / not running / foreign process
#   logs PORT          tail -n 40 -f of run/dev-PORT.log (start writes it: the output of the dev server is teed there)
set -u
CMD=${1:-}; PORT=${2:-}; ROOT=$(cd "$(dirname "$0")/.." && pwd)
PIDFILE=$ROOT/.run.$PORT.pid; TAG="[robotapp]"
LOGFILE=$ROOT/run/dev-$PORT.log   # git-ignored by *.log




























if [ "$CMD" = status ]; then   # read-only: never writes, never kills
  pid=""; [ -s "$PIDFILE" ] && pid=$(cat "$PIDFILE"); case "$pid" in ''|*[!0-9]*) pid="" ;; esac
  alive=0; [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && alive=1
  owners=$(pids_on_port)
  if [ -z "$owners" ]; then echo "$TAG not running (nothing listening on port $PORT)"; exit 0; fi
  for o in $owners; do   # an owner is ours when it is the pid file's pid or one of its direct children
    if [ "$alive" = 1 ] && { [ "$o" = "$pid" ] || pgrep -P "$pid" 2>/dev/null | grep -qx "$o"; }; then continue; fi
    echo "$TAG port $PORT is held by PID $o, which is not our dev server (pid file: ${pid:-none}). Left alone."; exit 0
  done
  code=$(curl -s -o /dev/null -m 3 -w '%{http_code}' "http://127.0.0.1:$PORT/" 2>/dev/null || true)   # 000 = no answer
  echo "$TAG running (pid $pid) on http://localhost:$PORT, HTTP ${code:-none}; log: $LOGFILE"
  exit 0
fi
