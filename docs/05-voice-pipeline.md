# 05 — Voice pipeline

This is the feature that justifies the project. Everything else is a logging app with charts.

## The VRAM budget — read this before changing models

RTX 4060, **8 GB VRAM**. Both faster-whisper and Ollama want the GPU.

| Configuration | VRAM | Verdict |
|---|---|---|
| Llama 3.1 8B Q4_K_M | ~5.0 GB | |
| + whisper `large-v3` float16 | ~4.5 GB | **9.5 GB — OOM** |
| + whisper `medium` int8 | ~1.5 GB | 6.5 GB — fits with headroom |
| + whisper `small` int8 | ~0.9 GB | 5.9 GB — comfortable fallback |

Chosen configuration: **Llama 3.1 8B Q4_K_M + faster-whisper `medium` int8**, sequenced.

Rules:
- Never load a 14B model. It OOMs.
- Never run `large-v3` in float16 alongside Ollama.
- **Transcribe first, release the whisper model, then call the LLM.** Do not hold both at peak.
- Under pressure, shrink whisper before shrinking the LLM — transcription degrades more gracefully than reasoning.

```python
# app/speech/transcribe.py — sequencing, not concurrency
async def transcribe(path: Path) -> Transcript:
    model = _load_whisper()          # ~1.5 GB
    try:
        segments, info = model.transcribe(str(path), word_timestamps=True)
        return _to_transcript(segments, info)
    finally:
        _release_whisper()           # free before the LLM call
```

## Stages

```
1. Telegram voice message (.oga, opus codec)
2. Download to temp
3. ffmpeg → 16 kHz mono wav          # whisper's expected input
4. faster-whisper int8 → transcript + word-level timestamps
5. release whisper from VRAM
6. deterministic metrics             ← the reliable signal
7. Assessor persona → rubric         ← commentary
8. persist utterance + assessment(source='ai')
9. reply
10. delete audio unless retention enabled
```

`ffmpeg` must be on `PATH`. Word timestamps are required — the pause analysis depends on them.

## Deterministic metrics

Computed in code, not by the model. These carry the trendline.

### Words per minute
`word_count / (duration_s / 60)`

Reference points for professional speech: roughly 130-160 wpm is comfortable; under 110 suggests hesitation; over 190 suggests rushing. His documented problem is hesitation and mental translation, so **wpm rising toward 140 with pause count falling is the single clearest evidence the method is working.**

### Filler density
Counted against an explicit token list — `um`, `uh`, `er`, `ah`, `you know`, `I mean`, `like` (only as a discourse marker), `sort of`, `kind of`.

Reported as **fillers per minute**, not a raw count, so recordings of different lengths compare.

Deliberately **not** counted: `basically`, `actually`. These are ordinary adverbs, not disfluencies, and the earlier plan wrongly conflated them.

Important framing, carried into the reply text: native professionals produce several fillers per minute. Over-monitoring them increases hesitation, because it adds cognitive load during production. This metric is tracked but **de-emphasised** in the reply — it is the easiest thing to measure and therefore the easiest thing to over-optimise. Goodhart's law applies directly.

### Pause statistics
From gaps between word timestamps.

```json
{
  "count": 14,
  "mean_ms": 420,
  "p95_ms": 1800,
  "longest_ms": 3200,
  "histogram": {"0-300": 8, "300-800": 4, "800-2000": 1, "2000+": 1}
}
```

The distribution matters more than the count. A deliberate 800 ms pause before a key point reads as authority. A 2500 ms stall mid-clause reads as a search for words. Same silence, opposite impression — so **long pauses at clause boundaries are fine; long pauses mid-clause are the problem.** The histogram plus word positions distinguishes them.

### Unfinished sentences
Heuristic: a segment ending without terminal punctuation, followed by a pause over 1200 ms and then a new grammatical subject. Trailing off is a stronger marker of non-fluency than fillers are.

Flagged as **approximate** in the UI. It is a heuristic over ASR output, not ground truth, and Whisper's punctuation is itself inferred.

### Type-token ratio
Unique words / total words. A crude vocabulary-range proxy. Low and flat over months suggests he is reaching for the same limited set — which is actionable, because it means the vocabulary work is not transferring into speech.

## Known limitations — state these honestly in the UI

| Limitation | Consequence |
|---|---|
| **Whisper normalises pronunciation.** It outputs its best guess at intended English. | Mispronunciations are silently corrected away. The transcript **cannot** be used to assess pronunciation or accent intelligibility. Only a human can do that. |
| ASR punctuation is inferred | Sentence-boundary metrics are approximate |
| No prosody analysis | Sentence stress and intonation — both central to sounding credible — are invisible to this pipeline |
| No speaker-perception model | Cannot tell whether a Glaswegian would find a given word ambiguous |

These limitations are precisely why the two weekly tutor sessions remain non-negotiable. The pipeline measures **fluency mechanics**. It cannot measure **intelligibility** or **prosody**, and those are a large part of what makes someone sound credible on a UK client call.

## Reply format

Short, specific, quoting his own words.

```
4:12 · 138 wpm · 2.1 fillers/min · 3 stalls over 2s

Structure     3/5
Answered it   2/5
Grammar       4/5
Register      3/5
Pace          4/5
Commercial    2/5   ← you gave a date

Fix 1: You said "it should be done by next week sometime."
       Never volunteer a date. Say "I'll confirm the timeline
       with our delivery lead and come back to you."

Fix 2: You opened with the technical detail. Lead with the
       recommendation, then the reasons.

Worked: "Can I check my understanding of the constraint?" —
        good, that is a discovery move.
```

The header line is measured fact. The rubric block is model opinion. The visual separation is deliberate and should survive into the dashboard.

## Audio retention

**Default: discard after transcription.** `utterance.audio_path` is null.

Recordings of his voice are biometric-adjacent. The transcript and derived metrics support every feature in the app; the audio itself is only useful for re-listening. If retention is enabled via config, files go to a gitignored local directory — never to cloud storage, and never to Neon. Enabling it would also make audio dominate storage, unlike the few megabytes everything else consumes.
