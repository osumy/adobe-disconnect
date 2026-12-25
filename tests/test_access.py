import pytest
from aiogram.types import CallbackQuery, Chat, Message, User

from adobe_disconnect.bot.app import allowed_users, authorized


def test_missing_allowlist_fails_closed(monkeypatch):
    monkeypatch.delenv("TELEGRAM_ALLOWED_USER_IDS", raising=False)
    monkeypatch.delenv("ALLOWED_USER_IDS", raising=False)
    with pytest.raises(ValueError):
        allowed_users("telegram")
    monkeypatch.setenv("ALLOWED_USER_IDS", "42, 43")
    assert allowed_users("telegram") == {42, 43}


@pytest.mark.parametrize(
    "kind,user_id,expected", [("private", 42, True), ("group", 42, False), ("private", 44, False)]
)
def test_access(kind, user_id, expected):
    user = User(id=user_id, is_bot=False, first_name="test")
    message = Message(message_id=1, date=1, chat=Chat(id=1, type=kind), from_user=user)
    callback = CallbackQuery(
        id="1", from_user=user, chat_instance="test", message=message, data="test"
    )
    assert authorized(message, {42}) == expected
    assert authorized(callback, {42}) == expected
