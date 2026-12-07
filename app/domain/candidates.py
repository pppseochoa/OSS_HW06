from collections.abc import Collection
from math import asin, cos, radians, sin, sqrt


EARTH_RADIUS_KM = 6371.0


def validate_location(location_id: str, registered_region_ids: Collection[str]) -> None:
    """Raise ValueError when the requested location is unregistered."""
    if location_id not in registered_region_ids:
        raise ValueError("Location is not a registered region.")


def distance_km(driver_position, candidate_position):
    """Return the great-circle distance for two (latitude, longitude) pairs in degrees."""
    driver_latitude, driver_longitude = map(radians, driver_position)
    latitude, longitude = map(radians, candidate_position)
    latitude_difference = latitude - driver_latitude
    longitude_difference = longitude - driver_longitude
    haversine = (
        sin(latitude_difference / 2) ** 2
        + cos(driver_latitude) * cos(latitude) * sin(longitude_difference / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(haversine, 1.0)))


def filter_candidates_by_distance(driver_position, candidates, max_distance_km):
    """Keep candidates within the maximum great-circle distance in kilometers."""
    return [
        candidate
        for candidate in candidates
        if distance_km(driver_position, candidate["coordinates"]) <= max_distance_km
    ]


def filter_candidates_by_travel_time(candidates, max_travel_time_minutes):
    """Keep candidates whose estimated travel time is within the limit in minutes."""
    return [
        candidate
        for candidate in candidates
        if candidate["travel_time_minutes"] <= max_travel_time_minutes
    ]
