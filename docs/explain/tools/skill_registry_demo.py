"""Real run of the skill registry: register, call, list, save, scaffold, copy (no ROS, no server, no network).

Usage: python -I docs/explain/tools/skill_registry_demo.py   (from the repo root; it puts the repo on sys.path)
Every case has a PREDICTION written from reading the code BEFORE the run. The script runs the case with the
repo's own classes and prints prediction, result and match. Used by docs/explain/12_skill_registry.md.
The HTTP call is a fake `requests.request` (no socket); the packages of new_skill / copy_skill are temp folders.
"""
import contextlib
import io
import json
import sys
import tempfile
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))      # the repo root, so `robot_agent` imports

from robot_agent.core import http_skill                              # noqa: E402
from robot_agent.core.skill_registry import SkillRegistry            # noqa: E402

RESULTS = []                                                         # (match, line) of every case


def case(label, predicted, actual):
    """Print one case: what we expected, what the code did, and whether they agree."""
    match = str(predicted) == str(actual)
    RESULTS.append(match)
    print(f"[{'ok' if match else 'WRONG'}] {label}\n      predicted: {predicted}\n      actual:    {actual}")


def short(out):
    """The few keys of a skill answer that the page talks about."""
    return {k: out[k] for k in ('isdone', 'msg', 'failed_step') if k in out}


# ---- a fake internal skill module (what a robot package would hold in skills/) ----
calls = []
demo = types.ModuleType('demo_skills')                                # a module made in memory
demo.wave = lambda node=None, **p: calls.append(('wave', p)) or {'isdone': True, 'msg': 'waved'}
demo.crash = lambda node=None, **p: 1 / 0                              # a skill that raises
sys.modules['demo_skills'] = demo                                     # so importlib.import_module finds it

# ---- a fake HTTP layer: requests.request returns a canned answer, nothing leaves the process ----
sent = []


class FakeReply:
    """The part of requests.Response that call_http_skill touches."""

    def __init__(self, body, status=200):
        self.body, self.status = body, status

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f'HTTP {self.status}')

    def json(self):
        return self.body


def fake_request(**kw):
    """Record the request and answer like a tiny skill server."""
    sent.append(kw)
    return FakeReply({'isdone': True, 'msg': 'hello from server'} if 'ok' in kw['url'] else {}, 200 if 'ok' in kw['url'] else 500)


http_skill.requests.request = fake_request                            # patch only in this process

work = Path(tempfile.mkdtemp(prefix='skill_demo_'))
reg = SkillRegistry(work)

print('== 1. register the three kinds ==')
reg.register_internal('wave', 'demo_skills', description='wave the hand')
reg.register_external('hello', 'http://skill.invalid/ok', timeout=5.0)
reg.register_plan('greet', 'wave::fast\nhello::name=Ann', description='wave then say hello')
case('kinds in registration order', ['wave:internal', 'hello:external', 'greet:plan', 'warmup_servers:internal'],
     [f"{s['name']}:{s['type']}" for s in reg.all()])
case('func_name defaults to the skill name', 'wave', reg._skills['wave'].func_name)

print('== 2. call them ==')
case('internal skill gets params as keywords', "{'isdone': True, 'msg': 'waved'}", short(reg.execute('wave', {'speed': 2})))
case('the function really received speed=2', "('wave', {'speed': 2})", calls[-1])
reg.execute('hello', {'who': 'Ann'})                                  # the fake records the request in `sent`
case('external skill: POST with JSON body', "('POST', {'who': 'Ann'})", (sent[-1]['method'], sent[-1]['json']))
case('plan skill runs both steps', "{'isdone': True}", {'isdone': reg.execute('greet', {})['isdone']})
case('unknown name', "{'isdone': False, 'msg': 'Skill \"nope\" not registered'}", short(reg.execute('nope', {})))

print('== 3. failures are answers, not exceptions ==')
reg.register_internal('crash', 'demo_skills')
case('a skill that raises', "{'isdone': False, 'msg': 'division by zero'}", short(reg.execute('crash', {})))
reg.register_external('down', 'http://skill.invalid/bad')
out = reg.execute('down', {})
case('an HTTP 500', "{'isdone': False, 'msg': 'HTTP 500'}", short(out))
reg.register_plan('two', 'wave::a\ncrash::b\nwave::c')
out = reg.execute('two', {})
ran = lambda arg: len([c for c in calls if c[1] == {'inputs': arg}])    # noqa: E731  (wave calls with this argument)
case('a plan stops at the failed step: (failed_step, step 1 ran, step 3 ran)', "(2, 1, 0)",
     (out['failed_step'], ran('a'), ran('c')))

