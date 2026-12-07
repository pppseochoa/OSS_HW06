import json
from pathlib import Path
from zoneinfo import ZoneInfo

from app.domain.candidates import distance_km, filter_candidates_by_distance, validate_location


REGIONS_PATH = Path(__file__).resolve().parents[2] / "resources" / "regions.json"
SEOUL_TIME = ZoneInfo("Asia/Seoul")


def load_patterns():
    data = json.loads(REGIONS_PATH.read_text(encoding="utf-8"))
    return data, {region["region_id"]: region for region in data["regions"]}


def time_band_for(now, time_bands):
    clock_time = now.astimezone(SEOUL_TIME).strftime("%H:%M")
    return next(band["id"] for band in time_bands if band["start"] <= clock_time < band["end"])


def select_region_candidates(regions, origin_id, max_distance_km, time_band):
    validate_location(origin_id, regions)
    origin_coordinates = regions[origin_id]["coordinates"]
    nearby = filter_candidates_by_distance(origin_coordinates, regions.values(), max_distance_km)
    return [
        {
            "region_id": region["region_id"],
            "name": region["name"],
            "distance_km": distance_km(origin_coordinates, region["coordinates"]),
            "reference_score": region["reference_scores"][time_band],
        }
        for region in nearby
        if region["region_id"] != origin_id and time_band in region["reference_scores"]
    ]
