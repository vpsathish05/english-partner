# 09 — Roadmap

## The sequencing rule

**Phase 2 must be in daily use for two weeks before Phase 3 starts.**

This is the most important line in this document. Building this app is enjoyable engineering work; speaking imperfect English into a microphone is not. The realistic failure mode is months of pleasant refactoring against imagined usage while the `session` table stays empty.

Gate on usage, not on completeness.

---

## Phase 1 — Skeleton (one weekend)

Prove the plumbing.

**Build**
- FastAPI app with the bot in lifespan
- `config.py` via pydantic-settings
- Neon connected; SQLAlchemy models; Alembic initial migration; `gate` rows seeded
- aiogram long polling
- **`AllowlistMiddleware`** — the security boundary, with a test
- Pydantic AI agent on Ollama, Coach persona
- Three tools: `log_session`, `get_progress`, `log_evidence`

**Done when**
- "did 45 minutes, unscripted on migration risk, couldn't say 'avoidable exposure'" produces a correct `session` row
- "how am I doing" returns real numbers from the database
- A second Telegram account is silently ignored
- `pytest` green

**Not in this phase:** voice, dashboard, drills, personas beyond Coach.

---

## Phase 2 — Voice assessment (the reason for the project)

Everything before this is a logging bot. This is the feature that closes the feedback loop the whole plan needs.

**Build**
- Voice handler: download → ffmpeg → 16 kHz wav
- faster-whisper `medium` int8, with **explicit VRAM sequencing** — load, transcribe, release, then LLM
- `speech/metrics.py`: wpm, filler density, pause histogram, unfinished sentences, type-token ratio
- Assessor persona with **few-shot anchors at 1, 3 and 5 per dimension**
- Persist `utterance` + `assessment(source='ai')`
- Reply separating measured facts from judged opinion

**Done when**
- A voice note returns something more useful than his own opinion
- `nvidia-smi` peak stays under 8 GB throughout
- Scores are not all 3-4 — if they are, the anchors are inadequate
- Audio is deleted after transcription

**Then stop and use it for two weeks.** Log real sessions. Send real voice notes. The next phase should be built against observed behaviour.

---

## Phase 3 — Dashboard

**Build**
- Jinja2 + HTMX + vendored Chart.js, bound to `127.0.0.1`
- `/` overview — gates first, then hours, 28-day adherence, evidence count, tutor calibration age
- `/speech` — the deterministic trendline, filtered by `whisper_model`
- `/rubric` — six dimensions, AI and tutor as separate series, divergence indicator
- `/evidence` — **printable**, with the summary sentence
- `/vocab` — due for review, plus total vs `used_for_real`

**Done when**
- `/evidence` prints cleanly enough to take into a manager conversation
- No chart mixes AI and tutor scores
- Charts have text summaries and `aria-label`s

---

## Phase 4 — Drills

**Build**
- Client personas: `sceptical_cio`, `angry_stakeholder`, `silent_evaluator`, `budget_pressured`, `technical_buyer`
- Multi-turn state in Postgres, recoverable across restart
- The four traps, timed off `turn_index`
- `weakest_dimension()` driving drill selection
- `drill_run` with `traps_sprung`
- `/drills` page: trap-avoidance rate over time
- **`tests/test_guardrails.py`** — prompt the agent toward each known error from `coaching-domain.md` and assert it does not comply

**Done when**
- The client interrupts vagueness and refuses answers lacking an owner and a date
- The volunteered-commitment trap fires and is recorded
- Guardrail tests pass — no joke phrase tables, no advice to quote dates or costs
- He reports the drill was uncomfortable. If it feels pleasant, the persona is too soft and worthless.

---

## Phase 5 — Proactive

**Build**
- APScheduler in-process
- Daily contextual nudge — naming today's session type and targeting his weakest dimension
- Weekly digest: hours, adherence, gates, one thing to fix
- Monthly prompt to record a tutor assessment
- Escalation when gates stay unmet against accumulating sessions

**Constraint:** run-on-demand means nudges only fire while the app is running. Windows Task Scheduler can launch it at a set time if wanted — but do not build a hosted daemon, since that reintroduces the Neon CU-hour ceiling described in [02-architecture.md](02-architecture.md).

**Done when**
- The nudge references his actual weakest dimension, not a static string
- The weekly digest is worth reading rather than noise

---

## Explicitly out of scope

| Not building | Why |
|---|---|
| Multi-user / auth | One person, one chat ID |
| Cloud hosting | Local by decision; also keeps Neon inside the free tier |
| Mobile app | Telegram *is* the mobile interface |
| Pronunciation scoring | Whisper normalises pronunciation away — see [05](05-voice-pipeline.md). Only a human can assess this. |
| Prosody / intonation analysis | Out of reach for this pipeline, and central to sounding credible — which is why the tutor stays |
| Combined "overall score" | Would average measured and judged signal, collapsing the distinction the design rests on |
| Fine-tuning a model | Vastly disproportionate to the benefit at this scale |

## Health checks on the project itself

Ask these monthly:

1. **Is the `session` table growing?** If not, the app is a hobby project, not a tool.
2. **Are there `source='tutor'` assessments?** If the newest is over five weeks old, the AI scores have lost their calibration anchor.
3. **Is `evidence` non-empty?** It is the only table that affects his career directly.
4. **Are the three gates resolved?** Unresolved after three months means the practice may be aimed at an unavailable posting.
5. **Are wpm rising and long pauses falling?** This is the one question the app can answer honestly with arithmetic. If both are flat after three months of real use, the method needs changing — not the code.
