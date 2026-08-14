"""Structural self-check. Runs with no dependencies installed.

Confirms the scaffold is complete and that the decisions recorded in docs/
are actually reflected in code — specifically the ones that would silently
cost money, leak data, or OOM the GPU.

    python scripts/verify.py
"""

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
fails: list[str] = []
checks = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global checks
    checks += 1
    if ok:
        print(f"  OK    {label}")
    else:
        print(f"  FAIL  {label}" + (f" - {detail}" if detail else ""))
        fails.append(label)


print("\nFiles")
EXPECTED = [
    "GOAL-PLAN.md", "pyproject.toml", "alembic.ini", ".env.example", ".gitignore",
    "app/main.py", "app/config.py",
    "app/db/models.py", "app/db/engine.py", "app/db/repo.py",
    "app/agent/agent.py", "app/agent/tools.py", "app/agent/personas.py", "app/agent/rubric.py",
    "app/bot/dispatcher.py", "app/bot/middleware.py", "app/bot/handlers.py",
    "app/speech/transcribe.py", "app/speech/metrics.py",
    "app/web/routes.py",
    "migrations/env.py",
    "scripts/start.ps1",
    "tests/test_metrics.py", "tests/test_middleware.py", "tests/test_guardrails.py",
]
for rel in EXPECTED:
    check(rel, (ROOT / rel).exists())

print("\nDocs")
for n in range(1, 11):
    hits = list((ROOT / "docs").glob(f"{n:02d}-*.md"))
    check(f"docs/{n:02d}-*.md", len(hits) == 1)
check("docs/README.md", (ROOT / "docs/README.md").exists())

print("\nSteering")
for name in ("product", "tech", "structure", "coaching-domain"):
    check(f".kiro/steering/{name}.md", (ROOT / f".kiro/steering/{name}.md").exists())

print("\nPython syntax")
for py in sorted(ROOT.glob("app/**/*.py")) + sorted(ROOT.glob("tests/*.py")):
    try:
        ast.parse(py.read_text(encoding="utf-8"))
        check(str(py.relative_to(ROOT)).replace("\\", "/"), True)
    except SyntaxError as e:
        check(str(py.relative_to(ROOT)).replace("\\", "/"), False, f"line {e.lineno}: {e.msg}")

print("\nSecurity invariants")
gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
check("gitignore blocks .env", ".env" in gitignore)
check("gitignore blocks audio/", "audio/" in gitignore)
check("gitignore allows .env.example", "!.env.example" in gitignore)

cfg = (ROOT / "app/config.py").read_text(encoding="utf-8")
check("config refuses 0.0.0.0 bind", "Refusing to bind" in cfg)
check("config defaults host to loopback", 'host: str = "127.0.0.1"' in cfg)
check("config guards whisper VRAM", "exceeds the 8GB VRAM budget" in cfg)
check("audio retention defaults off", "retain_audio: bool = False" in cfg)

mw = (ROOT / "app/bot/middleware.py").read_text(encoding="utf-8")
check("middleware compares allowed chat id", "telegram_allowed_chat_id" in mw)
check("middleware fails closed on unknown id", "chat_id is None" in mw)

print("\nDesign invariants")
models = (ROOT / "app/db/models.py").read_text(encoding="utf-8")
check("assessment.source exists (D7)", 'source: Mapped[str] = mapped_column(String(8), index=True)' in models)
check("utterance records whisper_model", "whisper_model" in models)
check("drill_run records traps_sprung", "traps_sprung" in models)
check("vocab tracks used_for_real", "used_for_real" in models)

metrics = (ROOT / "app/speech/metrics.py").read_text(encoding="utf-8")
check("fillers exclude 'basically'", "basically" not in metrics.split("FILLER_TOKENS")[1].split(")")[0])
check("long-pause threshold defined", "LONG_PAUSE_MS" in metrics)

eng = (ROOT / "app/db/engine.py").read_text(encoding="utf-8")
check("engine sets pool_pre_ping (Neon scale-to-zero)", "pool_pre_ping=True" in eng)
check("engine uses the pooled url", "neon_database_url" in eng)

env = (ROOT / "migrations/env.py").read_text(encoding="utf-8")
check("alembic uses the DIRECT url", "alembic_url" in env)

print(f"\n{checks - len(fails)}/{checks} passed")
if fails:
    print("\nFailures:")
    for f in fails:
        print("  -", f)
    sys.exit(1)
print("Scaffold verified.\n")
