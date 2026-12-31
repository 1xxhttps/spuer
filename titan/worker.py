import asyncio
import logging
from aiogram.types import FSInputFile
from aiogram.exceptions import TelegramRetryAfter, TelegramNetworkError
from .gemini import Gemini

log = logging.getLogger(__name__)

class RepostWorker:
    def __init__(self, bot, db, settings):
        self.bot, self.db, self.settings = bot, db, settings
        self.gemini = Gemini(settings.gemini_api_key, settings.gemini_model)
        self._lock = asyncio.Lock()

    async def run(self):
        while True:
            try:
                if await self.db.get_setting("auto", "1") != "1":
                    await asyncio.sleep(3)
                    continue
                async with self._lock:
                    job = await self.db.next_job()
                    if job:
                        await self.process(job)
                await asyncio.sleep(1 if job else 3)
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Worker loop recovered from an unexpected error")
                await asyncio.sleep(5)

    async def process(self, job):
        attempts = job["attempts"] + 1
        try:
            if not await self.db.source_enabled(job["source_chat"]):
                await self.db.set_job(job["id"], "failed", "Source disabled or removed", attempts)
                return
            raw = (job["text"] or "").strip()
            if not raw:
                await self.db.set_job(job["id"], "failed", "No text/caption available for safe review", attempts)
                return
            rewritten = await self.gemini.rewrite(raw)
            if not rewritten or "[نیازمند بررسی]" in rewritten:
                await self.db.set_job(job["id"], "failed", "Gemini marked content as needing review", attempts)
                return
            signature = await self.db.get_setting("signature", "")
            hashtags = await self.db.get_setting("hashtags", "")
            final_text = "\n\n".join(x for x in (rewritten, hashtags, signature) if x.strip())
            if len(final_text) > 1024 and job["media_type"]:
                raise ValueError("Caption exceeds Telegram media caption limit")
            destination = await self.db.get_setting("destination", self.settings.default_destination)
            if not destination:
                destination = self.settings.default_destination
            if job["media_type"] == "photo":
                sent = await self.bot.send_photo(destination, job["file_id"], caption=final_text)
            elif job["media_type"] == "video":
                sent = await self.bot.send_video(destination, job["file_id"], caption=final_text)
            else:
                sent = await self.bot.send_message(destination, final_text, disable_web_page_preview=True)
            await self.db.record_published(job, destination, sent.message_id)
            await self.db.set_job(job["id"], "published", None, attempts)
            log.info("Published job id=%s", job["id"])
        except TelegramRetryAfter as e:
            await self.db.set_job(job["id"], "retry", "Telegram rate limit", attempts)
            await asyncio.sleep(min(e.retry_after, 60))
        except (TelegramNetworkError, TimeoutError) as e:
            await self.db.set_job(job["id"], "retry", type(e).__name__, attempts)
            await asyncio.sleep(min(2 ** attempts, 60))
        except Exception as e:
            log.exception("Job failed id=%s", job["id"])
            status = "retry" if attempts < 4 else "failed"
            await self.db.set_job(job["id"], status, type(e).__name__, attempts)
            if status == "retry":
                await asyncio.sleep(min(2 ** attempts, 30))

    async def close(self):
        await self.gemini.close()
