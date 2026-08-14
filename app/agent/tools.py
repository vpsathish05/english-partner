"""Agent tools. Thin: validate, call repo, return a short result.

Flat signatures only - primitives and Literal enums. 8B/9B models fumble
nested schemas (docs/10-decisions.md D14).
"""

from datetime import date
from typing import Literal

from pydantic_ai import RunContext

from app.db.engine import SessionFactory
from app.db import repo

SessionKind = Literal["solo", "tutor", "writing", "drill"]
EvidenceKind = Literal[
    "client_call_attended",
    "minutes_written",
    "status_report",
    "internal_presentation",
    "question_answered_live",
    "escalation_handled",
    "demo_delivered",
]


def _parse_date(s: str) -> date | str:
    """Parse ISO date or 'today'. Returns error string on failure."""
    if s.strip().lower() == "today":
        return date.today()
    try:
        return date.fromisoformat(s.strip())
    except (ValueError, TypeError):
        return f"Error: could not parse date '{s}'. Use ISO format (YYYY-MM-DD) or 'today'."


async def log_session(
    ctx: RunContext,
    session_date: str,
    kind: SessionKind,
    minutes: int,
    note: str = "",
) -> str:
    """Log a practice session. date: ISO or 'today'. kind: solo|tutor|writing|drill."""
    d = _parse_date(session_date)
    if isinstance(d, str):
        return d  # Error message
    if minutes < 1 or minutes > 480:
        return "Error: minutes must be between 1 and 480."
    async with SessionFactory() as db:
        sid = await repo.create_session(db, session_date=d, kind=kind, minutes=minutes, note=note or None)
        await db.commit()
    return f"Session #{sid} logged: {kind}, {minutes} min on {d}."


async def get_progress(ctx: RunContext, window_days: int = 28) -> str:
    """Get progress summary. Returns hours, sessions, evidence count."""
    if window_days < 1:
        window_days = 28
    async with SessionFactory() as db:
        data = await repo.get_progress(db, window_days=window_days)

    return (
        f"Hours: {data['total_hours']}/{data['hours_target']}. "
        f"This week: {data['sessions_this_week']} sessions. "
        f"Last {data['window_days']} days: {data['sessions_in_window']} sessions. "
        f"Evidence items: {data['evidence_count']}."
    )


async def log_evidence(
    ctx: RunContext,
    evidence_date: str,
    kind: EvidenceKind,
    description: str,
) -> str:
    """Log a career-evidence item. This is what you show your manager."""
    d = _parse_date(evidence_date)
    if isinstance(d, str):
        return d  # Error message
    if not description.strip():
        return "Error: description cannot be empty."
    async with SessionFactory() as db:
        eid = await repo.add_evidence(db, evidence_date=d, kind=kind, description=description.strip())
        await db.commit()
    return f"Evidence #{eid} logged: {kind} on {d}."



async def add_vocab(
    ctx: RunContext,
    term: str,
    meaning: str,
) -> str:
    """Add a vocabulary term for spaced repetition. term: the word/phrase. meaning: definition."""
    if not term.strip() or not meaning.strip():
        return "Error: both term and meaning are required."
    async with SessionFactory() as db:
        vid = await repo.add_vocab_term(db, term=term.strip(), meaning=meaning.strip())
        await db.commit()
    if vid is None:
        return f"Term '{term}' already exists in the vocabulary bank."
    return f"Vocab #{vid} added: '{term}'. It will appear in spaced repetition quizzes."