print('== 4. aliases ==')
reg.update('wave', aliases=['hi', 'Wave Hand'])
case('alias resolves to the name', ('wave', 'wave'), (reg.resolve('hi'), reg.resolve('  WAVE   hand ')))
case('an alias that is another skill name', 'alias "hello" is the name of skill "hello"', reg.check_aliases('wave', ['hello']))
case('an alias with a parser character', 'alias "a::b" contains \':\'', reg.check_aliases('wave', ['a::b']))

print('== 5. the file skills.json ==')
data = json.loads((work / 'skills.json').read_text())
case('update() saved the file, and with it EVERY skill in memory (register_* alone does not write)',
     ['wave', 'hello', 'greet', 'crash', 'down', 'two'], [d['name'] for d in data])
reg._save()                                                          # what POST /skills does after registering
reg2 = SkillRegistry(work)
case('a fresh registry lists them at once: all() calls refresh(), which reads the changed file',
     [s['name'] for s in reg.all()], [s['name'] for s in reg2.all()])
reg3 = SkillRegistry(work)
with contextlib.redirect_stdout(io.StringIO()):                        # load_saved prints one line
    loaded = reg3.load_saved()
case('load_saved() says True when the file existed', True, loaded)

print('== 6. scaffold and copy (temp packages, run as the CLI does) ==')
tmp = Path(tempfile.mkdtemp(prefix='skill_pkgs_'))
for pkg in ('botA', 'botB'):                                           # two empty robot packages
    (tmp / pkg / 'skills').mkdir(parents=True)
    (tmp / pkg / 'configs').mkdir()
    (tmp / pkg / '__init__.py').write_text('')
    (tmp / pkg / 'skills' / '__init__.py').write_text('')
    (tmp / pkg / 'configs' / '__init__.py').write_text('')
    (tmp / pkg / 'configs' / 'skills_config.py').write_text(f"_PKG = '{pkg}.skills'\nSKILL_CONFIGS = {{\n}}\n")
sys.path.insert(0, str(tmp))
from robot_agent import copy_skill, new_skill                        # noqa: E402


def run_cli(module, *argv):
    """Run module.main() with argv, swallowing its printing; return (exit code, printed text)."""
    buf = io.StringIO()
    old = sys.argv
    sys.argv = [module.__name__, *argv]
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            return module.main(), buf.getvalue()
    finally:
        sys.argv = old


code, _ = run_cli(new_skill, 'botA', 'wave')
cfg_a = tmp / 'botA/configs/skills_config.py'


def wave_lines():
    """How many lines of botA's config name the skill (one line = one registration)."""
    return len([ln for ln in cfg_a.read_text().splitlines() if "'wave'" in ln])


case('new_skill: exit code, file, one config line', "(0, True, 1)",
     (code, (tmp / 'botA/skills/wave.py').exists(), wave_lines()))
code, _ = run_cli(new_skill, 'botA', 'wave')
case('new_skill again: nothing to do, config still has one line', "(0, 1)", (code, wave_lines()))
code, _ = run_cli(new_skill, 'botA', 'Bad-Name')
case('new_skill with a bad name is refused', 2, code)
for mod in [m for m in sys.modules if m.startswith('botA')]:           # forget the first import of botA
    del sys.modules[mod]
code, text = run_cli(copy_skill, 'wave', '--from', 'botA', '--to', 'botB')
case('copy_skill: file written in botB, registered there', "(0, True, True)",
     (code, (tmp / 'botB/skills/wave.py').exists(), "'wave'" in (tmp / 'botB/configs/skills_config.py').read_text()))
print('      botB skills_config.py now reads:', repr((tmp / 'botB/configs/skills_config.py').read_text()))
print('      botA line:', [ln for ln in (tmp / 'botA/configs/skills_config.py').read_text().splitlines() if "'wave'" in ln])

print(f'\n{sum(RESULTS)} of {len(RESULTS)} predictions matched')
