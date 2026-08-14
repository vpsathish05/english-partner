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

## What's live now

- Telegram bot with inline button menus (`/menu` or `/start`)
- 🎯 Speaking prompts (17 scenarios, tap for another)
- 📝 Manual session logging (tap buttons for kind + duration)
- 📋 Evidence logging (one-tap: attended call, wrote minutes, etc.)
- 📊 Progress display (hours, sessions this week, evidence count)
- 💬 Free-text coaching (ask anything, agent responds using enterprise IT vocabulary)
- 🎙️ Voice notes → transcript → metrics → rubric score → auto-save
- Daily reminders (7:00 AM prompt, 9:30 PM nudge if no session)
- Evening check skips Sundays (rest day)

## What's not built yet

- Vocabulary delivery + spaced repetition quiz (Phase 2C)
- Writing review — paste text, get markup (Phase 2D)
- Dashboard with charts at localhost:8000 (Phase 3)
- Drill mode — hostile UK client persona (Phase 4)

## Non-goals — do not build these

- **Multi-user / auth.** One chat_id, whitelisted in middleware.
- **Cloud hosting.** Local only.
- **Gamification / streaks.** Rest days are by design.
- **Pronunciation scoring.** Whisper normalises pronunciation away. Only a human tutor can assess this.
- **Tutor replacement.** The app supplies volume and trend; the human supplies ground truth.

## The measurement principle

| Category | Examples | Trust |
|---|---|---|
| **Measured** | wpm, filler density, pause distribution, unfinished sentences | Deterministic. Reliable. |
| **Judged** | structure, register, over-promising, "did he answer" | LLM opinion from a 9B model. Directional only. |

Every `assessment` row is tagged with `source` (`ai` | `tutor` | `self`). Never average across sources. Charts must separate them.

## Design rule for the bot

**Make it effortless.** The user should open Telegram, see what to do, do it, and close. Zero friction. Every tap or message saved is a win. If the user has to think about how to log something, the UX has failed.
