from app.domain.candidates import filter_candidates_by_travel_time


def test_filter_excludes_high_demand_candidate_over_travel_time_limit():
    candidates = [
        {"region_id": "within_limit", "travel_time_minutes": 8, "reference_score": 85},
        {"region_id": "at_limit", "travel_time_minutes": 10, "reference_score": 90},
        {"region_id": "over_limit", "travel_time_minutes": 10.5, "reference_score": 99},
    ]

    eligible_candidates = filter_candidates_by_travel_time(
        candidates, max_travel_time_minutes=10
    )

    assert [candidate["region_id"] for candidate in eligible_candidates] == [
        "within_limit",
        "at_limit",
    ]
