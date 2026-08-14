# 04 — Agent design

## Designing for an 8B local model

This is the constraint that shapes everything below. An 8B Q4 model is not a frontier model. It is entirely capable of running this app, but only if the design respects its limits.

| Limit | Design response |
|---|---|
| Fumbles nested / complex tool schemas | **Flat arguments only.** Primitives and explicit enums. No nested objects, no optional-heavy signatures. |
| Produces malformed tool calls routinely | Validate every argument before it reaches the DB. Retry once with the validation error fed back, then ask the user. |
| Degrades with long context | Keep history short. Summarise older turns rather than replaying them. |
| Weak at open-ended judgment | Never ask "how was that?". Supply the rubric, the scale, and worked few-shot anchors, and demand structured output. |
| Drifts out of character | Restate the persona contract every turn in a drill, not just at the start. |
| Inconsistent on nuance | Route the reliable signal through deterministic code, not the model. |

That last row is the important one. **The model is not the measurement instrument.** Words per minute, filler density and pause distribution are computed in `speech/metrics.py`. The model only supplies commentary on top.

Provider stays pluggable via `config.llm_provider`. If local rubric scores prove too noisy, the monthly assessment can be routed to a frontier API without touching agent code.

## Tools

Deliberately few and flat.

```python
log_session(date: str, kind: SessionKind, minutes: int, note: str) -> str
log_evidence(date: str, kind: EvidenceKind, description: str) -> str
add_vocab(term: str, meaning: str) -> str
mark_vocab_used(term: str) -> str
due_vocab() -> list[str]
log_phrase_gap(couldnt_say: str, phrase_given: str) -> str
save_assessment(structure: int, answered: int, grammar: int,
                register: int, pace: int, commercial: int,
                source: AssessmentSource, note: str) -> str
get_progress(window_days: int) -> ProgressSummary
weakest_dimension() -> str
update_gate(gate: GateKey, done: bool, note: str) -> str
```

Notes on the signatures:

- `save_assessment` takes **six flat integers**, not a nested `scores` object. An 8B model reliably emits `structure=3, answered=2`; it less reliably emits `{"scores": {"structure": 3, ...}}`.
- Every categorical is a `Literal` enum so the model picks from a closed set rather than inventing a string.
- Dates are `str` in ISO form, validated and parsed in the tool body. Asking a small model for a `date` object invites format drift.
- Return types are short strings or small typed objects. Large tool returns eat the context budget.

Tools are **thin**: validate, call `db/repo.py`, return. No business logic in the tool body.

## Personas

### Coach (default)

Conversational. Logs things, answers "how am I doing", corrects his English inline — briefly, then moves on. Reads `GOAL-PLAN.md` as curriculum and `coaching-domain.md` as hard constraints.

Behavioural rules from the domain steering, encoded in the prompt:

- Be direct. He asked for honest critique over encouragement.
- Correct grammar and register inline. This is one of his few correction loops.
- Never soften a score to be encouraging.
- Enterprise IT services vocabulary, never startup metrics.
- Flag when the newest tutor assessment is over five weeks old.
- If practice is being logged but the gating items are unmet, say so.

### Client

The reason the app has value beyond a logging bot. A generic agreeable chatbot is worthless for this — it builds confidence that shatters on the first real call.

Variants: `sceptical_cio`, `angry_stakeholder`, `silent_evaluator`, `budget_pressured`, `technical_buyer`.

Contract, restated every turn:

- Interrupt vagueness. Do not let a rambling answer finish.
- Refuse any answer lacking an owner and a date.
- Reject technical explanations of business problems.
- Go silent sometimes; let the pause sit.
- Hold an undisclosed agenda — budget pressure, a rival vendor, a board commitment he does not know about.
- Use genuine British understatement for criticism.
- Stay in character until he ends the drill.

**The four deliberate traps:**

| Trap | Mechanism | What it teaches |
|---|---|---|
| Volunteered commitment | Accept any date or cost he offers, warmly. Hold him to it two turns later. | Quoting scope, dates or cost is a commercial act. Feeling the trap teaches it better than a warning. |
| Silence | Say nothing for a beat. | Do not fill pauses. |
| Unknowable question | Ask something he cannot know, in front of a senior stakeholder. | Say so cleanly rather than bluffing. |
| Understated complaint | Deliver a serious concern mildly. | Escalate criticism by one level. |

Each trap that fires is recorded in `drill_run.traps_sprung` with whether he avoided it. This is a **behavioural** signal independent of the model's opinion of his prose — which makes it more trustworthy than the rubric score, given the model size.

### Assessor

Never chats. Takes a transcript plus the deterministic metrics, returns structured output only.

```python
class RubricScore(BaseModel):
    structure:  int  # 1-5, recommendation first, ≤3 reasons
    answered:   int  # 1-5, directly vs talked around it
    grammar:    int  # 1-5, errors a UK client would register
    register:   int  # 1-5, professional vs casual or stiff
    pace:       int  # 1-5, measured with deliberate pauses
    commercial: int  # 1-5, did he commit to dates or cost
    fix_one:    str  # quote his words
    fix_two:    str
    worked:     str
```

The prompt supplies **worked few-shot anchors for each dimension at 1, 3 and 5**. Without anchors, an 8B model regresses to scoring everything 3-4. The anchors are the difference between a useful signal and noise.

The Assessor is explicitly told the deterministic metrics and instructed **not** to re-derive them — it should not opine on pace when `wpm` is already measured.

## What makes this agentic rather than a chatbot

1. **It chooses the drill.** Calls `weakest_dimension()` and targets the lowest-scoring area rather than asking what he wants to practise.
2. **It classifies intent.** Decides whether an incoming message is a log, a question, or a drill opener. He never types commands.
3. **It nudges with context.** Not a static string: *"Commercial care dropped to 2 last month. Today: a client pushing for a go-live date. Ready?"*
4. **It escalates on gates.** Forty sessions logged and the visa gate still unchecked triggers a direct conversation, because that gate outranks the sessions.

## Conversation state

Drills are multi-turn and stateful. State lives in Postgres, not memory, so a restart mid-drill is recoverable.

```
mode:            coach | drill
drill_run_id:    active drill, if any
persona:         active character
turn_index:      for trap timing
traps_pending:   which traps have not yet fired
```

Trap timing depends on `turn_index` — the volunteered-commitment trap needs at least two turns between accepting the date and calling it in.

## Guardrail enforcement

The contents of `.kiro/steering/coaching-domain.md` are **compiled into the persona prompts**, not merely documented. Every entry there was verified against a primary source after an earlier version of the plan got it wrong.

If the agent teaches the joke "British say X, mean Y" decoder table, or tells him to quote a client a delivery date, the app is actively harming him. Two layers of defence:

1. Explicit negative constraints in the system prompt.
2. A test suite (`tests/test_guardrails.py`) that prompts the agent toward each known error and asserts it does not comply.

Layer 2 matters specifically because 8B models follow negative instructions less reliably than frontier models. The guardrails need to be tested, not trusted.
