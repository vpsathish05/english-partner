# 03 — Data model

## The column that matters most

```sql
assessment.source  ENUM('ai', 'tutor', 'self')
```

This is the schema-level enforcement of the app's core principle. A local 8B model and a human tutor are not interchangeable judges of English. Rules:

- Every assessment carries its source.
- The dashboard plots `ai` and `tutor` as **separate series**, never combined.
- No query ever averages across sources.
- If the newest `source='tutor'` row is more than five weeks old, the app says so — because at that point the AI scores have no calibration anchor.

If the two series diverge sharply, that is itself signal: it means either the local model is miscalibrated or the user's self-perception is drifting.

## Entity relationships

```
practitioner (exactly one row)
│
├──< session ─────────────< utterance ──────< assessment
│      date, kind,           transcript,       scores jsonb,
│      minutes, note         wpm, fillers,     source, note
│                            pauses jsonb
│
├──< drill_run
│      kind, persona, transcript jsonb,
│      verdict, weak_dim_targeted, traps_sprung jsonb
│
├──< vocab ──────────< vocab_review
│      term, meaning,     reviewed_on
│      used_for_real
│
├──< evidence
│      date, kind, description
│
├──< gate  (exactly three rows: visa | tutor | exposure)
│      done, note, updated_at
│
├──< phrase_gap
│      couldnt_say, phrase_given, source_session
│
└──< agent_message
       role, content, tool_calls jsonb, persona, created_at
```

## Tables

### `practitioner`
Single row. Profile, timezone (`Asia/Kolkata`), `start_date`, `cefr_baseline`, `hours_target`.

Exists as a table rather than config so the dashboard can compute "week N of the plan" and adherence without hardcoding.

### `session`
One row per practice session.

| Column | Notes |
|---|---|
| `date` | Date, not timestamp — sessions are day-grained |
| `kind` | `solo` \| `tutor` \| `writing` \| `drill` |
| `minutes` | Integer. Feeds the hours total. |
| `note` | Free text, including "what I couldn't say" |
| `source` | `bot` \| `manual` — did the agent log it, or was it backfilled |

### `utterance`
One row per voice note. The deterministic metrics live here because they are facts about the recording, not opinions.

| Column | Type | Notes |
|---|---|---|
| `transcript` | text | From faster-whisper |
| `duration_s` | numeric | |
| `word_count` | int | |
| `wpm` | numeric | Derived, stored for query simplicity |
| `filler_count` | int | Counted against an explicit token list |
| `pause_stats` | jsonb | `{count, mean_ms, p95_ms, longest_ms, histogram}` |
| `unfinished_sentences` | int | Heuristic — see [05](05-voice-pipeline.md) |
| `audio_path` | text, nullable | **Null by default.** Audio is discarded post-transcription unless retention is enabled. |
| `whisper_model` | text | Which model produced this, so metrics stay comparable across model changes |

`whisper_model` matters: switching from `small` to `medium` changes transcript fidelity, which changes filler counts. Without it, a model upgrade looks like a regression in the trendline.

### `assessment`
| Column | Notes |
|---|---|
| `scores` | jsonb: `{structure, answered, grammar, register, pace, commercial}`, each 1-5 |
| `source` | `ai` \| `tutor` \| `self` — see above |
| `note` | The two fixes, quoted |
| `utterance_id` | Nullable — tutor assessments have no recording attached |
| `model` | Nullable. Which LLM produced an `ai` score, for the same comparability reason. |

Scores are `jsonb` rather than six columns because the rubric may gain a dimension, and a schema migration per rubric tweak is friction that discourages improving the rubric.

### `drill_run`
| Column | Notes |
|---|---|
| `kind` | `discovery` \| `escalation` \| `pushback` \| `translate` \| `saying_no` \| `ambiguous_no` \| `dont_know` |
| `persona` | Which client character |
| `weak_dim_targeted` | The dimension the agent chose to target |
| `traps_sprung` | jsonb — which deliberate traps fired and whether he fell for them |
| `verdict` | Structured outcome |

`traps_sprung` is the interesting column. The Client persona sets deliberate traps (accepting a volunteered date then holding him to it; understating a serious complaint). Recording which traps fire and whether he avoided them gives a behavioural signal independent of the LLM's opinion of his prose.

### `vocab` + `vocab_review`
Spaced repetition on days **1, 3, 7, 21** from `added_on`. Next due date is computed from `count(vocab_review)`, not stored — one less thing to keep consistent.

`used_for_real` is a boolean he sets himself. A term is not learned until used with a real person; recognition is not the goal. The dashboard reports `used_for_real` count separately from total count, because the gap between them is the honest measure.

### `evidence`
Date, kind, description. Kinds: client call attended, minutes written, status report, internal presentation, question answered live, escalation handled, demo delivered.

This table is the point of the app from a career perspective. It must be printable — it is what he shows his manager when asking to be considered for client work.

### `gate`
Exactly three rows, keyed `visa` / `tutor` / `exposure`. Boolean plus a note.

Seeded by migration, never created at runtime. The dashboard surfaces these above practice stats, because the review established these outrank practice hours: a UK posting is mostly a commercial and immigration decision.

### `phrase_gap`
"What I couldn't say" → the phrase he was given. Feeds vocabulary and gives the tutor a concrete agenda.

### `agent_message`
Full conversation log with `tool_calls` as jsonb. Two purposes: short-window context for the agent, and auditability — when a local model produces a strange score, you need to see what it was actually asked.

## Indexes

```sql
CREATE INDEX ix_session_date        ON session (date DESC);
CREATE INDEX ix_assessment_src_date ON assessment (source, date DESC);
CREATE INDEX ix_utterance_created   ON utterance (created_at DESC);
CREATE INDEX ix_evidence_date       ON evidence (date DESC);
CREATE INDEX ix_agent_msg_created   ON agent_message (created_at DESC);
```

Every dashboard query is "recent rows, ordered by date, filtered by source." These five cover all of them. The dataset is small — a few thousand rows over eight months — so nothing more elaborate is warranted.

## Storage estimate against the Neon free tier

| Table | Rows in 8 months | Approx |
|---|---|---|
| `session` | ~180 | negligible |
| `utterance` | ~150, ~3 KB transcripts | ~0.5 MB |
| `assessment` | ~200 | negligible |
| `drill_run` | ~100, transcripts | ~2 MB |
| `agent_message` | ~10,000 | ~15 MB |
| **Total** | | **well under 0.5 GB** |

Audio is not stored by default. If retention were enabled, voice notes would dominate everything else — a reason to leave it off.

## Migration policy

Alembic, using the **direct** (non-pooled) Neon connection string. Pooled connections are unreliable for DDL.

The three `gate` rows are seeded in the initial migration. `practitioner` is seeded from `.env` on first run.
