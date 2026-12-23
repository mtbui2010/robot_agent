

























def call(fleet, path, body=None):
    """GET `path`, or POST `body` as JSON; returns the decoded answer. A refusal ends the script with the fleet's words."""
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f'http://{fleet}{path}', data=data, headers={'Content-Type': 'application/json'},
                                     method='GET' if body is None else 'POST')
    try:
        with urllib.request.urlopen(request, timeout=60) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as err:
        raise SystemExit(f'fleet refused {path} ({err.code}): {err.read().decode(errors="replace")[:500]}') from None















def start(fleet, operator, name=None, text=None):
    """Start a saved preset (`name`) or a text that is not saved; the run waits for Next before the first plan."""
    if name is None:
        return call(fleet, '/fleet/presets/run', {'operator': operator, 'text': text})
    return call(fleet, f'/fleet/presets/{urllib.parse.quote(name)}/start', {'operator': operator})
