



DEFAULT_URL          = os.environ.get("OLLAMA_URL", "http://localhost:11434")
# One model for every role (planner, understanding, translation, QA): 2026-10-09 comparison, qwen3-vl 8b-instruct
# as accurate as 32b and ~3x faster; one resident model also stops Ollama reloading between roles.
DEFAULT_TEXT_MODEL   = os.environ.get("OLLAMA_TEXT_MODEL", "qwen3-vl:8b-instruct")
DEFAULT_VISION_MODEL = os.environ.get("OLLAMA_VISION_MODEL", "qwen3-vl:8b-instruct")
# seconds before a call gives up (raises): a dead / hung server ends the run with a clear message instead of
# blocking it forever
DEFAULT_TIMEOUT_S    = float(os.environ.get("OLLAMA_TIMEOUT_S", "180"))
