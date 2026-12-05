"""Plan skills: a skill defined as a plan of other skills.

A plan skill is stored in ``skills.json`` like any other skill (``type: 'plan'``)
and runs through ``SkillRegistry.execute`` — so the dashboard, ``POST
/skill/<name>``, the CLI, the planners and other plan skills can all call it::

    pick_top:
        move::$loc=counter@kitchen$
        lift::1
        movej::pre_pick
        forward::0.1
        fine_move::$inputs$
        forward::-0.5
        movej::give
        lift::0.5

    pick_top::cup                      # $inputs$ = 'cup', $loc$ = its default
    pick_top::inputs='cup', loc='table@kitchen'

Lines follow the plan syntax of the direct mode: ``skill::args``, ``&&`` runs
steps in parallel, ``!skill`` ignores its failure, ``~skill`` counts it as
failed, ``#`` starts a comment. ``$name$`` is a parameter, ``$name=default$``
gives it a default; ``$inputs$`` is what follows ``pick_top::``. As in the
direct mode, each step's result is passed on to the steps after it.

On a failure the plan stops where it is. Nothing is run to "clean up": a
fold / lift-home from an unknown pose can hit the furniture the arm is in, so
the robot is left as it stopped and the result says which step failed.
"""
import logging
import re
import threading
import time

from ..contract import NoAnswer, step_answer
from .hook_effect import run_effect_hook
from ..safe_parse import parse_kwargs

logger = logging.getLogger(__name__)

# $name$ or $name=default$
_PARAM = re.compile(r'\$([A-Za-z_]\w*)(?:=([^$]*))?\$')
# {name}: a value from an earlier step's result, e.g. ask's answer:
#   ask::inputs="뭐 드실래요?", options="신라면, 짜파게티"
#   fine_move::{answer}
_REF = re.compile(r'\{([A-Za-z_]\w*)\}')
_NAME = re.compile(r'^[A-Za-z_][\w\-]*$')
MAX_DEPTH = 5

_local = threading.local()


def parse_inputs(s: str) -> dict:
    """The ``skill::args`` argument rules of the direct mode: no ``=`` means the
    whole string is ``inputs``; else ``dict(<args>)``, falling back to
    ``inputs`` when that does not evaluate."""
    s = s.strip()
    if not s or s in ('None', ''):
        return {}
    if '=' not in s:
        return {'inputs': s}
    try:
        return parse_kwargs(s)
    except Exception:
        if '->' in s:
            # loc=식탁->table@kitchen: falling back to inputs would run the
            # whole line as one name. The said->real value needs quotes.
            raise ValueError(f'cannot read "{s}": put a said->real value in quotes '
                             f"(loc='식탁->table@kitchen')")
        return {'inputs': s}


def plan_lines(plan: str) -> list:
    """[(line_no, [(action, args), ...])] — one entry per step, several when
    joined by ``&&``. Comments and lines without ``::`` are skipped."""
    out = []
    for no, raw in enumerate(plan.replace('\\n', '\n').split('\n'), 1):
        line = raw.split('#', 1)[0].strip()
        if '::' not in line:
            continue
        group = []
        for part in line.split('&&'):
            bits = part.split('::')
            if len(bits) == 2 and bits[0].strip():
                group.append((bits[0].strip(), bits[1].strip()))
        if group:
            out.append((no, group))
    return out


def plan_params(plan: str) -> dict:
    """{name: default or None} for every ``$name$`` in *plan*. Raises
    ValueError when one parameter is given two different defaults."""
    found: dict = {}
    for m in _PARAM.finditer(plan):
        name, default = m.group(1), m.group(2)       # default None: no "=" given
        if name in found and None not in (found[name], default) and found[name] != default:
            raise ValueError(f'${name}$ has two defaults: {found[name]!r} and {default!r}')
        if found.get(name) is None:
            found[name] = default
    return found


def _bare(action: str) -> str:
    """The skill a step calls: no ``!`` / ``~`` / ``%`` (not narrated, direct mode), no spoken name (``이동->move``)."""
    action = action.replace('!', '').replace('~', '').replace('%', '').strip()
    return action.rpartition('->')[2].strip()


