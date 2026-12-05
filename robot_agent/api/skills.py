import contextlib

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Literal, Optional

from ..contract import skill_verdict, step_answer
from ..connect.safe_url import backslash_refusal
from ..core.secret_keep import keep_skill
from ..core.secret_views import skill_view
from ..state import current
from . import models as M
from .models import OPEN
from .no_echo import NoEchoRoute

router = APIRouter(route_class=NoEchoRoute)


class SkillIn(BaseModel):
    name: str
    type: Literal['internal', 'external', 'plan']
    description: str = ''
    module_path: str = ''
    func_name: str = ''
    url: str = ''
    timeout: float = 30.0
    method: str = 'POST'
    headers: dict = Field(default_factory=dict)
    plan: str = ''
    aliases: list[str] = Field(default_factory=list)


class SkillUpdate(BaseModel):
    name: Optional[str] = None          # rename (plan skills only)
    description: Optional[str] = None
    module_path: Optional[str] = None
    func_name: Optional[str] = None
    url: Optional[str] = None
    timeout: Optional[float] = None
    method: Optional[str] = None
    headers: Optional[dict] = None
    plan: Optional[str] = None
    aliases: Optional[list[str]] = None


@router.get('/skills', response_model=list[M.SkillInfo], **OPEN)
def list_skills():
    """Header values are '' here; ``headers_set`` names those that are set (docs/secrets.md)."""
    return [skill_view(skill) for skill in current().sr.all()]


@router.post('/skills/reload', response_model=M.OkCount, **OPEN)
def reload_skills():
    import importlib
    state = current()
    sr = state.sr
    try:
        skills_mod = importlib.import_module(f'{state.robot_pkg}.configs.skills_config')
        # invalidate module cache so file changes on disk are picked up
        importlib.reload(skills_mod)
        SKILL_CONFIGS = skills_mod.SKILL_CONFIGS
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'Could not load skills_config: {e}')

    # Plan skills are data the operator wrote, not code: keep them — and the
    # aliases given to code skills, which skills_config does not carry.
    with sr.lock:
        sr.refresh(force=True)
        plans = sr.plan_skills()
        aliases = {s.name: list(s.aliases) for s in sr._skills.values() if s.aliases}
        sr._skills.clear()
        sr.load_from_skill_configs(SKILL_CONFIGS)
        for p in plans:
            sr._skills.setdefault(p.name, p)
        for name, al in aliases.items():
            if name in sr._skills:
                sr._skills[name].aliases = al
        sr._save()
    return {'ok': True, 'count': len(sr.all())}


@router.get('/skills/status', response_model=dict[str, M.SkillStatus], **OPEN)
def skills_status():
    import importlib
    result = {}
    for s in current().sr.all():
        if s.get('type') != 'internal':
            continue
        name = s['name']
        module_path = s.get('module_path', '')
        func_name = s.get('func_name') or name
        if not module_path:
            result[name] = {'ok': False, 'error': 'no module_path'}
            continue
        try:
            mod = importlib.import_module(module_path)
            if not hasattr(mod, func_name):
                result[name] = {'ok': False, 'error': f'no function "{func_name}" in module'}
            else:
                result[name] = {'ok': True, 'error': ''}
        except Exception as e:
            result[name] = {'ok': False, 'error': str(e)}
    return result


