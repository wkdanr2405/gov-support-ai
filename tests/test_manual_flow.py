"""직접 입력(실데이터) 흐름 검증: 사람이 화면에 값을 넣었을 때 손으로 계산한 정답과 같은 금액이 나오는지 본다.
기대값은 법령 수치(data/tax_params/2026.yaml)를 보고 손으로 계산해 적었다 (엔진 결과를 베끼지 않았다). 단위: 원.

손계산 근거 (수도권 단가는 1차연도 [청년 등 700 / 청년 외 400], 비수도권 [700 / 1000이 아니라 청년외 700, 청년 1000], 만원):
 A 서울 인원 10→13, 청년 0→2: 청년 2명×700 + 청년 외 1명×400 = 1,800만 = 18,000,000
 B 부산 인원 20→25, 청년 0: 청년 외 5명×700 = 3,500만 = 35,000,000
 C 연구개발비 당기 10억, 전년 0: 당기분 25% = 2.5억 = 250,000,000
 D 당기 10억, 전년 2억, 직전 4년 평균 2억(전년이 평균 이상): 증가분 (10억-2억)×50% = 4억 > 당기분 2.5억 → 400,000,000
 E 서울 인원 10→12, 청년 0→3: 청년 증가 3명은 전체 증가 2명이 한도 → 청년 2명×700, 청년 외 0 = 1,400만 = 14,000,000
 F 인원 10→8 (감소): 0원
 G A + C: 18,000,000 + 250,000,000 = 268,000,000 (두 공제는 서로 겹치지 않아 합산)
"""
import re
from datetime import date

import pytest

from tests.test_app import md, run

OLD = date(2016, 1, 1)          # 설립 5년이 훨씬 지난 회사: 창업감면이 끼어들지 않게 한다


def put(at, key, value):
    for kind in (at.text_input, at.number_input, at.selectbox, at.checkbox, at.date_input):
        try:
            kind(key=key).set_value(value)
            return
        except KeyError:
            continue
    raise KeyError(key)


def enter(**vals):
    """직접 입력 모드(빈 칸)에서 값을 하나씩 넣고 다시 실행한다."""
    at = run()
    assert at.radio(key="mode").value == "직접 입력"
    base = dict(founded=OLD, rev="5,000,000,000", assets="4,000,000,000")
    base.update(vals)
    for k, v in base.items():
        put(at, k, v)
        if k == "known":                      # 체크해야 '연평균' 칸이 열린다 (닫힌 칸에는 값을 넣을 수 없다)
            at.run()
    at.run()
    assert not at.exception
    return at


def total_won(at) -> int:
    v = next(m.value for m in at.metric if m.label == "첫해 예상 감면액")
    return int(re.sub(r"[^\d]", "", v) or 0)


CASES = [
    ("A 수도권 청년 2 + 청년 외 1 증가", dict(sido="서울", ep=10, ec=13, yp=0, yc=2), 18_000_000),
    ("B 비수도권 청년 외 5 증가", dict(sido="부산", ep=20, ec=25, yp=0, yc=0), 35_000_000),
    ("C 연구개발비 당기분", dict(sido="서울", rc="1,000,000,000"), 250_000_000),
    ("D 연구개발비 증가분이 더 유리", dict(sido="서울", rc="1,000,000,000", rp="200,000,000", known=True, avg4="200,000,000"), 400_000_000),
    ("E 청년 증가가 전체 증가를 넘으면 전체 증가가 한도", dict(sido="서울", ep=10, ec=12, yp=0, yc=3), 14_000_000),
    ("F 인원 감소는 공제 없음", dict(sido="서울", ep=10, ec=8, yp=0, yc=0), 0),
    ("G 고용 + 연구개발비 합산", dict(sido="서울", ep=10, ec=13, yp=0, yc=2, rc="1,000,000,000"), 268_000_000),
]


@pytest.mark.parametrize("name,vals,expected", CASES, ids=[c[0][:1] for c in CASES])
def test_typed_values_match_hand_computed_answer(name, vals, expected):
    at = enter(**vals)
    assert total_won(at) == expected, name


def test_blank_screen_says_nothing_entered_yet():
    at = run()
    assert total_won(at) == 0
    assert any("아직 입력" in str(i.value) for i in at.info)


def test_unit_mistake_in_won_is_warned_but_not_blocked():
    at = enter(sido="서울", rev="50", assets="40")              # '50억 원'을 50으로 잘못 넣은 경우
    assert any("단위" in str(w.value) for w in at.warning)
    assert not at.exception


