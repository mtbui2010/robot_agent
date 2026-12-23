"""MotionClient: the robot service of the scene server (robot_body's unified HTTP API).

The HTTP, cancel and failure handling are robot_body.skill's (its docs/api_contract.md, C rows). Moves go through
POST /command and the state comes from GET /state; the one route of the old API still used is GET /tool_pose (the
