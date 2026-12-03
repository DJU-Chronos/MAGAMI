"""공지 제목만 보고 하는 1차 정리 (AI·API 키 없이 규칙으로).

메인 공지 칸 자동 수집은 제목·날짜·링크만 얻고 본문은 열지 않는다(docs/decisions.md D1).
그래도 제목에 마감일을 적어 두는 공지가 많아서, 그런 공지는 원문을 열지 않고 마감일을 채운다.

    "... 학생 진행요원 모집 (~11.22.(일)까지)"            → 2026-11-22
    "... 신청안내(★11.9.(월)~11.13.(금),17:00까지★)"      → 2026-11-13 17:00
    "... 수강신청 안내 11/3(화)~11/5(금) 17시까지"        → 2026-11-05 17:00

- 날짜 바로 뒤에 '까지' 또는 '마감'이 있을 때만 마감일로 읽는다.
  "특별 강연 안내 (11/04 수 14시)"처럼 행사 날짜만 있는 제목은 읽지 않는다.
- 연도가 없으면 게시일 기준으로 가장 가까운 미래 날짜로 해석한다(docs/schema.md).
- 제목 규칙으로 못 읽은 공지는 지금처럼 크롬 확장으로 본문을 정리한다.

관심 키워드(.env의 ALERT_KEYWORDS)와 보도자료·홍보 글 구분도 여기서 한다.
"""

from __future__ import annotations

import re
from datetime import date

# 날짜: 11.22 / 11/22 / 11월 22일 / 2026.11.22 (앞이 숫자면 다른 숫자의 일부라 제외)
_DATE = re.compile(
    r"(?<!\d)(?:(20\d{2})\s*[./년]\s*)?(\d{1,2})\s*(?:[./]|월)\s*(\d{1,2})(?!\d)\s*일?"
)
# 날짜와 '까지·마감' 사이에 올 수 있는 것: 점, (요일), 쉼표, 시각
_BETWEEN = re.compile(
    r"\s*\.?\s*(?:\(\s*[월화수목금토일]\s*\))?\s*[.,]?\s*"
    r"(?:(오전|오후)\s*)?"
    r"(?:(\d{1,2})\s*(?::\s*(\d{2})|시(?:\s*(\d{1,2})\s*분)?))?"
    r"\s*\)?\s*"
)
_ANCHOR = re.compile(r"까지|마감")

# 보도자료·홍보 글: 제목 앞머리 말머리로만 판단한다 (신청 공지를 잘못 숨기지 않게 좁게 잡음)
_NEWS_TAG = re.compile(r"^\W*[\[【(]\s*(보도자료|홍보자료|홍보안내|언론보도|보도|기사)\s*[\]】)]")


def _year_for(month: int, day: int, posted: date | None, year: int | None) -> int | None:
    if year:
        return year
    if posted is None:
        return None
    candidate = (posted.year, month, day)
    return posted.year if candidate >= (posted.year, posted.month, posted.day) else posted.year + 1


def _time_text(ampm: str | None, hour: str | None, minute: str | None, minute_ko: str | None) -> str | None:
    if hour is None:
        return None
    h = int(hour)
    m = int(minute or minute_ko or 0)
    if ampm == "오후" and h < 12:
        h += 12
    if ampm == "오전" and h == 12:
        h = 0
    if h == 24 and m == 0:
        return "23:59"  # 자정 마감은 그날 23:59 (extension/prompt.md와 같은 규칙)
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return None
    return f"{h:02d}:{m:02d}"


def deadline_from_title(title: str | None, posted_at: str | None) -> tuple[str | None, str | None]:
    """제목에서 (마감일 'YYYY-MM-DD', 마감 시각 'HH:MM' 또는 None)을 읽는다. 못 읽으면 (None, None)."""
    if not title:
        return None, None
    try:
        posted = date.fromisoformat(posted_at) if posted_at else None
    except ValueError:
        posted = None

    found: tuple[str, str | None] | None = None
    for anchor in _ANCHOR.finditer(title):
        head = title[: anchor.start()]
        # '까지' 바로 앞에서 끝나는 마지막 날짜를 찾는다
        for match in reversed(list(_DATE.finditer(head))):
            between = _BETWEEN.fullmatch(head[match.end():])
            if between is None:
                continue
            month, day = int(match.group(2)), int(match.group(3))
            year = _year_for(month, day, posted, int(match.group(1)) if match.group(1) else None)
            if year is None:
                break
            try:
                deadline = date(year, month, day).isoformat()
            except ValueError:
                break
            found = (deadline, _time_text(*between.groups()))
            break
        if found:
            return found  # 제목에 '까지'가 여러 번이면 첫 번째 마감을 쓴다
    return None, None


