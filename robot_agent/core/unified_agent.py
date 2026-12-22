import asyncio, base64, threading, time

from . import direct_command, estop, model_steps
from .planning.step_request import steps_planner
from .run_control import begin_run, cancel_requested, wait_if_paused
from ..contract import group_answer, step_answer
from .hook_effect import run_effect_hook
from typing import AsyncIterator, Any

# Direct-mode narration says a step's `inputs` only; these skills' `options` too when they have no
# inputs. `ask` is not narrated now (Announcer.SILENT_ACTIONS: it says its own question).
_SAY_OPTIONS = {'ask'}


def _encode_log_image(img: Any) -> str | None:
    """Encode an image value to a base64 JPEG string.

    Skills produce numpy RGB (HxWx3 uint8); we convert to BGR and JPEG-encode.
    Other types (bytes already-jpeg, base64 str, PIL) are best-effort.
    Returns ``None`` if encoding fails or the input isn't an image.
    """
    if img is None:
        return None
    try:
        import numpy as np
        import cv2
        if isinstance(img, np.ndarray):
            arr = img
            if arr.ndim == 3 and arr.shape[2] == 3:
                arr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
            ok, buf = cv2.imencode('.jpg', arr)
            if not ok:
                return None
            return base64.b64encode(buf.tobytes()).decode('ascii')
    except Exception:
        pass
    try:
        from PIL import Image
        import io
        if isinstance(img, Image.Image):
            buf = io.BytesIO()
            img.convert('RGB').save(buf, format='JPEG')
            return base64.b64encode(buf.getvalue()).decode('ascii')
    except Exception:
        pass
    if isinstance(img, (bytes, bytearray)):
        return base64.b64encode(bytes(img)).decode('ascii')
    if isinstance(img, str):
        return img
    return None


def _flagged(answer):
    """A dict answer with its failure said in ``isdone``; None is a failed ``NoAnswer``. Anything else is left alone: a
    plan cannot read it and the run ends with an error (a direct step) or the group's verdict decides."""
    return step_answer(answer) if answer is None or isinstance(answer, dict) else answer


def _emit_world(emit, node, skill=None, params=None, result=None, group=False) -> None:
    """Update the persisted WorldState and emit a ``world`` event so the
    dashboard's Robot State panel stays current in the open-loop / direct paths
    too (these run raw skills, so there is no symbolic ``apply_effect``).

    Two sources, both best-effort:
      * symbolic — if a ``skill`` just ran and the robot's ``sage_namemap``
        defines ``apply_skill_effect(world, skill, params, result)``, apply it
        (sets ``found``/``holding``/``opened`` from the executed skill);
      * sensor — ``reconcile_world`` refreshes ``arrived`` from localization.
    Never breaks a run.
    """
    try:
        from ..state import current
        from .planning.loop import reconcile_world, _robot_namemap, _read_robot_xy
        st = current()
        world = st.world
        if skill:
            namemap = _robot_namemap()
            fn = getattr(namemap, 'apply_skill_effect', None) if namemap else None
            if callable(fn):
                try:
                    from ..spoken import real_step
                    skill, params = real_step(skill, params)    # 이동->move::식탁->table → move, table
                    run_effect_hook(fn, world, skill, params, result, node, group)
                except Exception:
                    pass
        reconcile_world(node, world)
        wd = world.to_dict()
        # Flag a cached object pose the base has moved away from (display + reuse).
        try:
            wd['found_pose_stale'] = world.found_pose_is_stale(_read_robot_xy(node))
        except Exception:
            pass
        emit({'event': 'world', 'world': wd})
        try:
            st.save_world()
        except Exception:
            pass
    except Exception:
        pass


def _client_data_root():
    """Client-side data root for captured datasets: ``~/.<robot_pkg>`` (on
    Windows ``~/Documents/.<robot_pkg>``), named after the running robot."""
    import sys
    from pathlib import Path
    try:
        from ..state import current
        name = '.' + current().robot_pkg
    except Exception:
        name = '.robot_agent'
    home = Path.home()
    if sys.platform.startswith('win'):
        return home / 'Documents' / name
    return home / name


