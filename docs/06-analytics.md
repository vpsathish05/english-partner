# 06 — Analytics dashboard

Server-rendered Jinja2, HTMX for partial refresh, Chart.js vendored into `static/`. Bound to `127.0.0.1:8000`. No authentication — see [07-security.md](07-security.md).

## Design rule carried from the data model

**Measured signal and judged signal are never mixed in one chart.** AI and tutor assessments are always separate series with visually distinct styling — tutor as a solid line, AI as dashed. No chart averages them.

## Pages

### `/` — Overview

Above the fold, in this order:

1. **The three gating items.** Visa route, tutor booked, real client exposure. Deliberately first, because these outrank practice hours — a UK posting is mostly a commercial and immigration decision, and the app should not let 140 hours of practice obscure an unchecked visa gate.
2. **Hours** against the ~115h target, with current plan week.
3. **28-day adherence**, not a streak. Rest days are designed in and missing one or two does not matter, so a fragile streak counter would misrepresent the plan.
4. **Evidence count**, with an explicit callout when zero.
5. **Tutor calibration age** — days since the last `source='tutor'` assessment. Turns amber past five weeks.

```sql
-- Adherence over the trailing 28 days
SELECT count(*) FROM session
WHERE date >= current_date - interval '28 days';
-- Expectation is 24 (6/week). Displayed as n/24, not as a streak.
```

### `/speech` — Speech metrics

The honest progress page. All deterministic.

- **wpm over time** with a shaded 130-160 comfortable band
- **fillers per minute** — plotted but visually de-emphasised, with a note that native professionals produce several per minute and that over-monitoring increases hesitation
- **pause distribution** as a stacked area of the histogram buckets; the `2000ms+` band shrinking is the signal that matters
- **unfinished sentences per minute**, labelled approximate
- **type-token ratio** — flat over months means vocabulary work is not reaching his speech

If wpm is rising and long pauses are falling, the method is working. That claim rests on arithmetic rather than on model opinion, which is why this page is more trustworthy than the next one.

```sql
SELECT created_at::date AS d, wpm,
       filler_count / (duration_s/60.0) AS fillers_per_min,
       (pause_stats->'histogram'->>'2000+')::int AS long_stalls
FROM utterance
WHERE whisper_model = :current_model   -- comparability
ORDER BY created_at;
```

The `whisper_model` filter matters: switching `small` → `medium` changes transcript fidelity and therefore filler counts. Without the filter a model upgrade looks like a regression.

### `/rubric` — Assessment trend

Six dimensions over time, AI and tutor as separate series.

- Per-dimension small multiples, first vs latest
- A visible divergence indicator when AI and tutor disagree by 2+ on any dimension — that means the local model is miscalibrated and its scores should be discounted
- Banner if no tutor assessment in five weeks

```sql
SELECT date, source, scores
FROM assessment
WHERE source IN ('ai','tutor')
ORDER BY date;
```

### `/drills` — Drill outcomes

The most trustworthy behavioural signal in the app, because it does not depend on the model judging prose quality.

- **Trap avoidance rate over time**, per trap type. Did he volunteer a date? Fill a silence? Bluff an unknowable question? Under-read understated criticism?
- Drills by kind, and which weak dimension each targeted
- Transcript viewer for review with his tutor

Volunteered-commitment avoidance climbing from 0% to 80% is concrete evidence, independent of any rubric score.

```sql
SELECT kind, traps_sprung, created_at FROM drill_run ORDER BY created_at DESC;
```

### `/evidence` — Career evidence

**Must be printable.** Clean print stylesheet, no navigation chrome.

This is the page he takes into a conversation with his manager. Grouped by kind, reverse-chronological, with a summary line: *"Since August: 14 client calls attended, 9 sets of minutes circulated, 3 internal presentations, 2 escalations."*

That sentence is the deliverable. Everything else in the app exists to make it true.

### `/vocab` — Vocabulary

- Due for review today (days 1/3/7/21)
- **Total terms vs `used_for_real` count** — the gap is the honest measure, because recognition is not the goal
- Phrase gaps: "what I couldn't say" and the phrase given, which doubles as a tutor agenda

## Charts

Chart.js, vendored, no CDN — the dashboard must work offline.

| Convention | Rule |
|---|---|
| Tutor series | Solid line, high contrast |
| AI series | Dashed line, muted |
| Measured metrics | Blue family |
| Judged metrics | Amber family |
| Target bands | Shaded background, never a line that competes with data |

Accessibility: never encode meaning in colour alone — line style differs too, and every chart has a text summary beneath it for screen readers. All charts carry `role="img"` with a descriptive `aria-label`.

## HTMX usage

Deliberately minimal. Full page loads for navigation; HTMX only for:

- Toggling a gate checkbox (`hx-post`, swap the badge)
- Marking a vocab term reviewed
- Changing a chart's date window

No HTMX-driven infinite scroll or live polling. The dataset is a few thousand rows over eight months; pagination and streaming would be premature.

## What is deliberately absent

| Not built | Why |
|---|---|
| Streak counter | Punishes designed-in rest days and misrepresents habit research |
| Leaderboards / badges | Single user; gamification is noise |
| Combined "overall score" | Would average measured and judged signal, destroying the distinction the whole design rests on |
| Export to PDF | Browser print on `/evidence` is sufficient |
| Mobile-responsive polish | Telegram is the mobile interface; the dashboard is for sitting down with data |
