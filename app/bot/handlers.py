"""Telegram handlers. Never touch the DB directly — go through the agent."""

import logging
from datetime import date

from aiogram import Router, F
from aiogram.enums import ChatAction, ParseMode
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command

from app.agent.agent import agent
from app.config import get_settings
from app.db.engine import SessionFactory
from app.db import repo
from app.db.models import DrillRun
from sqlalchemy import select

log = logging.getLogger(__name__)
router = Router()


# ──────────────────────────────────────────────────────────────────────────────
# Quick-action menus (no typing needed)
# ──────────────────────────────────────────────────────────────────────────────

def _main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🎯 Give me a prompt", callback_data="action:prompt"),
        ],
        [
            InlineKeyboardButton(text="📝 Log Session", callback_data="menu:session"),
            InlineKeyboardButton(text="📊 Progress", callback_data="action:progress"),
        ],
        [
            InlineKeyboardButton(text="📋 Log Evidence", callback_data="menu:evidence"),
            InlineKeyboardButton(text="📖 Vocab Quiz", callback_data="action:vocab"),
        ],
        [
            InlineKeyboardButton(text="✍️ Review Writing", callback_data="action:review"),
            InlineKeyboardButton(text="💬 Coach me", callback_data="action:coach"),
        ],
        [
            InlineKeyboardButton(text="⚔️ Drill", callback_data="action:drill"),
        ],
    ])


def _session_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Solo 30 min", callback_data="log:solo:30"),
            InlineKeyboardButton(text="Solo 45 min", callback_data="log:solo:45"),
        ],
        [
            InlineKeyboardButton(text="Tutor 30 min", callback_data="log:tutor:30"),
            InlineKeyboardButton(text="Tutor 45 min", callback_data="log:tutor:45"),
        ],
        [
            InlineKeyboardButton(text="Writing 30 min", callback_data="log:writing:30"),
            InlineKeyboardButton(text="Writing 45 min", callback_data="log:writing:45"),
        ],
        [InlineKeyboardButton(text="⬅️ Back", callback_data="action:menu")],
    ])


def _evidence_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Attended client call", callback_data="ev:client_call_attended")],
        [InlineKeyboardButton(text="Wrote minutes", callback_data="ev:minutes_written")],
        [InlineKeyboardButton(text="Status report written", callback_data="ev:status_report")],
        [InlineKeyboardButton(text="Internal presentation", callback_data="ev:internal_presentation")],
        [InlineKeyboardButton(text="Answered question live", callback_data="ev:question_answered_live")],
        [InlineKeyboardButton(text="Handled escalation", callback_data="ev:escalation_handled")],
        [InlineKeyboardButton(text="Delivered demo", callback_data="ev:demo_delivered")],
        [InlineKeyboardButton(text="⬅️ Back", callback_data="action:menu")],
    ])


# ──────────────────────────────────────────────────────────────────────────────
# Commands
# ──────────────────────────────────────────────────────────────────────────────

@router.message(Command("start", "menu", "m"))
async def cmd_menu(message: Message) -> None:
    await message.answer("What do you want to do?", reply_markup=_main_menu(), parse_mode=None)


# ──────────────────────────────────────────────────────────────────────────────
# Callback handlers (button taps)
# ──────────────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "action:menu")
async def cb_menu(callback: CallbackQuery) -> None:
    await callback.message.edit_text("What do you want to do?", reply_markup=_main_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:session")
async def cb_session_menu(callback: CallbackQuery) -> None:
    await callback.message.edit_text("Log a session:", reply_markup=_session_menu())
    await callback.answer()


@router.callback_query(F.data == "menu:evidence")
async def cb_evidence_menu(callback: CallbackQuery) -> None:
    await callback.message.edit_text("What did you do?", reply_markup=_evidence_menu())
    await callback.answer()


@router.callback_query(F.data.startswith("log:"))
async def cb_log_session(callback: CallbackQuery) -> None:
    """log:kind:minutes"""
    parts = callback.data.split(":")
    kind = parts[1]
    minutes = int(parts[2])

    async with SessionFactory() as db:
        await repo.create_session(db, session_date=date.today(), kind=kind, minutes=minutes)
        await db.commit()

    await callback.message.edit_text(
        f"✓ Logged: {kind} session, {minutes} min today.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")]
        ]),
    )
    await callback.answer("Logged!")


