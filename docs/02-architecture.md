# 02 — Architecture

## Process model

One Python process. FastAPI owns the event loop; the aiogram bot runs as a lifespan-managed background task on the same loop.

```
┌──────────────────────── single asyncio loop ────────────────────────┐
│                                                                      │
│  FastAPI (uvicorn)                     aiogram Dispatcher            │
│    │                                     │  (long polling task)      │
│    │  GET /  /speech  /evidence          │                           │
│    ▼                                     ▼                           │
│  web/routes.py                      bot/middleware.py                │
│    │                                  (chat_id allowlist)            │
│    │                                     │                           │
│    │                                     ▼                           │
│    │                                bot/handlers.py                  │
│    │                                     │                           │
│    │                        ┌────────────┴────────────┐              │
│    │                        ▼                         ▼              │
│    │                 speech/transcribe.py      agent/agent.py        │
│    │                 speech/metrics.py         (Pydantic AI)         │
│    │                        │                         │              │
│    │                        │                    agent/tools.py      │
│    │                        │                         │              │
│    └────────────┬───────────┴─────────────────────────┘              │
│                 ▼                                                     │
│           db/repo.py  →  db/models.py                                │
└──────────────────────────────┬───────────────────────────────────────┘
                               │ asyncpg
                               ▼
                     ┌──────────────────┐        ┌─────────────┐
                     │  Neon Postgres   │        │   Ollama    │
                     │  (PgBouncer)     │        │ localhost   │
                     └──────────────────┘        │   :11434    │
                                                 └─────────────┘
```

Why one process: two processes would need IPC or a shared queue to let the bot and the dashboard see the same state. With a single user and on-demand execution, that complexity buys nothing. The classic pitfall — mixing a sync web framework with an async bot so that only one of them works — is avoided by using FastAPI and aiogram, both asyncio-native.

```python
# app/main.py — the integration point
@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(start_polling())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
```

## Component decisions

### Telegram: long polling, not webhooks

Webhooks need a public HTTPS endpoint — meaning a domain, a TLS certificate, and a tunnel (ngrok/cloudflared) for local development. For a single-user bot started on demand, `getUpdates` polling needs none of that.

The handler layer stays transport-agnostic so a later webhook migration is a config change rather than a rewrite.

### Bot library: aiogram 3

Async-native and built on `asyncio`/`aiohttp`, so it shares FastAPI's loop cleanly. python-telegram-bot is equally mature; aiogram's dispatcher-and-middleware model maps better onto the allowlist-then-route pattern this app needs.

### Agent: Pydantic AI

Typed tools, typed structured outputs, native async, FastAPI-style ergonomics, low learning curve. LangGraph is designed for complex stateful multi-agent graphs; this app has one agent with swappable personas, so LangGraph's learning curve buys nothing. CrewAI is built around multi-agent collaboration, which is also not the shape of this problem.

Pydantic AI's typed tool signatures matter more than usual here, because the model is small — see [04-agent-design.md](04-agent-design.md).

### LLM: Ollama, local

OpenAI-compatible endpoint at `http://localhost:11434/v1`, so the provider is swappable via config.

Hardware is an RTX 4060 with **8GB VRAM**. That puts the ceiling at the 7-9B class:

| Model | Q4_K_M size | Notes |
|---|---|---|
| **Llama 3.1 8B** | ~5.0 GB | Recommended default. ~45 tok/s on a 4060. Solid tool calling. |
| Qwen 2.5 / 3 7-8B | ~5 GB | Strong alternative, good structured output |
| Mistral 7B | ~4.5 GB | Lowest memory |
| Gemma 2 9B | ~6.5 GB | Quality ceiling, only with short context |
| Anything 14B+ | — | **Will OOM. Do not attempt.** |

Ollama has supported native tool calling since v0.3.

### Database: Neon Postgres

Two connection strings, used for different things:

| Use | String | Why |
|---|---|---|
| Application | **Pooled** (PgBouncer) | Handles connection churn |
| Alembic migrations | **Direct** (non-pooled) | Pooled connections are unreliable for DDL |

Neon scales to zero after ~5 minutes idle and resumes in a few hundred milliseconds. Consequences:

- `pool_pre_ping=True` is mandatory — otherwise the first query after idle hits a dead connection
- Tolerate one reconnect-and-retry on cold start
- Free tier is 0.5 GB storage and 100 CU-hours per project per month. At the 0.25 CU floor that is ~400 wall-clock hours against a ~730-hour month, so a **24/7 connection would exceed the free tier around day 17**. On-demand execution keeps this comfortably inside the limit — which is one reason the run-on-demand decision matters architecturally, not just operationally.

### Dashboard: Jinja2 + HTMX + Chart.js

Server-rendered, no build step, no `node_modules`. Chart.js is vendored into `static/` so the dashboard works offline. HTMX handles partial refreshes without a SPA.

A React/Vite frontend was considered and rejected: it adds a toolchain and a second dev server for a single-user local page with perhaps six views.

## Data flow: a voice note

```
1. Telegram voice message (.oga / opus)
2. middleware  → chat_id allowlisted?  reject if not
3. handler     → download file to a temp path
4. ffmpeg      → 16 kHz mono wav
5. faster-whisper (int8) → transcript + word-level timestamps
6. release the whisper model from VRAM
7. speech/metrics.py → wpm, filler density, pause histogram,
                       unfinished sentences   [deterministic]
8. agent Assessor persona → six-dimension rubric  [judged]
9. repo → insert utterance + assessment(source='ai')
10. reply: score, two fixes quoting his words, one thing that worked
11. discard audio unless retention is explicitly enabled
```

Steps 5-6 and step 8 are **sequenced deliberately** — both want the GPU, and 5 GB + 4.5 GB does not fit in 8 GB. See [05-voice-pipeline.md](05-voice-pipeline.md) for the VRAM budget.

## Layering

```
bot/handlers  →  agent  →  agent/tools  →  db/repo  →  db/models
web/routes    →  db/repo  →  db/models
speech/*      →  pure functions, no DB access
```

Rules: handlers never touch the database directly; tools never write SQL; `app.db` imports nothing from the layers above it, so the data layer is independently testable.

## What is not in the architecture, and why

| Omitted | Reason |
|---|---|
| Redis / task queue | Single user, no concurrent load. Postgres is sufficient state. |
| Docker | Local Windows machine with a specific GPU. Containerising GPU passthrough adds friction for no benefit. |
| Auth on the dashboard | Bound to `127.0.0.1`. See [07-security.md](07-security.md) for why this is a real constraint, not laziness. |
| Scheduler daemon | Run-on-demand. Proactive nudges fire only while running; Windows Task Scheduler can launch the app if wanted. |
| Vector store / RAG | The curriculum is one file that fits in context. Retrieval would be premature. |
