import aiosqlite
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources(
  chat_id TEXT PRIMARY KEY, title TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1,
  added_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, source_chat TEXT NOT NULL, source_message INTEGER NOT NULL,
  text TEXT NOT NULL DEFAULT '', media_type TEXT, file_id TEXT, status TEXT NOT NULL DEFAULT 'queued',
  attempts INTEGER NOT NULL DEFAULT 0, last_error TEXT, created_at TEXT NOT NULL,
  UNIQUE(source_chat, source_message)
);
CREATE TABLE IF NOT EXISTS published(
  id INTEGER PRIMARY KEY AUTOINCREMENT, source_chat TEXT NOT NULL, source_message INTEGER NOT NULL,
  destination TEXT NOT NULL, destination_message INTEGER, published_at TEXT NOT NULL,
  UNIQUE(source_chat, source_message)
);
"""

class Database:
    def __init__(self, path):
        self.path = path
        self.conn = None

    async def init(self):
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        await self.conn.executescript(SCHEMA)
        await self.conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('destination','')")
        await self.conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('signature','')")
        await self.conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('hashtags','')")
        await self.conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES('auto','1')")
        await self.conn.commit()

    async def close(self):
        if self.conn:
            await self.conn.close()

    async def get_setting(self, key, default=""):
        cur = await self.conn.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = await cur.fetchone()
        return row["value"] if row else default

    async def set_setting(self, key, value):
        await self.conn.execute(
            "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value))
        )
        await self.conn.commit()

    async def add_source(self, chat_id, title):
        await self.conn.execute(
            "INSERT INTO sources(chat_id,title,enabled,added_at) VALUES(?,?,1,?) "
            "ON CONFLICT(chat_id) DO UPDATE SET title=excluded.title,enabled=1",
            (str(chat_id), title, datetime.now(timezone.utc).isoformat())
        )
        await self.conn.commit()

    async def sources(self):
        cur = await self.conn.execute("SELECT * FROM sources ORDER BY title")
        return await cur.fetchall()

    async def toggle_source(self, chat_id):
        await self.conn.execute("UPDATE sources SET enabled=1-enabled WHERE chat_id=?", (str(chat_id),))
        await self.conn.commit()

    async def delete_source(self, chat_id):
        await self.conn.execute("DELETE FROM sources WHERE chat_id=?", (str(chat_id),))
        await self.conn.commit()

    async def source_enabled(self, chat_id):
        cur = await self.conn.execute("SELECT enabled FROM sources WHERE chat_id=?", (str(chat_id),))
        row = await cur.fetchone()
        return bool(row and row["enabled"])

    async def enqueue(self, msg):
        media_type, file_id = None, None
        if msg.photo:
            media_type, file_id = "photo", msg.photo[-1].file_id
        elif msg.video:
            media_type, file_id = "video", msg.video.file_id
        text = msg.text or msg.caption or ""
        try:
            await self.conn.execute(
                "INSERT INTO jobs(source_chat,source_message,text,media_type,file_id,status,created_at) "
                "VALUES(?,?,?,?,?,'queued',?)",
                (str(msg.chat.id), msg.message_id, text, media_type, file_id,
                 datetime.now(timezone.utc).isoformat())
            )
            await self.conn.commit()
            return True
        except aiosqlite.IntegrityError:
            return False

    async def next_job(self):
        cur = await self.conn.execute(
            "SELECT * FROM jobs WHERE status IN ('queued','retry') ORDER BY id LIMIT 1"
        )
        return await cur.fetchone()

    async def set_job(self, job_id, status, error=None, attempts=None):
        if attempts is None:
            await self.conn.execute("UPDATE jobs SET status=?,last_error=? WHERE id=?", (status, error, job_id))
        else:
            await self.conn.execute(
                "UPDATE jobs SET status=?,last_error=?,attempts=? WHERE id=?",
                (status, error, attempts, job_id)
            )
        await self.conn.commit()

    async def record_published(self, job, dest, dest_msg):
        await self.conn.execute(
            "INSERT OR IGNORE INTO published(source_chat,source_message,destination,destination_message,published_at) "
            "VALUES(?,?,?,?,?)",
            (job["source_chat"], job["source_message"], dest, dest_msg,
             datetime.now(timezone.utc).isoformat())
        )
        await self.conn.commit()

    async def counts(self):
        result = {}
        for status in ("queued", "retry", "published", "failed"):
            cur = await self.conn.execute(
                "SELECT COUNT(*) n FROM jobs WHERE status=?" if status != "published"
                else "SELECT COUNT(*) n FROM jobs WHERE id IN (SELECT id FROM jobs WHERE status='published')",
                (status,) if status != "published" else ()
            )
            result[status] = (await cur.fetchone())["n"]
        return result

    async def recent_errors(self, limit=8):
        cur = await self.conn.execute(
            "SELECT source_chat,source_message,last_error,created_at FROM jobs "
            "WHERE status='failed' ORDER BY id DESC LIMIT ?", (limit,)
        )
        return await cur.fetchall()
