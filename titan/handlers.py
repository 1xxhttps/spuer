import logging
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from .gemini import Gemini

log = logging.getLogger(__name__)

class Form(StatesGroup):
    source = State()
    destination = State()
    signature = State()
    hashtags = State()

def build_router(settings, db, worker):
    router = Router()

    def is_admin(uid):
        return uid == settings.admin_id

    def menu():
        kb = InlineKeyboardBuilder()
        items = [
            ("➕ افزودن کانال مبدأ", "add_source"),
            ("📚 نمایش منابع", "sources"),
            ("🎯 تنظیم کانال مقصد", "destination"),
            ("✍️ تنظیم امضا", "signature"),
            ("#️⃣ تنظیم هشتگ", "hashtags"),
            ("⏯ بازنشر خودکار", "auto"),
            ("📥 پیام‌های در صف", "queue"),
            ("📊 وضعیت ربات", "status"),
            ("🧾 گزارش خطاها", "errors"),
            ("🔌 بررسی اتصال", "check"),
        ]
        for label, data in items:
            kb.button(text=label, callback_data=data)
        kb.adjust(2)
        return kb.as_markup()

    @router.message(CommandStart())
    async def start(message: Message):
        if not is_admin(message.from_user.id):
            return
        await message.answer(
            "سلام. پنل مدیریت TITAN AUTO REPOSTER\n\n"
            "یادآوری: بات فقط پیام کانال‌هایی را می‌بیند که به آن‌ها اضافه شده و دسترسی لازم دارد.",
            reply_markup=menu()
        )

    @router.message(Command("help"))
    async def help_cmd(message: Message):
        if is_admin(message.from_user.id):
            await message.answer("برای مدیریت از /start استفاده کن.")

    @router.channel_post()
    async def channel_post(message: Message):
        if await db.source_enabled(message.chat.id):
            if message.media_group_id:
                log.warning("Skipped album update from chat=%s: album forwarding is not enabled", message.chat.id)
                return
            if message.text or message.caption:
                await db.enqueue(message)

    @router.callback_query()
    async def callbacks(call: CallbackQuery, state: FSMContext):
        if not is_admin(call.from_user.id):
            await call.answer("دسترسی ندارید", show_alert=True)
            return
        data = call.data
        await call.answer()
        if data == "add_source":
            await state.set_state(Form.source)
            await call.message.answer(
                "آیدی عددی کانال یا @username را بفرست.\n"
                "مهم: ابتدا ربات را به کانال اضافه کن و دسترسی دیدن پیام‌ها بده."
            )
        elif data == "sources":
            rows = await db.sources()
            if not rows:
                await call.message.answer("هنوز منبعی ثبت نشده است.")
            for row in rows:
                kb = InlineKeyboardBuilder()
                kb.button(text="فعال/غیرفعال", callback_data=f"toggle:{row['chat_id']}")
                kb.button(text="حذف", callback_data=f"delete:{row['chat_id']}")
                await call.message.answer(
                    f"{row['title']} | {row['chat_id']} | {'فعال' if row['enabled'] else 'غیرفعال'}",
                    reply_markup=kb.as_markup()
                )
        elif data.startswith("toggle:"):
            await db.toggle_source(data.split(":",1)[1])
            await call.message.answer("وضعیت منبع تغییر کرد.")
        elif data.startswith("delete:"):
            await db.delete_source(data.split(":",1)[1])
            await call.message.answer("منبع حذف شد.")
        elif data == "destination":
            await state.set_state(Form.destination)
            await call.message.answer("آیدی عددی یا @username کانال مقصد را بفرست. ربات باید در مقصد ادمین باشد.")
        elif data == "signature":
            await state.set_state(Form.signature)
            await call.message.answer("امضای دلخواه را بفرست. برای حذف، فقط - بفرست.")
        elif data == "hashtags":
            await state.set_state(Form.hashtags)
            await call.message.answer("هشتگ‌ها را بفرست. برای حذف، فقط - بفرست.")
        elif data == "auto":
            current = await db.get_setting("auto", "1")
            await db.set_setting("auto", "0" if current == "1" else "1")
            await call.message.answer("بازنشر خودکار: " + ("فعال" if current != "1" else "غیرفعال"))
        elif data == "queue":
            counts = await db.counts()
            await call.message.answer(f"در صف: {counts['queued'] + counts['retry']}\nمنتشرشده: {counts['published']}\nناموفق: {counts['failed']}")
        elif data == "status":
            counts = await db.counts()
            auto = await db.get_setting("auto", "1")
            await call.message.answer(f"وضعیت: فعال\nبازنشر: {'روشن' if auto == '1' else 'خاموش'}\nصف: {counts['queued'] + counts['retry']}")
        elif data == "errors":
            rows = await db.recent_errors()
            if not rows:
                await call.message.answer("خطای نهایی ثبت نشده است.")
            else:
                text = "\n".join(f"{r['source_chat']} / پیام {r['source_message']}: {r['last_error']}" for r in rows)
                await call.message.answer(text[:3800])
        elif data == "check":
            try:
                me = await call.bot.get_me()
                await call.message.answer(f"اتصال تلگرام برقرار است: @{me.username}")
            except Exception:
                log.exception("Telegram connection test failed")
                await call.message.answer("اتصال تلگرام ناموفق بود.")
            try:
                await worker.gemini.rewrite("سلام")
                await call.message.answer("اتصال Gemini برقرار است.")
            except Exception:
                log.exception("Gemini connection test failed")
                await call.message.answer("اتصال Gemini ناموفق بود.")

    @router.message(Form.source)
    async def add_source(message: Message, state: FSMContext):
        if not is_admin(message.from_user.id):
            return
        value = (message.text or "").strip()
        if not value or len(value) > 100:
            await message.answer("شناسه معتبر نیست.")
            return
        try:
            chat = await message.bot.get_chat(value)
            await db.add_source(chat.id, chat.title or chat.username or str(chat.id))
            await message.answer(f"منبع ثبت شد: {chat.title or chat.id}")
            await state.clear()
        except Exception:
            log.exception("Source registration failed")
            await message.answer("بات نتوانست کانال را پیدا کند. بات را به کانال اضافه کن و دوباره تلاش کن.")

    @router.message(Form.destination)
    async def set_destination(message: Message, state: FSMContext):
        if not is_admin(message.from_user.id):
            return
        value = (message.text or "").strip()
        try:
            chat = await message.bot.get_chat(value)
            await db.set_setting("destination", str(chat.id))
            await message.answer("کانال مقصد ذخیره شد.")
            await state.clear()
        except Exception:
            await message.answer("کانال پیدا نشد یا بات به آن دسترسی ندارد. بات باید در مقصد ادمین باشد.")

    @router.message(Form.signature)
    async def set_signature(message: Message, state: FSMContext):
        if is_admin(message.from_user.id):
            await db.set_setting("signature", "" if message.text.strip() == "-" else message.text[:500])
            await message.answer("امضا ذخیره شد.")
            await state.clear()

    @router.message(Form.hashtags)
    async def set_hashtags(message: Message, state: FSMContext):
        if is_admin(message.from_user.id):
            await db.set_setting("hashtags", "" if message.text.strip() == "-" else message.text[:300])
            await message.answer("هشتگ‌ها ذخیره شد.")
            await state.clear()

    return router
