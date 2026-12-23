"""The site folder robot_agent needs, written by robot_body.launch.site: the active location, the dashboard buttons
and configs/locations/<site>/connections.json. It is this package's own configs/ (tracked in git, robot_body rule R17):
common/ is shared by the real robot and every sim, with ONE button file; a start never writes over a file that is there.
A run dir (tests, dry runs: --run-dir) gets a copy under <run dir>/configs instead. Which site follows the robot and the backend:
  BG2 sim (ROBOT=ffw_bg2)            aiworker_sim  the real-like list without odom and scan (a BG2 has no base) plus the sim-only overview
  SG2 sim (ROBOT=ffw_sg2...)         sg2_sim       the real connection list plus the sim-only overview camera
  real robot (AIWORKER_REAL_ROBOT=1) sg2_yujin     the three real cameras and the read-only state
All three are written from ONE data file, configs/site_connections.yaml (aiworker_robot/site_connections.py); what each sim publishes is
declared in its profile (profile/ffw_bg2.yaml, profile/ffw_sg2.yaml) and tests/test_bg2_ros_contract.py, tests/test_sim_ros_contract.py
keep the two equal.
Config layers (robot_agent docs/common_config.md): the COMMON part (connection list, button seeds, FIND_CONFIGS) is the same for the
sim and the real site; the SITE part (name, ENV, MAP) is each location's own. Connections the user added stay across starts."""
