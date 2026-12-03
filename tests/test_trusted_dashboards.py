"""Who may command a robot (docs/safety.md "Who may command"): the caller's address, the page's origin and the list file.
robot_fleet runs the same tables."""
import pytest

from robot_agent.api import trusted_dashboards as T

OWN = 'Robot-PC'
D = T.DEFAULT_ENTRIES

ALLOWED = [
    (None, '192.168.1.5:8001'), (None, None),
    # the default list: the dashboard on this machine, port 3007
    ('http://localhost:3007', '192.168.1.5:8001'), ('http://127.0.0.1:3007', 'evil.example'),
    ('HTTP://LocalHost:3007', None),
    # served from the very host that is asked (ports may differ)
    ('http://192.168.1.5:3000', '192.168.1.5:8001'), ('https://[fd00::5]', '[FD00::5]:8001'),
    ('http://localhost:5000', 'localhost:8001'), ('http://127.0.0.1:5000', '127.0.0.1:8001'),
    ('http://8.8.8.8', '8.8.8.8:8001'), ('http://robot-pc:3000', 'ROBOT-PC:8001'),
    ('http://Robot-PC.local:3000', 'robot-pc.local:8001'),
]
REFUSED = [
    # loopback is no longer enough by itself: another port needs the Host to say the same
    ('http://localhost:3000', '192.168.1.5:8001'), ('http://127.0.0.1:3000', 'localhost:8001'),
    ('https://[::1]:3000', None), ('https://localhost:3007', '192.168.1.5:8001'),
    # another machine's dashboard is not trusted by default, local network or not
    ('http://192.168.1.9:3007', '192.168.1.5:8001'), ('http://10.1.2.3:3007', None), ('http://[fd00::5]:3007', None),
    ('http://other-pc:3007', '192.168.1.5:8001'),
    # a name an outside DNS can point here (rebinding), also when Origin and Host agree
    ('http://evil.example:3007', 'evil.example:8001'), ('http://localhost.evil.example', 'localhost.evil.example'),
    ('http://robot-pc.evil.example', 'robot-pc.evil.example'), ('http://other-pc.local', 'other-pc.local'),
    ('http://192.168.1.5.nip.io', '192.168.1.5.nip.io'),
    # malformed Origin or Host
    ('null', '192.168.1.5:8001'), ('null', 'null'), ('', '192.168.1.5:8001'), ('http://', ''),
    ('192.168.1.5:3007', '192.168.1.5:8001'), ('ftp://192.168.1.5', '192.168.1.5'), ('file://', 'localhost'),
    ('http://192.168.1.5/page', '192.168.1.5'), ('http://user@192.168.1.5', '192.168.1.5'),
    ('http://192.168.1.5:99999', '192.168.1.5'), ('http://192.168.1.5 http://localhost', '192.168.1.5'),
    ('http://[::1', '[::1'), ('http://[192.168.1.5]', '192.168.1.5'), ('http://fd00::5', 'fd00::5'),
    ('http://192.168.1.5:3000', None), ('http://192.168.1.5', 'x@192.168.1.5'),
]
LOCAL = ['127.0.0.1', '127.9.9.9', '::1', '10.0.0.2', '172.16.0.1', '172.31.255.254', '192.168.0.9', '169.254.1.1',
         'fd12::9', 'fe80::1%eth0', '::ffff:192.168.1.5']
NOT_LOCAL = ['8.8.8.8', '172.32.0.1', '100.64.0.1', '192.169.0.1', '2001:db8::1', '2606:4700::1', '::ffff:8.8.8.8',
             '0.0.0.0', '', 'robot-pc', 'localhost']


@pytest.fixture(autouse=True)
def own_name(monkeypatch):
    monkeypatch.setattr(T.socket, 'gethostname', lambda: OWN)


def one(value):
    return [] if value is None else [value]


@pytest.mark.parametrize('origin, host', ALLOWED)
def test_these_pages_may_command(origin, host):
    assert T.page_allowed(one(origin), one(host), D)


@pytest.mark.parametrize('origin, host', REFUSED)
def test_these_pages_may_not_command(origin, host):
    assert not T.page_allowed(one(origin), one(host), D)


def test_a_repeated_header_is_refused_even_with_a_star():
    page = 'http://192.168.1.5:3007'
    assert not T.page_allowed([page, page], ['x'], D) and not T.page_allowed([page, page], ['x'], ('*',))
    assert not T.page_allowed(['http://192.168.1.5:1'], ['192.168.1.5', 'evil.example'], D)


def test_the_star_allows_any_page_and_a_listed_origin_is_exact():
    assert T.page_allowed(['http://evil.example'], ['x'], ('*',))
    listed = ('https://dash.example:8443',)
    assert T.page_allowed(['https://dash.example:8443'], ['x'], listed)
    for other in ('http://dash.example:8443', 'https://dash.example', 'https://a.dash.example:8443'):
        assert not T.page_allowed([other], ['x'], listed)
    assert T.page_allowed(['https://dash.example'], ['x'], ('https://dash.example',))


@pytest.mark.parametrize('client', LOCAL)
def test_callers_on_the_robot_or_its_network(client):
    assert T.is_local_address(client) and T.refusal([], [], client, D) is None


