# Changelog

All interface changes of embodiplan are listed here. Versions follow SemVer.
The action rules carry their own version, `embodiplan.ACTION_MODEL_VERSION`.

## 0.2.8 (action model 1.0)

### Changed
- `DEFAULT_HOST` is now `http://localhost:11434` (Ollama on the same machine). It was `http://ollama.aistations.org`, one network's address inside the library. A planner built without `host=` (and every factory, `get(...)` and `SAGEPlanner`) now talks to the local Ollama; with none running the call fails with a connection error. **Callers that relied on the old default must pass `host=`** (robot_agent passes the host of its planner config; when it leaves it `None` the new default applies). No other interface change; the action model is unchanged.