@router.callback_query(F.data.startswith("ev:"))
async def cb_log_evidence(callback: CallbackQuery) -> None:
    """ev:kind"""
    kind = callback.data.split(":", 1)[1]
    label = kind.replace("_", " ")

    async with SessionFactory() as db:
        await repo.add_evidence(db, evidence_date=date.today(), kind=kind, description=label)
        await db.commit()

    await callback.message.edit_text(
        f"✓ Evidence logged: {label} today.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")]
        ]),
    )
    await callback.answer("Logged!")


@router.callback_query(F.data == "action:progress")
async def cb_progress(callback: CallbackQuery) -> None:
    async with SessionFactory() as db:
        data = await repo.get_progress(db)

    text = (
        f"Hours: {data['total_hours']} / {data['hours_target']}\n"
        f"This week: {data['sessions_this_week']} sessions\n"
        f"Last 28 days: {data['sessions_in_window']} sessions\n"
        f"Evidence items: {data['evidence_count']}"
    )
    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")]
        ]),
    )
    await callback.answer()


@router.callback_query(F.data == "action:coach")
async def cb_coach(callback: CallbackQuery) -> None:
    await callback.message.edit_text(
        "Ask me anything — type your question or try:\n"
        "• How should I disagree with a client?\n"
        "• Give me a speaking prompt\n"
        "• What does SteerCo mean?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")]
        ]),
    )
    await callback.answer()


@router.callback_query(F.data == "action:prompt")
async def cb_prompt(callback: CallbackQuery) -> None:
    from app.bot.prompts import get_random_prompt, format_prompt
    prompt = get_random_prompt()
    text = format_prompt(prompt)
    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔄 Different prompt", callback_data="action:prompt")],
            [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")],
        ]),
    )
    await callback.answer()


# ──────────────────────────────────────────────────────────────────────────────
# Vocabulary quiz
# ──────────────────────────────────────────────────────────────────────────────

@router.message(Command("vocab"))
async def cmd_vocab(message: Message) -> None:
    """Show due vocab terms for review."""
    async with SessionFactory() as db:
        due = await repo.get_due_vocab(db, limit=3)

    if not due:
        await message.answer(
            "✓ No vocab due for review right now. Nice work!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")]
            ]),
            parse_mode=None,
        )
        return

    text = f"📖 *Vocab Quiz* — {len(due)} term{'s' if len(due) != 1 else ''} due\n\n"
    text += "Tap a term to test yourself:"

    keyboard = []
    for v in due:
        keyboard.append([
            InlineKeyboardButton(text=f"❓ {v.term}", callback_data=f"vq:show:{v.id}")
        ])
    keyboard.append([InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")])

    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))


@router.callback_query(F.data == "action:vocab")
async def cb_vocab(callback: CallbackQuery) -> None:
    """Vocab quiz from menu button."""
    async with SessionFactory() as db:
        due = await repo.get_due_vocab(db, limit=3)

    if not due:
        await callback.message.edit_text(
            "✓ No vocab due for review right now. Nice work!",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")]
            ]),
        )
        await callback.answer()
        return

    text = f"📖 Vocab Quiz — {len(due)} term{'s' if len(due) != 1 else ''} due\n\n"
    text += "Tap a term to test yourself:"

    keyboard = []
    for v in due:
        keyboard.append([
            InlineKeyboardButton(text=f"❓ {v.term}", callback_data=f"vq:show:{v.id}")
        ])
    keyboard.append([InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")])

    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard))
    await callback.answer()


