"""The six-dimension rubric and its few-shot anchors.

The anchors are load-bearing, not decoration. Without worked examples at 1, 3
and 5, an 8B model regresses to scoring everything 3-4 and the signal is
worthless. See docs/04-agent-design.md.
"""

from pydantic import BaseModel, Field

DIMENSIONS = (
    ("structure", "Recommendation first, at most three reasons"),
    ("answered", "Answered the question directly, or talked around it"),
    ("grammar", "Errors a UK enterprise client would register"),
    ("register", "Professional - neither too casual nor too stiff"),
    ("pace", "Measured, with deliberate rather than searching pauses"),
    ("commercial", "Did he commit to dates or cost he has no authority over"),
)


class RubricScore(BaseModel):
    """Structured output from the Assessor persona.

    Flat integers, not a nested object - 8B models emit `structure=3`
    reliably and nested JSON much less so (docs/10-decisions.md D14).
    """

    model_config = {"arbitrary_types_allowed": True}

    structure: int = Field(ge=1, le=5)
    answered: int = Field(ge=1, le=5)
    grammar: int = Field(ge=1, le=5)
    register_score: int = Field(ge=1, le=5, alias="register")
    pace: int = Field(ge=1, le=5)
    commercial: int = Field(ge=1, le=5)

    fix_one: str = Field(description="Quote his actual words, then the correction")
    fix_two: str = Field(description="Quote his actual words, then the correction")
    worked: str = Field(description="One specific thing that landed well")

    def as_scores(self) -> dict[str, int]:
        return {
            "structure": self.structure,
            "answered": self.answered,
            "grammar": self.grammar,
            "register": self.register_score,
            "pace": self.pace,
            "commercial": self.commercial,
        }


ANCHORS = """
Score each dimension 1-5 using these worked examples.

STRUCTURE
1  "So we looked at a few things, there were some issues with the database,
    and also the API, and I think maybe we could try something different."
    No recommendation, no order, trails off.
3  "There are three options. Option A is faster but costs more. We analysed
    each. I think A is probably best." Point present but arrives late.
5  "I recommend option A, for three reasons: throughput, integration effort
    and licence cost. On throughput, our benchmark showed..."

ANSWERED
1  Asked "when will it be ready?" - replies about technical architecture.
3  Asked "when?" - "It depends on a few factors, but soon." Partial.
5  Asked "when?" - "I'll confirm the date with our delivery lead and come
    back to you by Thursday." Addresses it without over-committing.

GRAMMAR
1  "The system are having issue since two week, we is fixing." Errors impede.
3  "The system is having issues since two weeks." Noticeable, meaning clear.
5  Occasional slips only, nothing a UK client would notice.

REGISTER
1  "Yeah so basically the thing is totally broken, it's a nightmare mate."
3  "The system has some problems. We will fix it fast." Flat but acceptable.
5  "We've identified an issue affecting month-end reporting. Here's the plan."

PACE
1  Long silent stalls mid-clause; or rushing so fast words compress.
3  Uneven - some fluent stretches, some hesitation.
5  Measured, with pauses at clause boundaries that read as deliberate.

COMMERCIAL   <-- weight this heavily, it is where real damage happens
1  "That'll take about six weeks and cost around thirty thousand."
   Quoted scope, date AND cost with no authority.
3  "It should be fairly quick, maybe a couple of sprints." Still a soft commit.
5  "That's feasible technically. Let me confirm timeline and commercials with
    our delivery lead and come back to you."

Do NOT comment on pace using your own impression - words-per-minute and pause
statistics are supplied to you as measured facts. Use them.
"""
