













def read_switch(tasks) -> dict | None:
    """The robot's ``CONFIG_LAYERS`` when merging is on, else None (today's behaviour)."""
    spec = getattr(tasks, 'CONFIG_LAYERS', None)
    if not isinstance(spec, dict) or not spec.get('merge'):
        return None
    return {'merge': True,
            'required': [str(g) for g in spec.get('required') or []],
            'common_file': str(spec.get('common_file') or 'skill_configs.json')}


def merge_keys(base: dict, site: dict) -> dict:
    """*base* copied; per key of *site*: None deletes it, any other value replaces it whole."""
    out = copy.deepcopy(base)
    for key, value in site.items():
        if value is None:
            out.pop(key, None)
        else:
            out[key] = copy.deepcopy(value)
    return out


def resolve(name: str, switch: dict, common: dict, site: dict, tasks_value):
    """The group *name* as skills see it (None when nothing defines it)."""
    if name in switch['required']:
        return copy.deepcopy(site[name]) if name in site else copy.deepcopy(tasks_value)
    base = common[name] if name in common else tasks_value
    if name not in site:
        return copy.deepcopy(base)
    if isinstance(base, dict) and isinstance(site[name], dict):
        return merge_keys(base, site[name])
    return copy.deepcopy(site[name])

