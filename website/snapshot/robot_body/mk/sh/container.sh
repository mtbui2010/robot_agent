





































































































declare_image() {
  [ -z "${BOX_BASE:-}" ] || [ -z "${BOX_PREBUILT:-}" ] \
    || die "refused: BOX_BASE and BOX_PREBUILT are both set: keep one"
  BASE_IMAGE=${BOX_PREBUILT:-${BOX_BASE:-ros:$ROS_DISTRO-ros-base}}
  BASE_APT=1
  [ -z "${BOX_PREBUILT:-}" ] || BASE_APT=0
  # the user's real primary group, not the one this shell has now (`sg docker` changes it)
  local user=${USER:-$(id -un)}
  USER_UID=$(id -u "$user")
  USER_GID=$(id -g "$user")
  [ "$USER_UID" != 0 ] || die "refused: host UID 0: the container user admin takes your UID, run make as yourself"
  EXTRA_APT=$(apt_packages)
  IMAGE_HASH=$({ cat "$FORMAT/Dockerfile" "$FORMAT/common.apt"
    echo "$ROS_DISTRO|$BASE_IMAGE|$BASE_APT|$EXTRA_APT|$USER_UID|$USER_GID"; } | short_hash)
}



















































































guard_config() {
  local have want
  have=$(inspect '{{index .Config.Labels "robot_body.config"}}')
  [ -n "$have" ] && [ "$have" != "<no value>" ] || return 0
  declare_image
  want=$(config_label)
  [ "$have" != "$want" ] || return 0
  say "refused: $SIM_CONTAINER was made with another configuration ($(config_difference "$have" "$want")):" \
      "$(recreate_line)"
  return 1
}
































step_image() {
  local label arg
  declare_image
  label=$("$DOCKER" image inspect -f '{{index .Config.Labels "robot_body.image"}}' "$IMAGE" 2>/dev/null || true)
  if [ "$label" = "$IMAGE_HASH" ] && [ "${REBUILD:-0}" != 1 ]; then
    say "image $IMAGE: exists, kept (REBUILD=1 builds it again)"
    return 0
  fi
  if [ -n "${BOX_PREBUILT:-}" ] && ! "$DOCKER" image inspect "$BOX_PREBUILT" >/dev/null 2>&1; then
    say "NOTICE: pulling $BOX_PREBUILT: ${BOX_PREBUILT_SIZE:-large download}, needs the network"
  fi
  local args=(--label "robot_body.image=$IMAGE_HASH")
  for arg in "ROS_DISTRO=$ROS_DISTRO" "BASE_IMAGE=$BASE_IMAGE" "BASE_APT=$BASE_APT" \
             "EXTRA_APT=$EXTRA_APT" "USER_UID=$USER_UID" "USER_GID=$USER_GID"; do
    args+=(--build-arg "$arg")
  done
  say "NOTICE: building $IMAGE: ${SIM_IMAGE_SIZE:-a few GB}, needs the network ..."
  "$DOCKER" build -t "$IMAGE" "${args[@]}" -f "$FORMAT/Dockerfile" "$FORMAT"
}








































































































step_up() {
  guard recreate
  local state creating=0
  state=$(inspect '{{.State.Status}}')
  [ -n "$state" ] && ! replaces "$state" || creating=1
  [ "$creating" != 1 ] && [ "${REBUILD:-0}" != 1 ] || step_image
  if [ "$creating" = 1 ]; then
    ensure_volumes
    if [ -n "$state" ]; then recreate; else compose_up ""; fi
    return
  fi
  case "$state" in
    running) say "container $SIM_CONTAINER: running, kept" ;;
    paused) say "container $SIM_CONTAINER: unpause"; "$DOCKER" unpause "$SIM_CONTAINER" >/dev/null ;;
    *) say "container $SIM_CONTAINER: $state, start"; "$DOCKER" start "$SIM_CONTAINER" >/dev/null ;;
  esac
}