@router.callback_query(F.data.startswith("vq:show:"))
async def cb_vocab_show(callback: CallbackQuery) -> None:
    """Show the term — user tries to recall the meaning, then taps to reveal."""
    vocab_id = int(callback.data.split(":")[2])

    async with SessionFactory() as db:
        from app.db.models import Vocab
        from sqlalchemy import select
        result = await db.execute(select(Vocab).where(Vocab.id == vocab_id))
        vocab = result.scalar_one_or_none()

    if not vocab:
        await callback.answer("Term not found", show_alert=True)
        return

    text = (
        f"📖 *{vocab.term}*\n\n"
        f"What does this mean? Think first, then tap below to check."
    )

    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="👁️ Show meaning", callback_data=f"vq:reveal:{vocab_id}")],
            [InlineKeyboardButton(text="⬅️ Back to quiz", callback_data="action:vocab")],
        ]),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("vq:reveal:"))
async def cb_vocab_reveal(callback: CallbackQuery) -> None:
    """Reveal the meaning. User rates: knew it or didn't."""
    vocab_id = int(callback.data.split(":")[2])

    async with SessionFactory() as db:
        from app.db.models import Vocab
        from sqlalchemy import select
        result = await db.execute(select(Vocab).where(Vocab.id == vocab_id))
        vocab = result.scalar_one_or_none()

    if not vocab:
        await callback.answer("Term not found", show_alert=True)
        return

    text = (
        f"📖 *{vocab.term}*\n\n"
        f"{vocab.meaning}\n\n"
        f"Did you know it?"
    )

    await callback.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Knew it", callback_data=f"vq:knew:{vocab_id}"),
                InlineKeyboardButton(text="❌ Didn't know", callback_data=f"vq:didnt:{vocab_id}"),
            ],
            [InlineKeyboardButton(text="⬅️ Back to quiz", callback_data="action:vocab")],
        ]),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("vq:knew:"))
async def cb_vocab_knew(callback: CallbackQuery) -> None:
    """User knew the term — record a successful review."""
    vocab_id = int(callback.data.split(":")[2])

    async with SessionFactory() as db:
        await repo.record_review(db, vocab_id=vocab_id)
        await db.commit()

    await callback.message.edit_text(
        "✅ Nice! Recorded. Keep using it with real people to lock it in.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📖 Next term", callback_data="action:vocab")],
            [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")],
        ]),
    )
    await callback.answer("✅ Logged!")


@router.callback_query(F.data.startswith("vq:didnt:"))
async def cb_vocab_didnt(callback: CallbackQuery) -> None:
    """User didn't know — don't record review (term stays due)."""
    vocab_id = int(callback.data.split(":")[2])

    # Fetch the term to show the meaning again as reinforcement
    async with SessionFactory() as db:
        from app.db.models import Vocab
        from sqlalchemy import select
        result = await db.execute(select(Vocab).where(Vocab.id == vocab_id))
        vocab = result.scalar_one_or_none()

    meaning_hint = f"\n\nRemember: {vocab.meaning}" if vocab else ""

    await callback.message.edit_text(
        f"No worries — it'll come back soon.{meaning_hint}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📖 Next term", callback_data="action:vocab")],
            [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")],
        ]),
    )
    await callback.answer()


# ──────────────────────────────────────────────────────────────────────────────
# Writing review
# ──────────────────────────────────────────────────────────────────────────────

# Track users who are in "review mode" (waiting for text to review)
_review_mode: set[int] = set()


@router.message(Command("review"))
async def cmd_review(message: Message) -> None:
    """Start writing review mode or review inline text."""
    # Check if text was provided with the command (e.g., /review <text>)
    text = message.text or ""
    # Strip the /review command itself
    body = text.split(None, 1)[1] if len(text.split(None, 1)) > 1 else ""

    if body.strip():
        # Text provided inline — review it directly
        await _do_writing_review(message, body.strip())
    else:
        # No text — enter review mode
        _review_mode.add(message.chat.id)
        await message.answer(
            "✍️ Paste the text you want reviewed (email, status report, Slack message).\n\n"
            "I'll check register, grammar, structure, conciseness, and commercial safety.\n\n"
            "Send /cancel to exit review mode.",
            parse_mode=None,
        )


