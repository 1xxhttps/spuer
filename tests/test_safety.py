from pathlib import Path

def test_no_telethon_or_session_code():
    root = Path(__file__).resolve().parents[1]
    source = "\n".join(p.read_text(encoding="utf-8") for p in root.rglob("*.py"))
    assert "Telethon" not in source
    assert "TelegramClient(" not in source
    assert ".session" not in source

def test_env_is_ignored():
    root = Path(__file__).resolve().parents[1]
    assert ".env" in (root / ".gitignore").read_text(encoding="utf-8")
