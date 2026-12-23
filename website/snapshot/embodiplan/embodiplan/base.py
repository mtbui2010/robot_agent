


















































ROBOT_ACTIONS = [
    "MoveTo", "Find", "Pick", "Place", "PutIn",
    "Open", "Close", "TurnOn", "TurnOff",
    "Wash", "Sit", "LieOn", "Serve", "Wait",
]

# Optional cross-domain actions (e.g. ALFWorld's heat/cool/clean), opt-in via the
# EMBODIPLAN_EXTRA_ACTIONS env var so the DEFAULT vocabulary — and therefore every
# existing AI2-THOR prompt and cached result — stays byte-identical. The verifier
# imports ROBOT_ACTIONS, so it stays in sync automatically. Set the var BEFORE
# importing embodiplan, e.g. EMBODIPLAN_EXTRA_ACTIONS="Heat,Cool,Clean".
# PYPLANNER_EXTRA_ACTIONS is the pre-rename name, still honoured.
_extra = os.environ.get("EMBODIPLAN_EXTRA_ACTIONS") or os.environ.get("PYPLANNER_EXTRA_ACTIONS", "")
for _a in (x.strip() for x in _extra.split(",")):
    if _a and _a not in ROBOT_ACTIONS:
        ROBOT_ACTIONS.append(_a)



STEP_SCHEMA = """\
Each step is a JSON object with exactly two fields:
  "action" : one action from the list above (exact spelling)
  "object" : target in CamelCase, e.g. Apple, CoffeeMachine, Kitchen, DiningTable





































































class PlanMetrics:
    """Metrics collected for every generate_plan / replan call."""
    method:        str   = ""
    model:         str   = ""
    backend:       str   = ""
    latency_s:     float = 0.0
    llm_calls:     int   = 0
    input_tokens:  int   = 0
    output_tokens: int   = 0
    num_steps:     int   = 0
    parse_ok:      bool  = True
    notes:         str   = ""
    extra:         dict  = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def tokens_per_step(self) -> float:
        return self.total_tokens / self.num_steps if self.num_steps else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "method":          self.method,
            "model":           self.model,
            "backend":         self.backend,
            "latency_s":       round(self.latency_s, 3),
            "llm_calls":       self.llm_calls,
            "input_tokens":    self.input_tokens,
            "output_tokens":   self.output_tokens,
            "total_tokens":    self.total_tokens,
            "num_steps":       self.num_steps,
            "tokens_per_step": round(self.tokens_per_step, 1),
            "parse_ok":        self.parse_ok,
            "notes":           self.notes,
        }
























































































































































































































































































































































class BasePlanner(ABC):
    """
    Abstract base for all embodiplan methods.

    Accepts any supported backend (ollama / openai / anthropic) via LLMBackend.
    All subclasses use self._chat() — backend-agnostic.
    """








































    def _make_metrics(self, **kwargs) -> PlanMetrics:
        """Helper to create a PlanMetrics pre-filled with method/model/backend."""
        return PlanMetrics(
            method  = self.name,
            model   = self.model,
            backend = self.provider,
            **kwargs,
        )

    @abstractmethod
    def generate_plan(
        self,
        task: str,
        obs: str,
        visible_objects: list[str],
    ) -> tuple[list[dict], PlanMetrics]:
        ...

    @abstractmethod
    def replan(
        self,
        task: str,
        completed: list[dict],
        failed_step: dict,
        failure_reason: str,
        obs: str,
        visible_objects: list[str],
    ) -> tuple[list[dict], PlanMetrics]:
        ...
