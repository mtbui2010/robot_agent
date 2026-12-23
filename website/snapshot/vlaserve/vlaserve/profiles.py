






















































    def check(self, spec: PolicySpec) -> list[str]:
        """Every disagreement between this robot and the policy. Empty means compatible."""
        problems = []
        missing = [c for c in spec.required_cameras if c not in self.cameras]
        if missing:
            problems.append(f"policy needs camera(s) {missing}; profile maps {sorted(self.cameras)}")
        extra = [c for c in self.cameras if c not in spec.cameras]
        if extra:
            problems.append(f"profile maps camera(s) {extra} the policy does not have "
                            f"(policy: {sorted(spec.cameras)})")
        if spec.state_dim is not None and self.state_dim is not None and self.state_dim != spec.state_dim:
            problems.append(f"state_dim: robot {self.state_dim}, policy {spec.state_dim}")
        if self.action_dim is not None and self.action_dim != spec.action_dim:
            problems.append(f"action_dim: robot {self.action_dim}, policy {spec.action_dim}")
        if self.action_names and spec.action_names and list(self.action_names) != list(spec.action_names):
            diff = [i for i, (a, b) in enumerate(zip(self.action_names, spec.action_names)) if a != b]
            problems.append(f"action_names differ (first mismatch at index {diff[0] if diff else 'length'}): "
                            "joint order must match training exactly")
        if spec.n_action_steps and self.fps:
            chunk_seconds = spec.n_action_steps / self.fps
            if chunk_seconds < 0.1:
                problems.append(f"a chunk of {spec.n_action_steps} steps lasts only "
                                f"{1e3 * chunk_seconds:.0f} ms at {self.fps} fps; inference must beat that")
        return problems
