# AGENTS.md — AI 에이전트용 설치 안내

> 사용자가 "이 레포 안내대로 설치해 줘"라고 하거나, Claude Code에서 `/magami-setup`을 입력하면 이 파일을 따른다. 레포 밖(빈 폴더)에서 시작했으면 먼저 `git clone https://github.com/DJU-Chronos/MAGAMI.git` 후 그 폴더에서 진행한다. 사람용 안내서는 [`docs/install.md`](docs/install.md)이고, 단계 번호(B-3, C-6 등)는 그 문서와 같다.

## 지켜야 할 것

- **API 키, 비밀번호, 앱 비밀번호, 인증 코드는 사용자가 직접 입력한다.** 대신 입력하거나 채팅으로 받지 않는다. 값을 화면에 출력하지 않는다.
- 구글 로그인·OAuth 동의·GitHub 로그인·크롬 설정 화면(`chrome://extensions`) 조작은 사용자가 직접 한다. 에이전트는 무엇을 누르면 되는지 알려 준다.
- 키를 파일에 둘 때는 `.env`에만 둔다. `.env`·`credentials.json`·`token.json`·`data/notices.json`은 커밋하지 않는다.
- 공지 목록·본문 페이지를 자동으로 여는 코드를 추가하거나 실행하지 않는다. 수집 범위는 [`docs/collection-policy.md`](docs/collection-policy.md)를 따른다. (`magami.daily`는 허용된 메인 페이지의 공지 칸만 읽는다)
- 자동 수집은 하루 1회다. 예약 실행을 두 개 이상 만들지 않는다.
- 단계마다 무엇을 했는지 짧게 알리고, 실패하면 출력 그대로 보여 주고 멈춘 뒤 사용자에게 묻는다.

## 먼저 물어볼 것

1. 원하는 방법. 모르면 **B**를 권한다.
   - A. 프롬프트 방식 (설치 없음)
   - B. 크롬 확장 (기본, 10분)
   - C. 매일 알림 + 체크 화면 (심화, Windows)
2. C라면: 개인 PC인지 (공용 PC에서는 C를 하지 않는다), 메일 알림이 필요한지, 캘린더 일괄 등록이 필요한지.

## A. 프롬프트 방식

1. `prompts/extract_notice.md`의 위치를 알려 주고, `prompts/README.md`의 사용법(복사 → AI 채팅에 붙여넣기 → 공지 정보 붙여넣기)을 요약해 준다.

## B. 크롬 확장

1. 레포가 로컬에 있는지 확인한다. 없으면 `git clone https://github.com/DJU-Chronos/MAGAMI.git`.
2. 파이썬이 있으면 `python scripts/sync_prompt.py --check`로 `extension/prompt.md`가 최신인지 확인한다. 다르면 `python scripts/sync_prompt.py`.
3. 사용자에게 안내한다 (B-2): `chrome://extensions` → 개발자 모드 → 압축해제된 확장 프로그램 로드 → `<레포 절대 경로>\extension` 선택 → 핀 고정. 경로는 실제 값으로 알려 준다.
4. 사용자에게 안내한다 (B-3): https://aistudio.google.com 에서 API 키 발급 → 확장 **설정**에 직접 붙여넣고 저장, 모델 칸은 비워 둠.
5. 사용자에게 안내한다 (B-4): 모집 공지 1건을 열고 **이 공지 정리하기** → 결과를 원문과 대조 → **확인하고 저장** → **구글 캘린더에 추가** → 캘린더 화면에서 **저장**.
6. 사용자가 캘린더에 일정이 보인다고 하면 완료. 오류 문구를 말하면 `docs/install.md`의 "B에서 자주 막히는 곳" 표로 해결한다.

## C. 매일 알림 + 체크 화면

레포 최상위 폴더에서 진행한다. 명령은 PowerShell 기준이다.

