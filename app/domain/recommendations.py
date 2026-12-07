def validate_recommendations(payload, candidate_regions):
    """Temporary pass-through for the decoded recommendation payload."""
    return payload["recommendations"], 0


def fallback_recommendations(eligible_candidates):
    """Rank prefiltered candidates using simulated scores and straight-line distances."""
    ranked_candidates = sorted(
        eligible_candidates,
        key=lambda candidate: (
            -candidate["reference_score"],
            candidate["distance_km"],
            candidate["region_id"],
        ),
    )

    recommendations = []
    for candidate in ranked_candidates[:3]:
        score = candidate["reference_score"]
        distance_km = candidate["distance_km"]
        recommendations.append(
            {
                "region": candidate["region_id"],
                "reason": f"모의 수요 점수 {score}/100, 직선거리 {distance_km:.2f}km입니다.",
            }
        )
    return recommendations
