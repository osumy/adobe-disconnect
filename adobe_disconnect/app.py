import asyncio
import logging
from functools import partial

from adobe_disconnect.bot.app import create_bots, create_dispatcher
from adobe_disconnect.bot.handlers import router
from adobe_disconnect.config import config
from adobe_disconnect.lms.scanner import scan
from adobe_disconnect.platforms.namasha import Namasha
from adobe_disconnect.recording.control import control
from adobe_disconnect.recording.worker import run_cycle
from adobe_disconnect.storage.database import engine, init_db

logger = logging.getLogger(__name__)


async def periodic(action, interval: int, shutdown: asyncio.Event):
    while not shutdown.is_set():
        try:
            await action()
        except Exception:
            logger.exception("Background job failed")
        try:
            await asyncio.wait_for(shutdown.wait(), interval)
        except TimeoutError:
            pass


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    bots = create_bots()
    dispatcher = create_dispatcher(router, bots)
    await init_db()
    client = None
    if config.NAMASHA_USERNAME and config.NAMASHA_PASSWORD:
        client = Namasha(config.NAMASHA_USERNAME, config.NAMASHA_PASSWORD)
    else:
        logger.info("No Namasha credentials configured, recording locally only")
    shutdown = asyncio.Event()
    scanning = asyncio.create_task(periodic(scan, 7200, shutdown))
    recording = asyncio.create_task(periodic(partial(run_cycle, client), 30, shutdown))
    try:
        await dispatcher.start_polling(*bots)
    finally:
        shutdown.set()
        control.stop()
        scanning.cancel()
        await asyncio.gather(scanning, recording, return_exceptions=True)
        if client:
            client.close()
        await engine.dispose()
