"""aiogram setup and long polling.

Long polling, not webhooks — no public HTTPS endpoint needed (docs D2).
AllowlistMiddleware registered FIRST, on every router.
"""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from app.bot.handlers import router
from app.bot.middleware import AllowlistMiddleware
from app.config import get_settings

log = logging.getLogger(__name__)


def _build_dispatcher() -> Dispatcher:
    dp = Dispatcher()

    # Security boundary: allowlist FIRST, before anything else processes.
    dp.message.middleware(AllowlistMiddleware())
    dp.callback_query.middleware(AllowlistMiddleware())

    dp.include_router(router)
    return dp


def _build_bot() -> Bot:
    settings = get_settings()

    # Corporate proxy injects a self-signed cert that breaks Telegram API SSL.
    # Override the connector's ssl setting to skip verification.
    from aiogram.client.session.aiohttp import AiohttpSession

    session = AiohttpSession()
    session._connector_init["ssl"] = False  # noqa: S501

    return Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN),
        session=session,
    )


# Module singletons
_dp = _build_dispatcher()
_bot = _build_bot()


# ──────────────────────────────────────────────────────────────────────────────
# Daily reminders
# ──────────────────────────────────────────────────────────────────────────────

SCHEDULE = {
    0: ("Solo session", "4 min unscripted on an unseen prompt, recorded. Then redo the worst 30 seconds."),
    1: ("Tutor session", "Bring a recording from yesterday and your 'couldn't say' list."),
    2: ("Solo session", "4 min unscripted speaking + 2 vocabulary terms."),
    3: ("Tutor session", "Run a scenario from the bank. Stay in character."),
    4: ("Solo session", "Unscripted speaking + spaced repetition review."),
    5: ("Writing day", "Write one real work artefact. Send it to your reviewer."),
    6: ("Rest day", "Off by design. Enjoy it."),
}


async def _send_daily_reminder() -> None:
    """Send the morning nudge based on day of week, with contextual weakest-dim advice."""
    settings = get_settings()
    today = datetime.now(ZoneInfo("Asia/Kolkata")).weekday()  # 0=Mon
    title, detail = SCHEDULE[today]

    if today == 6:  # Sunday — rest day
        text = f"🌿 {title}\n{detail}"
    else:
        from app.bot.prompts import get_random_prompt, format_prompt
        from app.db.engine import SessionFactory
        from app.db import repo

        prompt = get_random_prompt()
        prompt_text = format_prompt(prompt)

        # Add contextual nudge based on weakest dimension
        dim_nudge = ""
        try:
            async with SessionFactory() as db:
                weak_dim = await repo.weakest_dimension(db)
            if weak_dim:
                dim_tips = {
                    "structure": "Focus today: open with your recommendation FIRST, then give max 3 reasons.",
                    "answered": "Focus today: before you finish speaking, ask yourself — did I actually answer the question?",
                    "grammar": "Focus today: watch article usage (a/the) and subject-verb agreement.",
                    "register": "Focus today: professional tone — not too casual, not too stiff. Imagine a UK SteerCo.",
                    "pace": "Focus today: embrace short pauses. They sound confident. Long stalls mid-clause don't.",
                    "commercial": "Focus today: do NOT volunteer dates, costs, or scope. Route those to your lead.",
                }
                tip = dim_tips.get(weak_dim, "")
                if tip:
                    dim_nudge = f"\n\n🎯 {tip}"
        except Exception:
            log.debug("weakest dim lookup failed for morning nudge", exc_info=True)

        text = f"🔔 {title}\n\n{detail}{dim_nudge}\n\n━━━━━━━━━━━━━━━━━━━━\n\n{prompt_text}"

    try:
        await _bot.send_message(
            chat_id=settings.telegram_allowed_chat_id,
            text=text,
            parse_mode=None,
        )
        log.info("daily reminder sent: %s", title)
    except Exception:
        log.exception("failed to send daily reminder")


