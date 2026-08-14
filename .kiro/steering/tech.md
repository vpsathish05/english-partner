# Tech stack and conventions

## Stack

| Layer | Choice | Notes |
|---|---|---|
| Language | Python 3.14 | |
| Web | FastAPI | Serves the dashboard and hosts the bot in its lifespan |
| Templating | Jinja2 + HTMX + Chart.js | No build step, no node_modules. Both vendored into `static/`. |
| Bot | aiogram 3.30 | Async-native, shares FastAPI's event loop. **Long polling**, not webhooks. |
| Agent | Pydantic AI 2.27 | Typed tools, typed outputs, native async. Result is `.output` not `.data`. |
| LLM | **Ollama, local** | `qwen3.5:9b` via `OllamaModel` from `pydantic_ai.models.ollama` |
| STT | faster-whisper 1.1 | Local, GPU (`medium`, `int8`). Needs nvidia-cublas-cu12 + nvidia-cudnn-cu12. |
| DB | **Local PostgreSQL** | `postgresql+asyncpg://postgres:051098@localhost:5432/englishpartner` |
| ORM | SQLAlchemy 2.0 async | Typed `Mapped[]` style, not legacy `Column()` |
| Migrations | Alembic | Single connection string (local PG, no pooler distinction needed) |
| Config | pydantic-settings | Reads `.env` |
| Package manager | pip (user install) | `python -m pip install <package>` |
| Tests | pytest | |

## Hardware

RTX 4060, **8GB VRAM**. CUDA 13.1 driver.

| Component | VRAM at chosen settings |
|---|---|
| qwen3.5:9b (Ollama) | ~6.5 GB |
| faster-whisper `medium` int8 | ~0.7 GB |
| Headroom | ~0.8 GB |

Rules:
- **Never load a 14B model.** OOMs on 8GB.
- **Never run whisper `large-v3` in float16.** Use `small` or `medium` at `int8`.
- Transcribe first via `asyncio.to_thread()`, then call the LLM. Sequential, not concurrent.
- If VRAM pressure appears, whisper is already at `medium`; next step is `small` or CPU fallback.

## CUDA DLL fix (Windows-specific)

`nvidia-cublas-cu12` and `nvidia-cudnn-cu12` install DLLs to `site-packages/nvidia/*/bin/`.
Windows won't find them unless added to PATH before importing CTranslate2.
This is handled in `app/speech/transcribe.py` at import time via `os.add_dll_directory()`.

## Telegram SSL fix (environment-specific)

Corporate proxy injects a self-signed cert. aiogram's SSL is disabled via:
```python
session._connector_init["ssl"] = False
```
in `app/bot/dispatcher.py`. This only affects connections to `api.telegram.org`.

## Working with qwen3.5:9b — constraints

- **Few, flat tools.** Primitives and Literal enums only. No nested objects.
- **Validate tool arguments** before DB writes. Malformed calls are routine.
- **`_parse_date` returns error string** instead of crashing on bad input.
- **Retry once** on malformed tool call, then fall back to asking the user.
- **Structured output with few-shot anchors** for rubric scoring.
- **Keep context short.** Summarise old turns rather than replaying them.
- **Provider stays pluggable.** `config.llm_provider` can switch to a frontier API.
- **Agent result is `.output`** not `.data` (Pydantic AI 2.27 API).
- **Typing indicator** sent via `ChatAction.TYPING` before all LLM calls.

## Commands

```bash
python -m pip install <package>                                    # install deps
python -m alembic upgrade head                                     # migrate
python scripts/seed_vocab.py                                       # seed 50 vocab terms
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000       # run
python -m pytest tests/                                            # test
ollama pull qwen3.5:9b                                             # model (already done)
```

Dashboard: `http://127.0.0.1:8000`
Bot: `@englishpartner05bot` on Telegram
Repo: `https://github.com/vpsathish05/english-partner`

## Conventions

- **Async everywhere.** No sync DB calls inside handlers. One `AsyncSession` per logical operation.
- **CPU/GPU work in `asyncio.to_thread()`.** Whisper transcription blocks — never run it on the event loop.
- **Repository layer.** Handlers and tools never write raw SQL; go through `app/db/repo.py`.
- **Tools are thin.** Validate, call repo, return a short string. No business logic.
- **Timezone.** Store UTC in the database. Render in `Asia/Kolkata`. Scheduler uses `ZoneInfo("Asia/Kolkata")`.
- **Secrets.** `.env` only, never committed.
- **Bind to 127.0.0.1.** The dashboard has no authentication. Never `0.0.0.0`.
- **Markdown fallback.** Bot sends Markdown first; on parse failure, resends as plain text. LLM output has unmatched markers routinely.
- **Voice notes auto-log.** A voice note creates a `session` row (linked), an `utterance` row, and an `assessment` row automatically. No manual logging needed.
- **Empty transcript guard.** If whisper produces no words, reply with "no speech detected" and return early.
- **Assessment scores parsed from LLM text** via regex, saved only if ≥4 of 6 dimensions found. Source tagged as `ai`.
- **Vocab detection uses word-boundary regex** (`\b`) to avoid false positives like "MSA" matching "Christmas".
- **Drill state in PostgreSQL.** ConversationState table tracks mode (coach/drill), turn_index, traps_pending. Survives restarts.
- **Morning reminder includes contextual tip** targeting the weakest rubric dimension from recent assessments.
- **Adherence excludes Sundays** from both active days and eligible days.
