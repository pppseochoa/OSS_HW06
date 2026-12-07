from app.domain.candidates import filter_candidates_by_distance


def test_filter_excludes_high_demand_candidate_outside_drivers_range():
    driver_position = (37.55, 126.97)
    candidates = [
        {"region_id": "near", "coordinates": (37.56, 126.97), "reference_score": 85},
        {"region_id": "far", "coordinates": (37.65, 126.97), "reference_score": 99},
    ]

    eligible_candidates = filter_candidates_by_distance(
        driver_position, candidates, max_distance_km=3.0
    )

    assert [candidate["region_id"] for candidate in eligible_candidates] == ["near"]
