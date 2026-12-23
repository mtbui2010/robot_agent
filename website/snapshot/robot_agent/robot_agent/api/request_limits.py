


























def run_refusal(planner, options, client: str) -> str:
    """Why a run asked by ``client`` (the TCP peer) with these choices must not start."""
    options = options or {}
    refused = planner_refusal(planner, options.get('generator'))
    if refused:
        return refused
    named = sorted(ELSEWHERE_OPTIONS & set(options))
    if named and not is_loopback_address(client):
        return f'options {", ".join(named)} can be set only from the robot computer itself (they choose servers or folders)'
    return ''
