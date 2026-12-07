from app.domain.candidates import filter_candidates_by_travel_time
from app.domain.recommendations import fallback_recommendations


def recommend_candidates(
    candidates, *, max_travel_time_minutes=None, recommend=None, metrics=None
):
    """Recommend eligible candidates, falling back when the provider is unavailable."""
    eligible_candidates = candidates
    if max_travel_time_minutes is not None:
        eligible_candidates = filter_candidates_by_travel_time(candidates, max_travel_time_minutes)
    if not eligible_candidates:
        return []

    if recommend is not None:
        try:
            recommendations = recommend(eligible_candidates)
        except (TimeoutError, ConnectionError):
            recommendations = []
        if recommendations:
            return recommendations

    recommendations = fallback_recommendations(eligible_candidates)
    if metrics is not None:
        metrics.fallback_count += 1
    return recommendations
