




## Rules

1. Keep the public API (`__all__`) backwards compatible within 0.x; robot_agent pins `>=0.2.1,<0.3`.
2. Bump SemVer, `ACTION_MODEL_VERSION` (for action rule changes) and [CHANGELOG.md](CHANGELOG.md) on interface changes.
3. Keep tests offline: no LLM server, no network.
4. Keep this file short: one-line rules and links; details go in `docs/*.md`.

## Test

`PYTHONPATH=$PWD python -m pytest -q tests`
