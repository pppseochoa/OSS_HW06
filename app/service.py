from app.domain.candidates import filter_candidates_by_travel_time


def recommend_candidates(candidates, *, max_travel_time_minutes, recommend):
    """Request recommendations only when candidates are within the travel time limit."""
    eligible_candidates = filter_candidates_by_travel_time(
        candidates, max_travel_time_minutes
    )
    if not eligible_candidates:
        return []

    return recommend(eligible_candidates)
