












    def __init__(self, loop) -> None:
        self._lp = loop

    @property
    def robot(self):
        return self._lp.robot

    def now(self) -> float:
        return self._lp._now()

    def lab(self, flag: str, **info) -> None:
        self._lp._lab(flag, **info)

    def role(self, name: str):
        return self._lp._role(name)

    def hand_action(self):
        return self._lp._hand_action()
