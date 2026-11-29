"""가입 신원 확인(사업자번호 검증숫자·시연/실제 모드·가림 저장)."""
from datetime import date

import pytest

from src.verify import check_digit, is_valid_bizno, mask_bizno, verify_identity, virtual_bizno

REAL_FORMAT_OK = "220-81-62517"      # 공개된 대기업 사업자번호(검증숫자 계산 확인용)


def test_check_digit_known_numbers_and_typos():
    assert is_valid_bizno(REAL_FORMAT_OK) and is_valid_bizno("124-81-00998")
    assert not is_valid_bizno("220-81-62518")                 # 마지막 숫자를 하나 틀림
    assert not is_valid_bizno("220-81-6251") and not is_valid_bizno("")       # 자리 수 부족·빈 값
    assert check_digit("220816251") == 7


@pytest.mark.parametrize("n", [1, 2, 37, 9999])
def test_virtual_numbers_are_valid_and_in_unused_band(n):
    v = virtual_bizno(n)
    assert is_valid_bizno(v) and v.startswith("000-")


def test_mask_keeps_no_original_number():
    m = mask_bizno(REAL_FORMAT_OK)
    assert m == "220-**-***17" and "81" not in m.replace("-", "")[3:5] and "625" not in m


def ident(**kw):
    base = dict(bizno=virtual_bizno(1), rep_name="가상대표", open_date=date(2020, 1, 1))
    base.update(kw)
    return base


def test_demo_mode_rejects_real_looking_number_with_plain_message():
    out = verify_identity("company", **ident(bizno=REAL_FORMAT_OK), mode="demo")
    assert not out["ok"] and "실제 사업자등록번호를 받지 않습니다" in " ".join(out["errors"])


def test_demo_mode_accepts_virtual_number_and_stores_only_masked():
    out = verify_identity("company", **ident(), mode="demo")
    r = out["record"]
    assert out["ok"] and r["bizno_masked"].startswith("000-**-") and "시연 모드" in r["status"]
    assert virtual_bizno(1).replace("-", "") not in str(r).replace("-", "")


def test_real_mode_accepts_valid_real_format_but_not_bad_checksum():
    assert verify_identity("company", **ident(bizno=REAL_FORMAT_OK), mode="real")["ok"]
    bad = verify_identity("company", **ident(bizno="220-81-62518"), mode="real")
    assert not bad["ok"] and "검증숫자" in " ".join(bad["errors"])


@pytest.mark.parametrize("kw,word", [(dict(rep_name="김1"), "대표자"), (dict(rep_name=""), "대표자"),
                                     (dict(open_date=date(2999, 1, 1)), "개업일자"), (dict(open_date=date(1900, 1, 1)), "개업일자")])
def test_bad_representative_or_open_date_rejected(kw, word):
    out = verify_identity("company", **ident(**kw), mode="demo")
    assert not out["ok"] and word in " ".join(out["errors"])


def test_expert_needs_license_kind_and_virtual_license_number_in_demo():
    ok = verify_identity("expert", **ident(), license_kind="세무사", license_no="가상-0001", mode="demo")
    assert ok["ok"] and ok["record"]["license_kind"] == "세무사" and ok["record"]["license_masked"].endswith("01")
    for kind, no in (("세무사", "123456"), ("변호사", "가상-0001"), ("공인회계사", "")):
        bad = verify_identity("expert", **ident(), license_kind=kind, license_no=no, mode="demo")
        assert not bad["ok"] and "자격" in " ".join(bad["errors"])


def test_db_registration_requires_valid_ident_and_saves_masked_record():
    from src.experts.db import get_identity, new_db, register_company, register_expert
    db = new_db()
    with pytest.raises(ValueError, match="실제 사업자등록번호"):
        register_company(db, "해든푸드(주)", "a@example.com", "010-0000-0009", ident=ident(bizno=REAL_FORMAT_OK))
    cid = register_company(db, "해든푸드(주)", "a@example.com", "010-0000-0009", ident=ident())
    got = get_identity(db, cid)
    assert got["bizno_masked"].startswith("000-**-") and got["rep_name"] == "가상대표" and ("사업자등록번호 형식·검증숫자", "통과") in got["checks"]
    eid = register_expert(db, "가온세무법인", "세무법인", 2021, 7, "소개", ["rnd_credit"], ["화상"],
                          ident=dict(**ident(bizno=virtual_bizno(5001)), license_kind="세무사", license_no="가상-0001"))
    assert get_identity(db, eid)["license_kind"] == "세무사"
    rows = db.execute("SELECT * FROM identities").fetchall()
    assert not any(virtual_bizno(1).replace("-", "") in "".join(str(c) for c in r).replace("-", "") for r in rows)     # 원본 번호는 DB 어디에도 없다


def test_signup_screen_rejects_real_number_and_admin_sees_checks():
    from tests.test_app import btn, fresh, login_ui
    at = fresh()
    at.radio(key="signup_role").set_value("회계법인/세무법인").run()
    next(t for t in at.text_input if t.label.startswith("법인명")).set_value("가온세무법인")
    next(t for t in at.text_area if t.label == "소개").set_value("연구개발비 공제를 주로 맡습니다.")
    next(m for m in at.multiselect if m.label == "전문 분야").set_value(["rnd_credit"])
    next(m for m in at.multiselect if m.label == "상담 방식").set_value(["화상"])
    at.text_input(key="pro_register_bizno").set_value(REAL_FORMAT_OK)
    btn(at, "회원가입").click().run()
    assert any("실제 사업자등록번호를 받지 않습니다" in e.value for e in at.error) and not at.success
    at.text_input(key="pro_register_bizno").set_value(virtual_bizno(5001))
    btn(at, "회원가입").click().run()
    assert any("접수되었습니다" in s.value for s in at.success)
    login_ui(at, "운영자", "admin-1")
    shown = " ".join(str(c.value) for c in at.caption)
    assert "000-**-" in shown and "대표 전문가 자격 세무사" in shown and "운영자가 직접 확인" in shown
    assert any("점검 항목" in df.value.columns for df in at.dataframe)
