from aiogram import Bot, Dispatcher, Router
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.types import CallbackQuery, Message

from adobe_disconnect.config import config


def authorized(event: Message | CallbackQuery, allowed: frozenset[int]) -> bool:
    message = event.message if isinstance(event, CallbackQuery) else event
    return bool(
        event.from_user
        and event.from_user.id in allowed
        and message
        and message.chat.type == "private"
    )


def create_bot() -> Bot:
    if not config.BOT_TOKEN:
        raise ValueError("Set BOT_TOKEN before starting the bot")
    session = None
    if config.API_BASE_URL:
        prefix = config.API_BASE_URL
        api = TelegramAPIServer(base=prefix + "{token}/{method}", file=prefix + "{token}/{path}")
        session = AiohttpSession(api=api)
    return Bot(token=config.BOT_TOKEN, session=session)


def create_dispatcher(router: Router) -> Dispatcher:
    users = config.allowed_users()

    def is_operator(event):
        return authorized(event, users)

    router.message.filter(is_operator)
    router.callback_query.filter(is_operator)
    dispatcher = Dispatcher(events_isolation=SimpleEventIsolation())
    dispatcher.include_router(router)
    return dispatcher
