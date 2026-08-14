# 01 — Overview

## The problem

The user is an experienced software engineer in India. Technically strong, delivers reliably. His gap is client-facing capability: intermediate spoken English (hesitates, translates mentally), no consulting experience, no exposure to UK business norms. He wants a UK onsite posting, with a longer-term partner ambition.

He built a self-study plan. A review of it found one flaw that outranked all others:

> Every measurement instrument in the plan was the learner assessing himself.

That fails for a specific reason. The defining characteristic of intermediate proficiency is that the learner's internal model of correct English is itself the broken part. He can fix the errors he perceives — filler words — and will cement the ones he cannot: article use, tense aspect, prepositions, register, sentence stress. The phenomenon is documented as [interlanguage fossilization](https://link.springer.com/article/10.1186/s40862-024-00303-y). Six months of unguided self-review produces a more fluent version of the same mistakes.

## What this app is for

**Closing that loop, daily, at near-zero marginal cost.**

He sends a four-minute voice note from wherever he is. The app returns:

- A transcript
- Deterministic metrics: words per minute, filler density, pause distribution, unfinished sentence count
- A rubric score across six dimensions
- Two specific fixes, quoting his own words

And separately, on request, it becomes a difficult UK client so he can practise discovery calls, escalations, and saying no — against something that interrupts him, refuses vague answers, and sets traps.

## What it deliberately is not

**Not a tutor replacement.** He has two human sessions a week. Those stay. The app supplies volume and trend; the human supplies ground truth. A local 8B model is a weak judge of register and cannot hear that a specific vowel length makes a word ambiguous to a Glaswegian. Any feature that makes dropping the tutor feel reasonable is a regression, and the data model actively resists it — see [03-data-model.md](03-data-model.md).

**Not multi-user.** One whitelisted `chat_id`. No auth system, no tenancy, no roles.

**Not hosted.** Runs when he starts it. No always-on daemon, no cloud bill.

**Not gamified.** Streaks that punish missed days are counterproductive here: rest days are designed in, and the research says [missing one or two days does not impede habit formation](https://www.scientificamerican.com/article/how-to-form-a-habit/). The dashboard reports adherence over a 28-day window rather than a fragile streak.

## The measurement principle

The whole design turns on one distinction:

| | Examples | Trust |
|---|---|---|
| **Measured** | words/minute, filler density, pause histogram, unfinished sentences, hours logged | Deterministic arithmetic. Reliable at any model size. **Carries the trendline.** |
| **Judged** | structure, register, did-he-answer, over-promising | LLM opinion. Directional. Softer from a local 8B model. |

These are never blended in a chart or an average. Speech metrics are the honest progress signal; rubric scores are commentary.

## Honest expectations

**What 8 months at ~1 hour/day produces:** a credible *junior* client-facing consultant. Can run a discovery call, write client-grade docs, present a recommendation, hold composure in an escalation.

**What it does not produce:** "trusted advisor" or partner-readiness. Those require years of real client exposure, client origination, and revenue ownership. Cambridge English puts [~200 guided hours per CEFR level](https://support.cambridgeenglish.org/hc/en-gb/articles/202838506-Guided-learning-hours); his realistic total is 100-140 hours, which is below one level's worth. Expect meaningful partial movement, not a transformation.

**What the app cannot influence at all:** whether his employer has a UK account needing onsite presence, whether he can be billed at a UK rate, and whether he meets the visa salary band. Per gov.uk, the intra-company [Senior or Specialist Worker route](https://www.gov.uk/senior-specialist-worker-visa) requires £52,500+; [Skilled Worker](https://www.gov.uk/skilled-worker-visa) has a £41,700 general threshold plus occupation going rate. *(Rephrased from gov.uk for licensing compliance.)* This is why the app tracks three "gating items" prominently and nags when they are unmet — practice hours are worth little if the posting is mechanically unavailable.

## The failure mode to watch

Building this app is enjoyable engineering work. Speaking imperfect English into a microphone is not. The realistic risk is three months of pleasant refactoring and zero hours of unscripted speech.

Mitigation is structural: **Phase 2 must be in daily use for two weeks before Phase 3 begins.** See [09-roadmap.md](09-roadmap.md). If the `session` table is empty while the architecture is being discussed, the project has failed regardless of code quality.
