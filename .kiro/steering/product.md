# Product

## What this project is

**Kaval** (`@englishpartner05bot`) — a Telegram AI coaching agent that trains Sathish toward credible client-facing consulting work.

Single user. Runs on his own machine, on demand. Not a SaaS, not multi-tenant.

## The core interaction

1. Bot sends a speaking prompt (morning, or on demand via 🎯 button)
2. User reads it, holds mic, speaks 1-4 minutes, releases
3. Bot transcribes (faster-whisper GPU), computes metrics, scores via LLM
4. Bot replies with: duration, wpm, fillers/min, stalls, rubric scores (1-5 on 6 dims), two fixes quoting his words, one thing that worked
5. Everything auto-saved to PostgreSQL: session + utterance + assessment

No typing. No switching apps. No manual logging.

## What's live now (all phases complete)

- Telegram bot with inline button menus (`/menu` or `/start`)
- 🎯 Speaking prompts (17 scenarios, tap for another)
- 📝 Manual session logging (tap buttons for kind + duration)
- 📋 Evidence logging (one-tap: attended call, wrote minutes, etc.)
- 📊 Progress display (hours, sessions this week, evidence count)
- 💬 Free-text coaching (ask anything, agent responds using enterprise IT vocabulary)
- 🎙️ Voice notes → transcript → metrics → rubric score → auto-save
- 📖 Vocabulary quiz — spaced repetition (days 1/3/7/21), 50 enterprise IT terms
- ✍️ Writing review — paste text, get LLM markup (register, grammar, structure, conciseness, commercial safety)
- ⚔️ Drills — multi-turn adversarial CLIENT persona with 4 timed traps, verdict on exit
- 📈 Dashboard at localhost:8000 (overview, speech metrics, rubric scores, evidence, vocab, drills)
- 🔔 Proactive nudges:
  - Morning 7:00 AM: prompt + contextual tip targeting weakest dimension
  - Vocab 8:00 AM: 3 due terms for spaced repetition
  - Evening 9:30 PM: nudge if no session logged (skip Sundays)
  - Sunday 7:00 PM: weekly digest (sessions, hours, vocab, weak dim)
  - Monday 9:00 AM: tutor calibration check (nudge if >35 days)
  - Monday 10:00 AM: gate escalation (if unmet after 4+ weeks)
- Auto-detect vocab terms in voice transcripts (marks `used_for_real`)

## Non-goals — do not build these

- **Multi-user / auth.** One chat_id, whitelisted in middleware.
- **Cloud hosting.** Local only.
- **Gamification / streaks.** Rest days are by design.
- **Pronunciation scoring.** Whisper normalises pronunciation away. Only a human tutor can assess this.
- **Tutor replacement.** The app supplies volume and trend; the human supplies ground truth.
- **Combined "overall score".** Dimensions shown separately, never averaged.
- **PDF export, mobile responsiveness.** Local dashboard, used on the dev machine.

## The measurement principle

| Category | Examples | Trust |
|---|---|---|
| **Measured** | wpm, filler density, pause distribution, unfinished sentences, TTR | Deterministic. Reliable. |
| **Judged** | structure, register, over-promising, "did he answer" | LLM opinion from a 9B model. Directional only. |
| **Behavioural** | drill traps sprung (volunteered date, bluffed, ignored complaint) | Binary signal. More trustworthy than rubric scores. |

Every `assessment` row is tagged with `source` (`ai` | `tutor` | `self`). Never average across sources. Charts must separate them.

## Design rule for the bot

**Make it effortless.** The user should open Telegram, see what to do, do it, and close. Zero friction. Every tap or message saved is a win. If the user has to think about how to log something, the UX has failed.
