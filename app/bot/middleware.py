"""The security boundary.

A Telegram bot is discoverable by username and replies to ANYONE by default.
Without this allowlist a stranger can converse with the coach, read progress
data through agent tools, consume the GPU, and write junk into the database.

Registered before every other middleware, on all routers.
Asserted in tests/test_middleware.py - this is not something to trust by
inspection. See docs/07-security.md.
"""

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.config import get_settings

log = logging.getLogger(__name__)


def _extract_chat_id(event: TelegramObject) -> int | None:
    """Pull the chat id out of whichever event shape this is.

    Returns None when it cannot be determined, which callers must treat as
    a rejection (fail closed).
    """
    if isinstance(event, Message):
        return event.chat.id
    if isinstance(event, CallbackQuery) and event.message is not None:
        return event.message.chat.id
    return None


class AllowlistMiddleware(BaseMiddleware):
    """Drop anything not from the single permitted chat id.

    Drops silently: replying "you are not authorised" confirms the bot is
    live and worth probing.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        allowed = get_settings().telegram_allowed_chat_id
        chat_id = _extract_chat_id(event)

        if chat_id is None:
            log.warning("rejected event with undeterminable chat_id: %s", type(event).__name__)
            return None

        if chat_id != allowed:
            log.warning("rejected chat_id=%s", chat_id)
            return None

        return await handler(event, data)
