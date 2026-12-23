




























start() {
  command -v "$PY" >/dev/null || { echo "no python $PY: make install" >&2; return 1; }
  mkdir -p "$OUT"
  local variant=()
  [ -z "${ROBOT:-}" ] || variant=(--robot "$ROBOT")
  start_one "robot service" "$SCENE_PORT" "$SERVICE_PID" "$SERVICE_LOG" /health \
    "$PY" -m robot_body.unified.service robot.yaml --backend "$BACKEND" --port "$SCENE_PORT" \
    "${variant[@]}" || return 1
  PROBE=$API_PROBE or_stop "$SERVICE_PID" "robot service" \
    start_one "API" "$PORT" "$API_PID" "$API_LOG" /skills \
    "$PY" -m "$PACKAGE.serve" --host "$API_BIND" --port "$PORT" \
    --service-url "http://$HOST:$SCENE_PORT" --run-dir "$OUT/api_$PORT"
}
