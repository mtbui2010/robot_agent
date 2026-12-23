












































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
