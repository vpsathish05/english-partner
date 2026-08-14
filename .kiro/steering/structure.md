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
│   │   ├── models.py         SQLAlchemy 2.0 Mapped[] models (12 tables)
│   │   └── repo.py           All queries (Phase 1-5, ~30 functions)
│   ├── agent/
│   │   ├── agent.py          Pydantic AI agent on Ollama qwen3.5:9b, 4 tools
│   │   ├── tools.py          log_session, get_progress, log_evidence, add_vocab
│   │   ├── personas.py       Coach / Client / Assessor / Writing Reviewer + GUARDRAILS
│   │   └── rubric.py         Six-dimension schema + few-shot anchors
│   ├── bot/
│   │   ├── dispatcher.py     aiogram Bot + Dispatcher + 6 scheduler jobs + SSL fix
│   │   ├── middleware.py     chat_id allowlist (security boundary)
│   │   ├── handlers.py       Commands, buttons, voice, vocab quiz, writing review, drills
│   │   └── prompts.py        17 speaking scenarios across 7 categories
│   ├── speech/
│   │   ├── transcribe.py     faster-whisper + CUDA DLL path fix + to_thread
│   │   └── metrics.py        wpm, fillers, pauses, unfinished sentences, TTR
│   └── web/
│       ├── routes.py         6 dashboard pages + HTMX gate toggle endpoint
│       ├── templates/        base.html + overview, speech, rubric, evidence, vocab, drills
│       └── static/           chart.min.js (vendored), htmx.min.js (vendored)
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
    ├── seed_vocab.py         Seeds 50 enterprise IT terms (idempotent)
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
| A vocab term | `scripts/seed_vocab.py` or via bot `add_vocab` tool |
| A scheduler job | `bot/dispatcher.py` |

## Layering

```
bot/handlers  →  agent  →  agent/tools  →  db/repo  →  db/models
bot/handlers  →  db/repo (direct for buttons, voice pipeline)
web/routes    →  db/repo  →  db/models
speech/*      →  pure functions, no DB access (metrics computed in handler)
dispatcher    →  db/repo (scheduler jobs query DB directly)
```

Never skip a layer. `app.db` imports nothing from layers above.

## Key implementation details

- Voice handler: downloads .oga → transcribes via `asyncio.to_thread()` → guards empty transcript → computes metrics → auto-logs session + utterance (linked via session_id) → asks LLM for rubric → parses scores via regex → saves assessment → detects vocab terms (word-boundary regex) → replies
- Assessment `source` column: `ai` | `tutor` | `self` — never mixed
- Drill mode: multi-turn CLIENT persona, state in PostgreSQL (ConversationState table), 4 traps timed by turn_index, verdict on exit
- Writing review: `/review` command enters review mode, next text is reviewed by WRITING_REVIEWER persona
- Vocab quiz: spaced repetition (days 1/3/7/21), inline buttons (show → reveal → knew/didn't)
- Scheduler: 6 jobs (morning 7:00 + weak-dim tip, vocab 8:00, evening 21:30, weekly digest Sun 19:00, tutor prompt Mon 9:00, gate escalation Mon 10:00)
- Bot markdown: tries Markdown first, falls back to plain text on parse error
- Typing indicator: ChatAction.TYPING sent before all LLM calls
