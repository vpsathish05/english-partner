# 10 — Decision log

Each entry: what was decided, why, and what was rejected. Revisit when a premise changes.

---

## D1 — Telegram as the interface

**Decided:** Telegram bot as the primary interface.

**Why:** Practice must happen wherever he is, with no friction. Voice notes are a first-class Telegram primitive, which makes the core feature — spoken assessment — a natural gesture rather than a workflow. He already has the app open.

**Rejected:** a web app with browser microphone recording (more friction, must be at a computer); WhatsApp (no comparable bot API for this use); a CLI (he would not use it from a car or a terrace, which is where the privacy problem gets solved).

---

## D2 — Long polling, not webhooks

**Decided:** `getUpdates` long polling.

**Why:** Webhooks need a public HTTPS endpoint — domain, TLS, and a tunnel for local development. The app runs on demand on a laptop. Polling needs none of it.

**Rejected:** webhooks with ngrok/cloudflared. Reconsider only if the app moves to a host. The handler layer stays transport-agnostic so this is a config change.

---

## D3 — One process for bot and web

**Decided:** FastAPI owns the loop; aiogram polls as a lifespan task.

**Why:** Two processes would need IPC or a shared queue to see the same state. Single user, on-demand: that complexity buys nothing. Both libraries are asyncio-native, so the common "either the bot works or the API works" failure — which happens when pairing a sync web framework with an async bot — does not arise.

**Rejected:** separate processes; Flask or Django for the web layer.

---

## D4 — Pydantic AI over LangGraph

**Decided:** Pydantic AI.

**Why:** Typed tools and typed structured outputs matter more than usual here, because the model is small and its outputs need constraining. Low learning curve, native async, FastAPI-like ergonomics.

**Rejected:** LangGraph — built for complex stateful multi-agent graphs; this is one agent with swappable personas, so its learning curve buys nothing. CrewAI — organised around multi-agent collaboration, wrong shape. Raw SDK calls — would mean hand-rolling tool validation and retry, which is exactly what the small model makes essential.

---

## D5 — Ollama local, and the honest cost of it

**Decided:** Ollama with Llama 3.1 8B Q4_K_M.

**Why:** $0 marginal cost, which matters for something intended for daily use; no usage anxiety; and his voice plus career data never leave the machine.

**Accepted cost — stated plainly:** an 8B Q4 model is a **weak judge of English register**. It will be softer than a human, inconsistent on nuance, and less reliable at following negative instructions. This is a real limitation, not a footnote.

**Mitigations:** deterministic metrics carry the trendline so the model is not the measurement instrument; tight structured output with few-shot anchors; tool-level validation as the primary guardrail with prompt instructions secondary; provider pluggable via `config.llm_provider` so the monthly assessment can be routed to a frontier API if local scores prove noisy.

**Rejected:** frontier API only (cost, and voice data leaving the machine); 14B models (OOM on 8 GB).

---

## D6 — VRAM sequencing over concurrency

**Decided:** transcribe, release whisper, then call the LLM. Whisper at `medium` int8.

**Why:** 8 GB total. Llama 3.1 8B is ~5.0 GB; whisper `large-v3` in float16 is ~4.5 GB. Together they OOM. Whisper `medium` int8 at ~1.5 GB leaves ~1.5 GB headroom when sequenced.

**Rejected:** whisper on CPU (slower, though a valid fallback); `large-v3` (does not fit); running both concurrently at peak.

**Escalation path:** if VRAM pressure appears, drop whisper to `small` before shrinking the LLM — transcription degrades more gracefully than reasoning.

---

## D7 — `assessment.source` as a schema-level guardrail

**Decided:** every assessment tagged `ai` | `tutor` | `self`; never averaged; always plotted as separate series.

**Why:** This is the whole point of the app expressed as a column. The original plan's fatal flaw was that all measurement was self-graded. If the app quietly becomes the sole judge, we have rebuilt that flaw with better graphics. Separating the sources makes it structurally visible when tutor calibration goes stale, and makes AI/tutor divergence a diagnostic signal rather than hidden noise.

