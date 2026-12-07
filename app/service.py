from app.domain.candidates import filter_candidates_by_travel_time
from app.domain.recommendations import fallback_recommendations


def recommend_candidates(candidates, *, max_travel_time_minutes, recommend=None):
    """Recommend eligible candidates, falling back when the provider is unavailable."""
    eligible_candidates = filter_candidates_by_travel_time(
        candidates, max_travel_time_minutes
    )
    if not eligible_candidates:
        return []

    if recommend is not None:
        try:
            recommendations = recommend(eligible_candidates)
        except (TimeoutError, ConnectionError):
            recommendations = []
        if recommendations:
            return recommendations

    return fallback_recommendations(eligible_candidates)
