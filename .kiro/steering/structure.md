# Project structure

```
goal-2026-27/
├── GOAL-PLAN.md              Curriculum the agent teaches from
├── .kiro/steering/           product / tech / structure / coaching-domain
├── .env                      Secrets (gitignored)
├── .env.example              Template with dummy values
├── .gitignore
├── pyproject.toml
├── alembic.ini
├── docs/                     10 design docs + README
├── app/
│   ├── __init__.py
│   ├── main.py               FastAPI app; starts bot in lifespan
│   ├── config.py             pydantic-settings, reads .env
│   ├── db/
│   │   ├── engine.py         Async engine + session factory (local PG)
│   │   ├── models.py         SQLAlchemy 2.0 Mapped[] models (full schema)
│   │   └── repo.py           All queries (create_session, get_progress, add_evidence)
│   ├── agent/
│   │   ├── agent.py          Pydantic AI agent on Ollama qwen3.5:9b, Coach persona
│   │   ├── tools.py          log_session, get_progress, log_evidence (flat args)
│   │   ├── personas.py       Coach / Client / Assessor prompts + GUARDRAILS block
│   │   └── rubric.py         Six-dimension schema + few-shot anchors
│   ├── bot/
│   │   ├── dispatcher.py     aiogram Bot + Dispatcher + scheduler + SSL fix
│   │   ├── middleware.py     chat_id allowlist (security boundary)
│   │   ├── handlers.py       Commands, buttons, voice handler, text→agent
│   │   └── prompts.py        17 speaking scenarios across 7 categories
│   ├── speech/
│   │   ├── transcribe.py     faster-whisper + CUDA DLL path fix + to_thread
│   │   └── metrics.py        wpm, fillers, pauses, unfinished sentences, TTR
│   └── web/
│       ├── routes.py         Placeholder (Phase 3)
│       ├── templates/
│       └── static/
├── migrations/
│   ├── env.py                Alembic config (reads DATABASE_URL from settings)
│   ├── script.py.mako
│   └── versions/             Initial schema + gate seeding
├── tests/
│   ├── test_metrics.py       22 tests — deterministic speech metrics
│   ├── test_guardrails.py    58 tests — persona prompt assertions
│   └── test_middleware.py    Security boundary tests
└── scripts/
    ├── scaffold.py           One-shot project scaffolder
    ├── start.ps1             Windows launcher with prereq checks
    └── verify.py             83 structural + invariant checks
```

## Where things go

| Adding... | Goes in |
|---|---|
| A new DB table | `db/models.py` → migration → `db/repo.py` |
| A new agent tool | `agent/tools.py` → register in `agent/agent.py` |
| A speaking prompt | `bot/prompts.py` PROMPTS list |
| A speech metric | `speech/metrics.py` (must be deterministic) |
| A dashboard page | `web/routes.py` + `web/templates/` |
| A Telegram command or button | `bot/handlers.py` |
| A new persona | `agent/personas.py` |

## Layering

```
bot/handlers  →  agent  →  agent/tools  →  db/repo  →  db/models
web/routes    →  db/repo  →  db/models
speech/*      →  pure functions, no DB access (metrics computed in handler)
```

Never skip a layer. `app.db` imports nothing from layers above.

## Key implementation details

- Voice handler: downloads .oga → transcribes via `asyncio.to_thread()` → computes metrics → asks LLM for rubric → parses scores via regex → saves utterance + assessment to DB
- Assessment `source` column: `ai` | `tutor` | `self` — never mixed
- Morning reminder at 7:00 AM includes a random speaking prompt from the bank
- Evening check at 9:30 PM only fires if no session logged and it's not Sunday
- Bot markdown: tries Markdown first, falls back to plain text on parse error
