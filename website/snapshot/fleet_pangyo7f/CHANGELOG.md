








- Starts the Isaac world, then the brains and the manager; `make stop SIM=isaac` stops them. `world_isaac.yaml` now uses the ports of `world.yaml`.

## The five-robot world on Isaac: `worlds/five_robots_7f/world_isaac.yaml`
- A second world file: the same robots, poses, walls and top-down camera with `engine: isaac`, ports 8442..8482 and camera 8492 (the MuJoCo file is unchanged). The world copy of omni300 declares its `issac` scene.
