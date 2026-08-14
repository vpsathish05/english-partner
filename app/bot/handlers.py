"""Telegram handlers. Never touch the DB directly — go through the agent."""

import logging
from datetime import date

from aiogram import Router, F
from aiogram.enums import ParseMode
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command

from app.agent.agent import agent
from app.config import get_settings
from app.db.engine import SessionFactory
from app.db import repo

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
            InlineKeyboardButton(text="💬 Coach me", callback_data="action:coach"),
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

        # Deterministic metrics
        wpm = words_per_minute(len(result.text.split()), result.duration_s)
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
            await repo.create_session(
                db, session_date=date.today(), kind="solo",
                minutes=max(1, int(result.duration_s / 60)),
            )

            # Save utterance
            from app.db.models import Utterance
            utt = Utterance(
                transcript=result.text,
                duration_s=result.duration_s,
                word_count=len(result.text.split()),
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

        # Final reply
        reply = f"✓ {metrics_text}\n\n{assessment_text}\n\n📝 Session + assessment saved."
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
    """Free-text messages route through the agent."""
    if not message.text:
        return

    log.info("user: %s", message.text[:80])

    try:
        result = await agent.run(message.text)
        reply = str(result.output)
        if not reply:
            reply = "I processed that but have nothing to say back."
    except Exception as e:
        log.exception("agent error")
        reply = f"Something went wrong: {type(e).__name__}: {e}"

    await _send(message, reply)
