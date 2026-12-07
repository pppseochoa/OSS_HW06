from unittest.mock import Mock

from app.service import recommend_candidates


def test_returns_no_recommendations_when_all_candidates_exceed_travel_time_limit():
    candidates = [
        {"region_id": "over_limit", "travel_time_minutes": 10.5, "reference_score": 99},
        {"region_id": "farther", "travel_time_minutes": 15, "reference_score": 96},
    ]
    recommend = Mock(return_value=[candidates[0]])

    recommendations = recommend_candidates(
        candidates, max_travel_time_minutes=10, recommend=recommend
    )

    assert recommendations == []
    recommend.assert_not_called()