async def _send_evening_check() -> None:
    """Evening nudge if no session logged today."""
    from datetime import date
    from app.db.engine import SessionFactory
    from sqlalchemy import select, func
    from app.db.models import PracticeSession

    today_date = date.today()
    if today_date.weekday() == 6:  # Sunday — rest day, no check
        return

    async with SessionFactory() as db:
        count = await db.scalar(
            select(func.count())
            .select_from(PracticeSession)
            .where(PracticeSession.date == today_date)
        )

    if count and count > 0:
        return  # Already logged, no nag

    settings = get_settings()
    try:
        await _bot.send_message(
            chat_id=settings.telegram_allowed_chat_id,
            text="⏰ No session logged today. Even 15 min counts.\n\n/menu → 📝 Log Session",
            parse_mode=None,
        )
    except Exception:
        log.exception("failed to send evening check")


async def _send_vocab_quiz() -> None:
    """Send due vocab terms as a daily quiz at 8:00 AM."""
    from app.db.engine import SessionFactory
    from app.db import repo

    settings = get_settings()

    async with SessionFactory() as db:
        due = await repo.get_due_vocab(db, limit=3)

    if not due:
        return  # Nothing due — skip silently

    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

    text = f"📖 Daily Vocab — {len(due)} term{'s' if len(due) != 1 else ''} due for review\n\nTap to test yourself:"

    keyboard = []
    for v in due:
        keyboard.append([
            InlineKeyboardButton(text=f"❓ {v.term}", callback_data=f"vq:show:{v.id}")
        ])
    keyboard.append([InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")])

    try:
        await _bot.send_message(
            chat_id=settings.telegram_allowed_chat_id,
            text=text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard),
            parse_mode=None,
        )
        log.info("vocab quiz sent: %d terms", len(due))
    except Exception:
        log.exception("failed to send vocab quiz")


# ──────────────────────────────────────────────────────────────────────────────
# Phase 5 — Proactive nudges
# ──────────────────────────────────────────────────────────────────────────────


async def _send_weekly_digest() -> None:
    """Sunday 7:00 PM: week-in-review summary."""
    from datetime import date, timedelta
    from app.db.engine import SessionFactory
    from app.db import repo

    settings = get_settings()

    async with SessionFactory() as db:
        progress = await repo.get_progress(db, window_days=7)
        vocab_stats = await repo.get_vocab_stats(db)
        weak_dim = await repo.weakest_dimension(db)
        calibration_age = await repo.get_tutor_calibration_age(db)

    # Build digest
    hours_week = progress["total_hours"]  # This is all-time; compute week hours
    # Sessions this week is already in progress
    sessions = progress["sessions_this_week"]

    lines = [
        "📊 Weekly Digest",
        "",
        f"Sessions this week: {sessions}",
        f"Total hours (all time): {progress['total_hours']} / {progress['hours_target']}",
        f"Evidence items: {progress['evidence_count']}",
    ]

    if vocab_stats["total"] > 0:
        lines.append(
            f"Vocab: {vocab_stats['used_for_real']}/{vocab_stats['total']} used for real, "
            f"{vocab_stats['due_count']} due for review"
        )

    if weak_dim:
        lines.append(f"Weakest dimension: {weak_dim}")

    if calibration_age is not None:
        lines.append(f"Tutor calibration: {calibration_age} days ago")
    else:
        lines.append("Tutor calibration: never (book a session!)")

    # Encouragement or nudge
    lines.append("")
    if sessions >= 5:
        lines.append("Strong week. Keep the consistency going.")
    elif sessions >= 3:
        lines.append("Decent week. One more session would have been ideal.")
    elif sessions > 0:
        lines.append("Light week. Volume is where the gains come from.")
    else:
        lines.append("No sessions this week. What got in the way?")

    text = "\n".join(lines)

    try:
        await _bot.send_message(
            chat_id=settings.telegram_allowed_chat_id,
            text=text,
            parse_mode=None,
        )
        log.info("weekly digest sent")
    except Exception:
        log.exception("failed to send weekly digest")


async def _send_tutor_prompt() -> None:
    """Check tutor calibration age. If >35 days, nudge to book a session."""
    from app.db.engine import SessionFactory
    from app.db import repo

    settings = get_settings()

    async with SessionFactory() as db:
        calibration_age = await repo.get_tutor_calibration_age(db)

    # Only nudge if overdue (>35 days = more than 5 weeks)
    if calibration_age is None or calibration_age > 35:
        age_text = f"{calibration_age} days" if calibration_age else "never"
        text = (
            f"🎓 Tutor Calibration Overdue\n\n"
            f"Last tutor assessment: {age_text}.\n"
            f"AI scores drift without ground truth. Your tutor sees things "
            f"the model cannot: pronunciation, intonation, confidence.\n\n"
            f"Book a tutor session this week. Bring your last 3 recordings."
        )

        try:
            await _bot.send_message(
                chat_id=settings.telegram_allowed_chat_id,
                text=text,
                parse_mode=None,
            )
            log.info("tutor prompt sent (age: %s)", age_text)
        except Exception:
            log.exception("failed to send tutor prompt")


async def _send_gate_escalation() -> None:
    """If gates remain unmet after the plan has been running 4+ weeks, escalate."""
    from datetime import date
    from app.db.engine import SessionFactory
    from app.db import repo

    settings = get_settings()

    # Only escalate if plan has been running at least 4 weeks
    plan_start = settings.plan_start_date
    weeks_elapsed = (date.today() - plan_start).days // 7
    if weeks_elapsed < 4:
        return

    async with SessionFactory() as db:
        gates = await repo.get_gates(db)

    unmet = [g for g in gates if not g.done]
    if not unmet:
        return  # All gates met

    gate_names = ", ".join(g.key for g in unmet)
    text = (
        f"🚨 Gate Escalation — Week {weeks_elapsed}\n\n"
        f"Unmet gates: {gate_names}\n\n"
        f"These outrank practice hours. A UK posting is mostly a commercial "
        f"and immigration decision. No amount of speaking practice changes "
        f"that without these gates clearing.\n\n"
        f"What's blocking each one? What action can you take THIS WEEK?"
    )

    try:
        await _bot.send_message(
            chat_id=settings.telegram_allowed_chat_id,
            text=text,
            parse_mode=None,
        )
        log.info("gate escalation sent: %s", gate_names)
    except Exception:
        log.exception("failed to send gate escalation")


_scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")

# Morning reminder at 7:00 AM IST
_scheduler.add_job(
    _send_daily_reminder,
    CronTrigger(hour=7, minute=0, timezone="Asia/Kolkata"),
    id="daily_morning",
    replace_existing=True,
)

# Evening check at 9:30 PM IST (only nudges if no session logged)
_scheduler.add_job(
    _send_evening_check,
    CronTrigger(hour=21, minute=30, timezone="Asia/Kolkata"),
    id="daily_evening",
    replace_existing=True,
)

# Vocab quiz at 8:00 AM IST (after morning prompt, before work)
_scheduler.add_job(
    _send_vocab_quiz,
    CronTrigger(hour=8, minute=0, timezone="Asia/Kolkata"),
    id="daily_vocab",
    replace_existing=True,
)

# Weekly digest: Sunday 7:00 PM IST
_scheduler.add_job(
    _send_weekly_digest,
    CronTrigger(day_of_week="sun", hour=19, minute=0, timezone="Asia/Kolkata"),
    id="weekly_digest",
    replace_existing=True,
)

# Tutor calibration check: every Monday 9:00 AM IST
_scheduler.add_job(
    _send_tutor_prompt,
    CronTrigger(day_of_week="mon", hour=9, minute=0, timezone="Asia/Kolkata"),
    id="tutor_prompt",
    replace_existing=True,
)

# Gate escalation: every Monday 10:00 AM IST (after tutor prompt)
_scheduler.add_job(
    _send_gate_escalation,
    CronTrigger(day_of_week="mon", hour=10, minute=0, timezone="Asia/Kolkata"),
    id="gate_escalation",
    replace_existing=True,
)


async def start_polling() -> None:
    """Start long polling + scheduler. Called from FastAPI lifespan."""
    _scheduler.start()
    log.info(
        "scheduler started: morning 7:00, vocab 8:00, evening 21:30, "
        "weekly Sun 19:00, tutor Mon 9:00, gates Mon 10:00 IST"
    )
    log.info("telegram bot starting long-poll...")
    try:
        await _dp.start_polling(_bot, handle_signals=False)
    finally:
        _scheduler.shutdown(wait=False)
        await _bot.session.close()
        log.info("telegram bot stopped")
