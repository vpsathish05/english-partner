# 08 — Setup

Windows, RTX 4060. Zero to running.

## Prerequisites

| Thing | Check | Notes |
|---|---|---|
| Python 3.12+ | `python --version` | 3.14 is present on this machine |
| uv | `uv --version` | `pip install uv` if missing |
| Ollama | `ollama --version` | Currently downloading |
| ffmpeg | `ffmpeg -version` | Required for audio conversion — **must be on PATH** |
| CUDA-capable GPU | `nvidia-smi` | RTX 4060, 8 GB |
| Neon account | — | Free tier is sufficient |
| Telegram account | — | For @BotFather |

`ffmpeg` is the one people forget. Without it the voice pipeline fails at stage 3. Install via `winget install Gyan.FFmpeg` or download and add to `PATH`, then confirm with `ffmpeg -version` in a **new** terminal.

## 1. Ollama and the model

```bash
ollama pull llama3.1:8b
ollama list                 # confirm it is there
ollama run llama3.1:8b      # smoke test, then /bye
```

Verify it fits in VRAM while loaded:

```bash
nvidia-smi
```

Expect roughly 5 GB used. If it is materially higher, you pulled a larger quantisation — check `ollama list` and pull the `q4_K_M` tag explicitly.

Ollama exposes an OpenAI-compatible endpoint at `http://localhost:11434/v1`, which is what Pydantic AI connects to.

**Do not pull a 14B model.** It will OOM on 8 GB.

## 2. Neon

1. Create a project at [neon.tech](https://neon.tech)
2. From the dashboard, copy **both** connection strings:
   - **Pooled** (contains `-pooler` in the host) → `NEON_DATABASE_URL`
   - **Direct** (no `-pooler`) → `NEON_DIRECT_URL`
3. Convert the scheme for asyncpg: `postgresql://` → `postgresql+asyncpg://`

The two strings are not interchangeable. Pooled connections break Alembic DDL, which produces confusing migration failures.

## 3. Telegram bot

1. Message [@BotFather](https://t.me/BotFather) → `/newbot`
2. Save the token — this is a high-sensitivity secret
3. Find your numeric chat ID: message [@userinfobot](https://t.me/userinfobot)

That chat ID goes into `TELEGRAM_ALLOWED_CHAT_ID`. Without it the bot talks to strangers — see [07-security.md](07-security.md).

## 4. Configure

```bash
copy .env.example .env
```

Fill in:

```ini
TELEGRAM_BOT_TOKEN=123456:ABC-your-real-token
TELEGRAM_ALLOWED_CHAT_ID=987654321

NEON_DATABASE_URL=postgresql+asyncpg://user:pass@ep-x-pooler.region.aws.neon.tech/neondb
NEON_DIRECT_URL=postgresql+asyncpg://user:pass@ep-x.region.aws.neon.tech/neondb

LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama3.1:8b

WHISPER_MODEL=medium
WHISPER_COMPUTE_TYPE=int8
WHISPER_DEVICE=cuda

RETAIN_AUDIO=false
TIMEZONE=Asia/Kolkata
PLAN_START_DATE=2026-08-05
HOURS_TARGET=115
```

Confirm `.env` is gitignored before you commit anything.

## 5. Install and migrate

```bash
uv sync
uv run alembic upgrade head
```

Migrations use `NEON_DIRECT_URL`. If you see connection errors during migration, you have almost certainly given it the pooled string.

## 6. Run

```bash
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or `scripts/start.ps1`, which checks that Ollama is responding before starting.

- Dashboard: <http://127.0.0.1:8000>
- Bot: message it on Telegram

`--host 127.0.0.1` is deliberate. Never `0.0.0.0`.

## 7. Verify the install

Work down this list; each step isolates a different failure.

```
[ ] ollama list shows llama3.1:8b
[ ] nvidia-smi shows ~5 GB when the model is loaded
[ ] ffmpeg -version works in a fresh terminal
[ ] alembic upgrade head completed
[ ] dashboard loads at 127.0.0.1:8000
[ ] bot replies to "hello"
[ ] bot ignores a message from a different Telegram account
[ ] "did 45 minutes unscripted today" creates a session row
[ ] a voice note returns a transcript and a score
[ ] nvidia-smi peak stays under 8 GB during a voice note
```

The eighth item is the security boundary. Borrow a second Telegram account and confirm the bot stays silent.

The tenth is the VRAM check. Watch `nvidia-smi` while a voice note processes; if it approaches 8 GB, drop `WHISPER_MODEL` to `small`.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| CUDA out of memory during a voice note | Whisper and Ollama loaded simultaneously | Confirm the sequencing releases whisper; drop to `WHISPER_MODEL=small` |
| `ffmpeg not found` | Not on PATH | Install and open a **new** terminal |
| First query after idle fails | Neon scaled to zero | Expected — `pool_pre_ping=True` plus one retry handles it |
| Migration hangs or errors oddly | Pooled string used for DDL | Use `NEON_DIRECT_URL` |
| Bot silent to your own messages | Wrong `TELEGRAM_ALLOWED_CHAT_ID` | Re-check with @userinfobot |
| Model emits malformed tool calls | Normal for 8B | Validation retries once; if persistent, try `qwen2.5:7b` |
| Everything scored 3/5 | Few-shot anchors missing from the Assessor prompt | Anchors are what separate signal from noise — see [04](04-agent-design.md) |
| Slow transcription | Running on CPU | Set `WHISPER_DEVICE=cuda`; verify with `nvidia-smi` |

## Cost

| Item | Cost |
|---|---|
| Neon free tier | $0 |
| Ollama, local | $0 |
| faster-whisper, local | $0 |
| **Total** | **$0/month** |

Local inference means no per-token billing and no usage anxiety, which matters for a habit you want to use daily. The tradeoff is model quality — see the honest limits in [04-agent-design.md](04-agent-design.md).
