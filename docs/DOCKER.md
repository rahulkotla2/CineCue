# Docker (optional)

Docker is **not** how you watch movies or book tickets with this app. The Linux backend has **no display**, so headed Chrome (required for BookMyShow) cannot run there. Use **`cinecue dev` on Windows** to actually watch showtimes and seats.

Use Compose only if you want a static UI container talking to an API. For BMS, point the UI at a **host** API, not the bundled headless backend.

```powershell
docker compose up --build
```

| Service | Container name | Port |
|---------|----------------|------|
| API | `cinecue-api` | 8000 |
| UI (nginx) | `cinecue-ui` | 8080 |

The backend image is `Dockerfile.backend` (Playwright Python). The frontend image is `frontend/Dockerfile`.

Environment: optional `.env` next to `docker-compose.yml`. `BMS_HEADLESS=1` is set in Compose on purpose; do not expect headed BMS scrapes inside the container.
