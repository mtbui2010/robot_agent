










































    def __init__(self, module, manifest: Optional[Manifest] = None, location_actions=None):
        if isinstance(module, str):
            module = importlib.import_module(module)
        self.namemap: ModuleType = module
        self.location_actions = frozenset(location_actions) if location_actions is not None else _LOCATION_ACTIONS
        self.manifest: Manifest = manifest if manifest is not None else self._manifest_from_namemap(module)
        self.geometry: Geometry = Geometry.from_dict(self.manifest.geometry)
        self.i18n: Messages = Messages(language=self.manifest.language or "en",
                                       phrases=dict(getattr(module, "PHRASES", {}) or {}))
        ov = getattr(module, "RECOVERY_OVERRIDES", None)
        if ov:
            self.recovery_overrides = ov





































    def bind(self, step, world: Any = None) -> Optional[tuple]:
        action = _step_get(step, "action")
        obj = _step_get(step, "object")
        if not action:
            raise Unbindable("step has no action")
        if action in self.noop_actions:
            return None
        skill = self.skill_map.get(action)
        if not skill or action not in self.supported_actions:
            raise Unbindable(f"no skill for action {action!r} on object {obj!r} on robot {self.manifest.robot!r}")
        if action == "Pick" and not obj:
            found = getattr(world, "found", None) if world is not None else None
            if not found:
                raise Unbindable("Pick requested but nothing has been found")
            obj = found
        if not obj:
            raise Unbindable(f"action {action!r} requires an object")

        nm = self.namemap
        to = getattr(nm, "to_loc" if action in self.location_actions else "to_obj", None)
        params = {"inputs": to(obj) if callable(to) else obj}
        if hasattr(nm, "build_params"):
            try:
                extra = nm.build_params(action, obj, world)
                if extra:
                    params.update(extra)
            except Exception:
                pass
        return skill, params



















































    def vlm_ask(self, prompt: str, step: Optional[dict] = None, node: Any = None):
        """A yes / no question on what the robot sees (the manifest's vlm VerifySpecs): the
        namemap's ``vlm_ask``; LookupError when it has none (the core then looks with Find)."""
        fn = getattr(self.namemap, "vlm_ask", None)
        if not callable(fn):
            raise LookupError("no VLM: the namemap has no vlm_ask()")
        return fn(prompt, step=step, node=node)