1. 파이썬 확인: `py -3.12 --version`. 없으면 C-1대로 설치를 안내하고 기다린다.
2. 설치와 확인 (C-2):
   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python -m pip install -e .
   .venv\Scripts\python -m unittest discover -s tests
   .venv\Scripts\python -m magami.daily --dry-run
   ```
   테스트가 `OK`가 아니거나 `가져온 공지 0건`이면 출력을 보여 주고 멈춘다.
3. 메일 알림을 원하면 (C-3): `.env.example`을 `.env`로 복사만 하고, 값 3개(`SMTP_USER`, `SMTP_PASSWORD`, `ALERT_EMAIL_TO`)는 사용자가 직접 채우게 한다. Gmail 앱 비밀번호 만드는 법은 `docs/daily-automation.md`를 안내한다. 채운 뒤에는 값이 비어 있지 않은지만 확인한다.
4. 한 번 실행하고 하루 1번 등록 (C-4):
   ```powershell
   .venv\Scripts\python -m magami.daily
   powershell -ExecutionPolicy Bypass -File scripts\setup_daily_windows.ps1 -WhatIf
   ```
   `-WhatIf` 결과를 보여 주고 사용자가 동의하면 `-WhatIf` 없이 다시 실행한다. `data/notices.json`이 생기면 심화 성공이다.
5. 캘린더 일괄 등록을 원하면 (C-6): Google Cloud 콘솔 단계를 하나씩 안내하고, 사용자가 받은 JSON을 레포 최상위에 `credentials.json`으로 두게 한다. 파일이 있는지만 확인하고 내용은 열지 않는다.
6. (Claude Code 사용자) 공지 고르기: 구글 캘린더 커넥터가 연결돼 있으면 `/magami-pick`으로 신청 공지를 카테고리별로 보고 고른 것만 캘린더에 넣을 수 있다고 알려 준다. 이 경로는 C-6(`credentials.json`)이 필요 없다. 순서는 `.claude/skills/magami-pick/SKILL.md`.
7. 체크 화면 (C-5): `.venv\Scripts\python -m streamlit run app/streamlit_app.py`를 실행하고, 왼쪽에서 **내 컴퓨터 파일**을 고르라고 안내한다. 추천 공지가 카테고리별로 나오면 원하는 공지만 **등록** 칸에 체크하고 등록 버튼을 누르게 한다(D12). 첫 등록 때 구글 로그인은 사용자가 브라우저에서 직접 한다.

## 끝났을 때

마지막에 아래 다섯 줄을 채워 보여 준다. 팀 외부 설치 평가 참가자는 이 요약을 진행한 팀원에게 전한다([`docs/quickstart.md`](docs/quickstart.md)). 이름·연락처는 넣지 않는다.

```text
1. 방법: ② 에이전트 (A 프롬프트 / B 크롬 확장 / C 매일 알림 중 진행한 것)
2. 결과: 성공 / 도움받아 성공 / 실패
3. 걸린 시간: 약 ○분 (첫 메시지부터 마지막 단계까지)
4. 막힌 단계: 단계 번호와 증상 (없으면 "없음")
5. 한 줄 의견: (사용자에게 물어서 적는다)
```

## 다른 학교로 바꿀 때

1. `config/channels.yaml`의 `school`과 `homepages` 주소를 바꾼다.
2. 각 사이트의 `robots.txt`와 이용약관을 사용자와 함께 확인하고, 허용될 때만 `robots_allowed: true`, `enabled: true`로 둔다. 확인 결과는 `docs/collection-policy.md` 표에 날짜와 함께 적는다.
3. `python -m magami.daily --dry-run`으로 공지가 나오는지 확인한다.

## 확인 명령

| 확인할 것 | 명령 |
|---|---|
| 테스트 | `python -m unittest discover -s tests` |
| 프롬프트 동기화 | `python scripts/sync_prompt.py --check` |
| 수집 (저장·알림 없이) | `python -m magami.daily --dry-run` |
| 공지 1건 정리 (Gemini 키 필요) | `python -m magami.extract --text-file <본문.txt> --url <원문 링크>` |
| 고를 공지 후보 (AI 분류 전) | `python -m magami.pick` (`--json`은 AI용) |
| 예약 등록 내용만 보기 | `powershell -ExecutionPolicy Bypass -File scripts\setup_daily_windows.ps1 -WhatIf` |
