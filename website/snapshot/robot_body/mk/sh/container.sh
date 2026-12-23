





































































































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



















































































    dest=${pair%%:*}; want=${pair#*:}
    got=$(mount_source "$dest")
    # links and trailing slashes are the same folder
    [ -n "$got" ] && [ "$(realpath -m -- "$got")" = "$(realpath -m -- "$want")" ] && continue
    echo "$dest from ${got:-nothing} (expected $want)"
  done
}

# a container without the label (made before it) is accepted on its mounts alone
guard_config() {
  local have want
































    say "refused: container $SIM_CONTAINER mounts other code; to recreate it: $(recreate_line)" \
        "(its /venv is first copied into volumes). Mounted: ${stale//$'\n'/; }"
    return 1
  fi
  guard_config
}

# ---- image ----
# built when absent, made from something else, or REBUILD=1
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








































































































  declare_image
  want=$(config_label) || die "refused: the configuration of $SIM_CONTAINER cannot be computed"
  [ "$have" != "$want" ] || {
    say "RECREATE=1: the mounts are current and the configuration is the same, $SIM_CONTAINER is" \
        "not made again (REBUILD=1 too replaces it)"
    return 1
  }
}

step_up() {
  guard recreate
  local state creating=0
  state=$(inspect '{{.State.Status}}')
  [ -n "$state" ] && ! replaces "$state" || creating=1
  [ "$creating" != 1 ] && [ "${REBUILD:-0}" != 1 ] || step_image
  if [ "$creating" = 1 ]; then
    ensure_volumes
