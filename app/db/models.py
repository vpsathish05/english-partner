"""SQLAlchemy 2.0 models. See docs/03-data-model.md for rationale.

This layer imports nothing from app.agent, app.bot or app.web so it stays
independently testable.
"""

from datetime import date, datetime
from typing import Any, Literal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

SessionKind = Literal["solo", "tutor", "writing", "drill"]
AssessmentSource = Literal["ai", "tutor", "self"]
GateKey = Literal["visa", "tutor", "exposure"]


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Practitioner(Base, TimestampMixin):
    """Exactly one row. A table rather than config so the dashboard can
    compute 'week N of the plan' without hardcoding."""

    __tablename__ = "practitioner"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    start_date: Mapped[date] = mapped_column(Date)
    hours_target: Mapped[int] = mapped_column(Integer, default=115)
    cefr_baseline: Mapped[str | None] = mapped_column(String(8), nullable=True)


class PracticeSession(Base, TimestampMixin):
    """One practice session. Day-grained, so `date` not `timestamp`."""

    __tablename__ = "session"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    kind: Mapped[str] = mapped_column(String(16))
    minutes: Mapped[int] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(8), default="bot")

    utterances: Mapped[list["Utterance"]] = relationship(back_populates="session")


class Utterance(Base, TimestampMixin):
    """One voice note. Deterministic metrics live here because they are facts
    about the recording, not opinions. See docs/05-voice-pipeline.md."""

    __tablename__ = "utterance"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("session.id"), nullable=True)

    transcript: Mapped[str] = mapped_column(Text)
    duration_s: Mapped[float] = mapped_column(Numeric(8, 2))
    word_count: Mapped[int] = mapped_column(Integer)
    wpm: Mapped[float] = mapped_column(Numeric(6, 2))
    filler_count: Mapped[int] = mapped_column(Integer)
    pause_stats: Mapped[dict[str, Any]] = mapped_column(JSONB)
    unfinished_sentences: Mapped[int] = mapped_column(Integer, default=0)
    type_token_ratio: Mapped[float | None] = mapped_column(Numeric(5, 4), nullable=True)

    audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    """Null by default. Audio is discarded post-transcription - see D11."""

    whisper_model: Mapped[str] = mapped_column(String(24))
    """Which model produced this. Switching small->medium changes transcript
    fidelity and therefore filler counts; without this a model upgrade looks
    like a regression in the trendline."""

    session: Mapped["PracticeSession | None"] = relationship(back_populates="utterances")


class Assessment(Base, TimestampMixin):
    """Rubric scores. `source` is the most important column in the schema -
    see docs/10-decisions.md D7. Never average across sources."""

    __tablename__ = "assessment"

    id: Mapped[int] = mapped_column(primary_key=True)
    utterance_id: Mapped[int | None] = mapped_column(ForeignKey("utterance.id"), nullable=True)
    date: Mapped[date] = mapped_column(Date, index=True)

    scores: Mapped[dict[str, int]] = mapped_column(JSONB)
    """{structure, answered, grammar, register, pace, commercial}, each 1-5.
    jsonb rather than six columns so adding a rubric dimension does not need
    a migration - friction there discourages improving the rubric."""

    source: Mapped[str] = mapped_column(String(8), index=True)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class DrillRun(Base, TimestampMixin):
    """A drill against a Client persona.

    `traps_sprung` is the interesting column: a behavioural signal that does
    not depend on the model judging prose quality, which makes it more
    trustworthy than the rubric given an 8B model.
    """

    __tablename__ = "drill_run"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    persona: Mapped[str] = mapped_column(String(32))
    weak_dim_targeted: Mapped[str | None] = mapped_column(String(24), nullable=True)
    transcript: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    traps_sprung: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    verdict: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)


class Vocab(Base, TimestampMixin):
    """Spaced repetition on days 1/3/7/21. Next-due is computed from the
    review count, not stored - one less thing to keep consistent."""

    __tablename__ = "vocab"

    id: Mapped[int] = mapped_column(primary_key=True)
    term: Mapped[str] = mapped_column(String(120), unique=True)
    meaning: Mapped[str] = mapped_column(Text)
    added_on: Mapped[date] = mapped_column(Date)
    used_for_real: Mapped[bool] = mapped_column(Boolean, default=False)
    """A term is not learned until used with a real person. Recognition is
    not the goal; the gap between total and this is the honest measure."""

    reviews: Mapped[list["VocabReview"]] = relationship(back_populates="vocab")


class VocabReview(Base):
    __tablename__ = "vocab_review"

    id: Mapped[int] = mapped_column(primary_key=True)
    vocab_id: Mapped[int] = mapped_column(ForeignKey("vocab.id"))
    reviewed_on: Mapped[date] = mapped_column(Date)

    vocab: Mapped["Vocab"] = relationship(back_populates="reviews")


class Evidence(Base, TimestampMixin):
    """The table that affects his career directly. Must be printable -
    it is what he shows his manager."""

    __tablename__ = "evidence"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    kind: Mapped[str] = mapped_column(String(48))
    description: Mapped[str] = mapped_column(Text)


class Gate(Base):
    """Exactly three rows, seeded by migration: visa | tutor | exposure.

    Surfaced above practice stats on the dashboard, because these outrank
    practice hours - a UK posting is mostly a commercial and immigration
    decision.
    """

    __tablename__ = "gate"

    key: Mapped[str] = mapped_column(String(16), primary_key=True)
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class PhraseGap(Base, TimestampMixin):
    """'What I couldn't say' -> the phrase given. Feeds vocabulary and gives
    the tutor a concrete agenda."""

    __tablename__ = "phrase_gap"

    id: Mapped[int] = mapped_column(primary_key=True)
    couldnt_say: Mapped[str] = mapped_column(Text)
    phrase_given: Mapped[str | None] = mapped_column(Text, nullable=True)


class AgentMessage(Base, TimestampMixin):
    """Conversation log. Two purposes: short-window context, and audit -
    when a local model produces a strange score you need to see what it was
    actually asked."""

    __tablename__ = "agent_message"

    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    persona: Mapped[str | None] = mapped_column(String(32), nullable=True)
    tool_calls: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)


class ConversationState(Base):
    """Drill state in Postgres, not memory, so a restart mid-drill is
    recoverable. `turn_index` drives trap timing."""

    __tablename__ = "conversation_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    mode: Mapped[str] = mapped_column(String(16), default="coach")
    drill_run_id: Mapped[int | None] = mapped_column(ForeignKey("drill_run.id"), nullable=True)
    persona: Mapped[str | None] = mapped_column(String(32), nullable=True)
    turn_index: Mapped[int] = mapped_column(Integer, default=0)
    traps_pending: Mapped[list[str]] = mapped_column(JSONB, default=list)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
