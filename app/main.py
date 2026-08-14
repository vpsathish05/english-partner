"""FastAPI application. Owns the event loop; the Telegram bot runs on it.

Single process by design - see docs/10-decisions.md D3. Both FastAPI and
aiogram are asyncio-native, so they share one loop cleanly rather than
needing IPC or fighting over a thread.
"""

import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.config import get_settings

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start the bot alongside the web app; cancel it cleanly on shutdown."""
    from app.bot.dispatcher import start_polling

    settings = get_settings()
    log.info(
        "starting: provider=%s model=%s whisper=%s/%s",
        settings.llm_provider,
        settings.ollama_model,
        settings.whisper_model,
        settings.whisper_compute_type,
    )

    bot_task = asyncio.create_task(start_polling(), name="telegram-polling")
    try:
        yield
    finally:
        bot_task.cancel()
        with suppress(asyncio.CancelledError):
            await bot_task
        log.info("bot polling stopped")


def create_app() -> FastAPI:
    app = FastAPI(
        title="English Partner",
        description="Client-facing readiness coach",
        lifespan=lifespan,
        # No public docs: this is a personal local app.
        docs_url=None,
        redoc_url=None,
    )

    from app.web.routes import router as web_router

    app.include_router(web_router)
    app.mount("/static", StaticFiles(directory="app/web/static"), name="static")
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    s = get_settings()
    # host is validated in config.py to reject 0.0.0.0 - the dashboard is
    # unauthenticated. See docs/07-security.md.
    uvicorn.run(app, host=s.host, port=s.port, log_level=s.log_level.lower())