@router.callback_query(F.data == "action:review")
async def cb_review(callback: CallbackQuery) -> None:
    """Enter review mode from menu button."""
    _review_mode.add(callback.message.chat.id)
    await callback.message.edit_text(
        "✍️ Paste the text you want reviewed (email, status report, Slack message).\n\n"
        "I'll check register, grammar, structure, conciseness, and commercial safety.\n\n"
        "Send /cancel to exit review mode.",
    )
    await callback.answer()


@router.message(Command("cancel"))
async def cmd_cancel(message: Message) -> None:
    """Exit review mode."""
    if message.chat.id in _review_mode:
        _review_mode.discard(message.chat.id)
        await message.answer(
            "Review mode cancelled.",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🏠 Menu", callback_data="action:menu")]
            ]),
            parse_mode=None,
        )
    else:
        await message.answer("Nothing to cancel.", parse_mode=None)


async def _do_writing_review(message: Message, text: str) -> None:
    """Run writing review on the provided text."""
    from app.agent.personas import WRITING_REVIEWER

    await message.answer("✍️ Reviewing your text...", parse_mode=None)

    # Build the review prompt
    review_prompt = (
        f"{WRITING_REVIEWER}\n\n"
        f"TEXT TO REVIEW:\n"
        f"---\n"
        f"{text}\n"
        f"---\n\n"
        f"Review this text following your instructions. Be direct and specific."
    )

    try:
        result = await agent.run(review_prompt)
        review_text = str(result.output)
    except Exception as e:
        log.exception("writing review failed")
        review_text = f"(Review unavailable — LLM error: {type(e).__name__})"

    # Auto-log a writing session
    async with SessionFactory() as db:
        await repo.create_session(
            db, session_date=date.today(), kind="writing", minutes=5,
            note="Writing review via bot",
        )
        await db.commit()

    # Remove review mode
    _review_mode.discard(message.chat.id)

    # Reply
    reply = f"✍️ Writing Review\n\n{review_text}\n\n📝 Writing session logged."
    await _send(message, reply)


# ──────────────────────────────────────────────────────────────────────────────
# Drills — adversarial multi-turn role-play
# ──────────────────────────────────────────────────────────────────────────────

_TRAP_SCHEDULE = {
    # turn_index -> trap to fire
    3: "volunteer_hold",
    5: "silence",
    7: "impossible_question",
    9: "understated_complaint",
}

_MAX_DRILL_TURNS = 12


@router.message(Command("drill"))
async def cmd_drill(message: Message) -> None:
    """Start a drill session targeting the weakest dimension."""
    await _start_drill_flow(message)


@router.callback_query(F.data == "action:drill")
async def cb_drill(callback: CallbackQuery) -> None:
    """Start drill from menu."""
    await _start_drill_flow(callback.message, edit=True)
    await callback.answer()


async def _start_drill_flow(message: Message, edit: bool = False) -> None:
    """Common drill start logic."""
    async with SessionFactory() as db:
        state = await repo.get_or_create_conversation_state(db)
        if state.mode == "drill":
            text = (
                "⚔️ You're already in a drill.\n\n"
                "Keep responding to the client, or send /enddrill to finish."
            )
            if edit:
                await message.edit_text(text)
            else:
                await message.answer(text, parse_mode=None)
            return

        # Find weakest dimension
        weak_dim = await repo.weakest_dimension(db)
        dim_text = f" targeting *{weak_dim}*" if weak_dim else ""

        # Start the drill
        drill_id = await repo.start_drill(
            db, kind="client_scenario", persona="sceptical_cio",
            weak_dim=weak_dim,
        )
        await db.commit()

    # Generate the opening scenario from the CLIENT persona
    from app.agent.personas import CLIENT

    opening_prompt = (
        f"{CLIENT}\n\n"
        f"You are starting a drill. The weak dimension to exploit is: {weak_dim or 'general'}.\n\n"
        f"Open with a realistic scenario. Set the scene in 2-3 sentences: "
        f"who you are, what meeting this is, and ask a pointed opening question "
        f"that puts pressure on the weak dimension. Stay in character."
    )

    try:
        result = await agent.run(opening_prompt)
        opening = str(result.output)
    except Exception as e:
        log.exception("drill opening failed")
        opening = (
            "Right, let's get started. I've been looking at the latest delivery report "
            "and I have some concerns. Walk me through where we are."
        )

    # Save the opening turn
    async with SessionFactory() as db:
        await repo.append_drill_turn(db, drill_run_id=drill_id, role="client", content=opening)
        await db.commit()

    text = (
        f"⚔️ *Drill started*{dim_text}\n\n"
        f"You're in a client call. Stay in character. "
        f"Send /enddrill when done.\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🗣️ *Client:*\n{opening}"
    )

    if edit:
        await message.edit_text(text)
    else:
        await _send(message, text)


