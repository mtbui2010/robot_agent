















ROUTERS = ['devices', 'skills', 'configs', 'buttons', 'agent', 'camera',
           'diagnostics', 'locations', 'planner', 'robot', 'tts', 'map', 'teleop', 'recorder', 'recordings', 'poses',
           # the fleet seams and the emergency stop (app_factory.create_app)
           'events', 'robot_info', 'event_stream', 'estop',
           'ai']   # the AI role cards (/ai/cards, /ai/models)


def main(out: str) -> None:
    app = FastAPI(title='robot_agent')
    for name in ROUTERS:
        app.include_router(importlib.import_module(f'robot_agent.api.{name}').router)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        spec = app.openapi()
    for w in caught:                       # e.g. duplicate POST /skills (agent.py + skills.py)
        print(f'warning: {w.message}', file=sys.stderr)
    with open(out, 'w') as f:
        json.dump(spec, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write('\n')
    print(f'{out}: {len(spec["paths"])} paths, {len(spec.get("components", {}).get("schemas", {}))} schemas')
