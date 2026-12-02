# 00. 개발·실행 안내 (개발자용 메모)

README에 있던 개발 메모를 옮겨 둔 문서입니다. 서비스 소개는 `README.md`를 보세요.

## 마감과 제출 (개발 일정 메모)
- 발표·제출: **2026-12-14 (월)**, 제출 방식은 **배포 URL** (README에는 적지 않는다: 서비스 소개와 수업 일정이 섞여 보이기 때문).
- 일정과 진행 상태는 `03-schedule.md`.

## 개발·배포 방식
- 코드 작성, 테스트, 화면 구동은 Claude Code(클라우드 작업 환경)에서 진행한다. 내 PC에 Python을 설치하지 않아도 된다.
- 배포는 Streamlit Community Cloud. `main`에 push하면 자동으로 다시 배포된다. 여러 파일을 바꾼 뒤에는 Manage app → Reboot app을 한 번 눌러야 이전 코드가 남지 않는다.
- API 키는 코드나 채팅에 넣지 않고 배포 서비스의 비밀 설정(Secrets) 또는 `.env`에만 넣는다. (`.env.example` 참고)

## (선택) 내 PC에서 직접 실행하고 싶다면 — Windows 기준
1. Python 3.11 이상 설치 (설치할 때 "Add Python to PATH"를 체크)
2. 이 폴더에서 터미널(PowerShell)을 열고 순서대로 입력
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```
3. 브라우저에 화면이 열리면 성공이다. (안 열리면 터미널에 나온 `http://localhost:8501` 주소를 직접 열기)

## Claude Code로 이어서 작업하기
- 이 폴더를 Claude Code로 열면 `CLAUDE.md`가 자동으로 읽혀서 프로젝트 규칙과 현재 상황을 바로 이해한다.
- `/status`: 오늘 기준 진행 상황과 이번 주 할 일을 요약한다.
- `/explain`: 방금 바뀐 내용을 쉬운 말로 설명한다.
