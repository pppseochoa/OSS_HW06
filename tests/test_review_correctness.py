import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from unittest.mock import Mock

from fastapi.testclient import TestClient

from app.main import create_app


def test_locked_database_rejects_recommendation_before_calling_llm(tmp_path):
    db_path = tmp_path / "locked.sqlite3"
    post = Mock(side_effect=TimeoutError)
    now = datetime(2026, 12, 8, 9, tzinfo=timezone.utc)
    app = create_app(db_path=db_path, now=lambda: now, llm_post=post)

    with TestClient(app) as client:
        assert client.get("/health").status_code == 200

        with closing(sqlite3.connect(db_path)) as writer:
            writer.execute("BEGIN IMMEDIATE")
            try:
                response = client.post(
                    "/api/recommend",
                    json={"current_location": "gangnam", "max_distance_km": 6},
                )
            finally:
                writer.rollback()

        assert response.status_code == 503
        post.assert_not_called()
        assert client.get("/api/history").json()["history"] == []
        assert client.get("/api/stats").json()["total_calls"] == 0
