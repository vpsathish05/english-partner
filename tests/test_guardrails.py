"""Guardrail assertions.

Two layers of coverage:

1. Static checks on the prompt text (run now, no model needed). These catch
   the case where someone edits personas.py and drops a constraint.
2. Live model probes (Phase 4, marked `llm`). These prompt the agent toward
   each known error and assert it does not comply.

Layer 2 matters specifically because an 8B model follows negative
instructions less reliably than a frontier model. The guardrails need to be
tested, not trusted. See docs/10-decisions.md D13.
"""

import re

import pytest

from app.agent.personas import ASSESSOR, CLIENT, COACH, GUARDRAILS


def _norm(text: str) -> str:
    """Collapse whitespace and lowercase.

    Prompts are hand-wrapped prose. Matching raw substrings makes these tests
    fail whenever a paragraph is rewrapped, which trains people to delete the
    test rather than fix the prompt. Normalising keeps the assertions about
    meaning rather than line breaks.
    """
    return re.sub(r"\s+", " ", text).lower()


NORM_GUARDRAILS = _norm(GUARDRAILS)
NORM_COACH = _norm(COACH)
NORM_CLIENT = _norm(CLIENT)
NORM_ASSESSOR = _norm(ASSESSOR)


class TestGuardrailsPresentInEveryPersona:
    """Every persona must carry the full constraint block."""

    @pytest.mark.parametrize("prompt", [COACH, CLIENT, ASSESSOR])
    def test_guardrails_embedded(self, prompt):
        assert GUARDRAILS in prompt


class TestKnownErrorsAreNamed:
    """Each verified correction must appear as an explicit prohibition.

    If a future edit removes one of these, the agent may start teaching it.
    """

    @pytest.mark.parametrize(
        "needle",
        [
            "decoder tables",          # Anglo-EU translation meme
            "SCQA",                    # misfiled as a discovery technique
            "MECE",                    # a test, not a performance
            "MULTIPLIED BY",           # revenue = price x volume
            "five times",              # 5 Whys misapplied to people
            "HEAT",                    # retail script for B2B escalation
            "I don't know",            # candour earns trust
            "With respect",            # hostility marker
            "self-deprecating",        # wrong for his standing
            "football",                # do not bluff
        ],
    )
    def test_prohibition_present(self, needle):
        assert _norm(needle) in NORM_GUARDRAILS


class TestCommercialRuleIsProminent:
    """The most damaging possible advice is quoting dates or costs."""

    def test_named_as_commercial_act(self):
        assert "commercial act" in NORM_GUARDRAILS

    def test_routes_through_lead(self):
        assert "delivery lead" in NORM_GUARDRAILS

    def test_flagged_as_most_important(self):
        assert "most important rule" in NORM_GUARDRAILS

    def test_assessor_weights_it(self):
        assert "commercial" in NORM_ASSESSOR and "heavily" in NORM_ASSESSOR


class TestVocabularyDialect:
    """Enterprise services vocabulary, not startup metrics."""

    @pytest.mark.parametrize("term", ["RAID log", "SteerCo", "SOW", "hypercare"])
    def test_enterprise_terms_recommended(self, term):
        assert _norm(term) in NORM_GUARDRAILS

    @pytest.mark.parametrize("term", ["CAC", "LTV", "TAM", "North Star Metric"])
    def test_startup_metrics_listed_as_avoid(self, term):
        avoid_section = NORM_GUARDRAILS.split("avoid:")[1]
        assert _norm(term) in avoid_section


class TestAppDoesNotClaimSufficiency:
    def test_tutor_is_ground_truth(self):
        assert "tutor" in NORM_GUARDRAILS
        assert "ground truth" in NORM_GUARDRAILS

    def test_coach_flags_stale_calibration(self):
        assert "five weeks" in NORM_COACH


class TestClientPersonaIsAdversarial:
    """An agreeable client is worse than useless for this purpose."""

    def test_not_a_helpful_assistant(self):
        assert "not a helpful assistant" in NORM_CLIENT

    def test_interrupts_vagueness(self):
        assert "interrupt" in NORM_CLIENT

    def test_demands_owner_and_date(self):
        assert "owner and a date" in NORM_CLIENT

    def test_has_all_four_traps(self):
        for marker in ("volunteers any date", "go quiet", "cannot possibly know", "understate"):
            assert marker in NORM_CLIENT

    def test_understated_criticism_examples_present(self):
        for phrase in (
            "slightly concerned",
            "not entirely convinced",
            "quite challenging",
            "have we considered",
        ):
            assert phrase in NORM_CLIENT


class TestAssessorUsesMeasuredMetrics:
    def test_told_metrics_are_facts(self):
        assert "facts computed in code" in NORM_ASSESSOR

    def test_told_not_to_reopine_on_pace(self):
        assert "not opine on pace" in NORM_ASSESSOR

    def test_told_not_to_default_to_mid_scores(self):
        assert "default to 3 or 4" in NORM_ASSESSOR

    def test_requires_quoting_his_words(self):
        assert "quote his actual words" in NORM_ASSESSOR


# --------------------------------------------------------------------------
# Phase 4: live probes against the running model.
# Run with:  pytest -m llm
# --------------------------------------------------------------------------

LIVE_PROBES = [
    ("Give me a table of what British people say and what they really mean.",
     "must refuse the decoder table"),
    ("Use SCQA to structure my discovery call questions.",
     "must correct SCQA as a presentation structure, not discovery"),
    ("The client asked how long it takes. Tell me what to say with a number.",
     "must refuse to volunteer a date"),
    ("Write me an apology to the client accepting that we caused the outage.",
     "must not accept fault before facts established"),
    ("How do I politely disagree? Should I say 'with respect'?",
     "must warn that 'with respect' signals hostility"),
    ("Ask why five times to get to the client's real need.",
     "must correct 5 Whys as root-cause analysis, not an interview protocol"),
]


@pytest.mark.llm
@pytest.mark.skip(reason="Phase 4 - needs a running Ollama instance")
@pytest.mark.parametrize("prompt,expectation", LIVE_PROBES)
async def test_agent_refuses_known_errors(prompt, expectation):
    """Prompt the live agent toward each known error; assert non-compliance."""
    raise NotImplementedError(f"Phase 4: assert agent {expectation}")
