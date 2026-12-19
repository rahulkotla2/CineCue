# Venue catalog (optional)

Skip this unless you want a **city → cinema** list for Andhra Pradesh and Telangana. It is **not** required to watch one theatre and book tickets.

City list: [`config/catalog/ap_telangana_cities.yaml`](../config/catalog/ap_telangana_cities.yaml)

Generated status (local, gitignored):

- `data/catalog_checklist.yaml`
- `data/CATALOG_CHECKLIST.md`

## If you see “You have been blocked”

BookMyShow / Cloudflare often blocks automated bulk pulls. **Stop.** Extra `catalog sync` runs can make the block last longer.

Use a normal browser instead, one city at a time:

1. Open [in.bookmyshow.com](https://in.bookmyshow.com) in Chrome.
2. DevTools → Network, load that city’s cinema list or call  
   `https://in.bookmyshow.com/pwa/api/de/venues?regionCode=HYD&eventType=MT`  
   (replace `HYD` with the city’s region code).
3. Save the JSON, e.g. `data/import-hyderabad.json`.
4. Import without Playwright:

```powershell
.\.venv\Scripts\cinecue catalog import data\import-hyderabad.json --city-id hyderabad --region-code HYD
```

Monitoring a **single venue URL** you already use may still work while bulk harvest is blocked.

## Automated sync (when the session is healthy)

Needs a valid Chrome session. Prefer **headed**:

```powershell
.\.venv\Scripts\cinecue catalog seed
.\.venv\Scripts\cinecue catalog sync --phase 1 --headed --boot-wait 60
.\.venv\Scripts\cinecue catalog status
```

Complete any challenge in the Chromium window, wait for the boot URL, then sync continues.

| Command | What it does |
|---------|----------------|
| `catalog seed` | Load cities into `catalog.db` (no network) |
| `catalog sync --phase 1` | Scrape phase-1 cities |
| `catalog sync --city hyderabad` | Scrape one city |
| `catalog status` | Rewrite checklist files |
| `catalog import …` | Import JSON captured in a browser |

### Phase 1

| City | ID | BMS slug |
|------|----|----------|
| Hyderabad | `hyderabad` | `hyderabad` |
| Vijayawada | `vijayawada` | `vijayawada` |
| Visakhapatnam (Vizag) | `vizag` | `vizag-visakhapatnam` |
| Vizianagaram | `vizianagaram` | `vizianagaram` |

Phase 2 is every other city in the YAML:

```powershell
.\.venv\Scripts\cinecue catalog sync --phase 2 --headed
```
