# 매일 자동 실행과 새 공지 이메일 알림

매일 자동 실행은 **내 컴퓨터에서 하루 1번** 합니다. 등록 방법은 아래 [내 컴퓨터에서 매일 실행 (Windows)](#내-컴퓨터에서-매일-실행-windows)에 있습니다.
GitHub Actions에서는 학교 홈페이지에 연결되지 않아 이렇게 바꿨고([`decisions.md`](decisions.md) D8), Actions의 예약 실행은 껐습니다(#47).

```
config/channels.yaml의 허용된 메인 공지 칸 → 제목·날짜·링크 수집 (src/magami/collect_homepage.py)
→ 내 컴퓨터의 data/notices.json과 비교 (src/magami/store.py)
→ 새 공지가 있으면 이메일 알림 (src/magami/notify.py)
→ data/notices.json에 저장
```

- 메인 공지 칸에는 제목·날짜·링크만 있으므로 자동 수집된 공지의 마감일은 대부분 비어 있습니다. 메일의 링크를 열고 크롬 확장으로 마감일을 정리합니다.
- 다만 제목에 마감일이 적힌 공지(예: `(~11.22.(일)까지)`, `11/3(화)~11/5(금) 17시까지`)는 원문을 열지 않고 마감일을 채우고, 메일에 **캘린더에 추가** 링크를 넣습니다. 날짜 바로 뒤에 '까지'나 '마감'이 있을 때만 마감일로 읽습니다. (2026-11 수집분 27건 중 6건)

## 관심 키워드로 메일 정리하기 (선택)

`.env`에 관심 키워드를 쉼표로 적으면, 제목에 그 단어가 들어 있는 공지를 메일 맨 위 **관심 키워드 공지**에 모읍니다. 띄어쓰기와 영문 대소문자는 무시합니다. `[보도자료]`·`[홍보안내]`처럼 신청할 것이 없는 소식 글은 메일 맨 아래에 제목만 짧게 보입니다.

```
ALERT_KEYWORDS=해커톤,공모전,현장실습
ALERT_KEYWORDS_ONLY=        # true로 하면 관심 키워드 공지가 있을 때만, 그 공지만 메일로 받음
```

- 키워드 판단은 제목만 봅니다. 제목에 없는 단어는 찾지 못하므로 키워드는 넓게 적는 것이 좋습니다. (예: `AI`, `인공지능`을 함께)
- `ALERT_KEYWORDS_ONLY=true`여도 모든 공지는 `data/notices.json`에 저장되어 체크 화면에서 볼 수 있습니다.
- 메일에 무엇이 들어갈지 미리 보려면 `python -m magami.daily --dry-run`을 실행합니다. 관심 공지는 `NEW★`, 제목에서 읽은 마감일은 `마감 2026-11-22`로 보입니다.
- 한 채널에서 오류가 나도 나머지 채널은 계속 수집합니다. 모든 채널이 실패했을 때만 실행이 실패로 끝납니다.

## 메일 알림 준비: Gmail 앱 비밀번호

일반 Gmail 비밀번호로는 보낼 수 없습니다. **앱 비밀번호**(16자리)가 필요합니다. 메일이 필요 없으면 건너뛰세요. 수집·저장은 그대로 됩니다.

1. 보내는 데 쓸 Google 계정에 **2단계 인증**을 켭니다. (Google 계정 → 보안)
2. Google 계정 → 보안 → **앱 비밀번호** (검색창에 "앱 비밀번호" 입력) → 이름에 `magami` → 만들기
3. 나온 16자리를 복사합니다. 이 화면을 닫으면 다시 볼 수 없습니다.
4. 레포 최상위의 `.env`에 넣습니다. (`.env.example`을 복사해 쓰면 됩니다)

| 이름 | 값 |
|---|---|
| `SMTP_USER` | 보내는 Gmail 주소 |
| `SMTP_PASSWORD` | 앱 비밀번호 16자리 |
| `ALERT_EMAIL_TO` | 받을 주소 (여러 개면 쉼표로 구분) |

> 개인 메인 계정 대신 알림 전용 Gmail 계정을 하나 만들어 쓰는 것을 권장합니다.

## GitHub Actions 워크플로 (수동 실행만)

[`.github/workflows/daily.yml`](../.github/workflows/daily.yml)은 예약 실행을 끄고 **수동 실행만** 남겨 두었습니다. 학교 홈페이지에 GitHub에서 다시 연결되는지 확인할 때만 씁니다.

- 실행: 레포 → **Actions** → **매일 공지 수집** → **Run workflow**. 결과는 `data` 브랜치의 `notices.json`에 저장됩니다(`main`은 보호 규칙 때문에 자동 커밋을 받지 않음).
- 메일까지 확인하려면 레포 → **Settings** → **Secrets and variables** → **Actions**에 위 표의 3개를 같은 이름으로 등록합니다. 없으면 알림만 건너뜁니다.
- 연결이 다시 되더라도 내 컴퓨터 예약 실행과 **둘 중 하나만** 씁니다 (하루 1회 수집 약속).

## 내 컴퓨터에서 한 번 실행

> Python은 **3.12**를 권장합니다 (자동 테스트와 같은 버전).

```bash
pip install -r requirements.txt
pip install -e .
python -m magami.daily --dry-run          # 저장·알림 없이 새 공지만 출력
python -m magami.daily                    # data/notices.json 저장 + (설정돼 있으면) 메일 발송
```

이메일 설정은 레포 최상위의 `.env`에 같은 이름(`SMTP_USER`, `SMTP_PASSWORD`, `ALERT_EMAIL_TO`)으로 넣습니다. `.env.example`을 복사해 쓰면 됩니다.

메일 발송에 실패하면 목록도 저장하지 않으므로, 설정을 고친 뒤 다시 실행하면 같은 공지를 다시 알립니다.

## 내 컴퓨터에서 매일 실행 (Windows)

> 2026-11-29에 GitHub Actions에서 두 번 실행했을 때 `www.dju.ac.kr` 연결이 시간 초과로 6곳 모두 실패했습니다. 같은 날 팀원 컴퓨터에서는 정상으로 수집됐습니다(6곳 27건). 원인은 확인되지 않았습니다. 우회 접속은 쓰지 않고, 이런 경우 내 컴퓨터에서 하루 1번 실행합니다.

1. 레포 최상위 폴더에서 가상환경을 준비합니다. (PowerShell)

   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python -m pip install -e .
   ```

2. `.env`에 메일 설정 3개를 넣습니다. (메일이 필요 없으면 건너뛰기)
3. 매일 09:00에 실행되도록 등록합니다. `-Time 18:30`처럼 시각을 바꿀 수 있습니다.

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup_daily_windows.ps1
   ```

4. 결과는 `data/daily.log`에 남고, 공지는 `data/notices.json`에 저장됩니다. 체크 화면에서는 `내 컴퓨터 파일`을 고릅니다.
5. 그만둘 때는 등록을 해제합니다.

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup_daily_windows.ps1 -Remove
   ```

- 하루 1번만 실행합니다. 그 시각에 PC가 꺼져 있었으면 다음에 켜고 로그인했을 때 한 번 실행합니다.
- **공용 PC에는 등록하지 마세요.** 메일 비밀번호가 든 `.env`와 예약 작업이 남습니다.
- GitHub Actions는 예약 실행이 꺼져 있어 하루에 두 번 수집되지 않습니다. 수동 실행은 연결 확인용으로만 씁니다.
