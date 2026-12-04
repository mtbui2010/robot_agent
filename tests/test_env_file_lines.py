"""The lines of a site's ``.env``: duplicates, quotes, ``export``; and no typed value echoed by a refused card line."""

import os
import types

import pytest

from robot_agent import state as state_mod
from robot_agent.api import agent as agent_api
from robot_agent.core import env_file
from robot_agent.core.ai_cards import manage

NAMES = ('LAB_TOKEN', 'OTHER_KEY', 'OPENAI_API_KEY')
KEY = 'sk-test-0123456789abcdef'


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in NAMES:
        monkeypatch.setenv(name, 'x')                   # set first: then the test's own writes are undone too
        monkeypatch.delenv(name)
    monkeypatch.setattr(env_file, '_BEFORE', {}, raising=False)


def reloaded(tmp_path) -> dict:
    """What the process holds after the site's .env is read again."""
    state_mod.AgentState._reload_env(types.SimpleNamespace(), tmp_path)
    return {name: os.environ[name] for name in NAMES if name in os.environ}


def test_setting_a_variable_leaves_one_line_of_it(tmp_path):
    path = tmp_path / '.env'
    path.write_text('# keys\nLAB_TOKEN=old\nOTHER_KEY=o\nexport LAB_TOKEN=older\n LAB_TOKEN = oldest\n')
    env_file.set_variable(path, 'LAB_TOKEN', 'new')
    assert path.read_text() == '# keys\nLAB_TOKEN=new\nOTHER_KEY=o\n'
    assert reloaded(tmp_path) == {'LAB_TOKEN': 'new', 'OTHER_KEY': 'o'}


def test_an_export_line_stays_an_export_line(tmp_path):
    path = tmp_path / '.env'
    path.write_text('export LAB_TOKEN=old\n')
    env_file.set_variable(path, 'LAB_TOKEN', 'new')
    assert path.read_text() == 'export LAB_TOKEN=new\n'


@pytest.mark.parametrize('line, value', [
    ('LAB_TOKEN="abc"', 'abc'), ("LAB_TOKEN='abc'", 'abc'), ('export LAB_TOKEN=abc', 'abc'),
    ('export  LAB_TOKEN="a b"', 'a b'), ('  LAB_TOKEN = abc  ', 'abc'),
    # ordinary and unmatched quotes are left as they are
    ('LAB_TOKEN=abc', 'abc'), ('LAB_TOKEN=a=b', 'a=b'), ('LAB_TOKEN="abc', '"abc'), ('LAB_TOKEN=\'abc"', '\'abc"'),
    ('LAB_TOKEN="', '"'), ('LAB_TOKEN=a"b"', 'a"b"'), ('LAB_TOKEN=', '')])
def test_reading_and_reloading_agree(tmp_path, line, value):
    (tmp_path / '.env').write_text(f'# LAB_TOKEN=comment\n{line}\n')
    assert env_file.read_variables(tmp_path / '.env') == {'LAB_TOKEN': value}
    assert reloaded(tmp_path) == {'LAB_TOKEN': value}


@pytest.mark.parametrize('value', ['"abc"', "'abc'", '""', 'abc', 'a"b'])
def test_a_stored_value_is_read_back_as_it_was_set(tmp_path, value):
    env_file.set_variable(tmp_path / '.env', 'LAB_TOKEN', value)
    assert env_file.read_variables(tmp_path / '.env')['LAB_TOKEN'] == value == os.environ['LAB_TOKEN']


@pytest.mark.parametrize('line, is_set', [('export OPENAI_API_KEY=k', True), ('OPENAI_API_KEY=""', False),
                                          ('OPENAI_API_KEY=k', True), ('OPENAI_API_KEY=', False)])
def test_the_key_list_reads_the_file_the_same_way(tmp_path, monkeypatch, line, is_set):
    (tmp_path / '.env').write_text(line + '\n')
    monkeypatch.setattr(agent_api, '_env_file', lambda: tmp_path / '.env')
    assert agent_api.get_api_keys()['openai'] is is_set


@pytest.mark.parametrize('field', sorted(manage.NUMBERS))
def test_a_refused_number_is_not_echoed(field):
    with pytest.raises(ValueError) as caught:
        manage._clean_line('vlms', {'url': 'http://127.0.0.1:1', field: KEY})
    assert field in str(caught.value) and KEY not in str(caught.value)
