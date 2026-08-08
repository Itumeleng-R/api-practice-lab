# API Practice Lab

A small, self-contained project for practicing real-world REST API
implementation patterns — the same patterns used by enterprise identity
systems like NetIQ Identity Manager and Access Manager.

It has three parts:

- **`server/`** — a mock "Identity API" (FastAPI + SQLite) that issues
  short-lived OAuth2 tokens and exposes bearer-token-protected user
  endpoints, loosely modeled on how an IDM/Access Manager provisioning
  API behaves. Data persists in `identity.db` across restarts.
- **`client/api_client.py`** — a Python client for the mock API above:
  authenticates, caches and refreshes tokens automatically, retries once
  on an unexpected 401, and logs every request like a structured log line.
- **`client/github_client.py`** — the same client pattern, but pointed at
  the REAL GitHub REST API with real bearer tokens, real rate limits,
  and (optionally) a real OAuth2 Device Flow exchange
  (`client/github_device_flow.py`) — so you can compare simulated vs.
  production behavior directly.

## Why this shape

This mirrors the actual mechanics you'll deal with against NetIQ/OpenText
APIs and most enterprise systems:

1. You don't get a permanent credential — you exchange one for a
   short-lived access token (**OAuth2 client credentials grant**).
2. Tokens expire. A production-grade client has to know when its token
   is stale *before* it fails, and also handle the case where the server
   rejects a token it thought was still good (revocation, clock drift,
   server restart).
3. Every request/response is worth logging — method, endpoint, status,
   latency — the same instinct you'd bring to reading a SIEM log.

## Setup

```bash
pip install -r requirements.txt
```

## Running it

**Terminal 1 — start the mock API:**
```bash
uvicorn server.main:app --reload --port 8000
```

**Terminal 2 — run the demo:**
```bash
python demo.py
```

The demo walks through: list users → create a user → fetch it by id →
let the token expire and watch the client refresh proactively → force a
bad token mid-flight and watch the client recover via the 401 → refresh
→ retry path.

**Run the tests** (server must be running):
```bash
pytest tests/ -v
```

Data lives in `identity.db` (created automatically, ignored by git).
Delete it any time to reset to the two seed users.

## Comparing against the real thing (GitHub)

Run the client against GitHub's actual API to see where the simulation
and production diverge:

```bash
python demo_github.py
```

Works with no setup at all (60 requests/hour, shared across whoever's
using this IP — you may see a 403 with rate-limit details logged; that's
the demo working, not breaking). For the full experience:

```bash
# Generate a token at https://github.com/settings/tokens (no scopes needed
# for public read access)
export GITHUB_TOKEN=ghp_xxxxxxxxxxxx
python demo_github.py
```

With a token you get 5,000 requests/hour instead of 60, and unlock the
`/user` "who am I" endpoint. Notice in the logs: same `Bearer <token>`
header pattern as the mock client, but **no token exchange step** — a
Personal Access Token *is* the bearer token, generated once in GitHub's UI.

### Bonus: the real OAuth2 exchange (Device Flow)

A PAT skips the actual OAuth2 handshake. `client/github_device_flow.py`
implements the real one — GitHub's Device Authorization Grant (RFC 8628),
the flow designed for CLIs/scripts that can't catch a browser redirect.
This is the closest thing to a genuine multi-step OAuth2 exchange you can
run end-to-end without a web server, and it's the same conceptual pattern
enterprise systems use for CLI tooling.

Setup takes about 2 minutes — see the docstring at the top of
`client/github_device_flow.py` for the exact steps (register a GitHub
OAuth App, enable Device Flow, no client secret required). Then:

```bash
export GITHUB_CLIENT_ID=your_client_id_here
python client/github_device_flow.py
```

It'll print a code, you approve it in a browser, and the script polls
GitHub until it receives a real access token — worth running once just
to watch the actual exchange happen.

## What to look at first

- `server/main.py` — the `_verify_token` function is the whole auth
  contract in about 10 lines. Compare this mentally to how Access
  Manager validates a session/token on each request.
- `client/api_client.py` — `TokenCache.is_valid()` and the retry logic
  in `_request()` are the two pieces that matter most. Almost every API
  client you write professionally will need some version of both.

## Ideas for extending this further

- Add a `refresh_token` grant type alongside `client_credentials` to the
  mock server.
- Add rate limiting to the mock server (mimic GitHub's headers) and
  handle it in `client/api_client.py` the way `github_client.py` does.
- Swap SQLite for Postgres to practice connection pooling.
- Try the Authorization Code flow (the one that needs a redirect/callback)
  against a service like Spotify, to compare against Device Flow.
