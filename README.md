# CineCue

**Cinema + cue.** When a showtime appears or a seat comes back, that’s your cue to book.

Sold-out films on [BookMyShow](https://in.bookmyshow.com) don’t stay sold out. Extra shows get added. People cancel. Those windows last minutes. CineCue watches the **theatre page** or the **seat map** and hits **Telegram** the instant something opens — you tap through and book.

It never buys the ticket. It only calls “now.”

---

## What it does

| Watch | You get a ping when |
|--------|---------------------|
| Theatre + date | A **new showtime** appears for that cinema |
| Seat map (one show) | **Seats come back** in the sections you chose (cancellations) |

One headed Chrome window on Windows does the checking. The UI is local: paste a BookMyShow URL, confirm the movie or sections, and leave it running.

---

## Book in three steps

1. **Install** once ([docs/INSTALL.md](docs/INSTALL.md)).
2. **Warm up** BookMyShow in a visible Chrome window (Cloudflare / login).
3. **Watch** a theatre or a seat map, then book from Telegram or the UI when it fires.

```powershell
cd cinecue
.\.venv\Scripts\cinecue warmup --config config\monitor.example.yaml --headed --wait 60
.\.venv\Scripts\cinecue dev
```

| | |
|--|--|
| App | http://127.0.0.1:5173 |
| API | http://127.0.0.1:8000/api/health |

Stop with **Ctrl+C**. Full day-to-day steps: [docs/USAGE.md](docs/USAGE.md).

---

## Names

Keep these. If this folder is still named `website-monitor` on disk, rename it to `cinecue` after Cursor is not using it.

| | |
|--|--|
| Product / UI | **CineCue** |
| GitHub repo | `cinecue` |
| Python package | `cinecue` |
| Command | `cinecue` |
| Frontend | `cinecue-ui` |

---

## Install (short)

Need **Windows**, **Google Chrome**, **Python 3.11+**, **Node.js 20+**.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
playwright install chromium
cd frontend
npm install
cd ..
copy .env.example .env
```

Put `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env` if you want alerts. Details and troubleshooting: [docs/INSTALL.md](docs/INSTALL.md).

---

## Docs

| File | What’s in it |
|------|----------------|
| [docs/INSTALL.md](docs/INSTALL.md) | Clone, Python, Node, Playwright, Telegram `.env` |
| [docs/USAGE.md](docs/USAGE.md) | Warmup, UI (showtimes + seats), CLI, data files |
| [docs/CATALOG.md](docs/CATALOG.md) | Optional city/cinema list (not needed to watch one theatre) |
| [docs/DOCKER.md](docs/DOCKER.md) | Containers — **not** for BookMyShow checking |
| [AGENTS.md](AGENTS.md) | Repo map for contributors and coding agents |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Tests before a PR |

---

## What is not in Git

Do not commit these (already gitignored):

- `.env` — bot token
- `data/` — Chrome profile, cookies, SQLite
- `.venv/`, `frontend/node_modules/`, `frontend/dist/`

This app talks to BookMyShow in a real browser. Use it for your own ticket watching. Respect their terms and do not hammer the site.