def called_skills(plan: str) -> list:
    return [_bare(a) for _, group in plan_lines(plan) for a, _ in group]


def validate_plan(name: str, plan: str, registry) -> str:
    """'' when *plan* can be saved as plan skill *name*, else why not."""
    if not _NAME.match(name or ''):
        return f'"{name}" is not a valid skill name (letters, digits, _ and -)'
    existing = registry._skills.get(name)
    if existing is not None and existing.type != 'plan':
        article = 'an' if existing.type[:1] in 'aeiou' else 'a'
        return f'"{name}" is already {article} {existing.type} skill'
    from . import model_steps
    steps = plan_lines(plan or '')
    if not steps:
        return 'the plan has no steps (one "skill::args" per line)'
    for no, group in steps:
        for action, _ in group:
            target = _bare(action)
            if target != name and registry.resolve(target) is None and not model_steps.is_action(target):
                return f'line {no}: unknown skill "{target}"'
    try:
        plan_params(plan)
    except ValueError as e:
        return str(e)
    # A plan that ends up calling itself would never finish.
    # Calls through an alias count as calls to the skill it names.
    canon = lambda c: name if c == name else (registry.resolve(c) or c)   # noqa: E731
    graph = {s.name: [canon(c) for c in called_skills(s.plan)]
             for s in registry._skills.values() if s.type == 'plan'}
    graph[name] = [canon(c) for c in called_skills(plan)]

    def reaches(node, seen):
        for nxt in graph.get(node, []):
            if nxt == name:
                return True
            if nxt in graph and nxt not in seen:
                seen.add(nxt)
                if reaches(nxt, seen):
                    return True
        return False
    if reaches(name, set()):
        return f'"{name}" would call itself (directly or through another plan skill)'
    return ''


def rename_calls(plan: str, old: str, new: str) -> str:
    """*plan* with every step that calls skill *old* calling *new* instead,
    keeping its ``!`` / ``~`` prefix, spoken name (``이동->``), arguments,
    parallel ``&&`` and comments."""
    pat = re.compile(r'(^|&&)(\s*[!~%]*\s*(?:[^:&#\n]*?->\s*)?)' + re.escape(old) + r'(\s*::)')
    out = []
    for line in plan.split('\n'):
        code, sep, comment = line.partition('#')
        out.append(pat.sub(lambda m: m.group(1) + m.group(2) + new + m.group(3), code) + sep + comment)
    return '\n'.join(out)


def plan_rename(registry, old: str, new: str):
    """('', {other plan skill: its updated plan}) when plan skill *old* can be
    renamed *new*, else (why not, {})."""
    skill = registry._skills.get(old)
    if skill is None or skill.type != 'plan':
        return f'"{old}" is not a plan skill — only plan skills can be renamed', {}
    if not _NAME.match(new or ''):
        return f'"{new}" is not a valid skill name (letters, digits, _ and -)', {}
    if new in registry._skills:
        return f'"{new}" is already a skill', {}
    taken = registry.registered_name(new)              # a core fallback does not reserve its name
    if taken not in (None, old):
        return f'"{new}" is an alias of skill "{taken}"', {}
    updates = {}
    for other in registry.plan_skills():
        if other.name != old and old in called_skills(other.plan):
            updates[other.name] = rename_calls(other.plan, old, new)
    return '', updates


def refs_to_params(args: str, ctx: dict):
    """(args, values): every ``{name}`` in *args* turned into a ``$__ref_name$``
    parameter whose value is ``ctx[name]`` (an earlier step's result), for
    `_substitute`. Raises ValueError for a name no earlier step returned."""
    values = {}

    def swap(m):
        name = m.group(1)
        if name not in ctx:
            known = ', '.join(k for k in ctx if k not in ('isdone', 'node')) or 'none'
            raise ValueError(f'{{{name}}}: no earlier step returned "{name}" (have: {known})')
        values[f'__ref_{name}'] = _ref(ctx, name)
        return f'$__ref_{name}$'
    return _REF.sub(swap, args), values


class _Said(str):
    """An earlier result that also has a spoken form: ``ask`` returns
    ``answer='table_top'`` and ``answer_text='식탁 앞'``. Used as a whole
    parameter value it goes in as ``'식탁 앞->table_top'``, so the next skill
    says what the user chose; inside longer text it is just the value."""

    def __new__(cls, value, said):
        obj = super().__new__(cls, value)
        obj.pair = f'{said}->{value}'
        return obj


