import asyncio
import logging
import os
import signal
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from dotenv import load_dotenv

from titan.config import Settings
from titan.db import Database
from titan.handlers import build_router
from titan.worker import RepostWorker

async def main():
    load_dotenv()
    settings = Settings.from_env()
    Path("data").mkdir(exist_ok=True)
    Path("logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler("logs/titan.log", encoding="utf-8")]
    )
    log = logging.getLogger("titan")
    db = Database(settings.database_path)
    await db.init()
    bot = Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    worker = RepostWorker(bot, db, settings)
    dp.include_router(build_router(settings, db, worker))
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass
    worker_task = asyncio.create_task(worker.run(), name="repost-worker")
    polling_task = asyncio.create_task(
        dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types()),
        name="telegram-polling"
    )
    log.info("TITAN started; Bot API only; no personal-account session.")
    try:
        await stop.wait()
    finally:
        log.info("Shutting down...")
        worker_task.cancel()
        polling_task.cancel()
        await asyncio.gather(worker_task, polling_task, return_exceptions=True)
        await worker.close()
        await bot.session.close()
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())
