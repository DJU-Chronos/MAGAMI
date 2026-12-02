# OSS 라이선스 점검표

> 새 오픈소스를 추가할 때는 팀 회의에서 필요성과 라이선스를 확인한 뒤 이 표에 기록합니다.
> 버전은 `requirements.txt`와 같습니다 (2026-11-27 고정, PyYAML은 2026-11-29 갱신).

| OSS명 | 버전 | 출처 | 라이선스 | 사용 목적 | 공개 가능 여부 |
|---|---|---|---|---|---|
| Requests | 2.34.2 | https://github.com/psf/requests | Apache-2.0 | 홈페이지 메인 페이지 요청 | 가능 |
| Beautiful Soup | 4.15.0 | https://www.crummy.com/software/BeautifulSoup/ | MIT | 홈페이지 메인 페이지에서 공지 제목·날짜·링크 추출 | 가능 |
| Streamlit | 1.67.0 | https://github.com/streamlit/streamlit | Apache-2.0 | 공지 체크 화면 | 가능 |
| Google API Python Client | 2.202.0 | https://github.com/googleapis/google-api-python-client | Apache-2.0 | 구글 캘린더 등록 | 가능 |
| google-auth-oauthlib | 1.5.0 | https://github.com/googleapis/google-auth-library-python-oauthlib | Apache-2.0 | 구글 계정 로그인 | 가능 |
| Google Gen AI SDK (google-genai) | 2.30.1 | https://github.com/googleapis/python-genai | Apache-2.0 | Gemini API 호출 | 가능 |
| python-dotenv | 1.2.3 | https://github.com/theskumar/python-dotenv | BSD-3-Clause | `.env`에서 API 키 읽기 | 가능 |
| Mozilla Readability | 0.6.0 | https://github.com/mozilla/readability | Apache-2.0 | 크롬 확장에서 공지 본문 추출 (`extension/vendor/`) | 가능 |
| PyYAML | 6.0.4 | https://github.com/yaml/pyyaml | MIT | 채널 목록 파일 읽기 | 가능 |

## 외부 서비스 이용 조건

| 서비스 | 확인한 문서 | 확인일 | 결과 | 우리 프로젝트에서 지키는 방법 |
|---|---|---|---|---|
| Gemini API | [Gemini API 추가 이용약관](https://ai.google.dev/gemini-api/terms) (2026-03-23 시행) | 2026-11-30 | 이용자는 **만 18세 이상**. 무료 사용량으로 보낸 내용·응답은 제품 개선에 쓰일 수 있고 사람이 검토할 수 있으므로 민감·개인정보를 보내지 말 것. 서비스 지역에서만 사용 가능 | 각 사용자가 **본인 키**를 발급해 씀(팀이 키를 나눠 주지 않음). 안내서에 18세 이상·개인정보 주의 표시. 공지 본문만 보내고 개인 연락처는 저장하지 않음 |
| Google Calendar API | [Google API 서비스 이용약관](https://developers.google.com/terms), [API 서비스 사용자 데이터 정책](https://developers.google.com/terms/api-services-user-data-policy) (2024-02-15) | 2026-11-30 | 필요한 최소 권한만 요청, 사용자 데이터는 사용자에게 보이는 기능에만 사용, 사용자 동의 없이 제3자에게 넘기지 않음. 민감한 권한을 쓰는 미검증 앱은 사용자 수 제한(100명)과 경고 화면이 있음. **비용**: 2026년부터 표준 등급(무료, 결제 계정·카드 불필요, 한도를 넘으면 요청만 잠시 제한)과 확장 등급(결제 계정 연결 후 직접 등록, 2027-04-01부터 무료 한도 초과분 과금)으로 나뉨 — [사용 등급 안내](https://developers.google.com/workspace/guides/quota-usage-tiers) 2026-12-02 확인 | 권한은 일정 만들기·찾기(`calendar.events`) 하나. 각 사용자가 **본인 Google Cloud 프로젝트**의 `credentials.json`으로 본인 캘린더에만 등록. 캘린더 데이터는 저장·전송하지 않음 |
| Chrome 확장 프로그램 | [Chrome 웹 스토어 프로그램 정책](https://developer.chrome.com/docs/webstore/program-policies) (권한·제한적 사용), [`activeTab` 설명](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab) | 2026-11-30 | 기능에 필요한 가장 좁은 권한만 요청. `activeTab`은 사용자가 확장을 누른 탭에만, 그 페이지에 있는 동안만 임시로 접근 권한을 줌. 웹 스토어에는 올리지 않고 레포에서 직접 설치(개발자 모드)하는 방식 | 권한 `activeTab`·`scripting`·`storage`와 Gemini 주소만 사용, 콘텐츠 스크립트 없음(자동 테스트로 확인). 읽은 본문은 저장하지 않고 정리 결과와 링크만 사용자 브라우저에 저장 |

## 공개 제한 검토

- 개인정보 포함 여부: 게시물 속 연락처 등 개인정보는 저장하지 않음
- 데이터 공개 제한 여부: 원문 전체를 저장하지 않고 정리한 정보와 원문 링크만 보관
- 비밀 정보: API 키·메일 앱 비밀번호는 각자 컴퓨터의 `.env`(커밋하지 않음)에, 크롬 확장의 키는 사용자 브라우저에만 저장. GitHub Actions를 수동 실행할 때만 GitHub Secrets를 쓴다 (`decisions.md` D8)

> 인스타그램 공식 API는 이번 활동 기간에 쓰지 않는다. ([`decisions.md`](decisions.md) D3)
