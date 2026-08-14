"""aiogram setup and long polling.

Long polling, not webhooks — no public HTTPS endpoint needed (docs D2).
AllowlistMiddleware registered FIRST, on every router.
"""

import logging
from datetime import datetime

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
    """Send the morning nudge based on day of week."""
    settings = get_settings()
    today = datetime.now().weekday()  # 0=Mon
    title, detail = SCHEDULE[today]

    if today == 6:  # Sunday — rest day
        text = f"🌿 {title}\n{detail}"
    else:
        from app.bot.prompts import get_random_prompt, format_prompt
        prompt = get_random_prompt()
        prompt_text = format_prompt(prompt)
        text = f"🔔 {title}\n\n{detail}\n\n━━━━━━━━━━━━━━━━━━━━\n\n{prompt_text}"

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


async def start_polling() -> None:
    """Start long polling + scheduler. Called from FastAPI lifespan."""
    _scheduler.start()
    log.info("scheduler started (morning 7:00, vocab 8:00, evening 21:30 IST)")
    log.info("telegram bot starting long-poll...")
    try:
        await _dp.start_polling(_bot, handle_signals=False)
    finally:
        _scheduler.shutdown(wait=False)
        await _bot.session.close()
        log.info("telegram bot stopped")
