import json
from functools import partial
from http.client import HTTPException
from os import getenv
from urllib import request
from urllib.parse import urlsplit

from app.domain.recommendations import format_recommendation_reason, validate_recommendations


SYSTEM_PROMPT = (
    "제공된 후보 중에서 수요 참고 점수와 직선거리를 고려해 최대 3곳을 추천하세요. "
    "후보의 region을 그대로 사용하고 중복을 피하세요. 수요 점수는 시뮬레이션 값입니다. "
    "제공되지 않은 정보나 실시간 통계를 추가하지 마세요. "
    'JSON 객체 {"recommendations": [{"region": "...", "reason": "..."}]}만 반환하세요. '
    "reason은 '모의 수요 점수 {reference_score}/100, 직선거리 {distance_km}km입니다.' "
    "형식으로 쓰고 거리는 소수 둘째 자리까지 표시하세요."
)


def _drop_ungrounded_reasons(payload, expected_reasons):
    if not isinstance(payload, dict) or not isinstance(payload.get("recommendations"), list):
        return payload

    items = []
    for item in payload["recommendations"]:
        if isinstance(item, dict):
            region = item.get("region")
            reason = item.get("reason")
            if (
                isinstance(region, str)
                and region in expected_reasons
                and isinstance(reason, str)
                and reason != expected_reasons[region]
            ):
                continue
        items.append(item)
    return {**payload, "recommendations": items}


class LLMClient:
    """Get validated recommendations from ChatKHU or an injected transport."""

    def __init__(
        self,
        *,
        current_location=None,
        time_band=None,
        api_url=None,
        model=None,
        post=None,
        has_api_key=None,
        validate=validate_recommendations,
        metrics=None,
    ):
        self._current_location = current_location
        self._time_band = time_band
        self._api_url = api_url if api_url is not None else getenv("FACTCHAT_API_URL")
        self._model = model if model is not None else getenv("FACTCHAT_MODEL")
        self._post = post
        self._has_api_key = has_api_key
        self._validate = validate
        self._metrics = metrics

    def recommend(self, candidates):
        if not candidates or self._has_api_key is False:
            return []

        api_key = getenv("FACTCHAT_API_KEY", "").strip()
        post = self._post
        if post is None:
            if not (
                api_key and self._api_url and self._model
                and self._current_location and self._time_band
            ):
                return []
            try:
                url = urlsplit(self._api_url)
            except ValueError:
                return []
            if url.scheme != "https" or not url.hostname or url.username is not None:
                return []
            post = partial(self._post_chatkhu, api_key=api_key)
        elif not (api_key or self._has_api_key):
            return []

        payload = {
            "current_location": self._current_location,
            "timezone": "Asia/Seoul",
            "time_band": self._time_band,
            "data_source": "simulation",
            "max_results": 3,
            "candidates": [
                {
                    "region": candidate["region_id"],
                    "name": candidate.get("name", candidate["region_id"]),
                    "reference_score": candidate["reference_score"],
                    "distance_km": round(candidate["distance_km"], 2),
                }
                for candidate in candidates
            ],
        }
        expected_reasons = {
            candidate["region"]: format_recommendation_reason(
                candidate["reference_score"], candidate["distance_km"]
            )
            for candidate in payload["candidates"]
        }
        candidate_regions = set(expected_reasons)
        for _ in range(2):
            if self._metrics is not None:
                self._metrics.total_calls += 1
            try:
                content = post(payload)
                if not isinstance(content, str):
                    self._record_failure()
                    continue
            except (OSError, HTTPException):
                self._record_failure()
                return []
            except ValueError:
                self._record_failure()
                continue

            original_items = ()
            try:
                response = json.loads(content)
                if isinstance(response, dict) and isinstance(response.get("recommendations"), list):
                    original_items = response["recommendations"]
                decoded = _drop_ungrounded_reasons(response, expected_reasons)
                recommendations, discarded = self._validate(decoded, candidate_regions)
            except ValueError:
                self._record_failure()
                self._record_discards(len(original_items))
                continue

            self._record_discards(discarded + len(original_items) - len(decoded["recommendations"]))
            if not recommendations:
                self._record_failure()
            return recommendations

        return []

    def _record_failure(self):
        if self._metrics is not None:
            self._metrics.failed_calls += 1

    def _record_discards(self, count):
        if self._metrics is not None:
            self._metrics.discarded_items += count

    def _post_chatkhu(self, payload, *, api_key):
        body = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        }
        http_request = request.Request(
            self._api_url,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        http_request.add_unredirected_header("Authorization", f"Bearer {api_key}")
        with request.urlopen(http_request, timeout=4) as response:
            envelope = json.load(response)
        try:
            return envelope["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ValueError("Chat completion is missing message content.") from None