def _begin_dataset(enabled, mode: str = 'backend') -> str | None:
    """Start per-run vision capture when `log_data` is on. Best-effort.

    ``mode='backend'`` opens a capture dir under ~/.<robot_pkg> (thread-local,
    read by recognition) and returns its path. ``mode='frontend'`` instead turns
    on dataset streaming, so the vision inputs/outputs travel over the agent
    WebSocket and the dashboard stores them — the backend writes nothing.
    """
    if not enabled:
        return None
    if mode == 'frontend':
        try:
            from ..skills import set_stream_dataset
            set_stream_dataset(True)
        except Exception:
            pass
        return None
    try:
        import time
        from ..skills import set_dataset_dir
        d = _client_data_root() / 'vision_logs' / time.strftime('%Y%m%d-%H%M%S')
        d.mkdir(parents=True, exist_ok=True)
        set_dataset_dir(str(d))
        return str(d)
    except Exception:
        return None


def _end_dataset(keep: bool = True, path: str | None = None) -> None:
    """Stop capture. With ``keep=False`` (failed-only filter and the run did not
    fail) the backend capture dir is discarded so only failed cases survive."""
    try:
        from ..skills import clear_dataset_dir, clear_stream_dataset
        clear_dataset_dir()
        clear_stream_dataset()
    except Exception:
        pass
    if not keep and path:
        try:
            import shutil
            shutil.rmtree(path, ignore_errors=True)
        except Exception:
            pass


def _is_failure_event(ev: dict) -> bool:
    """True when an event marks this run as a failed case — used by the
    "log failed only" filter. Covers execution failures (a step returning
    ``isdone: False`` / ``status: failed``), run-level errors, and SAGE
    planning-time symbolic violations."""
    try:
        name = ev.get('event')
        if name == 'error':
            return True
        if name == 'step_done':
            if ev.get('status') == 'failed':
                return True
            res = ev.get('result')
            if isinstance(res, dict) and res.get('isdone') is False:
                return True
        if name == 'done':
            st = ev.get('status')
            if st is not None:
                return st not in ('success', 'planned', 'understood')
            return ev.get('success') is False
        # SAGE: symbolic precondition violations found while planning.
        if name == 'plan_step' and ev.get('phase') == 'verified' and ev.get('ok') is False:
            return True
        if name == 'plan_step' and ev.get('violations'):
            return True
        if name == 'replan':
            return True
    except Exception:
        pass
    return False


def _make_log_fn(emit, step_index: int, allow_say: bool = True):
    """Build a per-step ``log_fn`` that turns a raw skill dict into a
    ``step_log`` WebSocket event. Extracts ``log_image`` (numpy RGB →
    base64 JPEG) and any streamed ``dataset`` payload (rgb/depth/results, sent
    when the frontend log target is active); the rest of the dict is
    JSON-serialised and shown under the step in the execution panel.
    """
    def log_fn(raw: Any):
        if not isinstance(raw, dict):
            raw = {'value': raw}
        img = raw.get('log_image')
        dataset = raw.get('dataset')
        # A skill can report progress mid-step with log_data({'say': '...'}) —
        # forwarded as the event's `say` so the dashboard speaks it.
        say = raw.get('say')
        # HRI skills (hri.reply / hri.ask) drive the browser directly:
        # `speak` is voiced unconditionally — it is the skill's output, not
        # narration — and `listen` asks the dashboard to capture one phrase and
        # POST it to /agent/listen/{id}.
        speak = raw.get('speak')
        listen = raw.get('listen')
        alarm = raw.get('alarm')            # an emergency-call skill (simulated): the browser plays the siren, in order
        qa_state = raw.get('qa_state')      # a qa skill running / over: the dashboard's "End Q&A" button
        choose = raw.get('choose')          # an ask skill did not understand: its options as buttons (utils.choose_open)
        data = {k: v for k, v in raw.items()
                if k not in ('log_image', 'log_image_reset', 'dataset', 'say', 'speak', 'speak_lang', 'speak_id',
                             'speak_rate', 'listen', 'alarm', 'qa_state', 'choose', 'choose_close')}
        ev = {
            'event': 'step_log',
            'step': step_index,
            'data': _serialize_result(data),
            'log_image': _encode_log_image(img),
            'ts': time.time(),
        }
        if dataset is not None:
            ev['dataset'] = _serialize_result(dataset)
        # log_data({'log_image_reset': True}) clears the dashboard's log image
        # (e.g. qa, before each answer, so a stale picture is never shown).
        if raw.get('log_image_reset'):
            ev['log_image_reset'] = True
        if allow_say and isinstance(say, str) and say.strip():
            ev['say'] = say
        if isinstance(speak, str) and speak.strip():
            ev['speak'] = speak
            ev['speak_lang'] = raw.get('speak_lang')
            if raw.get('speak_id'):           # the skill waits for "spoken" (POST /agent/listen/<id>)
                ev['speak_id'] = raw.get('speak_id')
            if raw.get('speak_rate'):         # the call's rate= / HRI_CONFIGS.speech_rate (was dropped here)
                ev['speak_rate'] = raw.get('speak_rate')
        if isinstance(listen, dict):
            ev['listen'] = _serialize_result(listen)
        if isinstance(alarm, dict):
            ev['alarm'] = _serialize_result(alarm)
        if isinstance(qa_state, dict):
            ev['qa_state'] = _serialize_result(qa_state)
        if isinstance(choose, dict):
            ev['choose'] = _serialize_result(choose)
        if raw.get('choose_close'):
            ev['choose_close'] = raw.get('choose_close')
        emit(ev)
    return log_fn