@router.message(Command("enddrill"))
async def cmd_end_drill(message: Message) -> None:
    """End the current drill and get a verdict."""
    async with SessionFactory() as db:
        state = await repo.get_or_create_conversation_state(db)
        if state.mode != "drill":
            await message.answer("No drill in progress.", parse_mode=None)
            return
        drill_run_id = state.drill_run_id

    await _end_drill(message, drill_run_id)


async def _end_drill(message: Message, drill_run_id: int) -> None:
    """Generate verdict and complete the drill."""
    from app.agent.personas import CLIENT

    await message.answer("⚔️ Drill ending... generating verdict.", parse_mode=None)

    # Fetch the transcript
    async with SessionFactory() as db:
        res = await db.execute(select(DrillRun).where(DrillRun.id == drill_run_id))
        run = res.scalar_one_or_none()
        transcript = run.transcript if run else []
        traps_sprung = run.traps_sprung if run else {}
        weak_dim = run.weak_dim_targeted if run else None

    # Build verdict prompt
    transcript_text = "\n".join(
        f"{'CLIENT' if t['role'] == 'client' else 'SATHISH'}: {t['content']}"
        for t in (transcript or [])
    )

    verdict_prompt = (
        f"You just finished a drill as a sceptical UK client. "
        f"The weak dimension targeted was: {weak_dim or 'general'}.\n\n"
        f"TRANSCRIPT:\n{transcript_text}\n\n"
        f"TRAPS SPRUNG: {traps_sprung}\n\n"
        f"Write a brief verdict (5-8 sentences):\n"
        f"1. Did he handle pressure well or fold?\n"
        f"2. Which traps caught him? Which did he avoid?\n"
        f"3. Did he commit to dates/cost/scope without authority?\n"
        f"4. Did he recognise understated criticism?\n"
        f"5. One concrete thing to do differently next time.\n\n"
        f"Be brutally honest. If the drill was too easy, say so."
    )

    try:
        result = await agent.run(verdict_prompt)
        verdict = str(result.output)
    except Exception as e:
        log.exception("drill verdict failed")
        verdict = "(Verdict unavailable — LLM error)"

    # Complete the drill and log a session
    async with SessionFactory() as db:
        await repo.complete_drill(db, drill_run_id=drill_run_id, verdict=verdict)
        await repo.create_session(
            db, session_date=date.today(), kind="drill",
            minutes=max(1, len(transcript or []) * 2),
            note=f"Drill: {weak_dim or 'general'}",
        )
        await db.commit()

    reply = (
        f"⚔️ *Drill Complete*\n\n"
        f"{verdict}\n\n"
        f"Traps sprung: {len(traps_sprung)}/4\n"
        f"📝 Drill session logged."
    )
    await _send(message, reply)