# 미리보기 글의 신청 기간 이름표. 이 이름표 뒤의 날짜만 마감일로 본다 ("일시 : 12.02~12.03" 같은 행사 날짜는 읽지 않음)
_PERIOD_LABEL = re.compile(
    r"(?:신청|접수|모집|지원|제출|참가신청|사전신청)\s*(?:기간|기한|마감|마감일|일정)|마감\s*(?:일|일시|기한)"
)
# 이름표 다음 항목이 시작되는 표시: 여기서 끊어야 다른 항목의 날짜를 읽지 않는다
_NEXT_ITEM = re.compile(r"[≫■♥▶►●◆※☎]|\s-\s|\n|신청\s*방법|접수\s*방법|대상\s*:|문의")
_SEGMENT_MAX = 80


def deadline_from_text(text: str | None, posted_at: str | None) -> tuple[str | None, str | None]:
    """본문 미리보기 같은 긴 글에서 (마감일, 마감 시각)을 읽는다. 못 읽으면 (None, None).

    1) '신청기간 : 11.24.(화) ~ 11.30.(월) 13시까지'처럼 신청 기간 이름표 뒤의 날짜 범위에서 끝 날짜(+시각)
    2) 이름표가 없으면 제목 규칙과 같이 '…까지'·'…마감' 바로 앞의 날짜
    """
    if not text:
        return None, None
    try:
        posted = date.fromisoformat(posted_at) if posted_at else None
    except ValueError:
        posted = None

    for label in _PERIOD_LABEL.finditer(text):
        segment = text[label.end(): label.end() + _SEGMENT_MAX]
        segment = re.sub(r"^\s*[:：]?\s*", "", segment)
        stop = _NEXT_ITEM.search(segment)
        if stop:
            segment = segment[: stop.start()]
        dates = list(_DATE.finditer(segment))
        if not dates:
            continue
        last = dates[-1]  # 기간이면 끝 날짜, 하루뿐이면 그 날짜
        month, day = int(last.group(2)), int(last.group(3))
        year = _year_for(month, day, posted, int(last.group(1)) if last.group(1) else None)
        if year is None:
            continue
        try:
            deadline = date(year, month, day).isoformat()
        except ValueError:
            continue
        between = _BETWEEN.match(segment[last.end():])
        return deadline, (_time_text(*between.groups()) if between else None)
    return deadline_from_title(text, posted_at)


def is_news(title: str | None) -> bool:
    """[보도자료]·[홍보안내]처럼 신청할 것이 없는 소식 글이면 True."""
    return bool(title and _NEWS_TAG.search(title))


def parse_keywords(text: str | None) -> list[str]:
    """'해커톤, 공모전,현장실습' → ['해커톤', '공모전', '현장실습']"""
    return [k.strip() for k in (text or "").replace("\n", ",").split(",") if k.strip()]


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text).lower()


def matched_keywords(title: str | None, keywords: list[str]) -> list[str]:
    """제목에 들어 있는 관심 키워드 (띄어쓰기·대소문자 무시)."""
    if not title:
        return []
    squashed = _squash(title)
    return [k for k in keywords if _squash(k) and _squash(k) in squashed]


def apply(notice: dict) -> dict:
    """자동 수집 공지에 제목 규칙 결과를 채운다. 이미 마감일이 있으면 건드리지 않는다."""
    out = dict(notice)
    if not out.get("deadline"):
        deadline, time_text = deadline_from_title(out.get("title"), out.get("posted_at"))
        if deadline:
            out["deadline"] = deadline
            out["deadline_time"] = time_text
    return out
