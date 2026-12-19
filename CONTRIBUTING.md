# Contributing

CineCue is a **movie-ticket watcher** (BookMyShow showtimes and seats). Keep user-facing copy about booking tickets, not generic site monitoring.

## Setup

Follow [docs/INSTALL.md](docs/INSTALL.md). Use a venv and `pip install -e ".[dev]"`.

## Checks before a pull request

```powershell
.\.venv\Scripts\pytest
cd frontend
npm run build
```

`npm run build` type-checks and produces `frontend/dist/` (gitignored).

## Code map

| Area | Path |
|------|------|
| CLI | `cinecue/cli.py`, `cinecue/catalog_cli.py` |
| HTTP API | `cinecue/api/app.py` |
| Showtime engine | `cinecue/engine.py`, `cinecue/adapters/bookmyshow.py` |
| Seat layout | `cinecue/seat_engine.py`, `cinecue/bms_seat_layout.py` |
| Jobs / scheduler | `cinecue/jobs/` |
| UI | `frontend/src/` |

## Style

- Python 3.11+, type hints on new public functions.
- Do not commit secrets or captured session files.
- Update [docs/USAGE.md](docs/USAGE.md) when user-facing commands change.

More context for agents: [AGENTS.md](AGENTS.md).
