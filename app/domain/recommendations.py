def validate_recommendations(payload, candidate_regions):
    """Return up to three valid recommendations and the number of invalid items."""
    if (
        not isinstance(payload, dict)
        or set(payload) != {"recommendations"}
        or not isinstance(payload["recommendations"], list)
    ):
        raise ValueError("Expected a JSON object containing a recommendations array.")

    recommendations = []
    discarded_count = 0
    seen_regions = set()
    for item in payload["recommendations"]:
        if not isinstance(item, dict) or set(item) != {"region", "reason"}:
            discarded_count += 1
            continue

        region = item["region"]
        reason = item["reason"]
        if (
            not isinstance(region, str)
            or not region.strip()
            or region not in candidate_regions
            or region in seen_regions
            or not isinstance(reason, str)
            or not reason.strip()
        ):
            discarded_count += 1
            continue

        seen_regions.add(region)
        recommendations.append(item)

    return recommendations[:3], discarded_count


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
        recommendations.append(
            {
                "region": candidate["region_id"],
                "reason": format_recommendation_reason(
                    candidate["reference_score"], candidate["distance_km"]
                ),
            }
        )
    return recommendations


def format_recommendation_reason(score: int, distance_km: float) -> str:
    return f"모의 수요 점수 {score}/100, 직선거리 {distance_km:.2f}km입니다."
