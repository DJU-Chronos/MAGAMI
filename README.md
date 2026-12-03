# 마감이 (MAGAMI)

> 흩어진 비교과·공모전 공지를 매일 모아 AI로 정리하고, 원하는 공지만 구글 캘린더에 등록하는 자동화 도구

2026 대전대학교 SW중심대학사업단 AI·OSS 프로젝트 동아리 · 팀 **크로노스**

> **바로 시작하기** → [`docs/quickstart.md`](docs/quickstart.md)
> - 링크로: [마감이 내려받기 (ZIP)](https://github.com/DJU-Chronos/MAGAMI/archive/refs/heads/main.zip) → 크롬 확장 설치 (10분)
> - 에이전트에게: `https://github.com/DJU-Chronos/MAGAMI 레포를 내려받고, 그 안의 AGENTS.md 안내대로 마감이를 설치해 줘.`
> - 설치 없이: [프롬프트 열기](https://raw.githubusercontent.com/DJU-Chronos/MAGAMI/main/prompts/extract_notice.md) → 전부 복사해 AI 채팅에 붙여넣기

---

## 1. 프로젝트 개요

| 항목 | 내용 |
|---|---|
| 프로그램 | 2026 AI·OSS 프로젝트 동아리 (AI 활용 프로젝트) |
| 팀명 | 크로노스 (DJU Chronos) |
| 수행 기간 | 2026.10.12 ~ 2026.11.30 (최종발표 2026.12.03) |
| 라이선스 | [MIT](LICENSE) |

## 2. 문제 정의

대학의 비교과 프로그램·공모전 소식은 학교 홈페이지, 사업단 홈페이지, 대학 공식 인스타그램, 사업단 인스타그램 등 여러 채널에 나뉘어 올라온다. 마감일은 공지 본문이나 포스터 이미지 안에 있어 직접 읽어야 하고, 확인한 일정은 다시 손으로 캘린더에 옮겨야 한다. 그래서 신청 기간을 놓치는 일이 생긴다.

## 3. 주요 기능

| 기능 | 설명 | 상태 |
|---|---|---|
| 공통 AI 정리 | 공지 본문·포스터에서 공지 여부, 행사명·신청 기간·마감일·대상·신청 방법을 정리 ([`prompts/`](prompts/)) | ✅ |
| 프롬프트 방식 | 설치 없이 AI 채팅에 붙여넣어 사용 (인스타그램 게시물 포함) | ✅ |
| 크롬 확장 프로그램 | 사용자가 연 공지에서 버튼 한 번 → 결과 확인·수정 → 구글 캘린더 추가·내 마감 목록 | ✅ |
| 매일 자동 실행 + 새 공지 메일 | 내 컴퓨터에서 하루 1회 실행하고 새 공지를 이메일로 알림 ([방법](docs/daily-automation.md)) | ✅ |
| 관심 키워드·제목 속 마감일 | 관심 키워드 공지를 메일 맨 위에 모으고, 제목에 적힌 마감일은 원문을 열지 않고 채워 메일에서 바로 캘린더에 추가 | ✅ |
| 메인 공지 칸 수집기 | 허용된 사업단 메인 공지 칸에서 제목·날짜·링크만 수집 | ✅ |
| **공지 고르기 → 캘린더 바로 등록** | AI가 수집한 공지 중 신청 공지만 카테고리(공모전·비교과·현장실습 등)별로 보여 주고, 고른 번호만 구글 캘린더 커넥터로 등록 (`/magami-pick`, [D11](docs/decisions.md)) | ✅ |
| 공지 체크 화면 + 캘린더 일괄 등록 | 공지 목록을 원문 링크와 함께 보고 체크한 것만 구글 캘린더에 등록 ([`app/`](app/)) | ✅ |
| 정확도 평가 | 실제 공지 30건 기준 마감일 정확도 측정 — 평가용 30건 중 30건 일치 ([결과](reports/accuracy/README.md)) | ✅ |

## 4. 동작 방식

```
 ① 자동 (하루 1회)              ② 크롬 확장 프로그램            ③ 프롬프트 방식
 허용된 메인 공지 칸의           사용자가 연 공지에서            링크·본문·캡처를
 제목·날짜·링크 수집             버튼 한 번                      AI에 붙여넣기 (인스타그램 포함)
 → 새 공지 이메일 알림
          └──────────────────────────┬──────────────────────────┘
                                     ▼
                  공통 AI 정리 (Gemini + prompts/의 추출 프롬프트)
                  공지 판별 · 행사명 · 신청 기간 · 마감일 · 대상 · 신청 방법
                                     ▼
                  공지 체크 화면 (원문 링크와 함께 확인)
                                     ▼
                  체크한 공지만 구글 캘린더 등록
```

**공지 고르기 (`/magami-pick`)** — ①로 모은 공지를 사용자가 하나씩 열지 않아도 되게 하는 경로다.

```
 매일 수집한 공지 → 후보 추리기 (보도자료·마감 지난 공지 제외, python -m magami.pick)
   → AI가 제목만 보고 신청 공지를 카테고리별 표로 (prompts/pick_notices.md)
   → 사용자는 번호만 고름 (제목에 마감일이 없으면 고른 공지만 본문 붙여넣기)
   → 구글 캘린더 커넥터로 바로 등록 (중복 확인)
```

세 경로 모두 **같은 추출 프롬프트**를 쓰고, 결과는 [`docs/schema.md`](docs/schema.md) 형식으로 나온다.

> 활동계획서와 달라진 점(홈페이지 본문·인스타그램 자동 수집 제외, 크롬 확장 추가)과 그 근거는 [`docs/decisions.md`](docs/decisions.md)에 정리했다.

## 5. 사용 방법

> 처음이면 [**바로 시작하기**](docs/quickstart.md)나 [**설치 안내서**](docs/install.md)를 따라 한다. 세 방법 중 하나만 해도 되며, B(크롬 확장)를 추천한다.

### 방법 A. 프롬프트 방식 (설치 없음)
공지 링크·본문이나 포스터 캡처를 AI 채팅에 붙여넣고 [`prompts/`](prompts/)의 프롬프트를 사용한다. 인스타그램 게시물도 이 방법으로 정리한다.

### 방법 B. 크롬 확장 프로그램
공지 페이지를 연 상태에서 확장 버튼을 누르면 AI가 마감일을 정리하고, 구글 캘린더에 바로 추가할 수 있다. 버튼을 누른 탭 하나만 읽는다. 설치·사용법은 [`extension/README.md`](extension/README.md).

### 방법 C. 매일 자동 알림 + 체크 화면
내 컴퓨터에 하루 1번 실행을 등록하면 새 공지를 이메일로 알려 준다 ([`docs/daily-automation.md`](docs/daily-automation.md)). GitHub Actions에서는 우리 학교 홈페이지에 연결되지 않아 이 방식을 쓴다 ([`docs/decisions.md`](docs/decisions.md) D8). 체크 화면(Streamlit)에서 원하는 공지를 골라 캘린더에 등록한다 ([`app/README.md`](app/README.md)).

### 방법 D. Claude로 공지 고르기 → 캘린더 바로 등록 (C 설치 후)
C로 매일 공지를 모으고 있다면, Claude Code에서 `/magami-pick`(또는 "새 공지 골라 줘")을 입력한다. Claude가 신청할 수 있는 공지만 카테고리별 표로 보여 주고, 번호를 고르면 **구글 캘린더 커넥터**로 바로 등록한다. Gemini 키와 `credentials.json`이 필요 없다. 커넥터는 Claude 앱 설정 → 커넥터에서 Google Calendar를 직접 연결한다. 순서는 [`.claude/skills/magami-pick/SKILL.md`](.claude/skills/magami-pick/SKILL.md).

AI 에이전트(Claude Code 등)에게 "이 레포 안내대로 설치해 줘"라고 요청해도 된다(Claude Code는 `/magami-setup`도 가능). API 키 입력과 구글 계정 연결처럼 개인 정보가 필요한 단계는 직접 진행한다. 에이전트가 따르는 순서는 [`AGENTS.md`](AGENTS.md)에 있다.

## 6. 우리 학교에 맞게 바꾸기

[`config/channels.yaml`](config/channels.yaml)의 홈페이지 주소만 바꾸면 다른 학교에서도 쓸 수 있도록 만든다. 크롬 확장과 프롬프트 방식은 학교와 상관없이 쓸 수 있다.

## 7. 수집 원칙

- 홈페이지는 `robots.txt`와 이용약관을 확인하고 **허용된 범위에서만** 수집한다. 확인 결과는 [`docs/collection-policy.md`](docs/collection-policy.md)에 기록한다.
- 대학 홈페이지 공지 목록·본문은 **자동으로 수집하지 않는다.** 메인 페이지 최신 공지 칸의 제목·날짜·링크만 가져온다.
- 크롬 확장은 **사용자가 연 탭을, 버튼을 누를 때만** 읽는다. 공지 목록을 자동으로 돌지 않는다.
- 자동 수집은 **하루 1회**로 제한한다.
- 게시물 속 개인 연락처 등 개인정보는 저장하지 않으며, 원문 전체가 아닌 **정리한 정보와 원문 링크만** 보관한다.
- AI가 정리한 결과는 항상 원문 링크와 함께 보여 주어 사용자가 직접 대조할 수 있게 한다.

## 8. 기술 스택

| 구분 | 내용 |
|---|---|
| 언어 | Python, JavaScript (크롬 확장) |
| AI | Gemini API (공지 판별·정보 추출) |
| 수집 | Requests, Beautiful Soup |
| 크롬 확장 | Chrome Extensions Manifest V3 (`activeTab`) |
| 화면 | Streamlit |
| 캘린더 | Google API Python Client |
| 자동 실행 | Windows 작업 스케줄러 (PR 테스트는 GitHub Actions) |

사용 오픈소스와 라이선스는 [`docs/oss-license-check.md`](docs/oss-license-check.md)에 정리한다.

## 9. 폴더 구조

```text
MAGAMI/
├─ config/        채널 목록 (자기 학교로 바꿀 때 이 파일만 수정)
├─ prompts/       공지 판별·정리 프롬프트 (세 경로가 함께 사용)
├─ src/           소스코드 (수집, AI 정리, 캘린더, 알림)
├─ app/           공지 체크 화면 (Streamlit)
├─ extension/     크롬 확장 프로그램
├─ tests/         테스트·정확도 평가
├─ data/          샘플 데이터, 정답 자료(ground_truth)
├─ docs/          계획서, 변경 기록, 주간 기록, 수집 정책, 데이터 형식, 라이선스 점검
├─ reports/       결과보고서, 발표자료
└─ assets/        이미지 등
```

## 10. 목표 지표

- 실제 공지 30건 기준 **마감일 정리 정확도 90% 이상** — 정의는 [`docs/schema.md`](docs/schema.md)
- 팀 외부 학생 **5명이 레포 안내만으로** 자기 캘린더 자동화 구현 — 확인 방법은 [`docs/decisions.md`](docs/decisions.md) D5

## 11. 빠른 실행 (개발자용)

> Python은 **3.12**를 권장한다 (자동 테스트와 같은 버전).

```bash
git clone https://github.com/DJU-Chronos/MAGAMI.git
cd MAGAMI
pip install -r requirements.txt
pip install -e .
python -m unittest discover -s tests      # 테스트
python -m magami.daily --dry-run          # 메인 공지 칸 수집 결과만 보기 (저장·알림 없음)
```

- 설치 안내서: [`docs/install.md`](docs/install.md) · 에이전트용: [`AGENTS.md`](AGENTS.md)
- 크롬 확장 설치: [`extension/README.md`](extension/README.md)
- 매일 자동 실행·메일 알림 설정: [`docs/daily-automation.md`](docs/daily-automation.md)
- API 키는 `.env`(로컬)와 GitHub Secrets에만 넣는다. `.env.example` 참고

## 12. 팀

| 이름 | GitHub | 담당 |
|---|---|---|
| 박세훈 (팀장) | [@PSHUN03](https://github.com/PSHUN03) | 일정·레포 관리, AI 추출 프롬프트, 크롬 확장, 자동 실행, 발표 |
| 이혜령 | [@kumaringring-lgtm](https://github.com/kumaringring-lgtm) | 홈페이지 수집, 공지 체크 화면, 구글 캘린더 등록 |
| 윤재원 | [@conelius17](https://github.com/conelius17) | 정답 자료·정확도 평가, 안내서·에이전트용 안내 파일, 설치 평가 |

협업 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md)를 따른다.

## 13. 참고 자료

| 문서 | 내용 |
|---|---|
| [`docs/project-plan.md`](docs/project-plan.md) | 사업단에 제출한 활동계획서 요약 |
| [`docs/decisions.md`](docs/decisions.md) | 계획서와 달라진 점과 근거 |
| [`docs/collection-policy.md`](docs/collection-policy.md) | 채널별 수집 허용 여부, 크롬 확장 원칙 |
| [`docs/schema.md`](docs/schema.md) | 공지 데이터 형식, 정확도 기준 |
| [`docs/oss-license-check.md`](docs/oss-license-check.md) | 사용 오픈소스와 라이선스 |
| [`docs/weekly-log.md`](docs/weekly-log.md) · [Wiki](https://github.com/DJU-Chronos/MAGAMI/wiki) | 주간 기록 · 회의록 |
| [`reports/`](reports/) | 결과보고서, 발표자료 |
