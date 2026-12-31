#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ $EUID -eq 0 ]]; then
  echo "برای نصب با کاربر عادی اجرا کن؛ اسکریپت فقط هنگام نصب سرویس sudo می‌زند."
  exit 1
fi
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
mkdir -p data logs
if [[ ! -f .env ]]; then
  read -rsp "Telegram Bot Token: " BOT_TOKEN; echo
  read -rp "Admin numeric Telegram ID: " ADMIN_ID
  read -rsp "Gemini API Key: " GEMINI_API_KEY; echo
  umask 077
  cat > .env <<EOF
BOT_TOKEN=${BOT_TOKEN}
ADMIN_ID=${ADMIN_ID}
GEMINI_API_KEY=${GEMINI_API_KEY}
GEMINI_MODEL=gemini-2.0-flash
DATABASE_PATH=data/titan.sqlite3
DEFAULT_DESTINATION=@xh1xbet
LOG_LEVEL=INFO
EOF
  chmod 600 .env
  unset BOT_TOKEN GEMINI_API_KEY
fi
cp deploy/titan.service /tmp/titan.service
sed "s|__APP_DIR__|$(pwd)|g; s|__RUN_USER__|$(id -un)|g" /tmp/titan.service | sudo tee /etc/systemd/system/titan.service >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable titan
sudo systemctl enable --now titan
echo "نصب و اجرای خودکار انجام شد."
echo "وضعیت: sudo systemctl status titan"
echo "گزارش زنده: sudo journalctl -u titan -f"