@pytest.mark.parametrize('client', NOT_LOCAL)
def test_callers_from_elsewhere_are_refused_whatever_the_page(client):
    assert not T.is_local_address(client)
    for origins in ([], ['http://localhost:3007']):
        reason, command = T.refusal(origins, ['x'], client, ('*',))
        assert 'local network' in reason and command == ''


def test_a_refusal_names_the_exact_make_line():
    reason, command = T.refusal(['http://Dash.Example:3007'], ['x'], '192.168.1.5', D)
    assert command == 'make api-add URL=http://dash.example:3007' and command in reason
    assert T.refusal(['http://[2001:db8::5]:1'], ['x'], '::1', D)[1] == "make api-add URL='http://[2001:db8::5]:1'"
    for origin in ('null', 'http://a;rm -rf x', "http://$(x)", 'http://a`b`'):
        assert T.refusal([origin], ['x'], '127.0.0.1', D)[1] == ''


@pytest.mark.parametrize('given, entry', [
    ('http://192.168.1.5:3007/robot/page?x=1&y=$z#frag', 'http://192.168.1.5:3007'),
    ('  HTTP://Dev-PC.local:80/ ', 'http://dev-pc.local'), ('https://robot.example.org:443/a', 'https://robot.example.org'),
    ('http://[FD00::5]:3007/', 'http://[fd00::5]:3007'), ('*', '*'),
])
def test_a_pasted_url_is_cut_to_its_origin(given, entry):
    assert T.entry_of(given) == entry


@pytest.mark.parametrize('given', ['', 'localhost:3007', '192.168.1.5', 'ftp://x', 'http://', 'http://a b', 'http://u@h',
                                   'http://h:99999', 'http://h:0', 'http://300.1.1.1', 'lan', 'lan:3007', '**',
                                   'http://*', 'null'])
def test_an_invalid_address_fails(given):
    with pytest.raises(ValueError):
        T.entry_of(given)


# ----- the list file --------------------------------------------------------------------------------------

def test_a_missing_file_is_the_default_without_a_warning(tmp_path):
    assert T.read_list(tmp_path / 'none') == (D, [])
    assert D == ('http://localhost:3007', 'http://127.0.0.1:3007')


def test_a_hand_written_file(tmp_path):
    path = tmp_path / 'list'
    path.write_text('# mine\n\nhttp://a:1/   # the desk\n  https://b\n')
    assert T.read_list(path) == (('http://a:1', 'https://b'), [])
    path.write_text('')
    assert T.read_list(path) == ((), [])


@pytest.mark.parametrize('content', [b'http://a:1\nnonsense\n', b'*\nhttp://a/page\n', b'\xff\xfe*\n', b'http://a#x\n'])
def test_a_malformed_file_is_the_default_with_a_warning_never_the_star(tmp_path, content):
    path = tmp_path / 'list'
    path.write_bytes(content)
    entries, warnings = T.read_list(path)
    assert entries == D and len(warnings) == 1 and str(path) in warnings[0]


def test_an_unreadable_file_is_the_default_with_a_warning(tmp_path):
    entries, warnings = T.read_list(tmp_path)      # a folder cannot be read as a file
    assert entries == D and warnings


def test_the_star_warns(tmp_path):
    path = tmp_path / 'list'
    path.write_text('*\n')
    entries, warnings = T.read_list(path)
    assert entries == ('*',) and 'ANY web page' in warnings[0]


def test_add_and_delete_keep_comments_and_defaults(tmp_path):
    path = tmp_path / 'api.local'
    T.add_entry(path, 'http://desk:3007/x')
    assert T.read_config(path) == ('127.0.0.1', D + ('http://desk:3007',), [])
    assert path.stat().st_mode & 0o777 == 0o644      # the agent in a container reads it as another user
    path.write_text(path.read_text() + '# keep me\n')
    T.delete_entry(path, 'http://localhost:3007')
    assert T.read_list(path)[0] == ('http://127.0.0.1:3007', 'http://desk:3007') and '# keep me' in path.read_text()
    assert 'already' in T.add_entry(path, 'http://desk:3007')
    with pytest.raises(ValueError, match='not in the list'):
        T.delete_entry(path, 'http://nobody')


def test_deleting_from_a_missing_file_writes_the_rest_of_the_default(tmp_path):
    path = tmp_path / 'api.local'
    T.delete_entry(path, 'http://localhost:3007')
    assert T.read_list(path)[0] == D[1:]


@pytest.mark.parametrize('call', [lambda p: T.add_entry(p, 'http://a'), lambda p: T.delete_entry(p, 'http://a'),
                                  lambda p: T.set_config(p, urls='http://a'), lambda p: T.set_config(p, host='0.0.0.0')])
def test_a_broken_file_is_not_overwritten(tmp_path, call):
    path = tmp_path / 'api.local'
    path.write_text('oops\n')
    with pytest.raises(ValueError, match='line 1'):
        call(path)
    assert path.read_text() == 'oops\n'


# ----- set: the whole list and the remembered host --------------------------------------------------------

