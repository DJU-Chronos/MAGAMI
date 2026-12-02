---
name: magami-setup
description: 마감이(MAGAMI) 설치를 처음부터 안내한다. 사용자가 "이 레포 안내대로 설치해 줘", "마감이 설치해 줘", "마감이 시작", "/magami-setup"처럼 마감이를 설치하거나 처음 써 보려고 할 때 사용한다.
---

# 마감이 설치 안내

레포 최상위의 `AGENTS.md`를 읽고 그 순서와 규칙을 그대로 따른다. 이 파일은 시작 신호일 뿐이고, 설치 단계·지켜야 할 것은 모두 `AGENTS.md`에 있다.

1. 지금 폴더가 MAGAMI 레포인지 확인한다(`AGENTS.md`, `extension/manifest.json`이 있는지). 아니면 사용자에게 알리고 `git clone https://github.com/DJU-Chronos/MAGAMI.git`로 내려받은 뒤 그 폴더에서 진행한다.
2. `AGENTS.md`의 "먼저 물어볼 것"부터 시작한다.
3. API 키·비밀번호·구글 로그인·`chrome://extensions` 조작은 사용자가 직접 한다. 값을 받거나 출력하지 않는다.
4. 끝나면 `AGENTS.md`의 "끝났을 때" 요약을 보여 준다.
