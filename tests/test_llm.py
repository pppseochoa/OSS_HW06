import json
from http.client import IncompleteRead
from io import BytesIO
from unittest.mock import Mock
from urllib.error import HTTPError
from uuid import uuid4

import pytest

from app.domain.recommendations import fallback_recommendations, validate_recommendations
from app.llm import LLMClient
from app.service import recommend_candidates


YEOUIDO = {"region": "yeouido", "reason": "모의 수요 점수 82/100, 직선거리 5.54km입니다."}
HONGDAE = {"region": "hongdae", "reason": "모의 수요 점수 76/100, 직선거리 4.06km입니다."}
OUTSIDE = {"region": "jamsil", "reason": "모의 수요 점수 87/100, 직선거리 12.49km입니다."}


@pytest.fixture
def candidates():
    return [
        {
            "region_id": "yeouido",
            "reference_score": 82,
            "distance_km": 5.54,
            "travel_time_minutes": 10,
        },
        {
            "region_id": "hongdae",
            "reference_score": 76,
            "distance_km": 4.06,
            "travel_time_minutes": 8,
        },
    ]


@pytest.fixture
def fallback(monkeypatch):
    spy = Mock(wraps=fallback_recommendations)
    monkeypatch.setattr("app.service.fallback_recommendations", spy)
    return spy


def recommend_with_client(candidates, post, validate, *, has_api_key=True):
    client = LLMClient(post=post, validate=validate, has_api_key=has_api_key)
    return recommend_candidates(
        candidates, max_travel_time_minutes=10, recommend=client.recommend
    )


def test_valid_json_is_validated_and_returned(candidates, fallback):
    payload = {"recommendations": [HONGDAE]}
    post = Mock(return_value=json.dumps(payload))
    validate = Mock(wraps=validate_recommendations)

    result = recommend_with_client(candidates, post, validate)

    post.assert_called_once()
    validate.assert_called_once_with(payload, {"yeouido", "hongdae"})
    assert result == [HONGDAE]
    fallback.assert_not_called()


def test_non_json_response_is_retried_exactly_once(candidates):
    post = Mock(side_effect=["not JSON", "still not JSON"])
    validate = Mock(wraps=validate_recommendations)

    recommend_with_client(candidates, post, validate)

    assert post.call_count == 2
    validate.assert_not_called()


def test_retry_success_returns_the_validated_recommendations(candidates, fallback):
    payload = {"recommendations": [HONGDAE]}
    post = Mock(side_effect=["not JSON", json.dumps(payload)])
    validate = Mock(wraps=validate_recommendations)

    result = recommend_with_client(candidates, post, validate)

    assert post.call_count == 2
    validate.assert_called_once_with(payload, {"yeouido", "hongdae"})
    assert result == [HONGDAE]
    fallback.assert_not_called()


def test_two_non_json_responses_use_the_existing_fallback(candidates, fallback):
    post = Mock(side_effect=["not JSON", "still not JSON"])
    validate = Mock(wraps=validate_recommendations)

    result = recommend_with_client(candidates, post, validate)

    assert post.call_count == 2
    fallback.assert_called_once_with(candidates)
    assert result == [YEOUIDO, HONGDAE]


def test_timeout_uses_the_existing_fallback(candidates, fallback):
    post = Mock(side_effect=TimeoutError)
    validate = Mock(wraps=validate_recommendations)

    result = recommend_with_client(candidates, post, validate)

    post.assert_called()
    validate.assert_not_called()
    fallback.assert_called_once_with(candidates)
    assert result == [YEOUIDO, HONGDAE]


def test_missing_api_key_uses_fallback_without_calling_transport(candidates, fallback):
    post = Mock(return_value=json.dumps({"recommendations": [HONGDAE]}))
    validate = Mock(wraps=validate_recommendations)

    result = recommend_with_client(candidates, post, validate, has_api_key=False)

    post.assert_not_called()
    validate.assert_not_called()
    fallback.assert_called_once_with(candidates)
    assert result == [YEOUIDO, HONGDAE]


def test_all_items_discarded_by_validation_use_fallback(candidates, fallback):
    payload = {"recommendations": [OUTSIDE]}
    post = Mock(return_value=json.dumps(payload))
    validate = Mock(return_value=([], 1))

    result = recommend_with_client(candidates, post, validate)

    validate.assert_called_once_with(payload, {"yeouido", "hongdae"})
    fallback.assert_called_once_with(candidates)
    assert result == [YEOUIDO, HONGDAE]


