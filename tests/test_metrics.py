"""Tests for deterministic speech metrics.

These carry the trendline, so they need to be right. No LLM, no DB, no mocks.
"""

from app.speech.metrics import (
    analyse_pauses,
    count_fillers,
    count_unfinished,
    type_token_ratio,
    words_per_minute,
)


class TestWordsPerMinute:
    def test_basic(self):
        assert words_per_minute(140, 60.0) == 140.0

    def test_half_minute(self):
        assert words_per_minute(70, 30.0) == 140.0

    def test_zero_duration_does_not_divide_by_zero(self):
        assert words_per_minute(10, 0.0) == 0.0


class TestFillers:
    def test_counts_genuine_disfluencies(self):
        assert count_fillers("um so uh the thing is er broken") == 3

    def test_counts_phrases(self):
        assert count_fillers("it's you know sort of done") == 2

    def test_excludes_basically_and_actually(self):
        """These are ordinary adverbs, not disfluencies. An earlier version
        of the plan wrongly conflated them."""
        assert count_fillers("basically the system actually works") == 0

    def test_case_insensitive(self):
        assert count_fillers("Um, UH, Er") == 3

    def test_strips_punctuation(self):
        assert count_fillers("um, uh. er!") == 3

    def test_empty(self):
        assert count_fillers("") == 0


class TestPauses:
    def test_needs_two_words(self):
        assert analyse_pauses([(0.0, 0.5)]).count == 0

    def test_ignores_coarticulation_gaps(self):
        # 20ms gaps are normal speech, not pauses.
        ts = [(0.0, 0.50), (0.52, 1.00), (1.02, 1.50)]
        assert analyse_pauses(ts).count == 0

    def test_buckets_correctly(self):
        ts = [
            (0.0, 1.0),
            (1.2, 2.0),   # 200ms  -> 0-300
            (2.5, 3.0),   # 500ms  -> 300-800
            (4.0, 4.5),   # 1000ms -> 800-2000
            (7.0, 7.5),   # 2500ms -> 2000+
        ]
        h = analyse_pauses(ts).histogram
        assert h["0-300"] == 1
        assert h["300-800"] == 1
        assert h["800-2000"] == 1
        assert h["2000+"] == 1

    def test_longest_is_the_max_gap(self):
        ts = [(0.0, 1.0), (1.5, 2.0), (5.0, 5.5)]
        stats = analyse_pauses(ts)
        assert stats.longest_ms == 3000.0
        assert stats.count == 2

    def test_serialises(self):
        ts = [(0.0, 1.0), (1.5, 2.0)]
        d = analyse_pauses(ts).to_dict()
        assert set(d) == {"count", "mean_ms", "p95_ms", "longest_ms", "histogram"}


class TestTypeTokenRatio:
    def test_all_unique(self):
        assert type_token_ratio("the quick brown fox") == 1.0

    def test_repetition_lowers_it(self):
        assert type_token_ratio("the the the the") == 0.25

    def test_case_and_punctuation_normalised(self):
        assert type_token_ratio("The the. THE!") == 1 / 3

    def test_empty(self):
        assert type_token_ratio("") == 0.0


class TestUnfinished:
    def test_detects_trailing_off(self):
        segments = [
            {"text": "So the migration was", "start": 0.0, "end": 2.0},
            {"text": "Anyway we fixed it.", "start": 3.5, "end": 5.0},
        ]
        assert count_unfinished(segments) == 1

    def test_terminated_sentence_is_not_flagged(self):
        segments = [
            {"text": "The migration completed.", "start": 0.0, "end": 2.0},
            {"text": "We verified it.", "start": 3.5, "end": 5.0},
        ]
        assert count_unfinished(segments) == 0

    def test_short_gap_is_not_flagged(self):
        """Unterminated but picked up quickly - a continuation, not a stall."""
        segments = [
            {"text": "The migration was", "start": 0.0, "end": 2.0},
            {"text": "successful.", "start": 2.2, "end": 3.0},
        ]
        assert count_unfinished(segments) == 0

    def test_empty(self):
        assert count_unfinished([]) == 0
