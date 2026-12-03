"""공지 제목만 보고 카테고리를 나눈다 (AI·API 키 없이 규칙으로, 매번 같은 결과).

파이썬 심화 흐름 "수집 → 카테고리별 추천 → 체크 → 체크한 것만 구글 캘린더 업로드"에서
'카테고리별 추천'에 쓴다. 카테고리 이름은 /magami-pick 프롬프트(prompts/pick_notices.md)와 같다.

- 제목 앞 말머리([앵커사업단 현장실습지원센터], (기간연장) 등)는 기관·상태 표시라 분류에 쓰지 않는다.
- 아래 표의 순서대로 처음 맞는 카테고리를 고른다. 예: "현장실습학기제 참여학생 모집"은
  '모집'보다 '현장실습'이 앞이라 현장실습·취업이다.
- [보도자료]·[홍보안내] 같은 소식 글은 '소식'으로 따로 둔다 (title_rules.is_news).
- 어디에도 맞지 않으면 '기타 신청'. 고르는 것은 사용자다.
- 공지 본문은 열지 않는다(docs/decisions.md D1). 제목만 쓴다.
"""

from __future__ import annotations

import re

from . import title_rules

OTHER = "기타 신청"
NEWS = "소식"

# (카테고리, 제목에 들어 있으면 이 카테고리로 보는 단어). 위에서부터 먼저 맞는 것을 쓴다.
CATEGORIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("공모전·경진대회", ("공모전", "경진대회", "해커톤", "챌린지", "아이디어톤", "콘테스트", "경연")),
    ("현장실습·취업", ("현장실습", "인턴", "채용", "취업", "박람회", "일자리")),
    ("수업·학사", ("수강신청", "계절학기", "계절수업", "학점교류", "마이크로디그리", "복수전공", "부전공", "전공신청")),
    ("장학·지원금", ("장학", "지원금", "지원사업", "출원지원")),
    ("비교과·교육", ("특강", "강연", "강좌", "교육과정", "교육프로그램", "교육생", "자격증", "캠프", "비교과", "워크숍", "세미나", "아카데미")),
    ("모집·참여", ("진행요원", "서포터즈", "기자단", "연수", "견학", "현장체험", "참여자", "참여학생", "참가자", "모집")),
)

# 화면에 보여 줄 순서 (신청 카테고리 → 기타 신청 → 소식)
ORDER: tuple[str, ...] = tuple(name for name, _ in CATEGORIES) + (OTHER, NEWS)

# 제목 앞 꾸밈 기호와 말머리: ★, ▶, _, [..], 【..】, (..)
_LEAD = re.compile(r"^(?:[\s★☆▶▷►■□◆◇●○※♥♡_\-·]+|\[[^\]]*\]|【[^】]*】|\([^)]*\))")


def strip_tags(title: str | None) -> str:
    """'(기간연장)_★★[앵커사업단 현장실습지원센터]2026학년도 ... 공모전' → '2026학년도 ... 공모전'"""
    text = title or ""
    while True:
        stripped = _LEAD.sub("", text, count=1)
        if stripped == text:
            return text.strip()
        text = stripped


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def categorize(title: str | None) -> str:
    """제목 하나의 카테고리 (ORDER 중 하나)."""
    if title_rules.is_news(title):
        return NEWS
    body = _squash(strip_tags(title))
    for name, words in CATEGORIES:
        if any(_squash(w) in body for w in words):
            return name
    return OTHER


def rank(category: str) -> int:
    """ORDER 안의 순서 (정렬용). 모르는 이름은 맨 뒤."""
    return ORDER.index(category) if category in ORDER else len(ORDER)