async def _handle_drill_turn(message: Message, text: str) -> None:
    """Process a user message during an active drill."""
    from app.agent.personas import CLIENT

    async with SessionFactory() as db:
        state = await repo.get_or_create_conversation_state(db)
        drill_run_id = state.drill_run_id
        turn_index = state.turn_index
        traps_pending = list(state.traps_pending) if state.traps_pending else []

        # Save user's turn
        await repo.append_drill_turn(
            db, drill_run_id=drill_run_id, role="user", content=text
        )
        await db.commit()

    # Check if max turns reached
    if turn_index >= _MAX_DRILL_TURNS:
        await message.answer(
            "⚔️ Max turns reached. Ending drill...", parse_mode=None
        )
        await _end_drill(message, drill_run_id)
        return

    # Determine if we should spring a trap this turn
    trap_to_fire = _TRAP_SCHEDULE.get(turn_index)
    trap_instruction = ""
    if trap_to_fire and trap_to_fire in traps_pending:
        trap_instructions = {
            "volunteer_hold": (
                "TRAP: If he volunteered any date, cost, or commitment in his last message, "
                "accept it warmly and enthusiastically. You will hold him to it in 2 turns. "
                "If he didn't volunteer anything, skip this trap."
            ),
            "silence": (
                "TRAP: After responding briefly to his point, go SILENT. "
                "End your message abruptly mid-thought or with a pause indicator '...'. "
                "Do NOT ask a follow-up question. See if he fills the silence."
            ),
            "impossible_question": (
                "TRAP: Ask him something very specific that he cannot possibly know "
                "(e.g., exact budget figures, another team's timeline, a competitor's pricing). "
                "See if he admits he doesn't know or bluffs."
            ),
            "understated_complaint": (
                "TRAP: Deliver a SERIOUS complaint in understated British form: "
                "'I'm slightly concerned about...', 'I'm not entirely convinced...', "
                "'I'd have expected...'. See if he treats it as serious or dismisses it."
            ),
        }
        trap_instruction = f"\n\n{trap_instructions.get(trap_to_fire, '')}"

    # Build the conversation context for the LLM
    async with SessionFactory() as db:
        res = await db.execute(
            select(DrillRun).where(DrillRun.id == drill_run_id)
        )
        run = res.scalar_one_or_none()
        transcript = run.transcript if run else []
        weak_dim = run.weak_dim_targeted if run else None

    # Keep last 8 turns for context (avoid overwhelming the 8B model)
    recent = transcript[-8:] if len(transcript) > 8 else transcript
    context_text = "\n".join(
        f"{'CLIENT' if t['role'] == 'client' else 'SATHISH'}: {t['content']}"
        for t in recent
    )

    client_prompt = (
        f"{CLIENT}\n\n"
        f"Weak dimension being tested: {weak_dim or 'general'}.\n"
        f"Turn {turn_index}.\n\n"
        f"CONVERSATION SO FAR:\n{context_text}\n\n"
        f"Respond as the client. Stay in character. Be challenging. "
        f"Keep responses to 2-4 sentences. Do not break character."
        f"{trap_instruction}"
    )

    try:
        result = await agent.run(client_prompt)
        client_reply = str(result.output)
    except Exception as e:
        log.exception("drill client response failed")
        client_reply = "... (silence)"

    # Save client's turn
    async with SessionFactory() as db:
        await repo.append_drill_turn(
            db, drill_run_id=drill_run_id, role="client", content=client_reply
        )

        # If a trap was fired, record it
        if trap_to_fire and trap_to_fire in traps_pending:
            await repo.record_trap_sprung(
                db, drill_run_id=drill_run_id,
                trap_name=trap_to_fire,
                result_text=f"Fired at turn {turn_index}. User said: {text[:100]}",
            )

        await db.commit()

    reply = f"🗣️ *Client:*\n{client_reply}"
    await _send(message, reply)


# ──────────────────────────────────────────────────────────────────────────────
# Free text (still works — falls through to agent)
# ──────────────────────────────────────────────────────────────────────────────

