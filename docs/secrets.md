# Secrets: keys, tokens, passwords

What the core does with them, for every robot. Decisions and their reasons: [MAP_secrets.md](MAP_secrets.md).

## Which variable may be a key, and where it may go

For every AI card and every older AI connection (`connect/key_names.py`, `pool.key_refusal`):

- Allowed: `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `WHISPER_API_KEY`, `AI_*_KEY`,
  `AI_*_TOKEN`, and the names in the machine's `AI_KEY_NAMES` (comma or space separated). `AI_KEY_NAMES` is read from
  the process environment only: a site's `.env` and the API cannot set it.
- A vendor's key (OpenAI, Anthropic, Gemini / Google) goes only to that vendor's official host over https. A proxy or
  a self-hosted server needs an `AI_*` (or listed) variable.
- A line that breaks this is saved, its key is not sent, and the save warning, the card line's `error` and the failed
  call say how to allow it. A pasted key that could not be sent is not stored (the save is refused).
- An HTTP connection's `token_env` may name any variable, but a vendor's key only for the vendor's address.

## What a site's `.env` may not set

These say where a request (with its key) goes and whom it trusts, so only the machine's own environment may set them
(`core/machine_env.py`); the machine's values keep counting:

- vendor server addresses: `OPENAI_`, `ANTHROPIC_`, `GEMINI_`, `GOOGLE_`, `AZURE_`, `WHISPER_` names ending in
  `BASE_URL`, `API_BASE`, `API_URL` or `ENDPOINT` (as `OPENAI_BASE_URL`);
- `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, in any case;
- `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `SSL_CERT_FILE`, `SSL_CERT_DIR`.

A line of the site's file with such a name is ignored and logged by name, never by value. The agent writes none either:
a pasted key under such a name is refused, also when `AI_KEY_NAMES` lists it. The file itself is not edited.

## What an answer never holds

Secrets (names read at any depth, in any case, `-` as `_`; `core/secret_views.py`):
`token`, `api_key`, `apikey`, `password`, `authorization` (any value); text under a name that ends in `token`, `secret`,
`password`, `passwd`, `apikey`, `secretkey`, `privatekey`, `accesskey` or whose last words are `api_key`,
`authorization`, `secret_key`, `private_key`, `access_key`, `pwd` (so `access_token`, `client_secret`, `x-api-key`; not
`token_env`, `max_tokens`, `key_set`, `key`, nor exactly these model text tokens: `eos_token`, `bos_token`,
`pad_token`, `unk_token`, `stop_token`, `image_token`, `last_token`); every value of `headers`; the `user:password@`
of a url and its secret query parameters. The stored files and the running connections keep the real values.

A query parameter is a secret when its name (any case, `-` as `_`, percent-decoded) ends in `token`, `secret`,
`password`, `passwd`, `pwd`, `apikey`, `secretkey`, `privatekey`, `accesskey`, `accesskeyid`, `signature` or
`credential`, or is or ends with `_key`, `_sig`, `_auth`, `_authorization`, `_jwt` (`api_key`, `key`, `token`, `sig`,
`X-Amz-Signature`). It is treated like the url's user part: left out of the shown url, named `url.query` in
`secrets_set`, kept when the shown url is saved back, removed by `clear_secrets`, dropped for a changed server, not
counted when two urls are compared, kept on its server in a redirect, refused with a backslash. In a text it reads
`name=****`.

| Answer | Shown as |
|---|---|
| `GET /connects` | the secret is absent, header values are `""`; `secrets_set: ["token", "headers.X-Api-Key", "url.userinfo", "url.query", "servers.0.url.userinfo"]` |
| `GET /skills` | `headers` values `""`, `headers_set: [names]`; the url without its user part and secret query |
| `GET /skill-configs`, `/skill-configs/{name}`, the `PATCH` answer | as `GET /connects`, without a `secrets_set` |
| `GET /ai/cards`, `/connects/servers`, `/diagnostics`, `/diagnostics/boot`, `/agent/llm-config`, run records | the same rule |

`skills.json` is not served as a site file. A 422 repeats no input.

## Saving back what was read

- `PUT /connects/{id}` (and `POST` of an existing id): a secret that is absent or `""` keeps the stored one;
  `clear_secrets: [names as in secrets_set]` removes it. A header left out stays.
- Skills: a header with `""` keeps its value; a header left out is removed.
- Global configs (`PUT`, `PATCH`), card lines, `/agent/llm-config`: absent or `""` keeps. These have no
  `clear_secrets`: a stored secret is removed by removing what holds it, or by changing its server.
- `api_key_env` and `token_env` (often written by hand) stay when a save leaves them out; `""` removes them.
- **A changed server address** (`port`, `provider`, and any name ending in `url`, `uri`, `endpoint` or `host`, also
  plural; for an `llm` connection also its backend `name`) drops what was stored at its level and below, unless sent
  anew. A changed address further down also drops the secrets of every level above it, and of the sections beside it
  that name no server of their own (`{server: {url}, auth: {password}}`). This is on the safe side: an unrelated
  `{robot: {host}, cloud: {api_key}}` loses the key too, and has to be typed again.
- Two urls are the same server when both read the same way (`connect/safe_url.url_identity`, the parser the request
  uses); the `user:password@`, secret query parameters and blanks at the ends do not count. A url with a backslash equals only itself, character
  by character.
- In a list, an item with an address takes the secrets of the stored item with that address; one without an address
  only those of an otherwise identical stored item. When two stored items fit and the list changed length, neither.
- `PUT` / `PATCH /skill-configs/{name}` answer with `warning` (names only) when a stored secret was not kept.

## A backslash in a url

`http://other\@good` goes to `other`. A connection (any type, and each server line) that has a secret and a backslash
in its url is refused and not saved: a stored one stays as it is, one written into the file by hand is listed with the
error and not connected. A skill is refused likewise (HTTP 400; written by hand it is not called). No key is sent to a
url with a backslash, space or control character. Shown and logged urls drop everything before the last `@` of the
address, backslash or not.

