"""All database queries. Nothing above this layer writes SQL.

Phase 1: create_session, get_progress, add_evidence, get_gates, update_gate.
Phase 2C: get_due_vocab, record_review, add_vocab_term, mark_used_for_real,
           get_vocab_term_by_name.
Phase 3: get_speech_metrics, get_rubric_scores, get_evidence_list,
         get_vocab_stats, get_tutor_calibration_age, get_overview_stats.
Phase 4: weakest_dimension, get_or_create_conversation_state, start_drill,
          complete_drill, get_drill_history.
"""

from datetime import date, timedelta

from sqlalchemy import desc, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    Assessment,
    ConversationState,
    DrillRun,
    Evidence,
    Gate,
    PracticeSession,
    Utterance,
    Vocab,
    VocabReview,
)


async def create_session(
    db: AsyncSession,
    *,
    session_date: date,
    kind: str,
    minutes: int,
    note: str | None = None,
) -> int:
    """Insert a practice session, return its id."""
    row = PracticeSession(date=session_date, kind=kind, minutes=minutes, note=note)
    db.add(row)
    await db.flush()
    return row.id


async def get_progress(db: AsyncSession, window_days: int = 28) -> dict:
    """Return summary stats for the dashboard and the agent's get_progress tool."""
    cutoff = date.today() - timedelta(days=window_days)

    # Total hours all time
    total_mins = await db.scalar(
        select(func.coalesce(func.sum(PracticeSession.minutes), 0))
    )

    # Sessions in window
    window_count = await db.scalar(
        select(func.count()).select_from(PracticeSession).where(PracticeSession.date >= cutoff)
    )

    # Sessions this week (Mon=0)
    today = date.today()
    week_start = today - timedelta(days=today.weekday())
    week_count = await db.scalar(
        select(func.count())
        .select_from(PracticeSession)
        .where(PracticeSession.date >= week_start)
    )

    # Evidence count
    evidence_count = await db.scalar(select(func.count()).select_from(Evidence))

    # Gates
    gates = await get_gates(db)
    gates_done = sum(1 for g in gates if g.done)

    return {
        "total_hours": round(total_mins / 60, 1),
        "hours_target": 115,
        "sessions_this_week": week_count,
        "sessions_in_window": window_count,
        "window_days": window_days,
        "evidence_count": evidence_count,
        "gates_done": gates_done,
        "gates_total": 3,
        "gates": [{"key": g.key, "done": g.done, "note": g.note} for g in gates],
    }


async def add_evidence(
    db: AsyncSession,
    *,
    evidence_date: date,
    kind: str,
    description: str,
) -> int:
    """Insert an evidence item, return its id."""
    row = Evidence(date=evidence_date, kind=kind, description=description)
    db.add(row)
    await db.flush()
    return row.id


async def get_gates(db: AsyncSession) -> list[Gate]:
    """Return all three gate rows."""
    result = await db.execute(select(Gate).order_by(Gate.key))
    return list(result.scalars().all())


async def update_gate(
    db: AsyncSession,
    *,
    key: str,
    done: bool,
    note: str | None = None,
) -> None:
    """Update a gate's status."""
    stmt = update(Gate).where(Gate.key == key).values(done=done, note=note)
    await db.execute(stmt)



# ---------------------------------------------------------------------------
# Phase 2C — Vocabulary & spaced repetition
# ---------------------------------------------------------------------------

# Spaced repetition schedule: review after 1, 3, 7, 21 days
_SR_INTERVALS = [1, 3, 7, 21]


async def get_due_vocab(db: AsyncSession, limit: int = 5) -> list[Vocab]:
    """Return vocab terms due for review.

    A term is due if:
    - It has fewer reviews than len(_SR_INTERVALS) (4), AND
    - The next review date (added_on + interval[review_count]) <= today.

    Returns oldest-due first, capped at `limit`.
    """
    today = date.today()

    # Subquery: count reviews per vocab
    review_counts = (
        select(
            VocabReview.vocab_id,
            func.count().label("cnt"),
        )
        .group_by(VocabReview.vocab_id)
        .subquery()
    )

    # All vocab with their review count (0 if never reviewed)
    # Use add_columns to carry the count alongside the Vocab object
    stmt = (
        select(Vocab, func.coalesce(review_counts.c.cnt, 0).label("review_count"))
        .outerjoin(review_counts, Vocab.id == review_counts.c.vocab_id)
        .where(
            (review_counts.c.cnt < len(_SR_INTERVALS))
            | (review_counts.c.cnt.is_(None))
        )
        .order_by(Vocab.added_on)
        .limit(limit * 3)  # Fetch extra to filter by due date in Python
    )
    result = await db.execute(stmt)
    candidates = result.all()  # List of (Vocab, review_count) tuples

    # Filter: check if next interval has passed
    due = []
    for row in candidates:
        v = row[0]
        review_count = row[1]
        if review_count >= len(_SR_INTERVALS):
            continue  # Fully reviewed
        interval = _SR_INTERVALS[review_count]
        next_due = v.added_on + timedelta(days=interval)
        if next_due <= today:
            due.append(v)
            if len(due) >= limit:
                break
    return due


