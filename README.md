# English Partner

A Telegram AI coaching bot that trains toward credible client-facing consulting work in the UK. Runs locally on a single machine with a local LLM — no cloud, no multi-user, no subscription.

Bot: `@englishpartner05bot` on Telegram  
Dashboard: `http://127.0.0.1:8000`

## What it does

Send a voice note → get back a transcript, speech metrics, and a rubric score. No typing. No switching apps.

| Feature | How |
|---|---|
| Voice assessment | Speak 1-4 min → wpm, fillers/min, stalls, rubric (6 dimensions, 1-5) |
| Speaking prompts | 17 scenarios across 7 categories (discovery, status update, pushback, escalation...) |
| Vocabulary quiz | 50 enterprise IT terms, spaced repetition (days 1/3/7/21) |
| Writing review | Paste an email/report → register, grammar, structure, conciseness, commercial safety check |
| Drills | Multi-turn adversarial UK client persona with 4 deliberate traps |
| Dashboard | Chart.js charts for speech metrics, rubric trends (AI vs tutor, never mixed), printable evidence page |
| Proactive nudges | Morning prompt + weak-dim tip, vocab quiz, evening check, weekly digest, tutor calibration, gate escalation |

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.14 |
| Web | FastAPI + Jinja2 + HTMX + Chart.js (vendored, no build step) |
| Bot | aiogram 3.30 (long polling, shares FastAPI event loop) |
| Agent | Pydantic AI 2.27 on Ollama `qwen3.5:9b` (local, 6.5 GB VRAM) |
| Speech | faster-whisper `medium/int8` on CUDA (0.7 GB VRAM) |
| Database | PostgreSQL (local) via SQLAlchemy 2.0 async |
| Hardware | RTX 4060 8GB, CUDA 13.1 |

## Setup

```bash
# Prerequisites: Python 3.14, PostgreSQL, Ollama, CUDA 13.1
ollama pull qwen3.5:9b

# Create database
createdb englishpartner

# Install dependencies
python -m pip install -r requirements.txt  # or from pyproject.toml

# Configure
cp .env.example .env
# Edit .env with your Telegram bot token and chat ID

# Migrate
python -m alembic upgrade head

# Seed vocabulary
python scripts/seed_vocab.py

# Run
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## Bot commands

| Command | What it does |
|---|---|
| `/start`, `/menu`, `/m` | Main menu with all actions |
| `/vocab` | Vocabulary quiz (due terms) |
| `/review` | Enter writing review mode (paste text) |
| `/drill` | Start adversarial drill (targets weakest dimension) |
| `/enddrill` | End drill, get verdict |
| `/cancel` | Exit review mode |

## Architecture

```
uvicorn → FastAPI lifespan → asyncio.create_task(telegram long-poll)
                              ↓
               Dispatcher (AllowlistMiddleware → Router)
               ├── /start, /menu → inline button menus
               ├── voice → transcribe → metrics → LLM rubric → save
               ├── vocab quiz → spaced repetition flow
               ├── writing review → WRITING_REVIEWER persona
               ├── drill → multi-turn CLIENT persona + traps
               └── text fallback → COACH agent
               
               Scheduler (APScheduler, 6 jobs)
               ├── 7:00 AM  → morning prompt + weak-dim tip
               ├── 8:00 AM  → vocab quiz (3 due terms)
               ├── 9:30 PM  → evening nudge (if no session)
               ├── Sun 7 PM → weekly digest
               ├── Mon 9 AM → tutor calibration check
               └── Mon 10 AM → gate escalation

Dashboard (localhost:8000)
├── /         → overview (gates, hours, adherence, calibration age)
├── /speech   → deterministic metric charts (blue = measured)
├── /rubric   → 6-dimension score charts (amber = judged, AI dashed, tutor solid)
├── /evidence → printable evidence table
├── /vocab    → terms, due count, used-for-real gap
└── /drills   → drill history, trap counts, verdicts
```

## Measurement principle

| Category | Examples | Trust |
|---|---|---|
| Measured | wpm, filler density, pause distribution, unfinished sentences | Deterministic. Reliable. |
| Judged | structure, register, over-promising | LLM opinion from 9B model. Directional only. |
| Behavioural | drill traps (volunteered date? bluffed? ignored complaint?) | Binary. Most trustworthy. |

Every assessment is tagged with `source` (ai / tutor / self). Never averaged across sources.

## Project structure

```
app/
├── main.py          FastAPI app + bot lifespan
├── config.py        pydantic-settings (.env)
├── db/              models (12 tables), repo (~30 queries), engine
├── agent/           Pydantic AI agent, 4 tools, 4 personas, rubric
├── bot/             dispatcher, handlers, middleware, prompts
├── speech/          faster-whisper transcription + deterministic metrics
└── web/             routes, templates (6 pages), static (Chart.js, HTMX)
```

## Non-goals

- Multi-user / authentication
- Cloud hosting
- Gamification / streaks
- Pronunciation scoring (Whisper normalises it away)
- Tutor replacement (app supplies volume + trend; human supplies ground truth)

## License

Private project. Not open source.
