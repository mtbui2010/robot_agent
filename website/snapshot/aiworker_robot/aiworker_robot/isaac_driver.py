














def build(declaration, scene=None, motion=True, world_factory=None):
    """The driver factory of `driver: aiworker_robot.isaac_driver:build` (SCENE=<name> picks the scene).

    `world_factory` is for tests: they stand a fake engine in for Isaac."""
    # the same scene choice as the MuJoCo driver
    scene = scene or os.environ.get('SCENE') or declaration.backend.scene
    driver = isaac_class(AiworkerMujocoDriver)(declaration, scene=scene, motion=motion)
    if os.environ.get('ISSAC_OUT'):  # the evidence files of this run
        driver.out = Path(os.environ['ISSAC_OUT'])
    return start_isaac(driver, world_factory)