async def record_review(db: AsyncSession, *, vocab_id: int) -> int:
    """Record a review for a vocab term. Returns the new review id."""
    row = VocabReview(vocab_id=vocab_id, reviewed_on=date.today())
    db.add(row)
    await db.flush()
    return row.id


async def add_vocab_term(
    db: AsyncSession, *, term: str, meaning: str
) -> int | None:
    """Add a new vocab term. Returns id, or None if term already exists."""
    existing = await db.execute(
        select(Vocab).where(func.lower(Vocab.term) == term.lower())
    )
    if existing.scalar_one_or_none():
        return None
    row = Vocab(term=term, meaning=meaning, added_on=date.today(), used_for_real=False)
    db.add(row)
    await db.flush()
    return row.id


async def mark_used_for_real(db: AsyncSession, *, vocab_id: int) -> None:
    """Mark a vocab term as used with a real person."""
    await db.execute(
        update(Vocab).where(Vocab.id == vocab_id).values(used_for_real=True)
    )


async def get_vocab_term_by_name(db: AsyncSession, term: str) -> Vocab | None:
    """Look up a vocab term by name (case-insensitive)."""
    result = await db.execute(
        select(Vocab).where(func.lower(Vocab.term) == term.lower())
    )
    return result.scalar_one_or_none()


async def get_all_vocab_terms(db: AsyncSession) -> list[str]:
    """Return all vocab term strings (for transcript matching)."""
    result = await db.execute(select(Vocab.term))
    return [row[0] for row in result.all()]


async def mark_vocab_used_by_names(db: AsyncSession, terms: list[str]) -> int:
    """Mark multiple vocab terms as used_for_real by name. Returns count updated."""
    if not terms:
        return 0
    count = 0
    for term in terms:
        result = await db.execute(
            select(Vocab).where(
                func.lower(Vocab.term) == term.lower(),
                Vocab.used_for_real.is_(False),
            )
        )
        vocab = result.scalar_one_or_none()
        if vocab:
            vocab.used_for_real = True
            count += 1
    return count


# ---------------------------------------------------------------------------
# Phase 4 — Drills
# ---------------------------------------------------------------------------

_DIMENSIONS = ["structure", "answered", "grammar", "register", "pace", "commercial"]


async def weakest_dimension(db: AsyncSession, days: int = 60) -> str | None:
    """Find the dimension with the lowest average AI score over recent assessments.

    Returns the dimension name, or None if no assessments exist.
    """
    cutoff = date.today() - timedelta(days=days)
    result = await db.execute(
        select(Assessment.scores)
        .where(Assessment.source == "ai", Assessment.date >= cutoff)
        .order_by(desc(Assessment.date))
        .limit(20)
    )
    rows = result.scalars().all()
    if not rows:
        return None

    # Average each dimension across available assessments
    totals: dict[str, list[int]] = {d: [] for d in _DIMENSIONS}
    for scores in rows:
        if not isinstance(scores, dict):
            continue
        for dim in _DIMENSIONS:
            val = scores.get(dim)
            if isinstance(val, int) and 1 <= val <= 5:
                totals[dim].append(val)

    # Find the lowest average
    averages = {}
    for dim, vals in totals.items():
        if vals:
            averages[dim] = sum(vals) / len(vals)

    if not averages:
        return None

    return min(averages, key=averages.get)


async def get_or_create_conversation_state(db: AsyncSession) -> ConversationState:
    """Get the singleton conversation state row, or create it if missing."""
    result = await db.execute(select(ConversationState).limit(1))
    state = result.scalar_one_or_none()
    if state is None:
        state = ConversationState(mode="coach", turn_index=0, traps_pending=[])
        db.add(state)
        await db.flush()
    return state


async def update_conversation_state(
    db: AsyncSession,
    *,
    mode: str | None = None,
    drill_run_id: int | None = None,
    persona: str | None = None,
    turn_index: int | None = None,
    traps_pending: list[str] | None = None,
) -> None:
    """Update conversation state fields (only non-None values are applied)."""
    state = await get_or_create_conversation_state(db)
    if mode is not None:
        state.mode = mode
    if drill_run_id is not None:
        state.drill_run_id = drill_run_id
    if persona is not None:
        state.persona = persona
    if turn_index is not None:
        state.turn_index = turn_index
    if traps_pending is not None:
        state.traps_pending = traps_pending
    await db.flush()


