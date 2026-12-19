# Install

CineCue is a **local movie-ticket watcher**: Python API + React UI. You run it on **Windows** with **Google Chrome**.

## What you need

| Tool | Version |
|------|---------|
| Windows | 10 or 11 |
| Google Chrome | Installed (headed BookMyShow session) |
| Python | 3.11 or newer |
| Node.js | 20 or newer |
| Git | To clone the repo |

Optional: a Telegram bot if you want “new show / new seats” on your phone.

---

## 1. Clone

```powershell
git clone <your-github-url>/cinecue.git
cd cinecue
```

---

## 2. Python

From the repo root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
playwright install chromium
```

`pip install -e ".[dev]"` installs the `cinecue` command and test tools.

Playwright’s Chromium is for tests and fallback. Live BookMyShow checks use **your installed Chrome**.

---

## 3. UI

```powershell
cd frontend
npm install
cd ..
```

---

## 4. Telegram (optional, recommended)

```powershell
copy .env.example .env
```

Edit `.env`:

| Variable | When you need it |
|----------|------------------|
| `TELEGRAM_BOT_TOKEN` | Alerts — token from [@BotFather](https://t.me/BotFather) |
| `TELEGRAM_CHAT_ID` | Alerts — your chat or channel id |
| `LOG_LEVEL` | Optional, default `INFO` |

Never commit `.env`.

Without Telegram, the UI still tracks showtimes and seats; you just will not get a phone ping.

---

## 5. Check the install

```powershell
.\.venv\Scripts\cinecue --help
.\.venv\Scripts\pytest
```

You should see CLI help and a green test run. Tests do not call live BookMyShow.

`data/` is created on first run (Chrome profile, databases). It is gitignored except `data/.gitkeep`.

---

## Next

[USAGE.md](USAGE.md) — warmup, then `cinecue dev`, then paste a movie URL and book when you get the ping.
