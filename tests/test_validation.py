import json

from app.domain.recommendations import validate_recommendations


YEOUIDO = {"region": "yeouido", "reason": "모의 수요 점수 82/100, 직선거리 5.54km입니다."}
HONGDAE = {"region": "hongdae", "reason": "모의 수요 점수 76/100, 직선거리 4.06km입니다."}
OUTSIDE = {"region": "jamsil", "reason": "모의 수요 점수 87/100, 직선거리 12.49km입니다."}


def test_returns_recommendations_from_valid_json():
    payload = json.loads(
        """
        {
          "recommendations": [
            {"region": "yeouido", "reason": "모의 수요 점수 82/100, 직선거리 5.54km입니다."},
            {"region": "hongdae", "reason": "모의 수요 점수 76/100, 직선거리 4.06km입니다."}
          ]
        }
        """
    )

    assert validate_recommendations(payload, {"yeouido", "hongdae"}) == (
        [YEOUIDO, HONGDAE],
        0,
    )


def test_excludes_regions_outside_the_candidate_list():
    payload = {"recommendations": [YEOUIDO, OUTSIDE, HONGDAE]}

    recommendations, _ = validate_recommendations(payload, {"yeouido", "hongdae"})

    assert recommendations == [YEOUIDO, HONGDAE]


def test_keeps_only_one_recommendation_per_region():
    payload = {"recommendations": [YEOUIDO, HONGDAE, YEOUIDO.copy()]}

    recommendations, _ = validate_recommendations(payload, {"yeouido", "hongdae"})

    assert recommendations == [YEOUIDO, HONGDAE]


def test_excludes_items_with_missing_or_nonstring_fields():
    payload = {
        "recommendations": [
            {"reason": "모의 수요 점수 82/100, 직선거리 5.54km입니다."},
            {"region": "yeouido"},
            {"region": ["yeouido"], "reason": "모의 수요 점수 82/100, 직선거리 5.54km입니다."},
            {"region": "yeouido", "reason": 82},
            YEOUIDO,
        ]
    }

    recommendations, _ = validate_recommendations(payload, {"yeouido"})

    assert recommendations == [YEOUIDO]


def test_limits_output_to_the_first_three_valid_recommendations():
    myeongdong = {"region": "myeongdong", "reason": "모의 수요 점수 89/100, 직선거리 1.54km입니다."}
    itaewon = {"region": "itaewon", "reason": "모의 수요 점수 78/100, 직선거리 3.07km입니다."}
    payload = {"recommendations": [YEOUIDO, HONGDAE, myeongdong, itaewon]}
    candidate_regions = {"yeouido", "hongdae", "myeongdong", "itaewon"}

    recommendations, discarded_count = validate_recommendations(payload, candidate_regions)

    assert recommendations == [YEOUIDO, HONGDAE, myeongdong]
    assert discarded_count == 0


def test_counts_each_discarded_invalid_item_once():
    payload = {
        "recommendations": [
            OUTSIDE,
            {"region": "jamsil"},
            YEOUIDO,
            YEOUIDO.copy(),
            HONGDAE,
        ]
    }

    _, discarded_count = validate_recommendations(payload, {"yeouido", "hongdae"})

    assert discarded_count == 3
