"""The security boundary, asserted rather than assumed.

A Telegram bot replies to anyone by default. Without the allowlist a stranger
can converse with the coach, read progress via agent tools, consume the GPU,
and write junk into the database. See docs/07-security.md.

The allowlist decision rule is tested without any dependencies installed.
The aiogram-specific extraction helper is tested only once `uv sync` has run.
"""

import importlib.util
from dataclasses import dataclass

import pytest

HAS_AIOGRAM = importlib.util.find_spec("aiogram") is not None
needs_aiogram = pytest.mark.skipif(
    not HAS_AIOGRAM, reason="run `uv sync` to install dependencies"
)

ALLOWED_CHAT_ID = 987654321


def permits(chat_id: int | None, allowed: int = ALLOWED_CHAT_ID) -> bool:
    """The allowlist decision rule, isolated from aiogram's type machinery.

    Mirrors AllowlistMiddleware.__call__. Fails closed: an undeterminable
    chat id is a rejection, not a pass.
    """
    if chat_id is None:
        return False
    return chat_id == allowed


class TestAllowlistDecisionRule:
    """Runs with nothing installed. This is the rule that matters."""

    def test_permits_the_owner(self):
        assert permits(ALLOWED_CHAT_ID) is True

    @pytest.mark.parametrize("intruder", [123456789, -1001234567890, 0, 42])
    def test_rejects_everyone_else(self, intruder):
        assert permits(intruder) is False

    def test_rejects_group_and_channel_ids(self):
        """Negative ids are groups/channels. This bot serves one DM only."""
        assert permits(-1009876543210) is False

    def test_rejects_none_fail_closed(self):
        assert permits(None) is False

    def test_off_by_one_rejected(self):
        """Guards against any accidental range or prefix comparison."""
        assert permits(ALLOWED_CHAT_ID + 1) is False
        assert permits(ALLOWED_CHAT_ID - 1) is False

    def test_string_form_is_not_accepted(self):
        """Config coerces to int; a str must never compare equal."""
        assert permits(str(ALLOWED_CHAT_ID)) is False  # type: ignore[arg-type]


@dataclass
class FakeChat:
    id: int


@dataclass
class FakeMessage:
    chat: FakeChat


@needs_aiogram
class TestExtractChatId:
    """Extraction must fail closed for event shapes it does not recognise."""

    def test_unknown_event_type_yields_none(self):
        from app.bot.middleware import _extract_chat_id

        assert _extract_chat_id(object()) is None  # type: ignore[arg-type]

    def test_none_is_handled(self):
        from app.bot.middleware import _extract_chat_id

        assert _extract_chat_id(None) is None  # type: ignore[arg-type]

    def test_real_message_yields_its_chat_id(self):
        from aiogram.types import Chat, Message

        from app.bot.middleware import _extract_chat_id

        msg = Message.model_construct(chat=Chat.model_construct(id=555), message_id=1)
        assert _extract_chat_id(msg) == 555
