from collections.abc import Collection


def validate_location(location_id: str, registered_region_ids: Collection[str]) -> None:
    """Raise ValueError when the requested location is unregistered."""
    if location_id not in registered_region_ids:
        raise ValueError("Location is not a registered region.")
