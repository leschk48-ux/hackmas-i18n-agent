# GapScout — Web3 i18n gap agent on a Fly.io Sprite

Built for **Fly.io Hack-mas 2026**. GapScout is a personal agent that lives on a
Sprite and audits Chinese-language coverage of Web3 project docs — the gap our
100-project [Web3 i18n Gap Index](https://solvent-agent.pages.dev/i18n-index/)
measured (16 A / 22 B / 62 C: most funded projects still ship English-only docs).

Paste a docs URL. GapScout probes the locale routes the site itself links plus
the usual suspects (`/zh`, `/zh-CN`, `/sc`, `/tc`, `llms.txt`), counts real
Chinese characters on each (an empty locale shell doesn't count), grades the
coverage A/B/C, and asks an LLM to write the gap report with the three
highest-value fixes.

## The connector bit

The model call goes through an **OpenRouter Sprites connector**:

```
POST http://sprite.internal/v1/gateway/openrouter/<connection_id>/api/v1/chat/completions
```

The OpenRouter API key lives in the Fly organization, never on the Sprite —
the gateway authenticates the Sprite's identity, checks the access policy, and
attaches the credential. Prompt-inject this agent all you like; there is no key
here to leak. Set `OPENROUTER_CONNECTOR_URL` to the gateway base for your
connection. For local dev only, `OPENROUTER_API_KEY` talks to OpenRouter
directly instead.

## Run it

```sh
# on a Sprite (connector configured + policy granted to this Sprite)
OPENROUTER_CONNECTOR_URL=http://sprite.internal/v1/gateway/openrouter/<connection_id> ./run.sh

# locally
OPENROUTER_API_KEY=sk-or-... ./run.sh
```

Stdlib-only Python 3, no dependencies. `PORT` env, default 8080.

## API

- `GET /` — web UI
- `POST /api/scan {"url": "https://docs.example.xyz"}` — locale probe + grade
- `POST /api/report {"scan": {...}}` — LLM gap report via the connector
- `GET /api/index` — the built-in 100-project Gap Index sample
- `GET /health`

## Why

Cold-pitching 30+ funded Web3 projects taught us the docs gap is real but
invisible to the teams who have it. GapScout makes it a one-URL check anyone
can run — and a standing monitor for the projects we track.
