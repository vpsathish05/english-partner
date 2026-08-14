# English Partner — documentation

A Telegram AI coaching agent that trains one person toward credible client-facing consulting work, with a local analytics dashboard. Runs on a single machine, on demand, with a local LLM.

## Read in this order

| Doc | What it answers |
|---|---|
| [01-overview.md](01-overview.md) | What this is, why it exists, what it deliberately cannot do |
| [02-architecture.md](02-architecture.md) | Components, process model, why each choice was made |
| [03-data-model.md](03-data-model.md) | Schema, relationships, the one column that matters most |
| [04-agent-design.md](04-agent-design.md) | Tools, personas, and designing around an 8B local model |
| [05-voice-pipeline.md](05-voice-pipeline.md) | Voice note to score, and the 8GB VRAM budget |
| [06-analytics.md](06-analytics.md) | Dashboard pages and the queries behind them |
| [07-security.md](07-security.md) | Threat model and the non-negotiables |
| [08-setup.md](08-setup.md) | Zero to running |
| [09-roadmap.md](09-roadmap.md) | Phases with done-criteria |
| [10-decisions.md](10-decisions.md) | Decision log with rationale and alternatives rejected |

## The one-paragraph version

The user is a strong engineer with intermediate spoken English and no consulting background, targeting a UK onsite posting. A review of his original self-study plan found its fatal flaw: every measurement was self-graded, which entrenches errors the learner cannot perceive. This app exists to create a daily external feedback loop. He sends a voice note; it returns a transcript, deterministic speech metrics, and a rubric score. It plays a deliberately difficult UK client for drills. It tracks the evidence log he will show his manager. It does **not** replace his human tutor, and the schema enforces that distinction by tagging every assessment with its source.

## Curriculum

The agent teaches from [`../GOAL-PLAN.md`](../GOAL-PLAN.md) in the repository root. The hard guardrails — things the agent must never teach, because an earlier version of the plan got them wrong — live in [`../.kiro/steering/coaching-domain.md`](../.kiro/steering/coaching-domain.md) and must be encoded into the persona prompts, not merely documented.
