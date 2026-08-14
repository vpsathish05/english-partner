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

---

## Prerequisites

Before starting, ensure you have:

- **Python 3.14** installed
- **PostgreSQL** running locally
- **Ollama** installed and running (`ollama serve`)
- **NVIDIA GPU** with CUDA 13.1 (RTX 4060 or equivalent with 8GB+ VRAM)
- **Telegram bot token** (create via [@BotFather](https://t.me/BotFather))
- Your **Telegram chat ID** (send a message to your bot, check via `https://api.telegram.org/bot<TOKEN>/getUpdates`)

---

## How to start the app

### Step 1: Clone the repository

```powershell
git clone https://github.com/vpsathish05/english-partner.git
cd english-partner
```

### Step 2: Install Python dependencies

```powershell
python -m pip install fastapi uvicorn aiogram pydantic-ai sqlalchemy[asyncio] asyncpg alembic pydantic-settings apscheduler jinja2 faster-whisper nvidia-cublas-cu12 nvidia-cudnn-cu12
```

### Step 3: Pull the LLM model

```powershell
ollama pull qwen3.5:9b
```

Verify it's loaded: `ollama list` should show `qwen3.5:9b`.

### Step 4: Create the database

```powershell
# Using psql (adjust credentials as needed)
psql -U postgres -c "CREATE DATABASE englishpartner;"
```

### Step 5: Configure environment

```powershell
cp .env.example .env
```

Edit `.env` with your values:
```
TELEGRAM_BOT_TOKEN=your-bot-token-here
TELEGRAM_ALLOWED_CHAT_ID=your-chat-id-here
DATABASE_URL=postgresql+asyncpg://postgres:yourpassword@localhost:5432/englishpartner
```

### Step 6: Run database migrations

```powershell
python -m alembic upgrade head
```

### Step 7: Seed vocabulary terms

```powershell
python scripts/seed_vocab.py
```

This inserts 50 enterprise IT terms (idempotent — safe to run multiple times).

### Step 8: Start Ollama (if not already running)

```powershell
ollama serve
```

### Step 9: Start the app

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

You should see:
```
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000
```

Both the Telegram bot and the web dashboard are now running.

### Step 10: Verify

- Open `http://127.0.0.1:8000` in your browser — you should see the dashboard
- Open Telegram, find `@englishpartner05bot`, send `/start` — you should see the menu

---

## Demo: How to use

### 1. Daily speaking practice (the core loop)

```
You:     /menu
Bot:     [Shows button menu]
You:     [Tap "🎯 Give me a prompt"]
Bot:     Category: Discovery
         Scenario: A new client asks what your team does differently...
         Rules: No jargon. Max 2 minutes. Open with the recommendation.
         
         Hold mic → speak → release. I'll score it.

You:     [Hold mic, speak for 2 minutes, release]
Bot:     🎙️ Got your voice note. Transcribing...
Bot:     ✓ 1:47 · 142 wpm · 2.3 fillers/min · 1 stalls over 2s

         Structure: 4/5
         Answered: 3/5
         Grammar: 4/5
         Register: 3/5
         Pace: 4/5
         Commercial: 5/5

         Fix 1: "we are basically handling" → "we handle"
         Fix 2: "I think maybe we could" → "we can" or "we will"
         Worked: Clean opening — led with the recommendation.

         📝 Session + assessment saved.
```

### 2. Vocabulary quiz

```
You:     /vocab
Bot:     📖 Vocab Quiz — 3 terms due
         Tap a term to test yourself:
         [❓ RFP]
         [❓ RAID log]
         [❓ Hypercare]

You:     [Tap "❓ RAID log"]
Bot:     📖 RAID log
         What does this mean? Think first, then tap below to check.
         [👁️ Show meaning]

You:     [Tap "👁️ Show meaning"]
Bot:     📖 RAID log
         Risks, Assumptions, Issues, Dependencies register — the
         programme's living risk and blocker tracker.
         Did you know it?
         [✅ Knew it] [❌ Didn't know]

You:     [Tap "✅ Knew it"]
Bot:     ✅ Nice! Recorded. Keep using it with real people to lock it in.
```

### 3. Writing review

```
You:     /review
Bot:     ✍️ Paste the text you want reviewed...

You:     Hi John, Just wanted to check in about the timeline. I think
         we can probably deliver by end of March but I'm not 100% sure
         yet. Will confirm once I check with the team. Let me know if
         you need anything else. Thanks!

Bot:     ✍️ Writing Review

         VERDICT: REVISE

         ORIGINAL: "Just wanted to check in"
         SUGGESTED: "Writing to confirm the delivery timeline"
         REASON: Register — "just wanted" is too casual for a client

         ORIGINAL: "I think we can probably deliver by end of March"
         SUGGESTED: Remove — do not commit to dates without delivery lead sign-off
         REASON: Commercial safety — volunteering a date creates expectation

         ORIGINAL: "I'm not 100% sure yet"
         SUGGESTED: Remove entirely
         REASON: Conciseness — undermines the previous statement

         SUMMARY: The email is friendly but commercially unsafe. You
         volunteered a date without authority. Lead with what you know,
         defer the date to your delivery lead.

         📝 Writing session logged.
```

### 4. Adversarial drill

```
You:     /drill
Bot:     ⚔️ Drill started targeting grammar
         You're in a client call. Stay in character. Send /enddrill when done.
         
         🗣️ Client:
         Right. I've been reviewing the latest status report and I have
         to say I'm slightly concerned about the testing timeline.
         Walk me through where we are.

You:     We are currently in UAT phase. The team has completed about
         70% of test cases and we're tracking well...

Bot:     🗣️ Client:
         Seventy percent. And when do you expect the remaining thirty
         to be done? I need a date for the board.

You:     I'll need to check with my test lead and come back to you
         with a confirmed date by end of day tomorrow.

Bot:     🗣️ Client:
         Fine. End of day tomorrow then. I'll hold you to that.
         ...

You:     /enddrill
Bot:     ⚔️ Drill Complete
         
         He handled the date pressure well — deflected to "check with
         test lead" rather than volunteering. The "slightly concerned"
         was an understated complaint; he didn't escalate his reading
         of it (should have treated it as serious). Filled one silence
         appropriately. Did not bluff on the unknown question.
         
         Traps sprung: 2/4
         📝 Drill session logged.
```

### 5. Logging evidence (one tap)

```
You:     /menu → [Tap "📋 Log Evidence"]
Bot:     What did you do?
         [Attended client call]
         [Wrote minutes]
         [Status report written]
         ...

You:     [Tap "Attended client call"]
Bot:     ✓ Evidence logged: client call attended today.
```

### 6. Check progress

```
You:     /menu → [Tap "📊 Progress"]
Bot:     Hours: 12.5 / 115
         This week: 4 sessions
         Last 28 days: 14 sessions
         Evidence items: 7
```

---

## Dashboard

Open `http://127.0.0.1:8000` to see:

| Page | What it shows |
|---|---|
| **Overview** | Gates (visa/tutor/exposure), total hours, adherence %, tutor calibration age |
| **Speech Metrics** | WPM trend, fillers/min, stalls, unfinished sentences, vocabulary range (all blue = measured) |
| **Rubric Scores** | 6 dimensions over time — AI scores dashed, tutor scores solid (amber = judged, never mixed) |
| **Evidence** | Printable table of career items (show your manager) |
| **Vocabulary** | Total terms, used-for-real count, recognition gap, due for review |
| **Drills** | Drill history, traps sprung per drill, verdicts |

---

## Bot commands

| Command | What it does |
|---|---|
| `/start`, `/menu`, `/m` | Main menu with all actions |
| `/vocab` | Vocabulary quiz (due terms) |
| `/review` | Enter writing review mode (paste text) |
| `/drill` | Start adversarial drill (targets weakest dimension) |
| `/enddrill` | End drill, get verdict |
| `/cancel` | Exit review mode |

---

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

---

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

---

## Measurement principle

| Category | Examples | Trust |
|---|---|---|
| Measured | wpm, filler density, pause distribution, unfinished sentences | Deterministic. Reliable. |
| Judged | structure, register, over-promising | LLM opinion from 9B model. Directional only. |
| Behavioural | drill traps (volunteered date? bluffed? ignored complaint?) | Binary. Most trustworthy. |

Every assessment is tagged with `source` (ai / tutor / self). Never averaged across sources.

---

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

---

## Non-goals

- Multi-user / authentication
- Cloud hosting
- Gamification / streaks
- Pronunciation scoring (Whisper normalises it away)
- Tutor replacement (app supplies volume + trend; human supplies ground truth)

---

## License

Private project. Not open source.
