




















































































class EstopState(_Open):
    estopped: bool                # the agent's latch: no command runs while true
    hook: bool                    # the robot pack implements the stop; false: only the agent can stop


class EstopResult(EstopState):
    ok: bool
    code: str = ''                # a FailureCode value when ok is false
    msg: str = ''
    cancelled: list = []
    errors: dict = {}
    unconfirmed: list = []        # hooks that gave no confirmation that they stopped
    run_id: Optional[str] = None
