from pathlib import Path

from cinecue.env_loader import load_project_dotenv


def test_load_project_dotenv(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("TELEGRAM_BOT_TOKEN=from-file\nTELEGRAM_CHAT_ID=123\n", encoding="utf-8")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    import cinecue.env_loader as mod

    monkeypatch.setattr(mod, "project_root", lambda: tmp_path)
    assert load_project_dotenv() is True

    import os

    assert os.environ["TELEGRAM_BOT_TOKEN"] == "from-file"
    assert os.environ["TELEGRAM_CHAT_ID"] == "123"