def test_partial_validation_failure_returns_only_valid_items(candidates, fallback):
    payload = {"recommendations": [OUTSIDE, HONGDAE]}
    post = Mock(return_value=json.dumps(payload))
    validate = Mock(return_value=([HONGDAE], 1))

    result = recommend_with_client(candidates, post, validate)

    validate.assert_called_once_with(payload, {"yeouido", "hongdae"})
    assert result == [HONGDAE]
    fallback.assert_not_called()


@pytest.fixture
def chatkhu_environment(monkeypatch):
    monkeypatch.setenv("FACTCHAT_API_KEY", uuid4().hex)
    monkeypatch.setenv("FACTCHAT_API_URL", "https://chat.example.invalid/v1/chat/completions")
    monkeypatch.setenv("FACTCHAT_MODEL", "test-model")


def test_default_transport_sends_openai_request_with_context(
    candidates, chatkhu_environment, monkeypatch
):
    content = json.dumps({"recommendations": [HONGDAE]})
    envelope = {"choices": [{"message": {"content": content}}]}
    open_url = Mock(return_value=BytesIO(json.dumps(envelope).encode("utf-8")))
    monkeypatch.setattr("urllib.request.urlopen", open_url)
    location = {"region": "seoul-station", "name": "서울역"}
    client = LLMClient(current_location=location, time_band="18:00-22:00")

    result = recommend_candidates(
        candidates, max_travel_time_minutes=10, recommend=client.recommend
    )

    assert result == [HONGDAE]
    open_url.assert_called_once()
    request = open_url.call_args.args[0]
    assert request.get_method() == "POST"
    assert request.full_url == "https://chat.example.invalid/v1/chat/completions"
    assert (request.get_header("Authorization") or "").startswith("Bearer ")
    body = json.loads(request.data)
    assert body["model"] == "test-model"
    context = json.loads(body["messages"][-1]["content"])
    assert context["current_location"] == location
    assert context["time_band"] == "18:00-22:00"
    assert context["data_source"] == "simulation"
    assert context["candidates"][1]["region"] == "hongdae"
    assert context["candidates"][1]["reference_score"] == 76
    assert context["candidates"][1]["distance_km"] == 4.06


@pytest.mark.parametrize("setting", ["FACTCHAT_API_KEY", "FACTCHAT_API_URL", "FACTCHAT_MODEL"])
def test_missing_real_transport_setting_uses_fallback(
    setting, candidates, chatkhu_environment, monkeypatch
):
    monkeypatch.delenv(setting)
    open_url = Mock(side_effect=AssertionError("Unexpected HTTP request"))
    monkeypatch.setattr("urllib.request.urlopen", open_url)
    client = LLMClient(current_location={"region": "seoul-station"}, time_band="18:00-22:00")

    assert recommend_candidates(
        candidates, max_travel_time_minutes=10, recommend=client.recommend
    ) == [YEOUIDO, HONGDAE]
    open_url.assert_not_called()


def test_http_failure_uses_existing_fallback(candidates, chatkhu_environment, monkeypatch):
    error = HTTPError("https://chat.example.invalid", 401, "Unauthorized", {}, None)
    open_url = Mock(side_effect=error)
    monkeypatch.setattr("urllib.request.urlopen", open_url)
    client = LLMClient(current_location={"region": "seoul-station"}, time_band="18:00-22:00")

    assert recommend_candidates(
        candidates, max_travel_time_minutes=10, recommend=client.recommend
    ) == [YEOUIDO, HONGDAE]
    open_url.assert_called_once()


def test_wrong_json_shape_retries_once(candidates):
    payload = {"recommendations": [HONGDAE]}
    post = Mock(side_effect=['{"recommendations": {}}', json.dumps(payload)])

    assert recommend_with_client(candidates, post, validate_recommendations) == [HONGDAE]
    assert post.call_count == 2


def test_rejects_reason_with_claims_outside_candidate_data(candidates, fallback):
    ungrounded = {"region": "yeouido", "reason": "현재 승객이 300명 대기 중입니다."}
    post = Mock(return_value=json.dumps({"recommendations": [ungrounded, HONGDAE]}))

    assert recommend_with_client(candidates, post, validate_recommendations) == [HONGDAE]
    fallback.assert_not_called()


def test_invalid_reason_does_not_hide_later_valid_item_for_same_region(candidates):
    wrong_reason = {"region": "hongdae", "reason": "모의 수요 점수 99/100, 직선거리 4.06km입니다."}
    post = Mock(return_value=json.dumps({"recommendations": [wrong_reason, HONGDAE]}))

    assert recommend_with_client(candidates, post, validate_recommendations) == [HONGDAE]


def test_incomplete_http_response_uses_fallback(candidates):
    post = Mock(side_effect=IncompleteRead(b""))

    assert recommend_with_client(candidates, post, validate_recommendations) == [YEOUIDO, HONGDAE]
