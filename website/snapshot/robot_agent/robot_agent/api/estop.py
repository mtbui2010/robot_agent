



























@router.get('/robot/estop', response_model=M.EstopState, **M.OPEN)
def get_estop():
    return estop.state()


@router.post('/robot/estop', response_model=M.EstopResult, **M.OPEN)
def press_estop():
    return estop.press(_node())


@router.post('/robot/estop/clear', response_model=M.EstopResult, **M.OPEN)
def clear_estop(request: Request):
    require_may_clear(request)
    return estop.clear(_node())
