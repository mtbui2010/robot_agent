










RESET_WHAT = ('objects', 'scene', 'all')  # `scene` = objects + drawers closed; this scene has no drawers




























































    def reset(self, what):
        """Objects back at their start (`objects`, `scene`); `all` also takes the robot home and releases what it holds."""
        if what not in RESET_WHAT:
            return {'ok': False, 'msg': f'unknown reset {what!r}: use one of {", ".join(RESET_WHAT)}'}
        refusal = self._why_not()
        if refusal:
            return {'ok': False, 'msg': 'not reset: ' + refusal}
        if what == 'all':
            return self._reset_all()
        restore = getattr(self.driver, 'restore_objects', None)
        if restore is None:
            return {'ok': False, 'msg': 'this backend cannot put the objects back'}
        names = restore()
        return {'ok': True, 'what': what, 'msg': f'{len(names)} objects back at their start' + (
            ' (this scene has no drawers)' if what == 'scene' else ''), 'objects': list(names)}

    def _reset_all(self):
        """The robot at its home pose, the hands open (nothing held), every object at its start."""
        restore = getattr(self.driver, 'restore_all', None)
        if restore is None:
            return {'ok': False, 'msg': 'this backend cannot put the robot back'}
        restore()
        return {'ok': True, 'what': 'all', 'msg': 'robot at its home pose, hands open, objects at their start'}
