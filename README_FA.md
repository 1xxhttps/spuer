# TITAN AUTO REPOSTER

ربات بازنشر تلگرام مبتنی بر **Telegram Bot API** و Gemini. این پروژه از Telethon استفاده نمی‌کند، وارد حساب شخصی نمی‌شود و هیچ فایل session شخصی نمی‌سازد.

## محدودیت دسترسی کانال‌ها
Bot API فقط پیام کانال‌هایی را به بات تحویل می‌دهد که بات عضو آن‌ها باشد و مجوزهای لازم را داشته باشد. بات را به کانال منبع اضافه کنید (در صورت نیاز ادمین کنید) و در کانال مقصد نیز دسترسی ارسال پیام بدهید. این پروژه راهی برای خواندن کانال‌های فاقد دسترسی بات ندارد.

## نصب روی Ubuntu VPS
```bash
unzip TITAN_AUTO_REPOSTER.zip
cd TITAN_AUTO_REPOSTER
chmod +x install.sh
./install.sh
نصب‌کننده در پایان سرویس را خودش فعال و اجرا می‌کند. برای بررسی:
```bash
sudo systemctl status titan
```
```
نصب‌کننده فقط سه مقدار می‌پرسد: Bot Token، Admin ID و Gemini API Key. مقادیر با ورودی مخفی در `.env` ذخیره می‌شوند و فایل با مجوز 600 محافظت می‌شود.

## مدیریت سرویس
```bash
sudo systemctl status titan
sudo systemctl restart titan
sudo systemctl stop titan
sudo journalctl -u titan -f
tail -f logs/titan.log
```

## پنل
به ربات `/start` بدهید. فقط Admin ID تعیین‌شده اجازه استفاده از پنل را دارد.

## نکات عملی
- بات باید در کانال‌های منبع عضو باشد. افزودن منبع از پنل فقط وقتی موفق می‌شود که `getChat` برای بات قابل دسترسی باشد.
- بات باید در کانال مقصد اجازه ارسال داشته باشد.
- پیام متنی، عکس و ویدئوی دارای کپشن پردازش می‌شوند.
- آلبوم‌ها عمداً رد می‌شوند تا ناقص بازنشر نشوند.
- پیام‌های بدون متن/کپشن و خروجی‌های مبهم Gemini منتشر نمی‌شوند.
- برای جلوگیری از تکرار، شناسه پیام منبع در SQLite یکتا است.
- صف و وضعیت jobها در SQLite پایدار است؛ کارهای queued/retry بعد از راه‌اندازی دوباره قابل بازیابی‌اند.
- این نسخه فایل‌ها را با `file_id` تلگرام بازنشر می‌کند؛ رسانه‌های غیرقابل‌دسترسی یا نامعتبر به‌صورت امن fail می‌شوند.
- پیش از استفاده واقعی، روی کانال آزمایشی تست کنید. Gemini ممکن است متن را اشتباه بازنویسی کند؛ خروجی شرط‌بندی/اطلاعات حساس را حتماً کنترل کنید.

## به‌روزرسانی
```bash
git pull
.venv/bin/pip install -r requirements.txt
sudo systemctl restart titan
```

## پشتیبان‌گیری و بازیابی
```bash
sudo systemctl stop titan
mkdir -p backups
cp data/titan.sqlite3 backups/titan-$(date +%F-%H%M).sqlite3
sudo systemctl start titan
```
برای بازیابی، سرویس را متوقف و نسخه پشتیبان را به `data/titan.sqlite3` برگردانید، سپس سرویس را شروع کنید.

## Termux
در Termux:
```bash
pkg update && pkg install python git
git clone <your-private-or-public-repo>
cd TITAN_AUTO_REPOSTER
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env
python main.py
```
Termux برای اجرای دائمی ۲۴ساعته مناسب تضمینی نیست؛ خاموشی گوشی، محدودیت باتری یا قطع اینترنت می‌تواند سرویس را متوقف کند. VPS توصیه می‌شود.

## امنیت
`.env`، پایگاه داده و لاگ‌ها در Git ثبت نشوند. اگر کلیدی افشا شد، فوراً آن را در ارائه‌دهنده مربوطه باطل و جایگزین کنید.
