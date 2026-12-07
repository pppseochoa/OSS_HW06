from unittest.mock import Mock

from app.service import recommend_candidates


def test_fallback_without_provider_ranks_eligible_candidates_and_limits_results():
    candidates = [
        {"region_id": "excluded", "travel_time_minutes": 11, "reference_score": 100, "distance_km": 1.0},
        {"region_id": "d", "travel_time_minutes": 9, "reference_score": 80, "distance_km": 1.0},
        {"region_id": "c", "travel_time_minutes": 8, "reference_score": 90, "distance_km": 2.004},
        {"region_id": "b", "travel_time_minutes": 10, "reference_score": 90, "distance_km": 2.001},
        {"region_id": "a", "travel_time_minutes": 9, "reference_score": 90, "distance_km": 2.001},
    ]

    recommendations = recommend_candidates(
        candidates, max_travel_time_minutes=10, recommend=None
    )

    assert [item["region"] for item in recommendations] == ["a", "b", "c"]
    assert recommendations[0]["reason"] == "모의 수요 점수 90/100, 직선거리 2.00km입니다."


def test_fallback_when_provider_times_out():
    candidate = {
        "region_id": "yeouido",
        "travel_time_minutes": 10,
        "reference_score": 82,
        "distance_km": 5.54,
    }
    recommend = Mock(side_effect=TimeoutError)

    recommendations = recommend_candidates(
        [candidate], max_travel_time_minutes=10, recommend=recommend
    )

    assert recommendations == [
        {"region": "yeouido", "reason": "모의 수요 점수 82/100, 직선거리 5.54km입니다."}
    ]
    recommend.assert_called_once_with([candidate])


def test_fallback_when_provider_returns_no_recommendations():
    candidate = {
        "region_id": "hongdae",
        "travel_time_minutes": 8,
        "reference_score": 76,
        "distance_km": 4.06,
    }

    recommendations = recommend_candidates(
        [candidate], max_travel_time_minutes=10, recommend=Mock(return_value=[])
    )

    assert recommendations == [
        {"region": "hongdae", "reason": "모의 수요 점수 76/100, 직선거리 4.06km입니다."}
    ]


def test_preserves_successful_provider_recommendations():
    candidate = {
        "region_id": "yeouido",
        "travel_time_minutes": 10,
        "reference_score": 82,
        "distance_km": 5.54,
    }
    provider_result = [
        {"region": "yeouido", "reason": "모의 수요 점수 82/100, 직선거리 5.54km입니다."}
    ]
    recommend = Mock(return_value=provider_result)

    assert recommend_candidates(
        [candidate], max_travel_time_minutes=10, recommend=recommend
    ) is provider_result
    recommend.assert_called_once_with([candidate])
