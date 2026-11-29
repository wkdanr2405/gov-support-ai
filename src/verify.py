"""가입 신원 확인: 사업자등록번호 형식(검증숫자), 대표자·개업일 입력 점검, 자격 종류·등록번호 형식, 마스킹.

두 가지 모드가 있다.
- demo(기본, 발표·제출용): 실제 사업자번호·실제 자격번호를 받지 않는다. 가상 번호(000으로 시작: 국세청이 쓰지 않는 대역)만 통과한다.
- real: 실제 번호를 받는다 (국세청 진위확인은 S2에서 연결). 설정(VERIFY_MODE=real)이 있을 때만 켜진다.
어느 모드든 사업자번호 원본은 저장하지 않고 가운데를 가린 값만 남긴다.
"""
import os
import re
from datetime import date

MODES = ("demo", "real")
LICENSES = ["세무사", "공인회계사"]
_W = (1, 3, 7, 1, 3, 7, 1, 3, 5)


def current_mode() -> str:
    """VERIFY_MODE 환경변수(또는 Streamlit secrets)가 real일 때만 실제 모드. 그 밖에는 모두 demo."""
    v = os.environ.get("VERIFY_MODE", "")
    if not v:
        try:
            import streamlit as st
            v = str(st.secrets.get("VERIFY_MODE", ""))
        except Exception:
            v = ""
    return "real" if v.strip().lower() == "real" else "demo"


def digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def check_digit(first9: str) -> int:
    """사업자등록번호 10번째 자리(검증숫자): 앞 9자리에 1·3·7·1·3·7·1·3·5를 곱해 더하고, 마지막 가중치 자리 값의 5배를 10으로 나눈 몫을 더한 뒤 10에서 일의 자리를 뺀다."""
    d = [int(c) for c in first9]
    total = sum(a * b for a, b in zip(d, _W)) + (d[8] * 5) // 10
    return (10 - total % 10) % 10


def is_valid_bizno(s: str) -> bool:
    d = digits(s)
    return len(d) == 10 and check_digit(d[:9]) == int(d[9])


def virtual_bizno(n: int) -> str:
    """시연용 가상 사업자번호: 000-00-NNNN + 검증숫자 (앞 3자리 000은 실제로 발급되지 않는 대역)."""
    first9 = f"00000{n % 10000:04d}"
    return f"{first9[:3]}-{first9[3:5]}-{first9[5:]}{check_digit(first9)}"


def format_bizno(s: str) -> str:
    d = digits(s)
    return f"{d[:3]}-{d[3:5]}-{d[5:]}" if len(d) == 10 else (s or "").strip()


def mask_bizno(s: str) -> str:
    """원본은 저장하지 않고 이 값만 남긴다: 123-45-67890 → 123-**-***90"""
    d = digits(s)
    return f"{d[:3]}-**-***{d[8:]}" if len(d) == 10 else ""


def mask_tail(s: str, keep: int = 2) -> str:
    s = (s or "").strip()
    return "*" * max(0, len(s) - keep) + s[-keep:] if s else ""


def verify_identity(role: str, bizno: str, rep_name: str, open_date: date, license_kind: str | None = None,
                    license_no: str | None = None, mode: str | None = None, today: date | None = None) -> dict:
    """가입 신원 입력을 점검한다. 돌려주는 값: ok, errors(쉬운 말), record(저장할 값: 원본 번호는 없음), checks(운영자가 볼 점검표)."""
    mode, today = mode or current_mode(), today or date.today()
    errors, checks = [], []
    d = digits(bizno)
    if not is_valid_bizno(d):
        errors.append("사업자등록번호가 맞지 않습니다. 숫자 10자리(예: 000-00-00012)이며 마지막 자리는 앞 번호로 계산되는 검증숫자입니다. 번호를 다시 확인해 주세요.")
        checks.append(("사업자등록번호 형식·검증숫자", "불일치"))
    else:
        checks.append(("사업자등록번호 형식·검증숫자", "통과"))
        if mode == "demo":
            if not d.startswith("000"):
                errors.append("시연 모드에서는 실제 사업자등록번호를 받지 않습니다. 000으로 시작하는 가상 번호를 사용해 주세요 (칸에 미리 채워진 번호 사용 가능).")
                checks.append(("시연용 가상 번호 대역(000)", "아님: 실제 번호로 보임"))
            else:
                checks.append(("시연용 가상 번호 대역(000)", "해당"))
    name = (rep_name or "").strip()
    if not (2 <= len(name) <= 20) or re.search(r"\d", name):
        errors.append("대표자 성명은 숫자 없이 2~20자로 입력해 주세요.")
        checks.append(("대표자 성명 형식", "불일치"))
    else:
        checks.append(("대표자 성명 형식", "통과"))
    if not (date(1950, 1, 1) <= open_date <= today):
        errors.append("개업일자는 1950년 이후 오늘까지의 날짜여야 합니다.")
        checks.append(("개업일자 범위", "불일치"))
    else:
        checks.append(("개업일자 범위", "통과"))
    lic_ok = True
    if role == "expert":
        pat = r"^가상-\d{3,6}$" if mode == "demo" else r"^[0-9A-Za-z-]{3,15}$"
        if license_kind not in LICENSES or not re.match(pat, (license_no or "").strip()):
            lic_ok = False
            errors.append("대표 전문가의 자격 종류를 고르고 등록번호를 입력해 주세요." +
                          (" 시연 모드에서는 가상 번호(예: 가상-0001)만 받습니다." if mode == "demo" else ""))
            checks.append(("자격 종류·등록번호 형식", "불일치"))
        else:
            checks.append(("자격 종류·등록번호 형식", "통과"))
    if errors:
        return dict(ok=False, errors=errors, record=None, checks=checks)
    status = ("형식 통과 (시연 모드: 국세청 조회 안 함)" if mode == "demo" else "형식 통과 (국세청 조회 전)")
    record = dict(mode=mode, bizno_masked=mask_bizno(d), rep_name=name, open_date=open_date.isoformat(), status=status,
                  license_kind=license_kind if role == "expert" else "", license_masked=mask_tail((license_no or "").strip()) if role == "expert" else "",
                  checks=checks)
    return dict(ok=True, errors=[], record=record, checks=checks)
