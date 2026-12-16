"""Response models of the routes the dashboard uses (OpenAPI for robotapp).

They describe the JSON these routes already return; they do not change it.
Every model allows extra fields, and the routes use
``response_model_exclude_unset=True`` (:data:`OPEN`), so a key the handler did
not send is not added and a key the model does not list is not dropped.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict

# route kwargs: keep the handler's keys exactly
OPEN = {'response_model_exclude_unset': True}


class _Open(BaseModel):
    model_config = ConfigDict(extra='allow')


# --- generic -----------------------------------------------------------------
class Ok(_Open):
    ok: bool
    error: Optional[str] = None


class OkName(Ok):
    name: Optional[str] = None


class OkCount(Ok):
    count: Optional[int] = None


class OkValue(Ok):
    value: Any = None


class OkText(Ok):
    text: Optional[str] = None


# --- robot -------------------------------------------------------------------
class RobotLanguages(_Open):
    robot: str
    language: str                 # the default language (manifest `language`)
    languages: list[str]          # the languages on at this site (a subset of `supported`), the default first; [] when the manifest names none
    declared: bool = True         # the manifest names a language at all; False: the dashboard offers only "detect"
    supported: list[str] = []     # what the manifest says it can talk in; `languages` is what this site has switched on (a subset)


class LanguagesIn(_Open):
    languages: list[str]          # the languages to switch on: a non-empty subset of `supported`


def _pack_keys_in_schema(schema: dict) -> None:
    """Document the keys ``core/pack/report.py`` adds (Step S27a) in the OpenAPI schema. They are not model fields: the model's
    fields stay the six old keys (tests/test_manifest_snapshot.py), and an extra key of the answer passes through (extra='allow')."""
    schema.setdefault('properties', {}).update({
        'pack': {'type': 'object', 'title': 'Pack', 'description': "the robot's pack header: schema, name, version, extends"},
        'goal_kinds': {'type': 'object', 'title': 'Goal Kinds', 'description': 'kind -> {feasible, needs, slots}'},
        'question_kinds': {'type': 'array', 'items': {'type': 'string'}, 'title': 'Question Kinds',
                           'description': 'the kinds the robot\'s questions carry'},
        'backend': {'type': 'string', 'title': 'Backend', 'description': 'what the robot pack runs on (body_capabilities)'},
        'provides': {'type': 'array', 'items': {'type': 'string'}, 'title': 'Provides',
                     'description': 'the capabilities this robot-backend pair serves'},
        'unsupported': {'type': 'array', 'items': {'type': 'string'}, 'title': 'Unsupported',
                        'description': 'declared by the robot, not served here (capability or capability/command)'}})


class RobotManifest(_Open):
    """``GET /robot/manifest``: what a fleet manager needs to know of this robot (docs/fleet_seams.md); read-only.
    When the robot's pack can be read the answer also has ``pack``, ``goal_kinds`` and ``question_kinds`` (core/pack/report.py)."""
    model_config = ConfigDict(extra='allow', json_schema_extra=_pack_keys_in_schema)
    robot: str                    # the manifest's `robot`
    version: str                  # the manifest's `version`
    plan_actions: list[str] = []  # the abstract actions a plan may use on this robot (sorted)
    capabilities: dict = {}       # the manifest's `capabilities`
    places: list[str] = []        # the ENV keys of the ACTIVE site (the robot's own place names)
    site: str = ''                # the active site (location); '' when the configs have no sites


# --- emergency stop ------------------------------------------------------------
class EstopState(_Open):
    estopped: bool                # the agent's latch: no command runs while true
    hook: bool                    # the robot pack implements the stop; false: only the agent can stop


class EstopResult(EstopState):
    ok: bool
    code: str = ''                # a FailureCode value when ok is false
    msg: str = ''
    cancelled: list = []
    errors: dict = {}
    unconfirmed: list = []        # hooks that gave no confirmation that they stopped
    run_id: Optional[str] = None


# --- who may command (api/dashboards.py) -------------------------------------
class DashboardAccess(_Open):
    allowed: bool                 # may the page (or program) that asks command this agent and clear its stop?
    reason: str = ''              # why not, with the line below
    command: str = ''             # the make api-add line that would trust this page ('' when no line would help)
    dashboards: list[str] = []    # the list in words; empty for a page that is not allowed


