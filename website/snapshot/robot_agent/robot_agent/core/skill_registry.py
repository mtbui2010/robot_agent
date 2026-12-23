











































































































































































































    def execute(self, name: str, params: dict, node: Any = None,
                log_fn=None) -> dict:
        # recorded on the current run's RunRecord (robot_agent.observe)
        from ..observe.record import observed_skill
        from . import stopped_work
        with stopped_work.running(name):        # a Stop meanwhile stays up until this call has returned
            return observed_skill(name, params, lambda: self._execute(name, params, node, log_fn))

    def _execute(self, name: str, params: dict, node: Any = None,
                 log_fn=None) -> dict:
        from ..spoken import SpokenError, split_params, split_skill
        from . import estop, model_steps
        if estop.latched():                         # nothing runs until the emergency stop is cleared
            return estop.refusal(name)
        try:
            said_name, name = split_skill(name)     # '이동->move' runs move
        except SpokenError as e:
            return {'isdone': False, 'msg': str(e)}
        skill = self.get(name)                      # a name or an alias
        if skill is None:                           # 'open::drawer.top': a model step, or nothing
            run = lambda to, call: self._execute(to, call, node, log_fn)    # noqa: E731
            return (model_steps.run_step(name, params, run)
                    or {'isdone': False, 'msg': f'Skill "{name}" not registered'})






























    def _run_code(self, skill, name: str, params: dict, node: Any, log_fn) -> dict:
        if skill.type == 'internal':
            from ..skills import _set_emitter, _clear_emitter
            try:
                mod = importlib.import_module(skill.module_path)
                func = getattr(mod, skill.func_name)
                if log_fn is not None:
                    _set_emitter(log_fn)
                try:
                    return func(node=node, **params)
                finally:
                    if log_fn is not None:
                        _clear_emitter()
            except Exception as e:
                tb = traceback.format_exc()
                logger.error(
                    f"Internal skill '{name}' ({skill.module_path}:{skill.func_name}) "
                    f"failed: {e}\n{tb}"
                )
                result = {'isdone': False, 'msg': str(e) or type(e).__name__}    # never a bare "no"
                if debug_response_enabled():
                    result.update({
                        'skill': name,
                        'module_path': skill.module_path,
                        'func_name': skill.func_name,
                        'traceback': tb,
                    })
                return result















































    def load_saved(self) -> bool:
        """Load from skills.json. Returns True if file existed and was loaded."""
        with self.lock:
            data = self._store.read()
            if not isinstance(data, list):
                if data is not None:
                    print('[SkillRegistry] Could not load skills.json: not a list')
                return False
            self._skills.update(self._defs(data))
            print(f'[SkillRegistry] Loaded {len(data)} skills from skills.json')
            return True




    def load_from_skill_configs(self, skill_configs: dict):
        for skill_name, entry in skill_configs.items():
            if isinstance(entry, tuple):
                module_path, func_name = entry
            else:
                module_path, func_name = entry, skill_name
            self.register_internal(
                name=skill_name,
                module_path=module_path,
                func_name=func_name,
                description=f'from {module_path}:{func_name}',
            )
