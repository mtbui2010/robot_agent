"""Real run for docs/explain/24_secrets_and_devices.md: the masked view, the save-back and the stored file.

Usage (from the repo root, no ROS, no server, no network; every secret below is made up):
    PYTHONPATH=. python docs/explain/tools/secrets_demo.py
"""
import json
import tempfile
from pathlib import Path

from robot_agent.core.device_manager import ConnectEntry, DeviceManager
from robot_agent.core.secret_keep import keep, lost_secrets
from robot_agent.core.secret_views import connection_view, hide, is_secret, secret_values

TOKEN = 'tok-made-up-0123456789'              # a made-up bearer token
HEADER = 'hdr-made-up-9876543210'             # a made-up header value
PASSWORD = 'pw-made-up-5555'                  # a made-up url password
CONFIG = {                                    # one HTTP connection as a person would type it
    'url': f'https://user:{PASSWORD}@api.example.test/v1?api_key={TOKEN}&lang=vi',
    'token': TOKEN,
    'token_env': 'AI_MY_KEY',
    'max_tokens': 256,
    'headers': {'X-Api-Key': HEADER, 'Accept': 'json'},
}


def show(title, value):
    """Print a titled JSON block."""
    print(f'--- {title}')
    print(json.dumps(value, indent=2, sort_keys=True))


def part1_names():
    """Which names count as secrets."""
    print('--- is_secret(name, value)')
    for name, value in [('token', 'x'), ('x-api-key', 'x'), ('access_token', 'x'), ('token_env', 'AI_KEY'),
                        ('max_tokens', 256), ('eos_token', '</s>'), ('hotkey', 'F5'), ('key', 'abc')]:
        print(f'{name!r:14} -> {is_secret(name, value)}')


def part2_view():
    """The masked view and the error text of one connection."""
    entry = {'id': 'c1', 'name': 'my-http', 'type': 'http', 'config': CONFIG, 'connected': False,
             'error': f'401 for https://api.example.test/v1?api_key={TOKEN} header {HEADER} Bearer {TOKEN}'}
    view = connection_view(entry)
    show('connection_view(entry)', {k: view[k] for k in ('config', 'secrets_set', 'error')})
    print('any secret left in the view text?', any(s in json.dumps(view) for s in (TOKEN, HEADER, PASSWORD)))
    print('secret_values found:', sorted(secret_values(CONFIG)))


def part3_save_back():
    """The editor sends the masked view back: what is kept, cleared or dropped."""
    shown, names = hide(CONFIG)
    saved = keep(shown, CONFIG)
    print('--- save back the masked view: same as stored?', saved == CONFIG)
    cleared = keep(shown, CONFIG, clear=['token'])
    print('--- clear=["token"]: token present?', 'token' in cleared, '| header kept?', cleared['headers']['X-Api-Key'] == HEADER)
    moved = dict(shown, url='https://other.example.test/v1')
    other = keep(moved, CONFIG)
    print('--- server changed: token kept?', 'token' in other, '| header values:', other.get('headers'))
    print('--- lost_secrets(stored, saved-without-token):', lost_secrets(CONFIG, cleared))
    print('names set:', names)


def part4_manager():
    """The DeviceManager itself: get_all, the file on disk, the view."""
    with tempfile.TemporaryDirectory() as folder:
        dm = DeviceManager(Path(folder))
        # put one entry in without a client, so nothing connects (private on purpose: the demo has no network)
        dm._connects['c1'] = ConnectEntry(id='c1', name='my-http', type='http', config=dict(CONFIG, agent_name='c1'))
        dm._save()
        raw = dm.get_all()[0]
        print('--- DeviceManager.get_all() config holds the token?', raw['config'].get('token') == TOKEN)
        print('--- connection_view(get_all()[0]) holds the token?', TOKEN in json.dumps(connection_view(raw)))
        text = (Path(folder) / 'connections.json').read_text(encoding='utf-8') if (Path(folder) / 'connections.json').exists() \
            else ''.join(p.read_text(encoding='utf-8') for p in Path(folder).rglob('*.json'))
        print('--- the file on disk holds the token?', TOKEN in text, '| files:', sorted(p.name for p in Path(folder).rglob('*') if p.is_file()))


if __name__ == '__main__':
    part1_names()
    part2_view()
    part3_save_back()
    part4_manager()
