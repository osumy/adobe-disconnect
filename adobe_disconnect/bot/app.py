"""One polling dispatcher and shared recording queue for Telegram and Bale."""

import os

from aiogram import Bot, Dispatcher, Router
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.types import CallbackQuery, Message

SERVERS = {"telegram": "https://api.telegram.org", "bale": "https://tapi.bale.ai"}


def allowed_users(platform: str) -> frozenset[int]:
    key = f"{platform.upper()}_ALLOWED_USER_IDS"
    raw = os.getenv(key) or (os.getenv("ALLOWED_USER_IDS") if platform == "telegram" else "")
    ids = frozenset(int(v) for v in (raw or "").split(",") if v.strip())
    if not ids or min(ids) <= 0:
        raise ValueError(f"Set {key} to the numeric IDs of trusted operators")
    return ids


def create_bots() -> dict[Bot, frozenset[int]]:
    mode = os.getenv("BOT_PLATFORM", "telegram").strip().lower()
    if mode not in (*SERVERS, "both"):
        raise ValueError("BOT_PLATFORM must be telegram, bale or both")
    bots = {}
    for platform, default_host in SERVERS.items():
        if mode not in (platform, "both"):
            continue
        key = platform.upper()
        token = os.getenv(f"{key}_BOT_TOKEN")
        host = os.getenv(f"{key}_API_BASE_URL") or default_host
        if not token and mode != "both":
            token = os.getenv("BOT_TOKEN")
            legacy = os.getenv("API_BASE_URL")
            if legacy:
                if mode == "telegram" and "bale.ai" in legacy:
                    raise ValueError("Choose BOT_PLATFORM=bale for the legacy Bale endpoint")
                host = legacy
        if not token:
            raise ValueError(f"Set {key}_BOT_TOKEN")
        server = TelegramAPIServer.from_base(host.rstrip("/").removesuffix("/bot"))
        bot = Bot(token=token, session=AiohttpSession(api=server))
        if any(other.id == bot.id for other in bots):
            raise ValueError("Use distinct bot IDs to isolate conversation state")
        bots[bot] = allowed_users(platform)
    return bots


def authorized(event: Message | CallbackQuery, allowed: frozenset[int]) -> bool:
    message = event.message if isinstance(event, CallbackQuery) else event
    return bool(
        event.from_user
        and event.from_user.id in allowed
        and message
        and message.chat.type == "private"
    )


def create_dispatcher(router: Router, bots: dict[Bot, frozenset[int]]) -> Dispatcher:
    def is_operator(event, bot: Bot):
        return authorized(event, bots[bot])

    router.message.filter(is_operator)
    router.callback_query.filter(is_operator)
    dispatcher = Dispatcher(events_isolation=SimpleEventIsolation())
    dispatcher.include_router(router)
    return dispatcher
