import asyncio
import logging

from adobe_disconnect.lms import scanner
from adobe_disconnect.recording import worker as recorder
from adobe_disconnect.storage.database import init_db
from adobe_disconnect.telegram.app import create_bot, create_dispatcher
from adobe_disconnect.telegram.handlers import router

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    dp = create_dispatcher(router)
    bot = create_bot()
    await init_db()
    logger.info("Database initialized.")
    scanner.start_scanner()
    logger.info("Scanner started.")
    recorder.start_recorder()
    logger.info("Recorder started.")
    logger.info("Starting bot...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
