"""A site's ``.env`` may not say where requests go or whom they trust (docs/secrets.md); the machine's environment may."""

import logging
import os
import types

import pytest

from robot_agent import state as state_mod
from robot_agent.core import env_file
from robot_agent.core.ai_cards import keys
from robot_agent.core.machine_env import machine_only

BLOCKED = ('OPENAI_BASE_URL', 'OPENAI_API_BASE', 'ANTHROPIC_BASE_URL', 'GOOGLE_GEMINI_BASE_URL', 'AZURE_OPENAI_ENDPOINT',
           'HTTP_PROXY', 'https_proxy', 'All_Proxy', 'no_proxy', 'REQUESTS_CA_BUNDLE', 'CURL_CA_BUNDLE',
           'SSL_CERT_FILE', 'SSL_CERT_DIR')
VALUE = 'http://typed-value.example:1'


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in (*BLOCKED, 'LAB_TOKEN'):
        monkeypatch.setenv(name, 'x')                   # set first: then the test's own writes are undone too
        monkeypatch.delenv(name)
    monkeypatch.setattr(env_file, '_BEFORE', {}, raising=False)


def reload_site(tmp_path, names):
    (tmp_path / '.env').write_text(''.join(f'{name}={VALUE}\n' for name in names))
    state_mod.AgentState._reload_env(types.SimpleNamespace(), tmp_path)


@pytest.mark.parametrize('name', BLOCKED)
def test_a_sites_env_does_not_set_it(tmp_path, name):
    reload_site(tmp_path, [name, 'LAB_TOKEN'])
    assert name not in os.environ and os.environ['LAB_TOKEN'] == VALUE


def test_the_machines_own_value_stays_also_after_the_site_is_left(tmp_path, monkeypatch):
    monkeypatch.setenv('HTTP_PROXY', 'http://machine:3128')
    reload_site(tmp_path, ['HTTP_PROXY'])
    assert os.environ['HTTP_PROXY'] == 'http://machine:3128'
    env_file.forget_site()
    assert os.environ['HTTP_PROXY'] == 'http://machine:3128'


def test_the_log_names_what_was_ignored_and_never_the_value(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        reload_site(tmp_path, ['OPENAI_BASE_URL', 'no_proxy'])
    assert 'OPENAI_BASE_URL' in caplog.text and 'no_proxy' in caplog.text and 'typed-value' not in caplog.text


@pytest.mark.parametrize('name', BLOCKED)
def test_it_is_not_written_by_the_agent(tmp_path, name):
    with pytest.raises(ValueError) as refused:
        env_file.set_variable(tmp_path / '.env', name, VALUE)
    assert name in str(refused.value) and 'typed-value' not in str(refused.value)
    assert name not in os.environ and not (tmp_path / '.env').exists()


def test_a_pasted_key_cannot_be_stored_under_such_a_name(monkeypatch):
    monkeypatch.setenv('AI_KEY_NAMES', 'HTTP_PROXY')
    line = {'provider': 'openai', 'model': 'm', 'url': 'http://h', 'api_key_env': 'HTTP_PROXY', 'api_key': 'sk-pasted'}
    with pytest.raises(ValueError) as refused:
        keys.take_keys('vlms', [line])
    assert 'sk-pasted' not in str(refused.value)


@pytest.mark.parametrize('name', ['OPENAI_API_KEY', 'AI_LAB_KEY', 'LAB_BASE_URL', 'ROBOT_AGENT_X', 'PROXY_NAME'])
def test_other_variables_are_still_the_sites(name):
    assert not machine_only(name)