def _ref(ctx: dict, name: str):
    v, said = ctx[name], ctx.get(f'{name}_text')
    if (isinstance(v, str) and isinstance(said, str) and said.strip() and said != v
            and '->' not in v and '->' not in said):
        return _Said(v, said.strip())
    return v


def _whole(v):
    """*v* as a whole parameter value — with its spoken form, if it has one."""
    return v.pair if isinstance(v, _Said) else v


def parse_step_args(args: str, ctx: dict) -> dict:
    """A direct-mode step's params, with ``{name}`` taken from earlier results."""
    if not _REF.search(args or ''):
        return parse_inputs(args)
    args, values = refs_to_params(args, ctx)
    return _substitute(args, values)


def _substitute(args: str, values: dict) -> dict:
    """Step params from *args* with every ``$name$`` replaced. Values go in
    after the args are parsed — as Python literals in ``k=v`` form, verbatim
    for a bare argument — so a value with commas or quotes cannot break the
    parsing the way plain text substitution would."""
    if '=' in _PARAM.sub('', args):
        return parse_inputs(_PARAM.sub(lambda m: repr(_whole(values[m.group(1)])), args))
    whole = _PARAM.fullmatch(args.strip())
    if whole:                                   # fine_move::$inputs$ keeps the value's type
        v = _whole(values[whole.group(1)])
        return {} if v in (None, '') else {'inputs': v}
    text = _PARAM.sub(lambda m: str(values[m.group(1)]), args)
    return parse_inputs(text) if '=' not in text else {'inputs': text}


def _apply_world_effect(action, params, result, node):
    """Mirror one step onto the Robot State, as the direct mode does after each
    of its own steps — the effect of `pick_top` is the effect of its `pick`."""
    try:
        from ..state import current
        from .planning.loop import _robot_namemap
        namemap = _robot_namemap()
        fn = getattr(namemap, 'apply_skill_effect', None) if namemap else None
        if callable(fn):
            from ..spoken import real_step
            action, params = real_step(action, params)
            run_effect_hook(fn, current().world, action, params, result, node)
    except Exception:
        pass