@router.post('/skills', response_model=M.Ok, **OPEN)
def add_skill(skill: SkillIn):
    sr = current().sr
    with sr.lock:                       # one edit at a time; see SkillRegistry
        sr.refresh(force=True)          # validate against what other machines saved
        error = sr.check_aliases(skill.name, skill.aliases)
        taken = sr.registered_name(skill.name)      # a core fallback does not reserve its name
        if not error and taken not in (None, skill.name):
            error = f'"{skill.name}" is an alias of skill "{taken}"'
        if error:
            raise HTTPException(status_code=400, detail=error)
        if skill.type == 'plan':
            from ..core.plan_skill import validate_plan
            error = validate_plan(skill.name, skill.plan, sr)
            if error:
                raise HTTPException(status_code=400, detail=error)
            sr.register_plan(name=skill.name, plan=skill.plan, description=skill.description)
        elif skill.type == 'internal':
            sr.register_internal(
                name=skill.name,
                module_path=skill.module_path,
                func_name=skill.func_name or skill.name,
                description=skill.description,
            )
        else:
            url, headers = _external_target(sr, skill)
            sr.register_external(
                name=skill.name,
                url=url,
                description=skill.description,
                timeout=skill.timeout,
                method=skill.method,
                headers=headers,
            )
        sr._skills[skill.name].aliases = [a.strip() for a in skill.aliases]
        sr._save()
        return {'ok': True}


def _external_target(sr, skill: SkillIn) -> tuple:
    """(url, headers) of an external skill; a save over an existing one keeps what the listing hid."""
    old = sr._skills.get(skill.name)
    url, headers = skill.url, skill.headers
    if old is not None and old.type == 'external':
        url, headers = keep_skill(url, headers, old.url, old.headers)
    _check_target(url, headers)
    return url, headers


def _check_target(url: str, headers) -> None:
    refused = backslash_refusal(url, bool(headers))
    if refused:
        raise HTTPException(status_code=400, detail=refused)


@router.put('/skills/{name}', response_model=M.OkName, **OPEN)
def update_skill(name: str, body: SkillUpdate):
    sr = current().sr
    with sr.lock:                       # one edit at a time; see SkillRegistry
        sr.refresh(force=True)          # validate against what other machines saved
        try:
            return _update_skill(sr, name, body)
        except HTTPException:
            sr.revert()                 # a refusal after the rename: drop the half-done edit
            raise


def _update_skill(sr, name: str, body: SkillUpdate):
    existing = sr._skills.get(name)
    new_name = (body.name or '').strip()
    if new_name and new_name != name:
        # Rename a plan skill; plan skills that call it are updated to the new
        # name. Shortcut buttons are free text and keep the old one.
        from ..core.plan_skill import plan_rename
        error, updates = plan_rename(sr, name, new_name)
        if error:
            raise HTTPException(status_code=400, detail=error)
        if body.plan is not None:
            from ..core.plan_skill import validate_plan
            error = validate_plan(name, body.plan, sr)
            if error:
                raise HTTPException(status_code=400, detail=error)
        sr.rename(name, new_name)
        for other, plan in updates.items():
            sr._skills[other].plan = plan
        name, existing = new_name, sr._skills[new_name]
    body.name = None
    if body.aliases is not None:
        error = sr.check_aliases(name, body.aliases)
        if error:
            raise HTTPException(status_code=400, detail=error)
        body.aliases = [a.strip() for a in body.aliases]
    if existing is not None and existing.type == 'plan' and body.plan is not None:
        from ..core.plan_skill import validate_plan
        error = validate_plan(name, body.plan, sr)
        if error:
            raise HTTPException(status_code=400, detail=error)
    if existing is not None:                      # '' keeps a header's value; a changed url drops them
        body.url, body.headers = keep_skill(body.url, body.headers, existing.url, existing.headers)
        _check_target(existing.url if body.url is None else body.url,
                      existing.headers if body.headers is None else body.headers)
    ok = sr.update(name, **body.model_dump(exclude_none=True))
    if not ok:
        raise HTTPException(status_code=404, detail=f'Skill "{name}" not found')
    sr._save()
    return {'ok': True, 'name': name}