def _serialize_result(obj: Any) -> Any:
    """Recursively make a skill result JSON-safe.

    Primitive types are kept as-is.  Large / non-serialisable objects are
    replaced with a summary dict: {"__type__": "<name>", ...size info...}.
    """
    # numpy scalars must be checked FIRST: np.bool_ is a subclass of int in
    # modern numpy, so the primitive branch below would leak it through to
    # json.dumps and crash with "Object of type bool_ is not JSON serializable".
    try:
        import numpy as np
        if isinstance(obj, np.ndarray):
            return {'__type__': 'ndarray', 'shape': list(obj.shape), 'dtype': str(obj.dtype)}
        if isinstance(obj, np.generic):
            obj = obj.item()  # fall through to primitive / NaN handling below
    except ImportError:
        pass

    # NaN / +Inf / -Inf are not valid JSON — replace with None so the browser's
    # JSON.parse doesn't choke on tokens like `NaN`.
    if isinstance(obj, float):
        import math
        return obj if math.isfinite(obj) else None

    if obj is None or isinstance(obj, (bool, int, str)):
        return obj

    if isinstance(obj, dict):
        return {k: _serialize_result(v) for k, v in obj.items()}

    if isinstance(obj, (list, tuple)):
        return [_serialize_result(v) for v in obj]

    # PIL Image
    try:
        from PIL import Image
        if isinstance(obj, Image.Image):
            return {'__type__': 'image', 'mode': obj.mode, 'size': list(obj.size)}
    except ImportError:
        pass

    # bytes / bytearray
    if isinstance(obj, (bytes, bytearray)):
        return {'__type__': type(obj).__name__, 'size': len(obj)}

    # fallback
    return {'__type__': type(obj).__name__, 'repr': repr(obj)[:200]}


def _loop_translates(planner, options) -> bool:
    """Does the assistant loop's own language layer (``input_pivot`` translate | both: ENV names given to the translator, the original kept for
    ``said``) read the request, so that the plain translation here must not run first? Then the task reaches the loop in the user's language."""
    import os
    from .planning.planner_names import is_assist
    sage = is_assist(planner, os.environ.get('ROBOT_AGENT_PLANNER'))
    pivot = str((options or {}).get('input_pivot') or os.environ.get('ROBOT_AGENT_INPUT_PIVOT') or 'none').lower()
    return bool(sage and pivot in ('translate', 'both'))


def _goals_replace_translation(planner, options) -> bool:
    """Typed ``goals`` from the caller (a fleet manager) that the assistant loop will take (``accept_goals`` named in the run's options): the prompt is
    only the caller's label of those goals and no planner reads it as a request, so the plain translation (an LLM call of 10-20 s that can
    also change the sense of an English label) is skipped. Anything else (no goals, another planner, ``accept_goals`` not given in the
    options) translates as before."""
    import os
    from .planning.planner_names import is_assist
    o = options or {}
    goals = o.get('goals')
    accepted = str(o.get('accept_goals', '')).lower() in ('1', 'true', 'yes', 'on')
    return bool(isinstance(goals, list) and goals and accepted and is_assist(planner, os.environ.get('ROBOT_AGENT_PLANNER')))


