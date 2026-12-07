import json
from unittest.mock import Mock

import pytest

from app.llm import LLMClient
from app.metrics import LLMMetrics
from app.service import recommend_candidates


CANDIDATE = {
    "region_id": "yeouido",
    "reference_score": 82,
    "distance_km": 5.54,
    "travel_time_minutes": 10,
}
VALID_RECOMMENDATION = {
    "region": "yeouido",
    "reason": "모의 수요 점수 82/100, 직선거리 5.54km입니다.",
}
VALID_RESPONSE = json.dumps({"recommendations": [VALID_RECOMMENDATION]})


def run_recommendation(post, metrics, *, has_api_key=True, candidates=None):
    if candidates is None:
        candidates = [CANDIDATE]
    client = LLMClient(post=post, has_api_key=has_api_key, metrics=metrics)
    return recommend_candidates(
        candidates, max_travel_time_minutes=10, recommend=client.recommend, metrics=metrics
    )


def test_successful_retry_counts_both_attempts_and_only_one_failure():
    metrics = LLMMetrics()
    post = Mock(side_effect=["not JSON", VALID_RESPONSE])

    assert run_recommendation(post, metrics) == [VALID_RECOMMENDATION]
    assert post.call_count == 2
    assert metrics == LLMMetrics(total_calls=2, failed_calls=1)


@pytest.mark.parametrize("error", [TimeoutError, ConnectionError])
def test_network_failure_counts_one_attempt_failure_and_fallback(error):
    metrics = LLMMetrics()
    post = Mock(side_effect=error)

    assert run_recommendation(post, metrics) == [VALID_RECOMMENDATION]
    post.assert_called_once()
    assert metrics == LLMMetrics(total_calls=1, failed_calls=1, fallback_count=1)


def test_two_bad_json_responses_count_two_failures_and_one_fallback():
    metrics = LLMMetrics()
    post = Mock(side_effect=["not JSON", '{"recommendations": {}}'])

    assert run_recommendation(post, metrics) == [VALID_RECOMMENDATION]
    assert post.call_count == 2
    assert metrics == LLMMetrics(total_calls=2, failed_calls=2, fallback_count=1)


def test_partial_validation_counts_discards_without_failing_the_call():
    metrics = LLMMetrics()
    invalid_reason = {"region": "yeouido", "reason": "모의 수요 점수 99/100, 직선거리 5.54km입니다."}
    outside_candidate = {"region": "jamsil", "reason": "모의 수요 점수 90/100, 직선거리 9.00km입니다."}
    payload = {
        "recommendations": [
            invalid_reason,
            VALID_RECOMMENDATION,
            VALID_RECOMMENDATION.copy(),
            outside_candidate,
        ]
    }
    post = Mock(return_value=json.dumps(payload))

    assert run_recommendation(post, metrics) == [VALID_RECOMMENDATION]
    post.assert_called_once()
    assert metrics == LLMMetrics(total_calls=1, discarded_items=3)


def test_all_items_invalid_counts_a_failed_call_discard_and_fallback():
    metrics = LLMMetrics()
    post = Mock(return_value='{"recommendations": [{"region": "yeouido"}]}')

    assert run_recommendation(post, metrics) == [VALID_RECOMMENDATION]
    post.assert_called_once()
    assert metrics == LLMMetrics(
        total_calls=1, failed_calls=1, discarded_items=1, fallback_count=1
    )


def test_missing_api_key_counts_fallback_without_a_call_attempt():
    metrics = LLMMetrics()
    post = Mock(return_value=VALID_RESPONSE)

    assert run_recommendation(post, metrics, has_api_key=False) == [VALID_RECOMMENDATION]
    post.assert_not_called()
    assert metrics == LLMMetrics(fallback_count=1)


def test_no_candidates_leave_all_counters_at_zero():
    metrics = LLMMetrics()
    post = Mock(return_value=VALID_RESPONSE)

    assert run_recommendation(post, metrics, candidates=[]) == []
    post.assert_not_called()
    assert metrics == LLMMetrics()


def test_shared_metrics_accumulate_across_requests():
    metrics = LLMMetrics()
    post = Mock(return_value=VALID_RESPONSE)

    for _ in range(2):
        assert run_recommendation(post, metrics) == [VALID_RECOMMENDATION]

    assert post.call_count == 2
    assert metrics == LLMMetrics(total_calls=2)
