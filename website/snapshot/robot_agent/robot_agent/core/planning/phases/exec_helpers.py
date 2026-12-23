























    def _bind(self, st, world):
        """``(skill, params)`` of a grounded step (None: a no-op); raises Unbindable. The step's object is
        already the robot's name (an ENV key / the object), so it goes in as is."""
        mapped = self.robot.bind(dict(st), world)
        if mapped is None:
            return None
        skill, p = mapped[0], dict(mapped[1] or {})
        a, o = st["action"], st["object"]
        rules = action_rules.active()
        if rules.args.get(a):                            # the pack's typed arguments of the action (S26); raises Unbindable
            p.update(action_rules.typed_params(rules, st, self._skill_params(skill)))
        if a in _LOC_ACTIONS or a in ("Find", "Pick"):
            p["inputs"] = self._query_of(st, o)          # the instance the person chose (which_one), else the name
        lang = getattr(self, "_run_lang", "en") or "en"
        if a in ("Say", "Announce") and not langdata.is_prompt_lang(lang):
            from .. import lexicon
            for k_ in ("inputs", "text"):
                if isinstance(p.get(k_), str) and p[k_].strip() and lexicon.lang_of(p[k_]) != lang[:2]:
                    p[k_] = self._in_lang(p[k_], lang)       # a Say in the user's language (F5.4)
        if a == "Find" and self.cfg["find_min_conf"] > 0 and "min_conf" in self._find_params:
            p["min_conf"] = self.cfg["find_min_conf"]
        if a == "Find" and self.cfg["find_verify"] and "verify" in self._find_params:
            p["verify"] = True
        return skill, p