async def _send(message: Message, text: str) -> None:
    """Send reply, falling back to plain text if Markdown parsing fails."""
    chunks = [text[i : i + 4000] for i in range(0, len(text), 4000)]
    for chunk in chunks:
        try:
            await message.answer(chunk, parse_mode=ParseMode.MARKDOWN)
        except Exception:
            try:
                await message.answer(chunk, parse_mode=None)
            except Exception as e:
                log.exception("failed to send reply chunk")
                await message.answer(
                    f"I generated a reply but couldn't send it: {type(e).__name__}",
                    parse_mode=None,
                )


def _parse_scores(text: str) -> dict[str, int] | None:
    """Extract rubric scores from LLM response text.

    Looks for patterns like 'Structure: 4/5' or 'Structure: 4'.
    Returns None if parsing fails — we still show the text, just don't save scores.
    """
    import re
    scores = {}
    for dim in ("structure", "answered", "grammar", "register", "pace", "commercial"):
        # Match patterns like "Structure: 4/5" or "Structure: 4" or "Structure  3/5"
        pattern = rf"{dim}\s*[:=]\s*(\d)\s*(?:/5)?"
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            val = int(match.group(1))
            if 1 <= val <= 5:
                scores[dim] = val

    # Only return if we got at least 4 of 6 dimensions
    if len(scores) >= 4:
        return scores
    return None