async def start_drill(
    db: AsyncSession,
    *,
    kind: str,
    persona: str,
    weak_dim: str | None = None,
) -> int:
    """Create a new DrillRun and set conversation state to drill mode.

    Returns the drill_run id.
    """
    run = DrillRun(
        kind=kind,
        persona=persona,
        weak_dim_targeted=weak_dim,
        transcript=[],
        traps_sprung={},
        completed=False,
    )
    db.add(run)
    await db.flush()

    # Set conversation state
    traps = ["volunteer_hold", "silence", "impossible_question", "understated_complaint"]
    await update_conversation_state(
        db,
        mode="drill",
        drill_run_id=run.id,
        persona=persona,
        turn_index=0,
        traps_pending=traps,
    )
    return run.id


async def append_drill_turn(
    db: AsyncSession,
    *,
    drill_run_id: int,
    role: str,
    content: str,
) -> None:
    """Append a turn to the drill transcript and increment turn_index."""
    result = await db.execute(
        select(DrillRun).where(DrillRun.id == drill_run_id)
    )
    run = result.scalar_one_or_none()
    if run is None:
        return

    transcript = list(run.transcript) if run.transcript else []
    transcript.append({"role": role, "content": content})
    run.transcript = transcript

    # Increment turn index in state
    state = await get_or_create_conversation_state(db)
    state.turn_index = state.turn_index + 1
    await db.flush()


async def record_trap_sprung(
    db: AsyncSession,
    *,
    drill_run_id: int,
    trap_name: str,
    result_text: str,
) -> None:
    """Record that a trap was sprung during a drill."""
    res = await db.execute(
        select(DrillRun).where(DrillRun.id == drill_run_id)
    )
    run = res.scalar_one_or_none()
    if run is None:
        return

    traps = dict(run.traps_sprung) if run.traps_sprung else {}
    traps[trap_name] = result_text
    run.traps_sprung = traps

    # Remove from pending
    state = await get_or_create_conversation_state(db)
    pending = list(state.traps_pending) if state.traps_pending else []
    if trap_name in pending:
        pending.remove(trap_name)
    state.traps_pending = pending
    await db.flush()


async def complete_drill(
    db: AsyncSession,
    *,
    drill_run_id: int,
    verdict: str,
) -> None:
    """Complete a drill run, save verdict, reset conversation state to coach."""
    res = await db.execute(
        select(DrillRun).where(DrillRun.id == drill_run_id)
    )
    run = res.scalar_one_or_none()
    if run:
        run.completed = True
        run.verdict = verdict

    # Reset state to coach mode
    await update_conversation_state(
        db,
        mode="coach",
        drill_run_id=None,
        persona=None,
        turn_index=0,
        traps_pending=[],
    )
    await db.flush()


