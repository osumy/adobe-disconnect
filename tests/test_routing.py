import pytest
from aiogram import Router
from aiogram.types import Update

from adobe_disconnect.bot.app import create_bots, create_dispatcher
from adobe_disconnect.bot.handlers import router


@pytest.fixture(autouse=True)
def env(monkeypatch):
    for key in (
        "BOT_PLATFORM",
        "API_BASE_URL",
        "BOT_TOKEN",
        "BALE_API_BASE_URL",
        "TELEGRAM_API_BASE_URL",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake")
    monkeypatch.setenv("TELEGRAM_ALLOWED_USER_IDS", "7")
    monkeypatch.setenv("BALE_BOT_TOKEN", "456:fake")
    monkeypatch.setenv("BALE_ALLOWED_USER_IDS", "8")


def test_default():
    (bot,) = create_bots()
    assert (
        bot.session.api.api_url(bot.token, "getMe") == "https://api.telegram.org/bot123:fake/getMe"
    )
    assert set(router.resolve_used_update_types()) == {"message", "callback_query"}


def test_bale(monkeypatch):
    monkeypatch.setenv("BOT_PLATFORM", "bale")
    (bot,) = create_bots()
    assert (
        bot.session.api.api_url(bot.token, "getUpdates")
        == "https://tapi.bale.ai/bot456:fake/getUpdates"
    )


def test_legacy_config(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")
    monkeypatch.setenv("BOT_TOKEN", "123:legacy")
    monkeypatch.setenv("API_BASE_URL", "https://proxy.example/bot")
    (bot,) = create_bots()
    assert (
        bot.session.api.api_url(bot.token, "getMe") == "https://proxy.example/bot123:legacy/getMe"
    )


async def test_two_bots_isolate_users_and_state(monkeypatch):
    monkeypatch.setenv("BOT_PLATFORM", "both")
    bots = create_bots()
    telegram, bale = bots
    local = Router()
    seen = []

    @local.message()
    async def record(message, bot):
        seen.append((bot.id, message.from_user.id))

    dispatcher = create_dispatcher(local, bots)
    for bot in bots:
        for uid in (7, 8):
            update = Update.model_validate(
                {
                    "update_id": 1,
                    "message": {
                        "message_id": 1,
                        "date": 1,
                        "from": {"id": uid, "is_bot": False, "first_name": "Demo"},
                        "chat": {"type": "private", "id": uid},
                        "text": "hello",
                    },
                }
            )
            await dispatcher.feed_update(bot, update)
    assert seen == [(123, 7), (456, 8)]
    await dispatcher.fsm.get_context(bot=telegram, chat_id=7, user_id=7).set_state("test")
    assert await dispatcher.fsm.get_context(bot=bale, chat_id=7, user_id=7).get_state() is None


def test_missing_bale_token_does_not_reuse_telegram(monkeypatch):
    monkeypatch.setenv("BOT_PLATFORM", "both")
    monkeypatch.delenv("BALE_BOT_TOKEN")
    with pytest.raises(ValueError, match="BALE_BOT_TOKEN"):
        create_bots()
