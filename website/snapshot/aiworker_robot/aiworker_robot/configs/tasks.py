











# folder) are site-only, as in kcare; the other groups are shared by every site. A site-only group has to be IN the site's file to
# be listed by GET /skill-configs (aiworker_robot/site.py writes it there), else only GET /skill-configs/MAP finds it.
CONFIG_LAYERS = {'merge': True, 'required': ['ENV', 'MAP'], 'common_file': 'skill_configs.json'}




# assumed: the owner's choice of models for this robot; the ports are the servers' usual ones
AI_CARDS_ALL = {
    # the mandatory card of every robot (once `llm`); the old id still resolves through the alias
    'vlm': {'kind': 'vlms', 'aliases': ['llm'],
            'servers': [{'provider': 'ollama', 'url': 'http://127.0.0.1:11434', 'model': 'qwen3-vl:8b-instruct'}]},
    'stt': {'kind': 'voices', 'servers': [{'url': 'http://127.0.0.1:8000',
                                           'model': 'deepdml/faster-whisper-large-v3-turbo-ct2'}]},
    # open vocabulary words
    'detector': {'kind': 'visions', 'skills': ['find', 'pick'],
                 'servers': [{'url': 'http://127.0.0.1:11435', 'model': 'grounded-sam'}]},
    # the vlaserve that serves the fine-tuned pi0.5 policy of the vla_bin skill (docs/vla_bin.md); on the real robot too
    'vla_bin': {'kind': 'vlas', 'servers': [{'url': 'http://127.0.0.1:11450', 'model': 'sg2-bin'}]},
}


















ENV = {
    'green mat': {
        'aliases': ['mat', 'target mat'],
        'loc': dict(_STANDS_AT_ORIGIN), 'surface': True,
        'point': {'x': 0.8, 'y': -0.25, 'z': 0.722},
        'source': 'sim/scenes/workbench_pick_place.xml:19 (target_mat pos 0.8 -0.25 0.721, half height 0.001: top 0.722)',
        'reach': 'right hand only (offline check, pitch 75 deg); the left hand, which takes the items, cannot reach it',
































































































# (URDF limit, maker's 107.6 mm); the head signs are not checked on the SG2.
HEAD_CONFIGS = {'pitch': {'straight': 0, 'down': 35, 'up': -10}, 'yaw': {'front': 0, 'left': 18, 'right': -18}} if _SG2 else {}
LIFT_CONFIGS = {'positions': {'top': 0.0, 'mid': -0.25, 'low': -0.5}} if _SG2 else {}
GRIP_CONFIGS = {'positions_mm': {'half': 50.0}} if _SG2 else {}
