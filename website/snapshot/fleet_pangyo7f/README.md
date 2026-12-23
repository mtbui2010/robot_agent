










2. Check: `make status` (asks the manager on `:8100`).
3. Open the dashboard: in the `robotapp` repo run `make run FLEET=1` (defaults `FLEET_PORT=8100`, `FLEET_NAME=fleet`), then open http://localhost:3007 and pick the fleet.
   `FLEET=1` exists after robotapp has the branch `fleet-switch`; until then use `NEXT_PUBLIC_FLEET_URL=http://127.0.0.1:8100 make run`.



- `make run SIM=mujoco` first runs `isaac-world-clear`, which stops the Isaac world in the box `sim_jazzy`. `make run SIM=isaac` stops the MuJoCo world on the host first. Only ONE world runs at a time (same ports).
- Ports: world services `8232..8272` (`worlds/five_robots_7f/world.yaml`: 8232, 8242, 8252, 8262, 8272); agents `8332..8372` (= service port + 100, `site/robots.mk`: 8332, 8342, 8352, 8362, 8372); manager `8100`.
- With `SIM=mujoco` the world runs on the host and the five agents run in the box (`box:` in `site/site.yaml`).









Docs: robot_fleet/docs/make_fleet.md. The fleet never moves a robot itself.








| robot | repo / variant | slot | api / service | start pose (clearance) | goal place (clearance, need) |
|---|---|---|---|---|---|
| gocart180 | gocart_robot / gocart180 | 4 | 8342 / 8242 | 18.27 4.60 (1.30; unchanged, door_front_04) | door_front_02 (1.10, 0.65) |
| gocart250 | gocart_robot / gocart250 | 5 | 8352 / 8252 | 17.57 19.30 (1.25; unchanged, door_front_07) | door_front_01 (1.39, 0.79) |
| gocart1000 | gocart_robot / gocart1000 | 6 | 8362 / 8262 | 39.20 9.85 (1.63) | hall_02 (1.18, 1.01) |
| gocart1500 | gocart_robot / gocart1500 | 7 | 8372 / 8272 | 3.20 11.25 (4.32) | hall_01 (1.20, 1.07) |
| omni300 | omni_robot / omni300 | 3 | 8332 / 8232 | 6.15 17.45 (2.85) | door_front_06 (1.31, 0.87) |



















## Known gaps (nothing of this fleet was run)

- gocart_robot maps only `door_front_02`, `door_front_01` and `hall_02` (`WORLD.env_places` in its `skill_configs_override.json`): a goal to `hall_01` or `door_front_06`
  ends `absent` for gocart1500 and omni300 until that repo maps them. omni_robot has no `WORLD` or `MAP` at all (only `spot_a`, `spot_b`): `goto` to any Pangyo place ends `absent`.
- `site/world.yaml` is `assumed` and not in robot_body's world format; the older world file `worlds/three_robots_7f/world.yaml` still has three robots (mir250 included); the fleet does not use it.
- `site/site.yaml` `box.python` got `omni_robot: /envs/omni_venv/bin/python`: the name follows the `<robot>_venv` rule of robot_body, `assumed`, not checked in the box.
