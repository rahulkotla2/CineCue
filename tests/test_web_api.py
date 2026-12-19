from unittest.mock import patch

from fastapi.testclient import TestClient

from cinecue.api.app import create_app


def test_create_job_discovers_without_schedule(tmp_path):
    app = create_app(data_dir=tmp_path / "data", enable_bms_browser=False, enable_dotenv=False)
    fake_shows = []

    class FakeAdapter:
        def fetch_shows(self, config, date_code):
            from cinecue.models import ShowRecord

            return [
                ShowRecord(
                    show_key="k1",
                    venue_code="ALUC",
                    date_code=date_code,
                    movie_title="Test Movie",
                    event_code="ET1",
                    event_group="EG1",
                    language="Telugu",
                    format="2D",
                    show_time_label="7:00 PM",
                    show_date_time="202611061900",
                    session_id="1",
                    show_time_code="ST1",
                    avail_status=3,
                    screen_name="A1",
                    booking_url="https://example.com",
                )
            ]

    with patch("cinecue.jobs.runner.get_adapter", return_value=FakeAdapter()):
        with TestClient(app) as client:
            url = (
                "https://in.bookmyshow.com/cinemas/HYD/allu-cinemas-kokapet/"
                "buytickets/ALUC/20261106"
            )
            res = client.post(
                "/api/jobs",
                json={"url": url, "interval_seconds": 120, "telegram_enabled": False},
            )
            assert res.status_code == 200
            body = res.json()
            assert body["status"] == "awaiting_schedule"
            assert body["can_schedule"] is True
            assert "Test Movie" in body["discovered_movies"]
            events = client.get(f"/api/jobs/{body['id']}/events")
            assert events.status_code == 200
            phases = [e["phase"] for e in events.json()]
            assert "discover_started" in phases
            assert "discover_completed" in phases
