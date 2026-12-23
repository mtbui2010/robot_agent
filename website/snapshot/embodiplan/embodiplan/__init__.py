









































from embodiplan.direct       import DirectPlanner
from embodiplan.cot          import CoTPlanner
from embodiplan.few_shot     import FewShotPlanner
from embodiplan.self_refine  import SelfRefinePlanner
from embodiplan.react        import ReActPlanner
from embodiplan.hierarchical import HierarchicalPlanner
from embodiplan.llm_router   import LLMRouterPlanner
from embodiplan.my_planner   import HierarchicalFewShotPlanner
from embodiplan.sage         import SAGEPlanner
from embodiplan.llmp         import LLMPPlanner
from embodiplan.saycan       import SayCanPlanner
from embodiplan              import action_model
from embodiplan.action_model import ACTION_MODEL_VERSION









__all__ = [
    "BasePlanner", "PlanMetrics", "LLMBackend", "parse_steps",
    "ROBOT_ACTIONS", "PROVIDER_MODELS", "DEFAULT_HOST", "DEFAULT_MODEL", "DEFAULT_BACKEND",
    "DirectPlanner", "CoTPlanner", "FewShotPlanner",
    "SelfRefinePlanner", "ReActPlanner", "HierarchicalPlanner", "LLMRouterPlanner",
    "HierarchicalFewShotPlanner", "SAGEPlanner", "GRACEPlanner",
    "direct", "cot", "few_shot", "self_refine", "react", "hierarchical", "llm_router",
    "hierarchical_few_shot", "sage", "grace",
    "get", "list_methods",
    "REGISTRY", "ALIASES", "DATA_DIR", "GT_DATASET",
    "action_model", "ACTION_MODEL_VERSION",
]



ALIASES: dict[str, str] = {"GRACE": "SAGE"}  # deprecated alias of SAGE


class _Registry(dict):
    """dict that also resolves deprecated method names (ALIASES) on lookup,
    without listing them when iterating."""

    def __getitem__(self, key):
        return super().__getitem__(ALIASES.get(key, key))

    def __contains__(self, key):
        return super().__contains__(ALIASES.get(key, key))

    def get(self, key, default=None):
        return super().get(ALIASES.get(key, key), default)


# ── Registry ──────────────────────────────────────────────────────────
REGISTRY: dict[str, type[BasePlanner]] = _Registry({
    "Direct":                DirectPlanner,
    "CoT":                   CoTPlanner,
    "Few-Shot CoT":          FewShotPlanner,
    "Self-Refine":           SelfRefinePlanner,
    "ReAct":                 ReActPlanner,
    "Hierarchical":          HierarchicalPlanner,
    "LLM Router":            LLMRouterPlanner,
    "Hierarchical Few-Shot": HierarchicalFewShotPlanner,
    "SAGE":                  SAGEPlanner,
    "LLM+P":                 LLMPPlanner,
    "SayCan":                SayCanPlanner,
})


def get(
    name: str,
    host: str  = DEFAULT_HOST,
    model: str = DEFAULT_MODEL,
    **kwargs,
) -> BasePlanner:
    """
    Instantiate a planner by registry name.

    Args:
        name:   One of "Direct", "CoT", "Few-Shot CoT", "Self-Refine",
                        "ReAct", "Hierarchical", "LLM Router".
        host:   Ollama server URL.
        model:  Ollama model name.
        **kwargs: Method-specific options (e.g. max_steps for ReAct).

    Returns:
        A ready-to-use BasePlanner instance.

    Example:
        planner = embodiplan.get("ReAct", model="llama3.2", max_steps=12)
    """
    cls = REGISTRY.get(name)
    if cls is None:
        available = ", ".join(f'"{k}"' for k in REGISTRY)
        raise ValueError(f"Unknown method '{name}'. Available: {available}")
    # provider and api_key are passed via **kwargs if supplied
    return cls(host=host, model=model, **kwargs)


def list_methods() -> list[dict]:
    """Return info about all registered planning methods."""
    return [
        {"name": name, "class": cls.__name__, "description": cls.description}
        for name, cls in REGISTRY.items()
    ]



def direct(host: str = DEFAULT_HOST, model: str = DEFAULT_MODEL,
           provider: str = DEFAULT_BACKEND, api_key: str = "") -> DirectPlanner:
    """Baseline: single LLM call → JSON plan."""
    return DirectPlanner(host=host, model=model, provider=provider, api_key=api_key)