def run_plan_skill(registry, skill, params: dict, node=None, log_fn=None) -> dict:
    from . import model_steps
    from .run_control import cancel_requested
    from ..connect.parallel import run_parallel_check

    depth = getattr(_local, 'depth', 0)
    if depth >= MAX_DEPTH:
        return {'isdone': False, 'msg': f'plan skills nested deeper than {MAX_DEPTH}'}

    def log(msg):
        if log_fn is not None:
            try:
                log_fn({'msg': msg})
            except Exception:
                pass

    declared, params = plan_params(skill.plan), dict(params or {})
    values = {}
    for pname, default in declared.items():
        if pname in params:
            values[pname] = params.pop(pname)
        elif default is not None:
            values[pname] = default
        else:
            return {'isdone': False, 'msg': f'{skill.name}: missing parameter "{pname}"'}
    params.pop('inputs', None)              # given but not used by this plan
    ctx, origin = params, {k: 'caller' for k in params}   # previous results; trace: who put each key

    steps = plan_lines(skill.plan)
    report, last = [], {'isdone': True}
    _local.depth = depth + 1
    try:
        prepared = model_steps.with_preparation(steps, registry, node, lambda s: s[1], lambda s, g: (s[0], g))
        for i, (no, group) in enumerate(prepared, 1):
            text = ' && '.join(f'{a}::{s}' for a, s in group)
            if cancel_requested():
                log(f'{skill.name} {i}/{len(steps)}: cancelled before {text}')
                return {**last, 'isdone': False, 'msg': 'cancelled', 'failed_step': i,
                        'failed_line': text, 'plan_steps': report}

            def run_one(action, args):
                args, refs = refs_to_params(args, ctx)      # {answer} → an earlier result
                p = _substitute(args, {**values, **refs})
                own = dict(p)
                p.update({k: v for k, v in ctx.items() if k != 'node'})
                name = _bare(action)
                _trace_carried(skill.name, i, len(steps), name, own, p, origin, log)
                ret = registry.execute(name, p, node=node, log_fn=log_fn)
                ret = step_answer(ret) if ret is None or isinstance(ret, dict) else {'isdone': bool(ret)}
                if 'not registered' not in str(ret.get('msg', '')):
                    if '!' in action and not ret.get('model_step'):
                        ret['isdone'] = True
                    if '~' in action:
                        ret['isdone'] = False
                if ret.get('isdone', True) or isinstance(ret, NoAnswer):
                    _apply_world_effect(name, p, ret, node)
                return ret

            t0 = time.time()
            try:
                if len(group) == 1:
                    ret = run_one(*group[0])
                else:
                    ret = run_parallel_check(funcs=[lambda g=g: run_one(*g) for g in group])
            except Exception as e:
                logger.exception(f'plan skill {skill.name}: step {i} raised')
                ret = {'isdone': False, 'msg': str(e)}
            ok = bool(ret.get('isdone', True))
            dt = time.time() - t0
            report.append({'step': i, 'line': text, 'isdone': ok, 'sec': round(dt, 2),
                           **({} if ok else {'msg': str(ret.get('msg', ''))[:300]})})
            log(f'{skill.name} {i}/{len(steps)}: {text} {"✓" if ok else "✗"} ({dt:.1f}s)'
                + ('' if ok else f' — {ret.get("msg", "")}'))
            ctx.update(ret)
            for k in ret:
                origin[k] = f'step {i} {text}'
            last = ret
            if ok and ret.get('stop'):
                # A step asked to end the plan here (e.g. check_fall::False): not a failure, the rest is skipped.
                log(f'{skill.name} {i}/{len(steps)}: plan stopped by {text}'
                    + (f' — {ret.get("stop_reason")}' if ret.get('stop_reason') else ''))
                return {**ret, 'isdone': True, 'stopped_at': i, 'plan_steps': report}
            if not ok:
                # Stop here, leaving the robot as it is: no fold / lift-home.
                return {**ret, 'isdone': False, 'failed_step': i, 'failed_line': text,
                        'msg': f'{skill.name} stopped at step {i} ({text}): {ret.get("msg", "")}',
                        'plan_steps': report}
        return {**last, 'isdone': True, 'plan_steps': report}
    finally:
        _local.depth = depth


_TRACE_SKIP = {'isdone', 'msg', 'plan_steps', 'failed_step', 'failed_line'}


def _trace_carried(plan, i, n, name, own, merged, origin, log):
    """Debug trace (temporary): the parameters a step gets from earlier steps'
    results rather than from its own line — and which it overrides. Scalars
    only, to keep the line short."""
    carried, overridden = [], []
    for k, v in merged.items():
        if k in _TRACE_SKIP or k == 'node':
            continue
        if not isinstance(v, (int, float, str, bool)) or (isinstance(v, str) and len(v) > 40):
            continue
        if k not in own:
            carried.append(f'{k}={v!r} ({origin.get(k, "?")})')
        elif own[k] != v:
            overridden.append(f'{k}: {own[k]!r}→{v!r} ({origin.get(k, "?")})')
    if not carried and not overridden:
        return
    msg = (f'[trace] {plan} {i}/{n} {name}: '
           + ('carried ' + ', '.join(carried) if carried else '')
           + (' | OVERRIDDEN ' + ', '.join(overridden) if overridden else ''))
    logger.warning(msg)
    log(msg)


def describe_plan_skills(registry) -> str:
    """One line per plan skill, for the direct planner's prompt (core/planning/direct_prompt.py)."""
    lines = []
    for s in registry._skills.values():
        if s.type != 'plan':
            continue
        try:
            ps = plan_params(s.plan)
        except ValueError:
            ps = {}
        args = ', '.join(k if v is None else f'{k}={v}' for k, v in ps.items())
        lines.append(f'- {s.name}::{"<inputs>" if "inputs" in ps else ""}'
                     + (f'  ({args})' if args else '')
                     + (f'  (also: {", ".join(s.aliases)})' if getattr(s, 'aliases', None) else '')
                     + (f' — {s.description}' if s.description else ''))
    return '\n'.join(lines)
