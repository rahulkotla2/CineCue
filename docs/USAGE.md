# Usage

Goal: **see a new showtime or a freed seat fast enough to book it on BookMyShow.**

---

## 1. First-time BookMyShow session

Cloudflare often blocks a brand-new Chrome profile. Warm up **once** with a visible window. Stop `cinecue dev` if it is already running (only one process may use the profile).

```powershell
.\.venv\Scripts\cinecue warmup --config config\monitor.example.yaml --headed --wait 60
```

Wait until **movie showtimes** show in the window. That profile is reused later (`data/bms_chrome_profile`).

---

## 2. Start the product

```powershell
.\.venv\Scripts\cinecue dev
```

| | URL |
|--|-----|
| Watch / book from the UI | http://127.0.0.1:5173 |
| API health | http://127.0.0.1:8000/api/health |

This starts the API, the scheduler, **one shared Chrome**, and the UI. **Ctrl+C** stops everything. The profile stays for next time.

---

## 3. Watch a movie (UI)

### New showtimes (theatre)

1. Open **New showtimes**.
2. Paste a BookMyShow **buy-tickets** URL for the cinema and date  
   (`…/cinemas/…/buytickets/…`).
3. Confirm the list of movies/times.
4. Optionally filter to one film title.
5. Schedule. When a **new time** appears, Telegram fires — open BookMyShow and book.

### Seat releases (one show)

1. On BookMyShow, open the show and copy the **seat-layout** URL  
   (`…/movies/…/seat-layout/…`).
2. In the app, open **Seat releases** and paste it.
3. Pick price sections (for example GOLD).
4. Schedule. When a **seat comes back** in those sections, you get a map ping — book that seat.

Minimum check interval is **60 seconds**. Do not set it lower; it will not help and it stresses the site.

UI trackers live in `data/jobs.db`. They do not use `data/monitor.yaml`.

Clear every tracker:

```powershell
.\.venv\Scripts\cinecue clear-trackers
```

---

## 4. Telegram

1. Bot token → `TELEGRAM_BOT_TOKEN` in `.env`.
2. Chat id → `TELEGRAM_CHAT_ID`.
3. Leave Telegram on when you create the tracker.

Secrets stay in `.env`, never in YAML you might commit.

---

## CLI only (no UI)

For a file-based watcher (same product, no browser UI):

```powershell
copy config\monitor.example.yaml data\monitor.yaml
```

Edit venue, date (`YYYYMMDD`), then:

```powershell
.\.venv\Scripts\cinecue check-once --config data\monitor.yaml
.\.venv\Scripts\cinecue run --config data\monitor.yaml
.\.venv\Scripts\cinecue preview-notify --config config\monitor.example.yaml
.\.venv\Scripts\cinecue reset-state --config data\monitor.yaml
```

`check-once` opens its own browser unless `dev` is already running.

API without Vite:

```powershell
.\.venv\Scripts\cinecue api --host 127.0.0.1 --port 8000
```

Then `npm run dev` inside `frontend/` if you still want the UI.

---

## Files on disk

| Path | Purpose | Git |
|------|---------|-----|
| `data/jobs.db` | UI trackers | ignored |
| `data/monitor.db` | Showtime baselines | ignored |
| `data/catalog.db` | Optional cinema catalog | ignored |
| `data/bms_chrome_profile/` | Chrome session | ignored |
| `data/browser_state.json` | Cookie backup | ignored |
| `config/monitor.example.yaml` | Safe example | committed |
| `.env` | Telegram | ignored |
| `.env.example` | Empty template | committed |

---

## Tests

```powershell
.\.venv\Scripts\pytest
```

---

## Extra: city catalog

You do **not** need this to watch one theatre. It only builds a city → cinema list. See [CATALOG.md](CATALOG.md).
