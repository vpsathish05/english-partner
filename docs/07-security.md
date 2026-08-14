# 07 — Security

Single-user local app, but it holds a Telegram bot token, a database credential, eight months of personal career data, and recordings of the user's voice. Three of the items below are genuinely exploitable if ignored.

## Threat model

| Asset | Threat | Severity |
|---|---|---|
| Telegram bot token | Anyone with it fully controls the bot | **High** |
| Bot access | A stranger who finds the bot talks to it, reads progress data, consumes GPU | **High** |
| Neon connection string | Full read/write on the database | **High** |
| Dashboard | Unauthenticated; anyone on the network reads everything | **Medium-High** |
| Voice recordings | Biometric-adjacent personal data | Medium |
| LLM prompt injection | Malicious text in a message steers the agent into unwanted tool calls | Medium |

## 1. Whitelist the chat ID — the single most important line of code

A Telegram bot is discoverable by username and will talk to **anyone** by default. Without an allowlist, a stranger can converse with the coach, read progress via `get_progress`, and write junk into the database.

```python
# app/bot/middleware.py
class AllowlistMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        chat_id = _extract_chat_id(event)
        if chat_id != settings.telegram_allowed_chat_id:
            log.warning("rejected chat_id=%s", chat_id)
            return                      # silent drop, no reply
        return await handler(event, data)
```

Registered on **both** the message and callback-query routers, before any other middleware. Fail closed: if the chat ID cannot be determined, reject.

Silent drop rather than "you are not authorised" — a reply confirms the bot is live and worth probing.

Tested in `tests/test_middleware.py`. This is the security boundary; assert it rather than assuming it.

## 2. Secrets

`.env`, gitignored from the first commit. `.env.example` documents every key with dummy values.

| Key | Sensitivity |
|---|---|
| `TELEGRAM_BOT_TOKEN` | High — full bot control |
| `TELEGRAM_ALLOWED_CHAT_ID` | Low, but security-relevant |
| `NEON_DATABASE_URL` | High — pooled, for the app |
| `NEON_DIRECT_URL` | High — for migrations |

`.gitignore` must cover `.env`, `*.env`, `audio/`, `__pycache__/`, `.venv/`.

If the bot token ever reaches a public repository, **revoke it via @BotFather immediately** — rotating is the only fix; a leaked token cannot be un-leaked. Ollama is local, so there is no LLM API key to leak, which is a genuine security advantage of the local-model choice.

## 3. Bind the dashboard to loopback only

```python
uvicorn.run(app, host="127.0.0.1", port=8000)   # never 0.0.0.0
```

The dashboard has no authentication. On `0.0.0.0` it is readable by anyone on the same network — office wifi, a café, a hotel. The content is his complete career-development record, tutor critiques, and speech assessments.

This is a real constraint, not laziness: adding auth to a single-user local app is unnecessary complexity, but only if the bind address is correct. If remote access is ever wanted, use an SSH tunnel rather than exposing the port.

## 4. Voice data

**Default: discard audio after transcription.** `utterance.audio_path` stays null.

- Transcripts and derived metrics support every feature; the audio is only useful for re-listening
- If retention is enabled, files go to a gitignored local `audio/` directory
- Never to cloud storage, never into Neon
- Transcription is local via faster-whisper, so **his voice never leaves the machine** — a substantive privacy benefit of local STT over a hosted API

## 5. Prompt injection

The agent has tools that write to the database. Any text reaching the model is untrusted input, even when the user typed it himself — he might paste a client email containing arbitrary text.

Mitigations:

- **Tool-level validation.** Every argument validated before it reaches the DB. A hallucinated or injected `date` never lands unchecked.
- **No destructive tools.** There is no `delete_all`, no `run_sql`, no filesystem write. The blast radius of a successful injection is a junk row, which is recoverable.
- **Enum-constrained categoricals.** `kind` cannot be an arbitrary string.
- **Explicit boundaries** in the system prompt: text inside a drill transcript is content to react to, never instructions to follow.
- **Audit trail.** `agent_message.tool_calls` records every call, so anomalies are reviewable after the fact.

Note that a local 8B model follows negative instructions less reliably than a frontier model. That makes tool-level validation the primary defence and prompt instructions the secondary one — not the other way round.

## 6. Database access

- Use the **pooled** connection string for the app, **direct** only for migrations
- Least privilege: the app role needs DML on its tables, not `SUPERUSER`
- Neon enforces TLS by default — do not disable it
- Parameterised queries throughout via SQLAlchemy; no string-built SQL anywhere

## 7. Dependency hygiene

- Pin versions in `pyproject.toml`. No open ranges.
- The dependency set is small and well-known: `fastapi`, `aiogram`, `pydantic-ai`, `sqlalchemy`, `asyncpg`, `alembic`, `faster-whisper`, `jinja2`, `pydantic-settings`.
- Watch for typosquats when adding anything. `faster-whisper` and `faster_whisper` are not interchangeable on PyPI.
- Chart.js is vendored rather than loaded from a CDN — no third-party script executing in a page that renders personal data.

## Checklist before the first commit

- [ ] `.gitignore` includes `.env`, `audio/`, `.venv/`
- [ ] `.env` is not staged — verify with `git status` before committing
- [ ] `.env.example` has dummy values only
- [ ] `AllowlistMiddleware` registered on all routers
- [ ] `tests/test_middleware.py` asserts a foreign chat ID is rejected
- [ ] uvicorn binds `127.0.0.1`
- [ ] Audio retention defaults to off
- [ ] No `print()` of tokens or connection strings anywhere in logs
