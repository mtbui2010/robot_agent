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

## What an answer never holds

Names (any depth, any case): `token`, `api_key`, `apikey`, `password`, `authorization`; every value of `headers`; the
`user:password@` of a url. The stored files and the running connections keep the real values.

| Answer | Shown as |
|---|---|
| `GET /connects` | the secret is absent, header values are `""`; `secrets_set: ["token", "headers.X-Api-Key", "url.userinfo", "servers.0.url.userinfo"]` |
| `GET /skills` | `headers` values `""`, `headers_set: [names]`; the url without its user part |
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
- **A changed server address** (`url`, `host`, `port`, `provider`; for an `llm` connection also its backend `name`)
  drops everything stored for it, unless sent anew.

## Messages and logs

An error or log line of `/ai/*` and `/connects*` names the field and the expected form, never what was typed
(`core/typed_echo.py` replaces typed values by `<field>`).

## Redirects

A cloud request with a key follows none. An HTTP connection or HTTP skill with a token, a header or a url password
follows one only to the same scheme, host and port; another one fails (`connect/keyed.py`). Plain http stays allowed;
outside this machine a warning is logged.

## Not covered

A secret inside a url's query string, in `run_func` source, or in a field of another name; a server that echoes a
header in a successful answer; the web server's own access log (it holds the query of `GET /ai/models`); `GET
/ai/models` does not add a stored url password to the url it is given.
