"""Manually check ChatKHU recommendations from the project root."""

import json
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from math import asin, cos, radians, sin, sqrt
from os import getenv
from pathlib import Path
from urllib.error import HTTPError

from app.domain.candidates import (
    EARTH_RADIUS_KM,
    filter_candidates_by_distance,
    validate_location,
)
from app.domain.recommendations import fallback_recommendations, validate_recommendations
from app.llm import LLMClient


REGIONS_PATH = Path(__file__).resolve().parents[1] / "resources" / "regions.json"
SEOUL_TIME = timezone(timedelta(hours=9), "Asia/Seoul")
ORIGIN_REGION = "gangnam"
MAX_DISTANCE_KM = 6.0


def distance_km(origin_coordinates, candidate_coordinates):
    """Calculate payload distances for rows retained by the existing distance filter."""
    origin_lat, origin_lon = map(radians, origin_coordinates)
    candidate_lat, candidate_lon = map(radians, candidate_coordinates)
    haversine = (
        sin((candidate_lat - origin_lat) / 2) ** 2
        + cos(origin_lat) * cos(candidate_lat) * sin((candidate_lon - origin_lon) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(haversine, 1.0)))


class SmokeClient(LLMClient):
    """Record model output and validation while using the normal HTTP transport."""

    def __init__(self, *, current_location, time_band):
        super().__init__(
            current_location=current_location, time_band=time_band, validate=self._record_validation
        )
        self.attempts = []
        self._last_content = None

    def _post_chatkhu(self, payload, *, api_key):
        attempt = {}
        self.attempts.append(attempt)
        try:
            content = super()._post_chatkhu(payload, api_key=api_key)
        except HTTPError as error:
            attempt["http_status"] = error.code
            raise
        except (OSError, HTTPException, ValueError) as error:
            attempt["error"] = type(error).__name__
            raise

        if not isinstance(content, str):
            attempt["error"] = "NonTextModelResponse"
            return content

        self._last_content = content
        redacted = content
        key_forms = {api_key, json.dumps(api_key)[1:-1], json.dumps(api_key, ensure_ascii=False)[1:-1]}
        for key_form in sorted(key_forms, key=len, reverse=True):
            redacted = redacted.replace(key_form, "[REDACTED]")
        attempt["raw_response"] = redacted
        return content

    def _record_validation(self, payload, candidate_regions):
        original = json.loads(self._last_content)
        original_items = original.get("recommendations") if isinstance(original, dict) else None
        attempt = self.attempts[-1]
        if isinstance(original_items, list):
            # Keep the count if the validator rejects the whole JSON response.
            attempt["discarded_count"] = len(original_items)
        recommendations, discarded = validate_recommendations(payload, candidate_regions)
        # The client removes ungrounded reasons before calling the validator.
        discarded += len(original_items) - len(payload["recommendations"])
        attempt["discarded_count"] = discarded
        return recommendations, discarded


def build_smoke_report(now):
    data = json.loads(REGIONS_PATH.read_text(encoding="utf-8"))
    regions = {row["region_id"]: row for row in data["regions"]}
    validate_location(ORIGIN_REGION, regions)
    origin = regions[ORIGIN_REGION]
    seoul_now = now.astimezone(SEOUL_TIME)
    clock_time = seoul_now.strftime("%H:%M")
    time_band = next(
        band["id"] for band in data["time_bands"] if band["start"] <= clock_time < band["end"]
    )
    nearby = filter_candidates_by_distance(origin["coordinates"], regions.values(), MAX_DISTANCE_KM)
    candidates = [
        {
            "region_id": row["region_id"],
            "name": row["name"],
            "distance_km": distance_km(origin["coordinates"], row["coordinates"]),
            "reference_score": row["reference_scores"][time_band],
        }
        for row in nearby
        if row["region_id"] != ORIGIN_REGION and time_band in row["reference_scores"]
    ]

    location = {"region": ORIGIN_REGION, "name": origin["name"]}
    client = SmokeClient(current_location=location, time_band=time_band)
    verified = client.recommend(candidates)
    fallback_used = bool(candidates) and not verified
    return {
        "current_location": location,
        "current_time": seoul_now.isoformat(timespec="seconds"),
        "time_band": time_band,
        "max_distance_km": MAX_DISTANCE_KM,
        "data_source": data["data_source"]["label"],
        "candidate_count": len(candidates),
        "attempts": client.attempts,
        "discarded_count": sum(attempt.get("discarded_count", 0) for attempt in client.attempts),
        "fallback_used": fallback_used,
        "recommendations": fallback_recommendations(candidates) if fallback_used else verified,
    }


def main():
    missing = [
        name
        for name in ("FACTCHAT_API_KEY", "FACTCHAT_API_URL", "FACTCHAT_MODEL")
        if not getenv(name, "").strip()
    ]
    if missing:
        print("누락된 환경 변수 " + ", ".join(missing))
        return 2

    report = build_smoke_report(datetime.now(timezone.utc))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["recommendations"] and not report["fallback_used"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
