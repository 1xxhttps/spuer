import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    bot_token: str
    admin_id: int
    gemini_api_key: str
    gemini_model: str
    database_path: str
    default_destination: str
    log_level: str

    @classmethod
    def from_env(cls):
        required = ("BOT_TOKEN", "ADMIN_ID", "GEMINI_API_KEY")
        missing = [k for k in required if not os.getenv(k)]
        if missing:
            raise RuntimeError("Missing required environment settings: " + ", ".join(missing))
        try:
            admin_id = int(os.environ["ADMIN_ID"])
        except ValueError as exc:
            raise RuntimeError("ADMIN_ID must be a numeric Telegram user ID") from exc
        return cls(
            bot_token=os.environ["BOT_TOKEN"].strip(),
            admin_id=admin_id,
            gemini_api_key=os.environ["GEMINI_API_KEY"].strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
            database_path=os.getenv("DATABASE_PATH", "data/titan.sqlite3"),
            default_destination=os.getenv("DEFAULT_DESTINATION", "@xh1xbet"),
            log_level=os.getenv("LOG_LEVEL", "INFO")
        )