# --- teleop ------------------------------------------------------------------
class TeleopFunction(_Open):
    name: str
    label: str
    available: bool               # a fresh state has arrived (the function is running)
    state: Optional[dict] = None  # its last state (core/teleop.py): state, ready, gripper_open, speed, input_age_s, stalled
    age_s: Optional[float] = None


class TeleopList(_Open):
    functions: list[TeleopFunction]


class TeleopEnableIn(_Open):
    on: bool
    confirm: bool = False         # required for on=true: a person is next to the robot


class TeleopModeIn(_Open):
    mode: str                     # a trigger mode the function lists in its state's `modes` (leader_follow)


class TeleopStartIn(_Open):
    confirm: bool = False         # required: a person is next to the robot


class TeleopSpeedIn(_Open):
    scale: float                  # 0..1, a fraction of the function's top speed


# --- poses ---------------------------------------------------------------------
class Pose(_Open):
    id: str
    label: str
    plan: str                     # one or more steps, written like a shortcut button's plan


class PoseIn(_Open):
    label: str
    plan: str


class PoseUpdate(_Open):
    label: Optional[str] = None
    plan: Optional[str] = None


class PoseList(_Open):
    speed: float                  # the one speed every pose runs at, 0.05..1
    poses: list[Pose]
    defaults_missing: int = 0     # seed poses of the robot package that are not in the list


class PoseSpeed(_Open):
    speed: float


class PoseDefaults(_Open):
    added: int


class PoseRun(_Open):
    isdone: bool
    msg: str = ''
    plan: str = ''                # the plan that ran (with the speed applied)


# --- recorder ----------------------------------------------------------------
class RecorderStatus(_Open):
    available: bool               # a fresh state has arrived: robot_teleop's recorder is running
    state: Optional[dict] = None  # {state: idle|recording|saving, episode, prompt, elapsed_s, counts, last, error, ready, root}
    age_s: Optional[float] = None
    dir: Optional[str] = None
    teleop: Optional[str] = None  # the teleop function switched on / off with the recording
    fields: list[str] = []        # the prompt fields the form shows, in order


class RecorderPromptIn(_Open):
    fields: dict[str, str]
    avoid: Optional[str] = None   # the sentence made last time: the next one is another sentence when there is one


class RecorderPrompt(_Open):
    prompt: str


class RecorderStartIn(_Open):
    prompt: str
    meta: Optional[dict] = None


class RecorderStopIn(_Open):
    label: str                    # success | failure | discard


class RecordingList(_Open):
    dir: str
    modes: list[str] = []          # the robot modes the listed episodes have (and the crop's modes)
    crop: Optional[dict] = None    # the robot's export crop spec (RECORDER config) or None: the export may cut the camera views with it
    episodes: list[dict]          # rows: id, day, episode, prompt, label, summary{...}, edit?, or {id, error}
    totals: dict                  # episodes, hours, success, failure, excluded


class RecordingSets(_Open):
    current: str                  # '' = the data folder itself
    sets: list[dict]              # {name, episodes}


class RecordingSetIn(_Open):
    name: str


class RecordingSetRenameIn(_Open):
    name: str
    new_name: str


class RecordingDetail(_Open):
    id: str
    prompt: str = ''
    summary: dict = {}
    series: dict = {}             # t, joints (arm joints x N), gripper, gripper_cmd; two-arm: joint_names, gripper_names, grippers
    cameras: dict = {}            # name -> {frames, first_t}
    edit: Optional[dict] = None


class RecordingEditIn(_Open):
    trim_start_s: Optional[float] = None
    trim_end_s: Optional[float] = None
    label: Optional[str] = None   # success | failure: overrides the label given when recording
    exclude: Optional[bool] = None
    note: Optional[str] = None
    robot_mode: Optional[str] = None   # overrides the mode recorded with the episode (left | right | front ...)
    prompt: Optional[str] = None       # overrides the prompt recorded with the episode (used by the list and the export; the raw files are not changed)


class RecordingEdit(_Open):
    version: int = 1


class RecordingTrashed(_Open):
    ok: bool
    trash: str                    # where the episode went: <data>/trash/<day>/<ep>


class RecordingAutoCleanIn(_Open):
    ids: Optional[list[str]] = None   # only these episodes (default: all)
    overwrite: bool = False           # also replace an existing trim


class RecordingAutoClean(_Open):
    cleaned: int
    skipped: int
    rows: list[dict] = []


