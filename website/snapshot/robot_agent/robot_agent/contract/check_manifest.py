"""Contract test: does a robot's manifest.yaml match its skills?

    python -m robot_agent.contract.check_manifest <pkg_dir> [--manifest PATH] [--strict]

``<pkg_dir>`` is the robot package directory (``my_robot/my_robot``),
its repo root (``my_robot``) or an importable package name. Nothing of the
robot is imported and no ROS is needed: the skill registry is read the way
``SkillRegistry`` builds it (``configs/skills_config.py`` ``SKILL_CONFIGS`` +
the saved ``skills.json``), and skill signatures are read from source.

Errors (exit 1):
  * the manifest does not load (bad field, unknown FailureCode in ``errors`` ...)
  * a manifest skill is not in the registry, or its module / function is missing
  * a manifest param the function cannot take (no such kwarg and no ``**kwargs``)
  * a function parameter without default that the manifest does not declare
  * a ``sensor`` verify naming a skill the robot does not have
  * ``planner.seed_memory`` naming a file that does not exist or is not JSONL
Warnings (exit 1 only with --strict): unknown manifest keys, an action the
namemap's ``SKILL_MAP`` binds to a different skill, skills that cannot be
inspected (external / defined indirectly).

From a robot package's own tests::

    from robot_agent.contract.check_manifest import assert_manifest_matches
    def test_manifest(): assert_manifest_matches(Path(__file__).parents[1] / "my_robot")
"""





























    def format(self) -> str:
        head = (f"manifest {self.manifest.source} ({self.manifest.robot}, {len(self.manifest.skills)} skills)"
                if self.manifest else f"manifest of {self.pkg_dir}")
        lines = [head + f": {len(self.errors)} error(s), {len(self.warnings)} warning(s)"]
        lines += [f"  ERROR   {e}" for e in self.errors]
        lines += [f"  warning {w}" for w in self.warnings]
        lines += [f"  note    {n}" for n in self.notes]
        return "\n".join(lines)













































































































































































































        real = known(s.name)
        if real is None:
            rep.errors.append(f"{where}: not in the skill registry (configs/skills_config.py / skills.json)")
            continue




















        declared = set(s.param_names)
        for p in s.param_names:
            if p not in sig.named and not sig.var_kw:
                rep.errors.append(f"{where}: param {p!r} is not accepted by {d['func_name']}() "
                                  f"(takes {', '.join(sorted(sig.named)) or 'nothing'})")
        for p in sorted(sig.required - declared):
            rep.errors.append(f"{where}: {d['func_name']}() requires {p!r}, which the manifest params do not declare")




























































def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m robot_agent.contract.check_manifest",
                                 description="Check a robot's manifest.yaml against its skills.")
    ap.add_argument("pkg_dir", help="robot package dir, its repo root, or an importable package name")
    ap.add_argument("--manifest", default=None, help="manifest file (default: <pkg>/configs/manifest.yaml)")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    a = ap.parse_args(argv)
    try:
        rep = check(a.pkg_dir, a.manifest)
    except FileNotFoundError as e:
        print(f"[check_manifest] {e}", file=sys.stderr)
        return 2
    print(rep.format())
    return 1 if rep.errors or (a.strict and rep.warnings) else 0
