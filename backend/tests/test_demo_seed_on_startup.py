from fastapi.testclient import TestClient

from backend.app.main import app


def test_simulated_view_is_filled_when_the_app_starts():
    # Entering the client runs the startup hook, as Render does after every restart.
    with TestClient(app) as client:
        data = client.get("/api/dashboard/stats", params={"data_source": "demo_seed"}).json()
        assert data["total_analyses"] > 0
        assert all(r["is_simulated"] for r in data["recent_analyses"])

        # Live traffic stays separate from the demo rows.
        live = client.get("/api/dashboard/stats", params={"data_source": "live_user"}).json()
        assert all(not r["is_simulated"] for r in live["recent_analyses"])