class RecordingExportIn(_Open):
    name: str
    fps: int = 30
    action: str = 'future_state'  # future_state | servo | ref | leader (two-arm episodes)
    leader: str = 'filtered'      # with action leader: filtered | raw leader stream
    horizon_s: float = 0.3
    labels: list[str] = ['success']
    crop: bool = False            # cut the camera views with the robot's crop spec (RECORDER config)
    auto_trim: bool = True        # an episode with no saved trim is cut to its suggested range: the idle start and end, where nothing changes, are left out


class RecordingExport(_Open):
    manifest: str
    episodes: int
    hours: float
    command: str = ''


# --- skills ------------------------------------------------------------------
class SkillInfo(_Open):
    name: str
    type: str
    description: Optional[str] = None
    module_path: Optional[str] = None
    func_name: Optional[str] = None
    url: Optional[str] = None
    timeout: Optional[float] = None
    method: Optional[str] = None
    headers: Optional[dict] = None          # values are '' (docs/secrets.md)
    headers_set: list[str] = []             # the headers that have a stored value
    plan: Optional[str] = None
    aliases: list[str] = []


class SkillStatus(_Open):
    ok: bool
    error: str = ''


class AgentValue(_Open):
    value: Any = None


# --- agent -------------------------------------------------------------------
class WorldStateOut(_Open):
    arrived: Optional[str] = None
    found: Optional[str] = None
    holding: Optional[str] = None
    opened: list[str] = []
    on: list[Any] = []
    holding_since: Optional[float] = None
    found_pose: Optional[Any] = None
    holding_pose: Optional[Any] = None
    # per field: {source: sensor | operator | belief | unknown, ts, ...}; opened also has containers /
    # unconfirmed (docs/guard.md)
    provenance: Optional[dict[str, Any]] = None


class CancelResult(_Open):
    ok: bool
    cancelled: list = []
    errors: dict = {}
    unconfirmed: list = []
    run_id: Optional[str] = None


class QaEndResult(_Open):
    ok: bool
    listens_released: Any = None


# --- runs --------------------------------------------------------------------
class RunInfo(_Open):
    run_id: str
    robot_id: Optional[str] = None
    user_id: Optional[str] = None
    role: Optional[str] = None
    state: str
    goal: Optional[str] = None
    created: Optional[float] = None
    updated: Optional[float] = None
    outcome: Optional[str] = None
    cancel_requested: Optional[bool] = None
    awaiting: Optional[str] = None
    pending: list = []
    n_events: Optional[int] = None
    client_ref: Optional[dict] = None   # only on a run started with one (docs/fleet_seams.md)
    events: Optional[list[dict]] = None


class RunList(_Open):
    active: Optional[str] = None
    runs: list[RunInfo] = []
    stopping: list[str] = []        # what was running at a Stop and has not ended; commands are refused meanwhile


class RunControlResult(_Open):
    run_id: Optional[str] = None
    action: str
    ok: bool
    reason: Optional[str] = None
    code: Optional[str] = None
    intent: Optional[str] = None
    intent_source: Optional[str] = None
    status: Optional[dict] = None


class RunMetrics(_Open):
    run_id: Optional[str] = None
    task_run_id: Optional[str] = None
    robot_id: Optional[str] = None
    user_id: Optional[str] = None
    goal: Optional[str] = None
    loop: Optional[str] = None
    started: Optional[float] = None
    duration_s: Optional[float] = None
    outcome: Optional[str] = None
    status: Optional[str] = None
    llm_calls: int = 0
    llm_errors: int = 0
    llm_latency_ms: float = 0.0
    planner_calls: int = 0
    skill_calls: int = 0
    replans: int = 0
    failure_codes: dict[str, int] = {}
    success: bool = False
    verified_success: bool = False
    live: Optional[bool] = None


class RunRecordOut(_Open):
    run_id: str
    path: Optional[str] = None
    live: bool = False
    n_rows: int = 0
    rows: list[dict] = []


# --- plan check --------------------------------------------------------------
class PlanFinding(_Open):
    line: int                     # from 1, in the given text
    step: str                     # '' for a line that is no step
    message: str
    code: Optional[str] = None    # problems only: syntax | unknown_skill | precondition | holding_at_end


class PlanCheck(_Open):
    ok: bool                      # no problem, nothing held at the end, no missing skill
    checked: bool                 # every step could be judged
    problems: list[PlanFinding]
    unchecked: list[PlanFinding]
    skills: list[str]
    missing_skills: list[str]
    places: list[str]
    holding_at_end: list[str]