@router.delete('/skills/{name}', response_model=M.Ok, **OPEN)
def delete_skill(name: str):
    sr = current().sr
    with sr.lock:                       # one edit at a time; see SkillRegistry
        sr.refresh(force=True)          # validate against what other machines saved
        from ..core.plan_skill import called_skills
        users = [p.name for p in sr.plan_skills()
                 if p.name != name and any(sr.resolve(c) == name for c in called_skills(p.plan))]
        if users:
            raise HTTPException(status_code=400,
                                detail=f'"{name}" is used by plan skill {", ".join(users)}')
        sr.remove(name)
        return {'ok': True}


@router.post('/skill/{name}')
def execute_skill(name: str, params: dict = {}):
    from ..core import stopped_work
    from ..core.run_control import begin_run
    state = current()
    node = state.dm._ros_node
    with stopped_work.running(name):        # a Stop from here on is for this command too
        if not begin_run(node):             # a past cancel is cleared; one whose work still runs is not
            return stopped_work.refusal()
        out = state.sr.execute(name, params, node=node)
    # a dict says its failure in isdone; another answer is rewritten only when it is a failure
    return step_answer(out) if isinstance(out, dict) or not skill_verdict(out).ok else out


def _ros_to_plain(obj):
    """ROS messages (anywhere in a dict / list) -> plain dicts, for JSON."""
    if hasattr(obj, 'get_fields_and_field_types'):
        from ..connect.ros.plain import message_to_plain
        return message_to_plain(obj)
    if isinstance(obj, dict):
        return {k: _ros_to_plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_ros_to_plain(v) for v in obj]
    return obj


@router.get('/agent/{agent_name}/get', response_model=M.AgentValue, **OPEN)
def get_from_agent(agent_name: str):
    """Latest value of a device agent (e.g. ``mobile_pose``), read-only.

    Unlike ``POST /skill/<name>`` and ``POST /agent/<name>/send`` this does NOT call
    ``begin_run``: a UI polling a pose must never clear a pending cancel.
    """
    from ..core.unified_agent import _serialize_result
    node = current().dm._ros_node
    if node is None:
        raise HTTPException(status_code=503, detail='No ROS node available')
    agent = node.agents.get(agent_name)
    if agent is None:
        raise HTTPException(status_code=404, detail=f'No device agent "{agent_name}"')
    from ..core import direct_command, estop
    # get() of a service / action client sends a request, which may start motion
    client = 'client' in getattr(agent, 'conn_type', '')
    if estop.latched() and client:
        raise HTTPException(status_code=409, detail=f'{agent_name}: the emergency stop is latched; clear it first')
    with direct_command.scope(agent_name) if client else contextlib.nullcontext() as refused:
        if refused:
            raise HTTPException(status_code=409, detail=refused['msg'])
        try:
            value = agent.get()
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    return {'value': _serialize_result(_ros_to_plain(value))}


@router.post('/agent/{agent_name}/send')
def send_to_agent(agent_name: str, params: dict = {}):
    from ..core import direct_command, estop, stopped_work
    if estop.latched():                     # a direct device command does not go through the skill registry
        return estop.refusal(agent_name)
    node = current().dm._ros_node
    if node is None:
        return {'isdone': False, 'msg': 'No ROS node available'}
    from ..core.run_control import begin_run
    with stopped_work.running(agent_name):  # a Stop from here on is for this command too
        # a past cancel is cleared first (one whose work or owner still moves is not), as in a plan; then the
        # pack has its say on who may move, and may claim the robot for the send
        if not begin_run(node):
            return stopped_work.refusal()
        with direct_command.scope(agent_name) as refused:
            return refused if refused else _send_now(node, agent_name, params)


def _send_now(node, agent_name: str, params: dict) -> dict:
    agent = node.agents.get(agent_name)
    if agent is None:
        return {'isdone': False, 'msg': f'No skill or device agent "{agent_name}"'}
    try:
        ret = agent.send(params if params else {})
        if isinstance(ret, dict):
            return step_answer(ret)
        return {'isdone': True, 'msg': str(ret)}
    except Exception as e:
        return {'isdone': False, 'msg': str(e)}