def test_set_replaces_the_whole_list_and_keeps_the_host(tmp_path):
    path = tmp_path / 'api.local'
    T.set_config(path, host='0.0.0.0')
    assert T.read_config(path) == ('0.0.0.0', D, [])                       # the defaults stay
    T.set_config(path, urls=' http://a:1/page  https://b ')
    assert T.read_config(path) == ('0.0.0.0', ('http://a:1', 'https://b'), [])
    T.set_config(path, urls='')
    assert T.read_config(path) == ('0.0.0.0', (), [])
    assert 'ANY web page' in T.set_config(path, urls='*')
    T.set_config(path, urls='http://c', host='127.0.0.1')                  # both at once
    assert T.read_config(path) == ('127.0.0.1', ('http://c',), [])
    assert path.read_text().count('host=127.0.0.1') >= 1 and '\nhost=0.0.0.0' not in path.read_text()


@pytest.mark.parametrize('given', [dict(), dict(host='192.168.1.5'), dict(host=''), dict(host='localhost'),
                                   dict(urls='http://ok nonsense'), dict(urls='http://ok', host='::')])
def test_a_bad_set_changes_nothing(tmp_path, given):
    path = tmp_path / 'api.local'
    with pytest.raises(ValueError):
        T.set_config(path, **given)
    assert not path.exists()


@pytest.mark.parametrize('content', ['host=0.0.0.0\noops\n', 'host=8.8.8.8\n', 'host=0.0.0.0\nhost=127.0.0.1\n', 'host=\n'])
def test_a_broken_file_means_this_machine_only(tmp_path, content):
    path = tmp_path / 'api.local'
    path.write_text(content)
    host, entries, warnings = T.read_config(path)
    assert (host, entries) == ('127.0.0.1', D) and warnings


def test_a_file_without_a_host_line_is_this_machine_only(tmp_path):
    path = tmp_path / 'api.local'
    path.write_text('http://a\n')
    assert T.read_config(path) == ('127.0.0.1', ('http://a',), [])


# ----- the words and the command line ---------------------------------------------------------------------

def test_the_message_of_make_run_is_three_short_lines(tmp_path):
    path = tmp_path / 'api.local'
    assert T.summary(path, '127.0.0.1') == [
        'control: this machine only; trusted dashboards: http://localhost:3007, http://127.0.0.1:3007',
        'trust a dashboard: make api-add URL=http://<host>:3007',
        'open to the network: make api-set HOST=0.0.0.0']
    opened = T.summary(path, '0.0.0.0')
    assert opened[0].startswith('control: LAN, no login; ')
    assert opened[2] == 'close to this machine: make api-set HOST=127.0.0.1'
    assert len(T.summary(path)) == 2                         # the address is not known: no third line


def test_the_message_of_make_run_warns_in_one_more_line(tmp_path):
    path = tmp_path / 'api.local'
    path.write_text('oops\n')
    lines = T.summary(path, '127.0.0.1')
    assert len(lines) == 4 and lines[3].startswith('WARNING: ')
    path.write_text('*\n')
    assert 'ANY web page (*)' in T.summary(path, '127.0.0.1')[0]


def test_api_list_shows_the_host_and_the_list(tmp_path):
    path = tmp_path / 'api.local'
    assert T.listing(path)[0] == 'host: 127.0.0.1 (this machine only)'
    T.set_config(path, host='0.0.0.0')
    text = '\n'.join(T.listing(path))
    assert 'host: 0.0.0.0 (the local network can send commands; there is no login)' in text
    assert '  http://localhost:3007' in text
    assert T.listing(path, saves_host=False)[0] == "host: chosen by this repo's make run (not kept here)"


def test_the_command_line(tmp_path, capsys, monkeypatch):
    path = str(tmp_path / 'api.local')

    def run(action, *flags, **env):
        for name in ('API_URL', 'API_SET_URL', 'API_SET_HOST'):
            monkeypatch.delenv(name, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        code = T.main(['--file', path, action, *flags])
        return code, capsys.readouterr()

    assert run('add', API_URL='http://desk:3007/a?b')[0] == 0
    assert run('delete', API_URL='http://desk:3007')[0] == 0
    code, out = run('add', API_URL='desk:3007')
    assert code == 1 and 'not a dashboard address' in out.err
    code, out = run('add')
    assert code == 1 and 'make api-add URL=' in out.err
    code, out = run('set')
    assert code == 1 and T.SET_USAGE in out.err
    assert run('set', API_SET_HOST='0.0.0.0', API_SET_URL='')[0] == 0
    assert run('host')[1].out == '0.0.0.0\n'
    assert T.read_list(path)[0] == ()
    code, out = run('set', '--no-saved-host', API_SET_HOST='0.0.0.0')
    assert code == 1 and 'does not use a saved host' in out.err


def test_the_file_runs_as_a_script_without_the_package(tmp_path):
    import subprocess
    import sys
    done = subprocess.run([sys.executable, '-I', T.__file__, '--file', str(tmp_path / 'l'), 'list'],
                          capture_output=True, text=True, cwd=tmp_path, check=False)
    assert done.returncode == 0 and 'localhost:3007' in done.stdout
