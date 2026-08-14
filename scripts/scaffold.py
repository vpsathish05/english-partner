"""One-shot scaffolder for package inits and Phase-1 stub modules.

Run once from the repo root:  python scripts/scaffold.py
Safe to re-run: it never overwrites an existing file.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INITS = {
    "app/__init__.py": '"""Kaval - client-facing readiness coach."""\n',
    "app/db/__init__.py": "",
    "app/agent/__init__.py": "",
    "app/bot/__init__.py": "",
    "app/speech/__init__.py": "",
    "app/web/__init__.py": "",
    "tests/__init__.py": "",
}

STUBS = {
    "app/db/repo.py": '''"""All database queries. Nothing above this layer writes SQL.

Phase 1 implements: create_session, get_progress, add_evidence, get_gates.
See docs/09-roadmap.md.
"""

from app.db.models import Evidence, Gate, PracticeSession  # noqa: F401


# TODO(phase1): async def create_session(db, *, date, kind, minutes, note) -> int
# TODO(phase1): async def get_progress(db, window_days: int) -> dict
# TODO(phase1): async def add_evidence(db, *, date, kind, description) -> int
# TODO(phase1): async def get_gates(db) -> list[Gate]
# TODO(phase2): async def save_utterance(db, metrics, transcript, model) -> int
# TODO(phase2): async def save_assessment(db, scores, source, model, note) -> int
# TODO(phase4): async def weakest_dimension(db) -> str
''',
    "app/agent/agent.py": '''"""Pydantic AI agent wired to Ollama.

Provider is pluggable via settings.llm_provider so the monthly assessment can
be routed to a frontier API if local scores prove noisy (docs D5).
"""

# TODO(phase1): build_agent() -> Agent, using OpenAIModel against
#   settings.ollama_base_url with settings.ollama_model.
# TODO(phase1): register tools from app.agent.tools
# TODO(phase1): retry-once-on-malformed-tool-call wrapper - routine with 8B
# TODO(phase4): persona switching driven by ConversationState
''',
    "app/agent/tools.py": '''"""Agent tools. Thin: validate, call repo, return a short result.

Flat signatures only - primitives and Literal enums. 8B models fumble nested
schemas (docs/10-decisions.md D14).
"""

# TODO(phase1): log_session, get_progress, log_evidence
# TODO(phase2): save_assessment (six flat ints, not a nested object)
# TODO(phase3): add_vocab, mark_vocab_used, due_vocab, log_phrase_gap
# TODO(phase4): weakest_dimension, update_gate
''',
    "app/bot/dispatcher.py": '''"""aiogram setup and long polling.

Long polling, not webhooks - no public HTTPS endpoint needed (docs D2).
AllowlistMiddleware must be registered FIRST, on every router.
"""

# TODO(phase1): build Bot + Dispatcher, register AllowlistMiddleware on
#   dp.message and dp.callback_query, include handlers router,
#   then `await dp.start_polling(bot)`.
''',
    "app/bot/handlers.py": '''"""Telegram handlers. Never touch the DB directly - go through the agent."""

# TODO(phase1): text handler -> agent
# TODO(phase2): voice handler -> speech pipeline -> assessor
# TODO(phase4): /drill command
''',
    "app/speech/transcribe.py": '''"""faster-whisper with explicit VRAM sequencing.

8GB budget: Llama 3.1 8B is ~5.0GB, whisper medium/int8 ~1.5GB. Load,
transcribe, RELEASE, then call the LLM. Never hold both at peak.
See docs/05-voice-pipeline.md.
"""

# TODO(phase2): _load_whisper() / _release_whisper()
# TODO(phase2): async def transcribe(path) -> Transcript, releasing in `finally`
# TODO(phase2): ffmpeg conversion to 16kHz mono wav (ffmpeg must be on PATH)
''',
    "app/web/routes.py": '''"""Dashboard routes. Read-only except gate toggles and vocab reviews.

Never mixes ai and tutor assessment series in one chart (docs D7).
"""

# TODO(phase3): / overview - gates FIRST, then hours, 28-day adherence,
#   evidence count, tutor calibration age
# TODO(phase3): /speech  - deterministic trendline, filtered by whisper_model
# TODO(phase3): /rubric  - six dims, ai vs tutor as separate series
# TODO(phase3): /evidence - printable
# TODO(phase3): /vocab   - due today, total vs used_for_real
# TODO(phase4): /drills  - trap avoidance rate over time
''',
}


def main() -> None:
    created, skipped = [], []
    for rel, body in {**INITS, **STUBS}.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            skipped.append(rel)
            continue
        path.write_text(body, encoding="utf-8")
        created.append(rel)

    for rel in ("app/web/templates", "app/web/static", "migrations/versions"):
        (ROOT / rel).mkdir(parents=True, exist_ok=True)
        keep = ROOT / rel / ".gitkeep"
        if not keep.exists():
            keep.touch()

    print(f"created {len(created)} file(s)")
    for c in created:
        print("  +", c)
    if skipped:
        print(f"skipped {len(skipped)} existing")


if __name__ == "__main__":
    main()
