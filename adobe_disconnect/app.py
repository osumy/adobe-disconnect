import asyncio
import logging

from adobe_disconnect.bot.app import create_bots, create_dispatcher
from adobe_disconnect.bot.handlers import router
from adobe_disconnect.lms import scanner
from adobe_disconnect.recording import worker as recorder
from adobe_disconnect.storage.database import init_db

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def periodic(action, interval: int):
    while True:
        try:
            await action()
        except Exception:
            logger.exception("%s failed", action.__name__)
        await asyncio.sleep(interval)


async def main():
    bots = create_bots()
    dp = create_dispatcher(router, bots)
    await init_db()
    logger.info("Database initialized.")
    scanning = asyncio.create_task(periodic(scanner.scan, 7200))
    logger.info("Scanner started.")
    recorder.start_recorder()
    logger.info("Recorder started.")
    logger.info("Starting bot...")
    try:
        await dp.start_polling(*bots)
    finally:
        scanning.cancel()
        await asyncio.gather(scanning, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(main())
