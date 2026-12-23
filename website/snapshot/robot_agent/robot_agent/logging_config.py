"""Logging setup for robot_agent.

Env vars:
    ROBOT_AGENT_LOG_LEVEL      DEBUG | INFO | WARNING | ERROR (default INFO)
    ROBOT_AGENT_DEBUG_RESPONSE 1 / true / yes -- include full traceback in
                               skill error responses (default off)

Logs to stderr and to a rotating file inside the caller-supplied log dir
(5 x 10 MB).
"""


































































def debug_response_enabled() -> bool:
    """True if skill error responses should include full traceback."""
    return os.environ.get('ROBOT_AGENT_DEBUG_RESPONSE', '').lower() in (
        '1', 'true', 'yes', 'on',
    )