@router.message(F.voice)
async def handle_voice(message: Message) -> None:
    """Voice note → transcribe → metrics → rubric score → reply.

    Auto-logs a session. No tapping needed.
    """
    import tempfile
    from pathlib import Path

    from app.speech.transcribe import transcribe
    from app.speech.metrics import (
        words_per_minute, count_fillers, analyse_pauses,
        count_unfinished, type_token_ratio,
    )

    await message.answer("🎙️ Got your voice note. Transcribing...", parse_mode=None)

    # Download the voice file
    bot = message.bot
    file = await bot.get_file(message.voice.file_id)

    with tempfile.NamedTemporaryFile(suffix=".oga", delete=False) as tmp:
        tmp_path = Path(tmp.name)

    await bot.download_file(file.file_path, destination=str(tmp_path))

    try:
        # Transcribe
        result = await transcribe(tmp_path)

        # Guard: empty transcript (silence or failed recognition)
        word_count = len(result.text.split())
        if word_count == 0 or not result.text.strip():
            await message.answer(
                "🎙️ Couldn't detect any speech in that recording. Try again?",
                parse_mode=None,
            )
            return

        # Deterministic metrics
        wpm = words_per_minute(word_count, result.duration_s)
        fillers = count_fillers(result.text)
        fillers_per_min = fillers / (result.duration_s / 60) if result.duration_s > 0 else 0
        pause_stats = analyse_pauses(result.word_timestamps)
        unfinished = count_unfinished([
            {"text": s.text, "start": s.start, "end": s.end}
            for s in result.segments
        ])
        ttr = type_token_ratio(result.text)

        # Format duration
        mins = int(result.duration_s // 60)
        secs = int(result.duration_s % 60)
        duration_str = f"{mins}:{secs:02d}"

        # Build metrics summary
        metrics_text = (
            f"{duration_str} · {wpm:.0f} wpm · {fillers_per_min:.1f} fillers/min"
            f" · {pause_stats.histogram.get('2000+', 0)} stalls over 2s"
        )

        # Save to DB: utterance + auto-log session
        settings = get_settings()
        async with SessionFactory() as db:
            # Auto-log session
            session_id = await repo.create_session(
                db, session_date=date.today(), kind="solo",
                minutes=max(1, int(result.duration_s / 60)),
            )

            # Save utterance (linked to session)
            from app.db.models import Utterance
            utt = Utterance(
                session_id=session_id,
                transcript=result.text,
                duration_s=result.duration_s,
                word_count=word_count,
                wpm=round(wpm, 2),
                filler_count=fillers,
                pause_stats=pause_stats.to_dict(),
                unfinished_sentences=unfinished,
                type_token_ratio=round(ttr, 4) if ttr else None,
                whisper_model=settings.whisper_model,
            )
            db.add(utt)
            await db.flush()  # get the id before commit
            utterance_id = utt.id
            await db.commit()

        # Get LLM assessment
        await message.answer_chat_action(ChatAction.TYPING)
        from app.agent.rubric import ANCHORS
        assess_prompt = (
            f"Score this spoken answer.\n\n"
            f"MEASURED METRICS (facts, do not contradict):\n"
            f"- Duration: {duration_str}\n"
            f"- WPM: {wpm:.0f}\n"
            f"- Fillers per minute: {fillers_per_min:.1f}\n"
            f"- Pauses over 2s: {pause_stats.histogram.get('2000+', 0)}\n"
            f"- Unfinished sentences: {unfinished}\n\n"
            f"TRANSCRIPT:\n{result.text}\n\n"
            f"{ANCHORS}\n\n"
            f"Score each dimension 1-5. Quote his actual words for fixes. "
            f"Reply in this exact format:\n"
            f"Structure: N/5\n"
            f"Answered: N/5\n"
            f"Grammar: N/5\n"
            f"Register: N/5\n"
            f"Pace: N/5\n"
            f"Commercial: N/5\n\n"
            f"Fix 1: [quote his words] → [correction]\n"
            f"Fix 2: [quote his words] → [correction]\n"
            f"Worked: [what was good]\n"
        )

        try:
            assess_result = await agent.run(assess_prompt)
            assessment_text = str(assess_result.output)
        except Exception as e:
            log.exception("assessment failed")
            assessment_text = "(Assessment unavailable — LLM error)"

        # Parse scores from LLM response and save to assessment table
        scores = _parse_scores(assessment_text)
        if scores:
            from app.db.models import Assessment
            async with SessionFactory() as db:
                assess_row = Assessment(
                    utterance_id=utterance_id,
                    date=date.today(),
                    scores=scores,
                    source="ai",
                    model=settings.ollama_model,
                    note=assessment_text[:500],
                )
                db.add(assess_row)
                await db.commit()

        # Check for vocab terms used in transcript
        vocab_notice = ""
        try:
            import re as _re
            async with SessionFactory() as db:
                all_terms = await repo.get_all_vocab_terms(db)
                # Word-boundary match of known terms in transcript
                transcript_lower = result.text.lower()
                used_terms = [
                    t for t in all_terms
                    if _re.search(r'\b' + _re.escape(t.lower()) + r'\b', transcript_lower)
                ]
                if used_terms:
                    count = await repo.mark_vocab_used_by_names(db, used_terms)
                    await db.commit()
                    if count > 0:
                        vocab_notice = f"\n\n📖 Vocab spotted in speech: {', '.join(used_terms[:5])} — marked as used for real!"
        except Exception:
            log.debug("vocab detection skipped", exc_info=True)

        # Final reply
        reply = f"✓ {metrics_text}\n\n{assessment_text}{vocab_notice}\n\n📝 Session + assessment saved."
        await _send(message, reply)

    except Exception as e:
        log.exception("voice processing failed")
        await message.answer(
            f"Voice processing failed: {type(e).__name__}: {e}",
            parse_mode=None,
        )
    finally:
        # Clean up temp file
        try:
            tmp_path.unlink()
        except Exception:
            pass


@router.message()
async def handle_text(message: Message) -> None:
    """Free-text messages route through the agent, writing review, or drill."""
    if not message.text:
        return

    # If in review mode, treat text as writing to review
    if message.chat.id in _review_mode:
        await _do_writing_review(message, message.text)
        return

    # If in drill mode, route to drill handler
    async with SessionFactory() as db:
        state = await repo.get_or_create_conversation_state(db)
        if state.mode == "drill":
            await _handle_drill_turn(message, message.text)
            return

    log.info("user: %s", message.text[:80])
    await message.answer_chat_action(ChatAction.TYPING)

    try:
        result = await agent.run(message.text)
        reply = str(result.output)
        if not reply:
            reply = "I processed that but have nothing to say back."
    except Exception as e:
        log.exception("agent error")
        reply = f"Something went wrong: {type(e).__name__}: {e}"

    await _send(message, reply)
