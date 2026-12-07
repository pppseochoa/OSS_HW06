import json
from datetime import datetime, timezone
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


SEOUL_EVENING_UTC = datetime(2026, 12, 8, 9, tzinfo=timezone.utc)
REQUEST = {"current_location": "gangnam", "max_distance_km": 6}
EMPTY_STATS = {
    "total_calls": 0,
    "failed_calls": 0,
    "discarded_items": 0,
    "fallback_count": 0,
}


@pytest.fixture(autouse=True)
def forbid_live_llm(monkeypatch):
    for name in ("FACTCHAT_API_KEY", "FACTCHAT_API_URL", "FACTCHAT_MODEL"):
        monkeypatch.delenv(name, raising=False)
    transport = Mock(side_effect=AssertionError("A web test attempted a live LLM call"))
    monkeypatch.setattr("urllib.request.urlopen", transport)
    yield
    transport.assert_not_called()


@pytest.fixture
def web_client(tmp_path):
    def open_client(*, now=SEOUL_EVENING_UTC, post=None, db_path=None):
        path = tmp_path / "test.sqlite3" if db_path is None else db_path
        return TestClient(create_app(db_path=path, now=lambda: now, llm_post=post))

    return open_client


def test_main_page_contains_location_controls_and_simulation_label(web_client):
    with web_client() as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert 'name="current_location"' in response.text
    assert 'name="max_distance_km"' in response.text
    assert "시뮬레이션 데이터" in response.text


def test_recommend_without_api_key_returns_ranked_fallback(web_client):
    with web_client() as client:
        response = client.post("/api/recommend", json=REQUEST)
        stats = client.get("/api/stats")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "fallback"
    assert body["time_band"] == "18:00-22:00"
    assert body["requested_at"].startswith("2026-12-08T18:00:00")
    assert body["requested_at"].endswith("+09:00")
    assert body["data_source"] == "simulation"
    assert 1 <= len(body["recommendations"]) <= 3
    best = body["recommendations"][0]
    assert best["rank"] == 1
    assert best["region"] == "seongsu"
    assert best["name"] == "성수"
    assert best["reference_score"] == 84
    assert all(0 < item["distance_km"] <= 6 for item in body["recommendations"])
    assert stats.status_code == 200
    assert stats.json() == {**EMPTY_STATS, "fallback_count": 1}


@pytest.mark.parametrize(
    "payload",
    [
        {**REQUEST, "current_location": "not-registered"},
        {**REQUEST, "max_distance_km": -1},
        {**REQUEST, "max_distance_km": "NaN"},
        {**REQUEST, "max_distance_km": "Infinity"},
        {"current_location": "gangnam"},
    ],
)
def test_invalid_inputs_return_422_without_saving_history(web_client, payload):
    post = Mock(side_effect=AssertionError("Invalid requests must not reach the model"))
    with web_client(post=post) as client:
        response = client.post("/api/recommend", json=payload)
        history = client.get("/api/history")

    assert response.status_code == 422
    post.assert_not_called()
    assert history.status_code == 200
    assert history.json()["history"] == []


def test_no_candidates_returns_empty_without_llm_or_fallback(web_client):
    post = Mock(side_effect=AssertionError("No candidates were selected"))
    with web_client(post=post) as client:
        response = client.post("/api/recommend", json={**REQUEST, "max_distance_km": 5})
        stats = client.get("/api/stats")

    assert response.status_code == 200
    assert response.json()["source"] == "no_candidates"
    assert response.json()["recommendations"] == []
    assert stats.status_code == 200
    assert stats.json() == EMPTY_STATS
    post.assert_not_called()


def test_mock_llm_uses_seoul_time_and_returns_only_valid_items(web_client):
    def fake_response(context):
        assert context["time_band"] == "10:00-18:00"
        candidate = next(row for row in context["candidates"] if row["region"] == "kondae")
        assert candidate["reference_score"] == 61
        return json.dumps(
            {
                "recommendations": [
                    {"region": "not-registered", "reason": "invalid"},
                    {
                        "region": "kondae",
                        "reason": f"모의 수요 점수 61/100, 직선거리 {candidate['distance_km']:.2f}km입니다.",
                    },
                ]
            }
        )

    post = Mock(side_effect=fake_response)
    before_evening = datetime(2026, 12, 8, 8, 59, 59, tzinfo=timezone.utc)
    with web_client(now=before_evening, post=post) as client:
        response = client.post("/api/recommend", json=REQUEST)
        stats = client.get("/api/stats")

    assert response.status_code == 200
    assert response.json()["source"] == "llm"
    assert [item["region"] for item in response.json()["recommendations"]] == ["kondae"]
    post.assert_called_once()
    assert stats.status_code == 200
    assert stats.json() == {**EMPTY_STATS, "total_calls": 1, "discarded_items": 1}


def test_fallback_history_and_attempt_metrics_survive_reopening_database(web_client):
    post = Mock(side_effect=["not JSON", TimeoutError()])
    with web_client(post=post) as client:
        first = client.post("/api/recommend", json=REQUEST)

    assert first.status_code == 200
    result = first.json()
    assert result["source"] == "fallback"
    assert post.call_count == 2
    with web_client() as reopened:
        history = reopened.get("/api/history")
        stats = reopened.get("/api/stats")

    assert history.status_code == 200
    entries = history.json()["history"]
    assert len(entries) == 1
    assert entries[0]["request_id"] == result["request_id"]
    assert entries[0]["source"] == "fallback"
    assert entries[0]["recommendations"] == result["recommendations"]
    assert stats.status_code == 200
    assert stats.json() == {**EMPTY_STATS, "total_calls": 2, "failed_calls": 2, "fallback_count": 1}


def test_health_is_healthy_without_llm_configuration(web_client, monkeypatch):
    monkeypatch.setenv("APP_VERSION", "step6-test")
    with web_client() as client:
        response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert body["llm_configured"] is False
    assert body["version"] == "step6-test"


def test_health_reports_database_failure(web_client, tmp_path):
    database_directory = tmp_path / "not-a-database.sqlite3"
    database_directory.mkdir()
    with web_client(db_path=database_directory) as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["database"] == "unavailable"
