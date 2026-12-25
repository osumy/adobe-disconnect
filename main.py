import asyncio
import logging
import scanner
import recorder
from bot import bot, dp
from handlers import router
from database import init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

async def main():
    await init_db()
    logger.info("Database initialized.")
    scanner.start_scanner()
    logger.info("Scanner started.")
    recorder.start_recorder() 
    logger.info("Recorder started.")
    logger.info("Starting bot...")
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())