def _given_goals(assist: bool, options) -> dict:
    """``run_blocking``'s ``goals`` from the run's options (``/ws/agent`` puts a caller's typed goals there): only the AssistLoop takes
    them, and only with its ``accept_goals`` on; none given: no argument (the call is the one it always was)."""
    goals = (options or {}).get('goals')
    return {'goals': list(goals)} if assist and isinstance(goals, list) and goals else {}


def _in_pack_script(text) -> bool:
    """Is the text written in the script of a language with a pack (``script.letters``; Korean ships one)?"""
    from .planning import langdata
    return langdata.any_script(text)


class UnifiedAgent:
    def __init__(self, skill_registry, device_manager):
        self.skill_registry = skill_registry
        self.device_manager = device_manager
        self._llm_cfg: dict = {}

    def configure_llm(self, cfg: dict):
        self._llm_cfg = cfg

    def effective_llm_cfg(self, card: str = 'llm') -> dict:
        """The LLM config of the card *card* (``llm``; ``plan`` for the planner):
        an explicit ``_llm_cfg`` (set via ``/agent/llm-config``) takes
        precedence; otherwise the card's first answering line. The in-memory
        ``_llm_cfg`` is cleared on restart, the card is not."""
        if self._llm_cfg:
            return self._llm_cfg
        try:
            if card == 'llm':
                return self.device_manager.active_llm_config()
            return self.device_manager.active_llm_config(card)
        except Exception:
            return {}

    # ------------------------------------------------------------------
    # Main async entry — yields events to WebSocket
    # ------------------------------------------------------------------
    @steps_planner      # planner 'steps': a sentence becomes a plan of skill steps (planning/step_request.py)
    async def run(self, prompt: str, lang: str = 'en',
                  planner: str | None = None,
                  plan_only: bool = False, log_data: bool = False,
                  log_mode: str = 'backend', log_all: bool = True,
                  options: dict | None = None) -> AsyncIterator[dict]:
        q: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_event_loop()
        # Failure tracking for the "log failed cases only" filter: a step that
        # returns isdone False, a run-level error, or SAGE symbolic violations.
        failed = {'v': False}

        def emit(event: dict):
            if not log_all and not failed['v'] and _is_failure_event(event):
                failed['v'] = True
            asyncio.run_coroutine_threadsafe(q.put(estop.say_why_ended(event)), loop)

        def _blocking():
            _ds_dir = None
            try:
                begin_run(own_run=True)   # drop a past cancel; refused: cancelled
                emit({'event': 'start', 'prompt':prompt})
                _ds_dir = _begin_dataset(log_data, log_mode)
                if _ds_dir:
                    emit({'event': 'log_dir', 'log_dir': _ds_dir})

                prompt_en = prompt
                if lang != 'en' and not _loop_translates(planner, options) and not _goals_replace_translation(planner, options):
                    emit({'event': 'status', 'msg': 'Translating...'})
                    from ..utils import translate
                    prompt_en = translate(prompt, to_language='english',
                                         llm_cfg=self._llm_cfg)
                    emit({'event': 'translated', 'text': prompt_en})

                # Closed-loop path. Activated either by an explicit UI planner
                # choice ('assist' | 'sage_plain' | 'direct' | a plug-in planner; planning/planner_names.py) or the
                # ROBOT_AGENT_CLOSED_LOOP=1 env gate. The legacy open-loop flow below remains the default fallback.
                import os as _os
                from .planning.planner_names import loop_choice
                # the ClosedLoop backend ('package.module:Class' / an entry point too) and AssistLoop or not
                _planner, _assist = loop_choice(planner, _os.environ.get('ROBOT_AGENT_PLANNER'))
                if (_planner is not None or plan_only
                        or _os.environ.get('ROBOT_AGENT_CLOSED_LOOP') == '1'):
                    from .planning.loop import ClosedLoop
                    _kw = {'planner': _planner} if _planner else {}
                    # 'assist': the backend plans; AssistLoop adds understanding / clarification and a guard per step
                    # (planning/assist_loop.py). 'sage_plain' = the plain ClosedLoop around the same planner.
                    _Loop = ClosedLoop
                    if _assist:
                        from .planning.assist_loop import AssistLoop as _Loop, ASSIST_OPTIONS
                        _kw = {'original': prompt, **{k: v for k, v in (options or {}).items() if k in ASSIST_OPTIONS}}
                        if (options or {}).get('generator'):
                            # the planner behind 'assist' (default ROBOT_AGENT_SAGE_GENERATOR / the sage backend)
                            _kw['generator'] = options['generator']
                    _lp = _Loop(self, emit=emit, **_kw)
                    from ..observe.record import note_loop
                    note_loop(_lp, prompt_en, lang, plan_only, kwargs=_kw)   # RunRecord context (replay)
                    for _ev in _lp.run_blocking(prompt_en, lang, plan_only=plan_only, **_given_goals(_assist, options)):
                        emit(_ev)
                    return

                emit({'event': 'status', 'msg': 'Generating task plan...'})
                from ..observe.record import note_direct
                note_direct(prompt_en, lang, kind='open')                  # RunRecord context
                from ..connect.llm import init_llm_client
                llm = init_llm_client(cfg=self.effective_llm_cfg('plan'))

                from ..state import current
                from .planning.direct_prompt import plan_answer
                from .planning.robot import RobotView
                # the direct planner's prompt, built from the robot (docs/direct_prompt.md); the
                # llm_direct backend asks the same way
                plan = plan_answer(llm, RobotView.load(current().robot_pkg), prompt_en)

                emit({'event': 'plan_raw', 'plan': plan})

                emit({'event': 'plan', 'plan': plan})

                if '::' not in plan:
                    emit({'event': 'error', 'msg': 'LLM returned no valid task plan'})
                    return

                tasks = self._parse_plan(plan)
                node = self.device_manager._ros_node
                ctx: dict = {'isdone': True}
                _emit_world(emit, node)   # initial Robot State snapshot

                for i, task_group in enumerate(tasks):
                    emit({'event': 'step_start', 'step': i + 1,
                          'total': len(tasks), 'task': str(task_group)})

                    if not ctx.get('isdone', True):
                        emit({'event': 'stopped', 'msg': 'Previous step failed'})
                        break

                    wait_if_paused()     # a paused run holds here, between two steps
                    if cancel_requested():
                        emit({'event': 'stopped', 'msg': 'Cancelled by user'})
                        break

                    log_fn = _make_log_fn(emit, i + 1)
                    if len(task_group) == 1:
                        ret = self._exec_task(task_group[0], node, ctx, log_fn=log_fn)
                    else:
                        ret = self._exec_parallel(task_group, node, ctx, log_fn=log_fn)

                    ctx.update(ret)
                    emit({'event': 'step_done', 'step': i + 1, 'result': _serialize_result(ret)})
                    _sk = task_group[0][0] if task_group and task_group[0] else None
                    _pa = task_group[0][1] if task_group and len(task_group[0]) > 1 else None
                    _emit_world(emit, node, skill=_sk, params=_pa, result=ret, group=len(task_group) > 1)  # Robot State
                    if isinstance(ret, dict) and ret.get('isdone', True) and ret.get('stop'):
                        # A step ended the plan here (e.g. check_fall::False): a success, the rest is
                        # skipped, and nothing more is said — the step has said what it had to.
                        stopped_by = f"{_sk}: {ret.get('stop_reason')}" if ret.get('stop_reason') else _sk
                        emit({'event': 'stopped', 'msg': f'plan stopped by {stopped_by}'})
                        break

                if cancel_requested():
                    emit({'event': 'done', 'status': 'aborted', 'success': False,
                          'msg': 'Cancelled by user'})
                else:
                    emit({'event': 'done', 'success': _serialize_result(ctx.get('isdone', True))})

            except Exception as e:
                import traceback
                failed['v'] = True
                emit({'event': 'error', 'msg': str(e), 'trace': traceback.format_exc()})
            finally:
                _end_dataset(keep=log_all or failed['v'], path=_ds_dir)
                emit({'event': '__end__'})

        threading.Thread(target=_blocking, daemon=True).start()

        while True:
            event = await q.get()
            if event.get('event') == '__end__':
                break
            yield event

    # ------------------------------------------------------------------
    # Direct execution (structured commands, no LLM)
    # ------------------------------------------------------------------
    async def run_direct(self, plan: str, log_data: bool = False,
                         log_mode: str = 'backend', log_all: bool = True,
                         lang: str = 'en') -> AsyncIterator[dict]:
        q: asyncio.Queue = asyncio.Queue()
        loop = asyncio.get_event_loop()
        failed = {'v': False}
        # Milestone phrases for the structured/direct path. speak_backend=False:
        # the dashboard speaks (it receives `say` on each event), the robot's own
        # speaker stays quiet.
        from .planning.announcer import Announcer
        announcer = Announcer(lang=lang, speak_backend=False)

        def _step_say(kind, vo, **kw):
            """(phrase, its language) for a step, in the run's language. A step written
            with plain names keeps them as written, the skill name included:
            ``move::drawer`` → "drawer move를 진행합니다"; the translated verb (이동) only
            for a spoken name (``이동->move::서랍->drawer`` → "서랍 이동을 진행합니다") or a
            Korean name (``move::식탁`` → "식탁 이동을 …"). The word maps that turned table
            into 테이블 are gone (2026-10-26)."""
            vo = dict(vo)
            native = vo.pop('_native', False)
            # A failure's msg is for the log, not for the ear: "'Exception in move': {'isdone': False, 'rets':
            # [...]}" was read out word by word. Only a short plain-text reason is said.
            r = str(kw.get('reason') or '')
            if r and (len(r) > 80 or any(c in r for c in '{}[]\'"') or 'Exception' in r or 'Traceback' in r):
                kw['reason'] = ''
            if not native and lang != 'en' and 'verb' not in vo and vo.get('action'):
                vo['verb'] = str(vo['action']).replace('_', ' ')      # pick_top → "pick top"
            return announcer.announce(kind, **kw, **vo), lang

        def _verb_obj(task_group):
            """Announcer kwargs of a step: {action} (the skill), {object} (its
            `inputs`) and {verb} when the plan says how to call the skill —
            the spoken sides of ``이동->move::식탁 앞->table_top``. An input
            taken from an earlier step (``pick::inputs={answer}``) is not known
            here — the narration read "{answer}" aloud — so it is left out:
            "잡기를 진행합니다". Only `inputs` is said (2026-10-27): the first
            param whatever its key read "True" for ``execute=True,
            inputs='drawer'`` and "0.5" for ``lift::height=0.5``; `options`
            only for the skills in _SAY_OPTIONS."""
            from ..spoken import SpokenError, said_of, split_skill
            from .plan_skill import _REF, parse_inputs
            try:
                skill, inputs = task_group[0][0], task_group[0][1]
                try:
                    said, skill = split_skill(skill)
                except SpokenError:
                    said = None
                skill = skill.replace('!', '').replace('~', '').replace('%', '').strip()
                raw = str(inputs).strip()
                try:
                    params = parse_inputs(raw)
                except ValueError:
                    params = {}
                if '=' in raw and params == {'inputs': raw}:
                    # did not evaluate (``drawer, execute=True``, ``inputs=cup, x=1``):
                    # the `inputs=` segment, else a leading one without a key
                    segs = [x.strip() for x in raw.split(',')]
                    val = next((x.split('=', 1)[1] for x in segs if x.startswith('inputs=')),
                               None if '=' in segs[0] else segs[0])
                else:
                    val = params.get('inputs')
                    if val is None and skill in _SAY_OPTIONS:
                        val = params.get('options')
                if isinstance(val, (list, tuple)):
                    val = ', '.join(str(v) for v in val)
                obj = '' if val is None else str(val).strip().strip('\'"')
                named = '->' in obj
                obj = '' if _REF.fullmatch(obj) else said_of(obj).strip()
                if obj in ('None', 'none', ''):
                    obj = ''
                native = bool(said) or named or _in_pack_script(obj)
                return {'action': skill, 'object': obj, '_native': native, **({'verb': said} if said else {})}
            except Exception:
                return {'action': '', 'object': ''}

        def emit(event: dict):
            if not log_all and not failed['v'] and _is_failure_event(event):
                failed['v'] = True
            asyncio.run_coroutine_threadsafe(q.put(estop.say_why_ended(event)), loop)

        def _run_phrase(kind):
            return {'say': announcer.announce(kind), 'say_lang': lang}

        def _blocking():
            _ds_dir = None
            try:
                begin_run(own_run=True)   # drop a past cancel; refused: cancelled
                emit({'event': 'start', 'prompt':plan})
                from ..observe.record import note_direct
                note_direct(plan, lang)                                    # RunRecord context (replay)
                _ds_dir = _begin_dataset(log_data, log_mode)
                if _ds_dir:
                    emit({'event': 'log_dir', 'log_dir': _ds_dir})
                tasks = self._parse_plan(plan)
                if not tasks:
                    emit({'event': 'error', 'msg': 'No valid commands found'})
                    return

                emit({'event': 'plan', 'plan': plan, 'say': announcer.announce('plan_ready')})
                node = self.device_manager._ros_node
                ctx: dict = {'isdone': True}
                _emit_world(emit, node)   # initial Robot State snapshot

                for i, task_group in enumerate(model_steps.with_preparation(tasks, self.skill_registry, node)):
                    _vo = _verb_obj(task_group)
                    # `%move::wait` (2026-10-28): this step is not narrated — neither its start nor its success;
                    # a failure is still said (a blind user must hear the robot is stuck). The narrated task of
                    # an `&&` group is its first one, so the `%` goes there.
                    _quiet = '%' in str(task_group[0][0]) if task_group and task_group[0] else False
                    _say, _say_lang = ('', lang) if _quiet else _step_say('step_start', _vo)
                    emit({'event': 'step_start', 'step': i + 1,
                          'total': len(tasks), 'task': str(task_group),
                          'say': _say, 'say_lang': _say_lang, **({'quiet': True} if _quiet else {})})

                    if not ctx.get('isdone', True):
                        emit({'event': 'stopped', 'msg': 'Previous step failed'})
                        break

                    wait_if_paused()     # a paused run holds here, between two steps
                    if cancel_requested():
                        emit({'event': 'stopped', 'msg': 'Cancelled by user', **_run_phrase('done_fail')})
                        break

                    log_fn = _make_log_fn(emit, i + 1)
                    if len(task_group) == 1:
                        ret = self._exec_task_direct(task_group[0], node, ctx, log_fn=log_fn)
                    else:
                        ret = self._exec_parallel_direct(task_group, node, ctx, log_fn=log_fn)

                    ctx.update(ret)
                    _ok = bool(ret.get('isdone', True)) if isinstance(ret, dict) else True
                    _reason = str(ret.get('msg', '')) if isinstance(ret, dict) and not _ok else ''
                    _say, _say_lang = (('', lang) if _quiet and _ok else
                                       _step_say('step_success' if _ok else 'step_fail', _vo, reason=_reason))
                    emit({'event': 'step_done', 'step': i + 1, 'result': _serialize_result(ret),
                          'say': _say, 'say_lang': _say_lang})
                    _sk = task_group[0][0] if task_group and task_group[0] else None
                    _pa = task_group[0][1] if task_group and len(task_group[0]) > 1 else None
                    _emit_world(emit, node, skill=_sk, params=_pa, result=ret, group=len(task_group) > 1)  # Robot State
                    if model_steps.stop_and_ask(ret, i + 1, emit, announcer, lang): break
                    if isinstance(ret, dict) and ret.get('isdone', True) and ret.get('stop'):
                        # A step ended the plan here (e.g. check_fall::False): a success, the rest is
                        # skipped, and nothing more is said — the step has said what it had to.
                        stopped_by = f"{_sk}: {ret.get('stop_reason')}" if ret.get('stop_reason') else _sk
                        emit({'event': 'stopped', 'msg': f'plan stopped by {stopped_by}'})
                        break

                if cancel_requested():
                    emit({'event': 'done', 'status': 'aborted', 'success': False,
                          'msg': 'Cancelled by user'})
                else:
                    _done_ok = bool(ctx.get('isdone', True))
                    emit({'event': 'done', 'success': _serialize_result(ctx.get('isdone', True)),
                          **({'say': ''} if ctx.get('stop') else
                             _run_phrase('done_success' if _done_ok else 'done_fail'))})

            except Exception as e:
                import traceback
                failed['v'] = True
                emit({'event': 'error', 'msg': str(e), 'trace': traceback.format_exc(),
                      **_run_phrase('done_fail')})
            finally:
                _end_dataset(keep=log_all or failed['v'], path=_ds_dir)
                emit({'event': '__end__'})

        threading.Thread(target=_blocking, daemon=True).start()

        while True:
            event = await q.get()
            if event.get('event') == '__end__':
                break
            yield event

    def _exec_task_direct(self, task: list, node: Any, ctx: dict, log_fn=None) -> dict:
        from ..skills import direct_run_scope
        from .plan_skill import parse_step_args
        action, inputs_str = task
        try:
            params = parse_step_args(inputs_str, ctx)   # {answer} → an earlier step's result
        except ValueError as e:
            return {'isdone': False, 'msg': str(e)}
        params.update({k: v for k, v in ctx.items() if k != 'node'})
        skip_fail, make_fail = '!' in action, '~' in action
        action = action.replace('!', '').replace('~', '').replace('%', '')     # %: not narrated (run_direct)

        with direct_run_scope():        # the registry keeps the holding belief (core/direct_belief.py)
            result = _flagged(self.skill_registry.execute(action, params, node=node, log_fn=log_fn))
        action = action.rpartition('->')[2].strip()      # 이동->move: the device agent is 'move'
        if 'not registered' not in result.get('msg', ''):
            if skip_fail and 'model_step' not in result:      # a failed model step is never ignored
                result['isdone'] = True
            if make_fail:
                result['isdone'] = False
            return result

        # Fallback: direct ROS device agent call
        try:
            if node is None:
                return {'isdone': False, 'msg': f'No ROS node — "{action}" not found'}
            agent = node.agents.get(action.replace('!', ''))
            if agent is None:
                return {'isdone': False, 'msg': f'No skill or device agent "{action}"'}
            conn = self.device_manager._connects.get(action)
            if conn is not None and conn.type == 'ros_topic':
                ret = agent.get()
            else:
                from ..spoken import split_params
                params, _ = split_params(params)         # the agent gets the real values
                with direct_command.scope(action) as refused:     # the pack's say on who may move
                    if refused:                          # as it is: '!' does not turn a refusal into success
                        return refused
                    ret = agent.send(params if params else {})
            ret  = step_answer(ret) if isinstance(ret, dict) else {'isdone': True, 'data': ret}
            if skip_fail:
                ret['isdone'] = True
            if make_fail:
                ret['isdone'] = False
            return ret
        except Exception as e:
            return {'isdone': False, 'msg': str(e)}

    def _exec_parallel_direct(self, task_group: list, node: Any, ctx: dict, log_fn=None) -> dict:
        from ..connect.parallel import run_parallel_check
        fns = [lambda t=task: self._exec_task_direct(t, node, ctx, log_fn=log_fn) for task in task_group]
        return run_parallel_check(funcs=fns)

    # ------------------------------------------------------------------
    # Plan parsing
    # ------------------------------------------------------------------
    def _parse_plan(self, plan: str) -> list:
        from .planning.plan_read import direct_group      # shared with the plan check: one reader of a line
        tasks = []
        for line in plan.replace('\\n', '\n').split('\n'):
            line = line.strip()
            if '::' not in line:
                continue
            group = direct_group(line)
            if group:
                tasks.append(group)
        return tasks

    def _exec_task(self, task: list, node: Any, ctx: dict, log_fn=None) -> dict:
        from .plan_skill import parse_step_args
        action, inputs_str = task
        try:
            params = parse_step_args(inputs_str, ctx)
        except ValueError as e:
            return {'isdone': False, 'msg': str(e)}
        params.update({k: v for k, v in ctx.items() if k != 'node'})
        return _flagged(self.skill_registry.execute(action, params, node=node, log_fn=log_fn))

    def _exec_parallel(self, task_group: list, node: Any, ctx: dict, log_fn=None) -> dict:
        from ..connect.parallel import run_parallel_check
        fns = [lambda t=task: group_answer(self._exec_task(t, node, ctx, log_fn=log_fn)) for task in task_group]
        return run_parallel_check(funcs=fns)

    def _parse_inputs(self, s: str) -> dict:
        from .plan_skill import parse_inputs     # shared with plan skills
        return parse_inputs(s)
