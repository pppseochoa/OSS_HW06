import pytest

from app.domain.candidates import validate_location


def test_validate_location_rejects_unregistered_region():
    registered_region_ids = {"hongdae", "yeouido"}

    with pytest.raises(ValueError):
        validate_location("unregistered-region", registered_region_ids)