## Messages and logs

An error or log line of `/ai/*` and `/connects*` names the field and the expected form, never what was typed
(`core/typed_echo.py` replaces typed values by `<field>`). The `robot_agent` log and its tracebacks hide url user
parts and secret query values.

## A server that quotes what it was sent

What a request sent as a secret (every header except the ordinary ones such as `Content-Type`, so tokens, keys and
cookies; url passwords and secret query values) is replaced by `****` (`connect/echo.py`):

- in an HTTP error reply (status 400 and up) of a keyed request: body, url, reason and headers, so also in the
  exception, the card line's `error`, records and logs;
- in a decoded answer of an HTTP connection or skill that reports a failure (`error`, or `isdone` / `ok` / `success`
  false), whatever the status;
- in an error of the OpenAI / Gemini client libraries that quotes the key;
- a header that cannot be sent (line break) is not quoted at all.

## The web server's log

The logging set-up of every robot (`setup_logging`) and `HttpServer` install filters (`connect/access_log.py`) on `uvicorn.access`, `uvicorn.error`,
`uvicorn.asgi` and `urllib3.connectionpool`: every query string reads `?<hidden>`, a secret url written into a path is
hidden, headers and bodies of trace lines are dropped. Headers are never part of the access line. A log written by a
proxy in front of the agent is not covered.

## Redirects

A cloud request with a key follows none. An HTTP connection or HTTP skill with a token, a header or a url password
or secret query follows one only to the same scheme, host and port; another one fails (`connect/keyed.py`). So does
one call of `HttpClient.send` / `infer_array` that brings its own `headers`, `auth`, `cookies` or secret url. Plain http stays allowed;
outside this machine a warning is logged.

## Not covered

A secret in a url path or fragment, in a query parameter of another name, in `run_func` source, in a field of another
name, or in a mapping or list under a name of the second group above (`secrets: {...}`); the `warning` follows list
items by position (a reordered list may name the wrong one); a server that quotes a secret in a successful answer, in
part, in another encoding, or shorter than 4 characters; a secret sent in a request body; `GET /ai/models` does not add
a stored url password to the url it is given; a connection id made of a url by hand (`agent_name`) keeps it.
