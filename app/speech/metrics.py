"""Deterministic speech metrics. No LLM involvement.

These carry the trendline. Per docs/10-decisions.md D8, the model is not the
measurement instrument - arithmetic is reliable at any model size, and a
local 8B model is not a dependable judge of fluency.

Pure functions, no DB access.
"""

from dataclasses import dataclass, field

# Genuine disfluencies. Deliberately EXCLUDES "basically" and "actually":
# those are ordinary adverbs, not fillers. An earlier version of the plan
# wrongly conflated them.
FILLER_TOKENS: frozenset[str] = frozenset(
    {"um", "uh", "er", "erm", "ah", "hmm", "mm"}
)
FILLER_PHRASES: tuple[str, ...] = (
    "you know",
    "i mean",
    "sort of",
    "kind of",
)

# Professional speech reference band. His documented problem is hesitation
# and mental translation, so wpm rising toward this band while long pauses
# fall is the clearest evidence the method is working.
COMFORTABLE_WPM = (130, 160)

LONG_PAUSE_MS = 2000
"""A pause this long mid-clause reads as searching for words."""

UNFINISHED_PAUSE_MS = 1200


@dataclass(slots=True)
class PauseStats:
    count: int = 0
    mean_ms: float = 0.0
    p95_ms: float = 0.0
    longest_ms: float = 0.0
    histogram: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "count": self.count,
            "mean_ms": round(self.mean_ms, 1),
            "p95_ms": round(self.p95_ms, 1),
            "longest_ms": round(self.longest_ms, 1),
            "histogram": self.histogram,
        }


@dataclass(slots=True)
class SpeechMetrics:
    duration_s: float
    word_count: int
    wpm: float
    filler_count: int
    fillers_per_min: float
    pause_stats: PauseStats
    unfinished_sentences: int
    type_token_ratio: float


def words_per_minute(word_count: int, duration_s: float) -> float:
    if duration_s <= 0:
        return 0.0
    return word_count / (duration_s / 60.0)


def count_fillers(transcript: str) -> int:
    """Count genuine disfluencies.

    Reported downstream as fillers-per-minute so recordings of different
    lengths compare. Note: this metric is tracked but DE-EMPHASISED in
    replies. Native professionals produce several per minute, and
    over-monitoring increases hesitation by adding load during production.
    It is the easiest thing to measure and therefore the easiest thing to
    over-optimise - Goodhart applies directly.
    """
    lowered = transcript.lower()

    phrase_hits = sum(lowered.count(p) for p in FILLER_PHRASES)
    tokens = (w.strip(".,!?;:\"'") for w in lowered.split())
    token_hits = sum(1 for t in tokens if t in FILLER_TOKENS)

    return phrase_hits + token_hits


def analyse_pauses(word_timestamps: list[tuple[float, float]]) -> PauseStats:
    """Pause distribution from word-level timestamps.

    The distribution matters more than the count. A deliberate 800ms pause
    before a key point reads as authority; a 2500ms stall mid-clause reads as
    searching for words. Same silence, opposite impression.

    Args:
        word_timestamps: (start_s, end_s) per word, in order.
    """
    if len(word_timestamps) < 2:
        return PauseStats()

    gaps_ms = [
        (word_timestamps[i + 1][0] - word_timestamps[i][1]) * 1000
        for i in range(len(word_timestamps) - 1)
    ]
    gaps_ms = [g for g in gaps_ms if g > 50]  # ignore ordinary co-articulation

    if not gaps_ms:
        return PauseStats()

    gaps_ms.sort()
    p95_idx = min(int(len(gaps_ms) * 0.95), len(gaps_ms) - 1)

    buckets = {"0-300": 0, "300-800": 0, "800-2000": 0, "2000+": 0}
    for g in gaps_ms:
        if g < 300:
            buckets["0-300"] += 1
        elif g < 800:
            buckets["300-800"] += 1
        elif g < LONG_PAUSE_MS:
            buckets["800-2000"] += 1
        else:
            buckets["2000+"] += 1

    return PauseStats(
        count=len(gaps_ms),
        mean_ms=sum(gaps_ms) / len(gaps_ms),
        p95_ms=gaps_ms[p95_idx],
        longest_ms=gaps_ms[-1],
        histogram=buckets,
    )


def type_token_ratio(transcript: str) -> float:
    """Unique words / total words. Crude vocabulary-range proxy.

    Low and flat over months suggests he is reaching for the same limited
    set - actionable, because it means vocabulary work is not transferring
    into speech.
    """
    words = [w.strip(".,!?;:\"'").lower() for w in transcript.split()]
    words = [w for w in words if w]
    if not words:
        return 0.0
    return len(set(words)) / len(words)


def count_unfinished(segments: list[dict]) -> int:
    """Heuristic: segment ends without terminal punctuation, then a pause
    over UNFINISHED_PAUSE_MS.

    Trailing off is a stronger non-fluency marker than fillers. Flagged as
    APPROXIMATE in the UI: this is a heuristic over ASR output, and Whisper's
    punctuation is itself inferred rather than observed.
    """
    unfinished = 0
    for i, seg in enumerate(segments[:-1]):
        text = (seg.get("text") or "").strip()
        if not text or text[-1] in ".!?":
            continue
        gap_ms = (segments[i + 1].get("start", 0) - seg.get("end", 0)) * 1000
        if gap_ms > UNFINISHED_PAUSE_MS:
            unfinished += 1
    return unfinished
