



































































































SG2=0; [ "$ROBOT" = ffw_sg2 ] && [ "$BACKEND" != issac ] && SG2=1
ROS_PROFILE=; [ "$BACKEND" != issac ] && case "$ROBOT" in ffw_sg2|ffw_bg2) ROS_PROFILE=$ROBOT ;; esac   # the profile whose contract the sim publishes
SG2_SCENE=$SCENE; [ "$SG2" = 1 ] && case "$SCENE" in */*) ;; *) SG2_SCENE=sg2/$SCENE ;; esac   # the SG2 scenes are in sim/scenes/sg2/





























    elif [ "$SG2" = 1 ]; then
        # the e-stop latch of the sim has its own folder: the real service (another process of this container) keeps its own latch in $OUT
        server=(env MUJOCO_GL="${MUJOCO_GL:-egl}" PYTHONPATH="$AIWORKER_REPO:$ROBOT_BODY_DIR:$ROBOT_AGENT_DIR${PYTHONPATH:+:$PYTHONPATH}"
                PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 "$PY" -m aiworker_robot.real --link mujoco --profile ffw_sg2
                --host 127.0.0.1 --port "$SCENE_PORT" --scene "$SG2_SCENE" --latch-dir "$OUT/sg2_sim_latch"
                --sim-speed "${SIM_SPEED:-3}"   # robot_body rule R16: the sim moves SIM_SPEED (default 3) times the robot's pace
                --ros-status-file "$ROS_STATUS_FILE" ${ODOM_NOISE:+--odom-noise "$ODOM_NOISE"} ${ODOM_BIAS:+--odom-bias $ODOM_BIAS})   # SLAM runs




























    elif [ -d "$AIWORKER_REPO/aiworker_robot/configs" ] && [ ! -w "$AIWORKER_REPO/aiworker_robot/configs" ]; then
        echo "note: $AIWORKER_REPO/aiworker_robot/configs is read-only: this run uses a copy under $OUT/${PREFIX}api_$PORT"
        SITE_ARGS=(--run-dir "$OUT/${PREFIX}api_$PORT")
    fi
    PROBE=$PROBE_HOST start_one API "$PORT" "$API_PIDFILE" "$API_LOG" /skills \
        env PYTHONPATH="$code_path" PYTHONDONTWRITEBYTECODE=1 AIWORKER_SCENE_URL="http://$SCENE_PROBE:$SCENE_PORT" ROBOT="$ROBOT" \
        "${profile_env[@]}" \
        "$API_PY" -m aiworker_robot.serve --host "$HOST" --port "$PORT" --scene-port "$SCENE_PORT" \
        "${SITE_ARGS[@]}" --camera-kind "$cameras"
