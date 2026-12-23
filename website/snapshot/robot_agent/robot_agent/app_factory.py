























































































    from .runtime import bootstrap

    # UI mode wants snappy uvicorn startup -> load devices in a background
    # thread (load_devices=False), then bootstrap() returns immediately.
    agent_state = bootstrap(
        robot_pkg=robot_pkg,
        data_dir=data_dir,
        config_dir=config_dir,
        location=location,
        load_devices=False,
        verbose=False,
    )






















    app = FastAPI(
        title=f'Robot Agent ({robot_pkg})',
        lifespan=_lifespan(agent_state, robot_pkg),
        default_response_class=NumpyJSONResponse,
    )
    app.state.agent_state = agent_state

    # CORS stays open for reading; who may change something is decided by the guard, in front of it
    app.add_middleware(
        CORSMiddleware,
        allow_origins=['*'],
        allow_credentials=True,
        allow_methods=['*'],
        allow_headers=['*'],
    )
    dashboards.install(app)

    for router in (devices_router, skills_router, configs_router, buttons_router, agent_router, camera_router,
                   diagnostics_router, locations_router, planner_router, robot_router, tts_router, map_router, teleop_router, recorder_router, recordings_router, poses_router, events_router, robot_info.router, event_stream.router, estop.router, dashboards.router, ai.router, plan_check.router, live_pose.router):
        app.include_router(router, prefix='')

    @app.get('/')
    def root():
        return {'status': 'ok', 'app': 'robot_agent', 'robot_pkg': robot_pkg}

    return app