def test_plausible_amounts_have_no_unit_warning():
    at = enter(sido="서울", ep=10, ec=13, yp=0, yc=2)
    assert not any("단위" in str(w.value) for w in at.warning)


def test_youth_more_than_total_is_blocked_with_plain_message():
    at = enter(sido="서울", ep=5, ec=5, yp=0, yc=9)
    assert any("청년" in str(e.value) and "많을 수 없" in str(e.value) for e in at.error)


def test_non_numeric_money_is_blocked():
    at = enter(sido="서울", rc="십억")
    assert any("숫자만" in str(e.value) for e in at.error)


def test_recommendation_changes_with_region_and_industry():
    """같은 회사라도 지역·업종·설립일이 바뀌면 추천 공고 목록이 달라진다 (한 목록이 모두에게 나오는 것이 아니다)."""
    def titles(at):
        return [str(c.value) for c in at.markdown if str(c.value).startswith("**") and "|" not in str(c.value)]
    a = enter(sido="서울", founded=date(2024, 1, 1))
    b = enter(sido="부산", founded=date(2016, 1, 1))
    assert titles(a) != titles(b)


# ---------- 가입 없이 직접 입력 (게스트) ----------
def _guest():
    from tests.test_app import fresh
    at = fresh()
    next(b for b in at.button if b.label == "가입 없이 직접 입력해 계산해 보기").click().run()
    assert not at.exception
    return at


def test_guest_can_enter_from_login_screen_without_account():
    at = _guest()
    assert at.session_state["auth"]["guest"] is True
    assert any("게스트" in str(m.value) for m in at.markdown)
    assert at.radio(key="mode").value == "직접 입력"


def test_guest_typed_values_give_hand_computed_amount():
    at = _guest()
    for k, v in dict(founded=OLD, rev="5,000,000,000", assets="4,000,000,000", sido="서울", ep=10, ec=13, yp=0, yc=2).items():
        put(at, k, v)
    at.run()
    assert total_won(at) == 18_000_000                                  # 케이스 A와 같은 값


def test_guest_gets_recommendations_report_and_pdf_but_not_expert_request():
    at = _guest()
    assert any(m.label == "추천 공고" for m in at.metric)
    next(b for b in at.button if b.label == "해설 만들기").click().run()          # 게스트도 해설·PDF를 만들 수 있다
    assert not at.exception
    assert any("PDF 내려받기" in str(getattr(e, "proto", "")) for e in at.get("download_button"))
    assert any("가입한 기업 계정으로만" in str(i.value) for i in at.info)
    assert not any(b.label == "상담 요청 보내기" for b in at.button)


def test_guest_leaves_nothing_in_shared_db():
    from src.experts.db import list_requests_by_client
    at = _guest()
    edb = at.session_state["expert_db"]
    before = list_requests_by_client(edb, None)
    for k, v in dict(sido="서울", ep=10, ec=13, yp=0, yc=2).items():
        put(at, k, v)
    at.run()
    assert list_requests_by_client(edb, None) == before == []


def test_guest_exit_returns_to_login_and_clears_inputs():
    at = _guest()
    put(at, "ep", 10)
    at.run()
    next(b for b in at.button if b.label == "나가기").click().run()
    assert "auth" not in at.session_state and any(b.label == "가입 없이 직접 입력해 계산해 보기" for b in at.button)


def test_zero_candidates_shows_plain_guidance():
    """불러온 공고가 있어도 이 기업 조건에 맞는 것이 없으면(여기서는 모두 마감) 이유를 알려 준다."""
    import json
    from pathlib import Path
    items = json.loads((Path(__file__).resolve().parents[1] / "data" / "sample" / "announcements_sample.json").read_text(encoding="utf-8"))
    for i in items:
        i["end"], i["source"], i["is_sample"] = "2020-01-01", "kstartup", False      # 테스트용: 모두 마감된 공고
    at = run()
    at.session_state["live"] = {"items": items, "statuses": [{"source": "kstartup", "label": "K-Startup (창업진흥원)", "mode": "live",
                                                            "count": len(items), "date": date.today().isoformat(), "age_days": 0, "reason": ""}]}
    at.run()
    assert not at.exception
    assert any("조건에 맞는 공고가 없습니다" in str(i.value) for i in at.info)