**Rejected:** a single `score` column; a combined "overall score" metric.

---

## D8 — Deterministic metrics carry the trendline

**Decided:** wpm, filler density, pause histogram, unfinished sentences and type-token ratio are computed in code. The LLM only comments.

**Why:** Arithmetic is reliable at any model size. Given D5, the local model cannot be the progress signal. "wpm rising toward 140 while long pauses fall" is a claim that rests on measurement, not opinion — and it is the honest answer to "is this working?"

**Rejected:** asking the LLM to estimate pace or fluency; a single LLM-generated fluency score.

---

## D9 — Jinja2 + HTMX over a SPA

**Decided:** server-rendered, no build step, Chart.js vendored.

**Why:** Six views, one user, local. A toolchain and a second dev server would be overhead for no gain. Vendoring means it works offline and no third-party script executes in a page rendering personal data.

**Rejected:** React/Vite; Streamlit (fights you on layout and print styling, and `/evidence` must print well).

---

## D10 — Run on demand, not hosted

**Decided:** starts when he starts it.

**Why:** No hosting cost, no exposed surface. Architecturally significant too: Neon's free tier is 100 CU-hours per project per month, which at the 0.25 CU floor is ~400 wall-clock hours against a ~730-hour month. A 24/7 connection would exceed the free tier around day 17. On-demand keeps it comfortably inside.

**Cost:** proactive nudges only fire while running. Windows Task Scheduler can launch the app at a set time.

**Rejected:** Fly.io / Railway hosting; a separate always-on scheduler daemon.

---

## D11 — Discard audio by default

**Decided:** transcribe, store the transcript, delete the file. `RETAIN_AUDIO=false`.

**Why:** Recordings of his voice are biometric-adjacent. Transcripts and derived metrics support every feature; audio is only useful for re-listening. Retaining it would also make audio dominate storage against the few megabytes everything else uses.

**Rejected:** keeping all audio; uploading audio to cloud storage.

---

## D12 — No streak counter

**Decided:** 28-day adherence window, not a streak.

**Why:** Rest days are designed into the plan, and the habit research contradicts the folklore — [Lally et al. found missing one or two days does not impede formation](https://www.scientificamerican.com/article/how-to-form-a-habit/). A streak that breaks on a designed rest day, or on an on-call week, creates a quitting trigger. That is the opposite of what this app is for.

**Rejected:** streaks, badges, gamification generally.

---

## D13 — Guardrails are tested, not trusted

**Decided:** `tests/test_guardrails.py` prompts the agent toward each known error in `coaching-domain.md` and asserts non-compliance.

**Why:** Every item in that file is something an earlier version of the plan got wrong, verified against a primary source. If the agent teaches the joke "British say X, mean Y" table, or tells him to quote a client a delivery date, the app is actively harming him. And per D5, an 8B model follows negative instructions less reliably than a frontier model — so the guardrails need assertions, not hope.

**Rejected:** relying on system-prompt instructions alone.

---

## D14 — Flat tool signatures

**Decided:** primitives and `Literal` enums only. `save_assessment` takes six flat integers rather than a nested scores object.

**Why:** 8B models reliably emit `structure=3, answered=2`; they much less reliably emit correct nested JSON. Every schema simplification is a direct reduction in malformed-call rate.

**Rejected:** nested Pydantic models as tool arguments; a single generic `log(kind, payload: dict)` tool.

---

## Open questions

| Question | Decide when |
|---|---|
| Are local rubric scores usable, or too noisy? | After ~10 AI assessments with 2+ tutor assessments to compare against |
| Route monthly assessment to a frontier API? | Only if AI/tutor divergence exceeds 2 points consistently |
| Is `medium` whisper enough, or is `small` needed? | Watch `nvidia-smi` peak during Phase 2 |
| Windows Task Scheduler for the daily nudge? | Phase 5 |
| Is Llama 3.1 8B the right model, or Qwen 2.5 7B? | Compare tool-call malformation rates during Phase 1 |
