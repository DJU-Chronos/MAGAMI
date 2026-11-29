# 매일 자동 실행과 새 공지 이메일 알림

[`.github/workflows/daily.yml`](../.github/workflows/daily.yml)이 매일 09:00(한국 시간)에 한 번 실행됩니다.

```
config/channels.yaml의 허용된 메인 공지 칸 → 제목·날짜·링크 수집 (src/magami/collect_homepage.py)
→ data 브랜치의 notices.json과 비교 (src/magami/store.py)
→ 새 공지가 있으면 이메일 알림 (src/magami/notify.py)
→ data 브랜치에 notices.json 저장
```

- 결과를 `main`이 아니라 **`data` 브랜치**에 저장하는 이유: `main`은 보호 규칙(PR + 승인 필수) 때문에 자동 커밋을 받지 않습니다.
- 메인 공지 칸에는 제목·날짜·링크만 있으므로 자동 수집된 공지의 마감일은 비어 있습니다. 메일의 링크를 열고 크롬 확장으로 마감일을 정리합니다.
- 한 채널에서 오류가 나도 나머지 채널은 계속 수집합니다. 모든 채널이 실패했을 때만 실행이 실패(빨간 표시)로 끝납니다.

## 켜는 방법 (fork한 사람도 같음)

### 1. Gmail 앱 비밀번호 만들기

일반 Gmail 비밀번호로는 보낼 수 없습니다. **앱 비밀번호**(16자리)가 필요합니다.

1. 보내는 데 쓸 Google 계정에 **2단계 인증**을 켭니다. (Google 계정 → 보안)
2. Google 계정 → 보안 → **앱 비밀번호** (검색창에 "앱 비밀번호" 입력) → 이름에 `magami` → 만들기
3. 나온 16자리를 복사합니다. 이 화면을 닫으면 다시 볼 수 없습니다.

> 개인 메인 계정 대신 알림 전용 Gmail 계정을 하나 만들어 쓰는 것을 권장합니다.

### 2. GitHub Secrets 등록

레포 → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

| 이름 | 값 |
|---|---|
| `SMTP_USER` | 보내는 Gmail 주소 |
| `SMTP_PASSWORD` | 앱 비밀번호 16자리 |
| `ALERT_EMAIL_TO` | 받을 주소 (여러 개면 쉼표로 구분) |

Secrets가 없으면 알림만 건너뛰고 수집·저장은 그대로 합니다.

### 3. Actions 권한 확인

레포 → **Settings** → **Actions** → **General** → **Workflow permissions** → **Read and write permissions** → Save

### 4. 실행해 보기

레포 → **Actions** → **매일 공지 수집** → **Run workflow**. 끝나면 `data` 브랜치에 `notices.json`이 생깁니다.

> **fork한 레포**는 예약 실행이 처음에 꺼져 있습니다. Actions 탭에서 "I understand my workflows, go ahead and enable them"을 누르고 위 4번을 한 번 실행하세요. 또 GitHub는 60일 동안 레포에 활동이 없으면 예약 실행을 멈춥니다.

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
- GitHub Actions와 함께 쓰면 하루에 두 번 수집하게 되므로 **둘 중 하나만** 켭니다.