async def get_drill_history(db: AsyncSession, limit: int = 20) -> list[dict]:
    """Return recent completed drills for the dashboard."""
    result = await db.execute(
        select(DrillRun)
        .where(DrillRun.completed.is_(True))
        .order_by(desc(DrillRun.created_at))
        .limit(limit)
    )
    rows = result.scalars().all()
    return [
        {
            "id": r.id,
            "date": r.created_at.strftime("%Y-%m-%d") if r.created_at else "",
            "kind": r.kind,
            "persona": r.persona,
            "weak_dim_targeted": r.weak_dim_targeted,
            "traps_sprung": r.traps_sprung or {},
            "traps_count": len(r.traps_sprung) if r.traps_sprung else 0,
            "verdict": r.verdict,
            "turns": len(r.transcript) if r.transcript else 0,
        }
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Phase 3 — Dashboard queries
# ---------------------------------------------------------------------------


async def get_speech_metrics(db: AsyncSession, days: int = 90) -> list[dict]:
    """Return utterance-level deterministic metrics for charting.

    Each row: {date, duration_s, wpm, filler_count, fillers_per_min,
    stalls, unfinished_sentences, type_token_ratio, word_count}.
    """
    cutoff = date.today() - timedelta(days=days)
    result = await db.execute(
        select(Utterance)
        .where(Utterance.created_at >= cutoff)
        .order_by(Utterance.created_at)
    )
    rows = result.scalars().all()
    out = []
    for u in rows:
        duration_min = float(u.duration_s) / 60 if u.duration_s else 0
        fillers_per_min = round(u.filler_count / duration_min, 1) if duration_min > 0 else 0
        stalls = 0
        if u.pause_stats and isinstance(u.pause_stats, dict):
            hist = u.pause_stats.get("histogram", {})
            stalls = hist.get("2000+", 0)
        out.append({
            "date": u.created_at.strftime("%Y-%m-%d") if u.created_at else "",
            "duration_s": float(u.duration_s),
            "wpm": float(u.wpm),
            "filler_count": u.filler_count,
            "fillers_per_min": fillers_per_min,
            "stalls": stalls,
            "unfinished_sentences": u.unfinished_sentences,
            "type_token_ratio": float(u.type_token_ratio) if u.type_token_ratio else 0,
            "word_count": u.word_count,
        })
    return out


async def get_rubric_scores(
    db: AsyncSession, days: int = 90, source: str | None = None
) -> list[dict]:
    """Return assessment scores over time for charting.

    Each row: {date, source, structure, answered, grammar, register, pace, commercial}.
    If source is given, filters to that source only.
    """
    cutoff = date.today() - timedelta(days=days)
    stmt = select(Assessment).where(Assessment.date >= cutoff)
    if source:
        stmt = stmt.where(Assessment.source == source)
    stmt = stmt.order_by(Assessment.date)
    result = await db.execute(stmt)
    rows = result.scalars().all()
    out = []
    for a in rows:
        scores = a.scores or {}
        out.append({
            "date": a.date.isoformat() if a.date else "",
            "source": a.source,
            "structure": scores.get("structure"),
            "answered": scores.get("answered"),
            "grammar": scores.get("grammar"),
            "register": scores.get("register"),
            "pace": scores.get("pace"),
            "commercial": scores.get("commercial"),
        })
    return out


async def get_evidence_list(db: AsyncSession) -> list[dict]:
    """Return all evidence items, most recent first."""
    result = await db.execute(
        select(Evidence).order_by(desc(Evidence.date))
    )
    rows = result.scalars().all()
    return [
        {
            "id": e.id,
            "date": e.date.isoformat() if e.date else "",
            "kind": e.kind,
            "description": e.description,
        }
        for e in rows
    ]


async def get_vocab_stats(db: AsyncSession) -> dict:
    """Return vocabulary summary for dashboard.

    {total, used_for_real, due_count, terms_due: [...]}
    Due = added but has fewer than 4 reviews (days 1/3/7/21 schedule).
    """
    total = await db.scalar(select(func.count()).select_from(Vocab)) or 0
    used = await db.scalar(
        select(func.count()).select_from(Vocab).where(Vocab.used_for_real.is_(True))
    ) or 0

    # Due for review: terms with fewer than 4 reviews
    # Subquery to count reviews per vocab item
    review_count_sq = (
        select(
            VocabReview.vocab_id,
            func.count().label("review_count"),
        )
        .group_by(VocabReview.vocab_id)
        .subquery()
    )
    # Terms that either have no reviews at all or fewer than 4
    due_result = await db.execute(
        select(Vocab)
        .outerjoin(review_count_sq, Vocab.id == review_count_sq.c.vocab_id)
        .where(
            (review_count_sq.c.review_count < 4) | (review_count_sq.c.review_count.is_(None))
        )
        .order_by(Vocab.added_on)
    )
    due_terms = due_result.scalars().all()

    return {
        "total": total,
        "used_for_real": used,
        "due_count": len(due_terms),
        "terms_due": [
            {"id": v.id, "term": v.term, "meaning": v.meaning}
            for v in due_terms[:20]  # Cap at 20 for display
        ],
    }


async def get_tutor_calibration_age(db: AsyncSession) -> int | None:
    """Days since the last tutor assessment. None if no tutor assessments exist."""
    last_tutor_date = await db.scalar(
        select(func.max(Assessment.date)).where(Assessment.source == "tutor")
    )
    if last_tutor_date is None:
        return None
    return (date.today() - last_tutor_date).days


async def get_overview_stats(db: AsyncSession) -> dict:
    """Comprehensive stats for the overview page.

    Combines get_progress data with tutor calibration age and adherence calc.
    """
    progress = await get_progress(db)
    calibration_age = await get_tutor_calibration_age(db)

    # Adherence: % of days with at least one session in the last 28 days (excl Sundays)
    cutoff = date.today() - timedelta(days=28)
    result = await db.execute(
        select(PracticeSession.date)
        .where(PracticeSession.date >= cutoff)
        .distinct()
    )
    active_days = {row[0] for row in result.all() if row[0].weekday() != 6}

    # Count non-Sunday days in the window
    eligible_days = 0
    for i in range(28):
        d = cutoff + timedelta(days=i + 1)
        if d.weekday() != 6:  # Skip Sundays
            eligible_days += 1

    adherence_pct = round(len(active_days) / eligible_days * 100) if eligible_days else 0

    return {
        **progress,
        "tutor_calibration_age": calibration_age,
        "adherence_pct": adherence_pct,
        "active_days_28": len(active_days),
        "eligible_days_28": eligible_days,
    }
