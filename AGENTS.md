# AGENTS.md

Guidance for coding agents and humans working in this repository.

## Project

- **Product:** CineCue (cinema + cue) — Telegram when a BookMyShow showtime or seat opens so you can book.
- **Repo folder:** `cinecue`
- **Python import:** `cinecue`
- **CLI:** `cinecue`

Do not rename the package, CLI, or UI product title without updating all of: `pyproject.toml`, `frontend/package.json`, `frontend/index.html`, Docker container names, and this file. Keep README copy about **movies / booking tickets**, not generic “website change detection.”

## Layout

```
cinecue/     Python package (engine, API, BMS adapters, jobs, catalog)
frontend/            Vite + React UI
config/              Committed examples (no secrets)
tests/               pytest, no live BookMyShow
docs/                INSTALL, USAGE, CATALOG, DOCKER
data/                Runtime only (gitignored except .gitkeep)
```

## What not to commit

- `.env`, tokens, cookies, Chrome profiles
- `data/**` except `data/.gitkeep`
- `.venv/`, `frontend/node_modules/`, `frontend/dist/`, `*.egg-info/`
- One-off probe dumps (HTML, network JSON, screenshots of live seats)

Do not add scratch scripts that write live BookMyShow payloads into `data/`.

## How to run locally

See [docs/INSTALL.md](docs/INSTALL.md) and [docs/USAGE.md](docs/USAGE.md).

Default local loop:

```powershell
pip install -e ".[dev]"
cd frontend && npm install && cd ..
cinecue dev
```

## Tests

```powershell
pytest
```

Prefer fixtures under `tests/fixtures/`. Do not add tests that require a live BookMyShow session unless the user explicitly asks.

## Product constraints

- BookMyShow needs **headed Chrome on Windows** and a shared profile under `data/bms_chrome_profile`.
- One Chrome profile at a time: stop `cinecue dev` before `warmup` or catalog sync that uses the same profile.
- If the site shows a block page, stop automated catalog sync. Document the browser-import path instead of bypassing Cloudflare.
- Telegram credentials live in `.env` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`).

## Changes

- Keep CLI help and docs in sync when you add or remove commands.
- Example config is `config/monitor.example.yaml`. CLI defaults should point there, not at a personal venue name.
- Docker docs must keep stating that containers are not for headed BMS scraping.
