from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from adobe_disconnect.config import config

session = AiohttpSession(
    api=TelegramAPIServer(
        base=f"{config.API_BASE_URL}{{token}}/{{method}}",
        file=f"{config.API_BASE_URL}{{token}}/{{path}}",
    )
)
bot = Bot(token=config.BOT_TOKEN, session=session)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)
