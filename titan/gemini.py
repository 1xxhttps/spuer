import asyncio
import httpx
import logging

log = logging.getLogger(__name__)

class Gemini:
    def __init__(self, api_key, model):
        self.api_key = api_key
        self.model = model
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(35.0, connect=10.0))

    async def rewrite(self, source_text):
        if not source_text.strip():
            return ""
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        prompt = (
            "بازنویسی حرفه‌ای فارسی انجام بده. فقط اطلاعات موجود در متن را حفظ کن؛ "
            "هیچ مسابقه، ضریب، زمان، نتیجه یا ادعایی نساز و چیزی را حدس نزن. "
            "لینک تبلیغاتی، کد معرف و امضای تبلیغاتی نامرتبط را حذف کن. "
            "اگر متن مبهم یا ناقص است، دقیقاً عبارت [نیازمند بررسی] را ابتدای خروجی بگذار. "
            "خروجی فقط متن بازنویسی‌شده باشد.\n\nمتن:\n" + source_text[:12000]
        )
        for attempt in range(4):
            try:
                r = await self.client.post(
                    url, params={"key": self.api_key},
                    json={"contents":[{"parts":[{"text":prompt}]}],
                          "generationConfig":{"temperature":0.2,"maxOutputTokens":1200}}
                )
                if r.status_code == 429 or r.status_code >= 500:
                    raise httpx.HTTPStatusError("Gemini temporary service error", request=r.request, response=r)
                r.raise_for_status()
                data = r.json()
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
            except (httpx.HTTPError, KeyError, IndexError, ValueError):
                if attempt == 3:
                    raise
                await asyncio.sleep(min(2 ** attempt, 20))
        raise RuntimeError("Gemini request failed")

    async def close(self):
        await self.client.aclose()
