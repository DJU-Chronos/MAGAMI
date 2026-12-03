"""새 공지 이메일 알림 (Gmail SMTP + 앱 비밀번호).

필요한 환경 변수 (내 컴퓨터에서는 레포 최상위 .env, GitHub Actions를 수동 실행할 때는 Secrets):
    SMTP_USER       보내는 Gmail 주소
    SMTP_PASSWORD   Gmail 앱 비밀번호 16자리 (일반 비밀번호 아님)
    ALERT_EMAIL_TO  받는 주소 (쉼표로 여러 개)

선택:
    ALERT_KEYWORDS       관심 키워드 (쉼표로 여러 개). 제목에 들어 있는 공지를 메일 맨 위에 모은다
    ALERT_KEYWORDS_ONLY  true면 관심 키워드 공지만 메일로 보낸다 (목록 저장은 모두 한다)
"""

from __future__ import annotations

import os
import smtplib
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from urllib.parse import urlencode

from . import title_rules

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465
EVENT_MINUTES = 30  # calendar_sync.EVENT_MINUTES, extension/lib.js와 같게
WEEKDAYS = "월화수목금토일"


def settings_from_env() -> dict | None:
    user = os.environ.get("SMTP_USER", "").strip()
    password = os.environ.get("SMTP_PASSWORD", "").replace(" ", "").strip()
    to = [a.strip() for a in os.environ.get("ALERT_EMAIL_TO", "").split(",") if a.strip()]
    if not (user and password and to):
        return None
    return {"user": user, "password": password, "to": to}


def keywords_from_env() -> list[str]:
    return title_rules.parse_keywords(os.environ.get("ALERT_KEYWORDS"))


def keywords_only_from_env() -> bool:
    return os.environ.get("ALERT_KEYWORDS_ONLY", "").strip().lower() in ("1", "true", "yes", "y")


def calendar_url(notice: dict) -> str | None:
    """구글 캘린더 '일정 추가' 화면 링크 (extension/lib.js의 calendarUrl과 같은 일정)."""
    if not notice.get("deadline"):
        return None
    day = date.fromisoformat(notice["deadline"])
    if notice.get("deadline_time"):
        hour, minute = (int(x) for x in notice["deadline_time"].split(":"))
        end = datetime(day.year, day.month, day.day, hour, minute)
        start = end - timedelta(minutes=EVENT_MINUTES)
        dates = f"{start:%Y%m%dT%H%M00}/{end:%Y%m%dT%H%M00}"
    else:
        dates = f"{day:%Y%m%d}/{day + timedelta(days=1):%Y%m%d}"
    details = "\n".join(filter(None, [
        f"원문: {notice['url']}" if notice.get("url") else None,
        "마감이로 정리함 — 원문과 꼭 대조하세요.",
    ]))
    params = {
        "action": "TEMPLATE",
        "text": f"[마감] {notice.get('title') or '공지'}",
        "dates": dates,
        "details": details,
        "ctz": "Asia/Seoul",
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(params)


def _deadline_text(notice: dict) -> str:
    day = date.fromisoformat(notice["deadline"])
    text = f"{day:%m/%d}({WEEKDAYS[day.weekday()]})"
    return text + (f" {notice['deadline_time']}" if notice.get("deadline_time") else "")


def _notice_lines(n: dict, today: date, matched: list[str] | None = None) -> list[str]:
    date_text = n.get("posted_at") or "날짜 없음"
    tag = f" ★{', '.join(matched)}" if matched else ""
    lines = [f"■ [{n.get('channel') or '채널'}] {n.get('title') or '(제목 없음)'} ({date_text}){tag}"]
    if n.get("deadline"):
        if n["deadline"] < today.isoformat():
            lines.append(f"   마감: {_deadline_text(n)} — 이미 지났습니다.")
        else:
            lines.append(f"   마감: {_deadline_text(n)} (원문에서 한 번 더 확인하세요)")
            lines.append(f"   캘린더에 추가: {calendar_url(n)}")
    else:
        lines.append("   마감일 미확인 — 원문을 열고 크롬 확장 '이 공지 정리하기'로 확인하세요.")
    lines.append(f"   {n.get('url')}")
    lines.append("")
    return lines


def group(new_notices: list[dict], keywords: list[str]) -> tuple[list[tuple[dict, list[str]]], list[dict], list[dict]]:
    """(관심 키워드 공지와 일치 키워드, 그 밖의 공지, 보도자료·홍보 소식)으로 나눈다."""
    interest, others, news = [], [], []
    for n in new_notices:
        matched = title_rules.matched_keywords(n.get("title"), keywords)
        if matched:
            interest.append((n, matched))
        elif title_rules.is_news(n.get("title")):
            news.append(n)
        else:
            others.append(n)
    return interest, others, news


def build_message(
    new_notices: list[dict],
    *,
    sender: str,
    to: list[str],
    keywords: list[str] | None = None,
    today: date | None = None,
) -> EmailMessage:
    keywords = keywords or []
    today = today or date.today()
    interest, others, news = group(new_notices, keywords)
    known = sum(1 for n in new_notices if n.get("deadline") and not title_rules.is_news(n.get("title")))

    msg = EmailMessage()
    subject = f"[마감이] 새 공지 {len(new_notices)}건"
    if keywords:
        subject += f" · 관심 {len(interest)}건"
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(to)

    lines = [f"새 공지 {len(new_notices)}건이 올라왔습니다. 마감일을 제목에서 바로 읽은 공지는 {known}건입니다.", ""]
    if keywords:
        lines += [f"── 관심 키워드 공지 {len(interest)}건 ({', '.join(keywords)})", ""]
        for n, matched in interest:
            lines += _notice_lines(n, today, matched)
        if not interest:
            lines += ["   (이번에는 없습니다)", ""]
        lines += [f"── 그 밖의 신청·모집 공지 {len(others)}건", ""]
    for n in others:
        lines += _notice_lines(n, today)
    if news:
        lines += [f"── 보도자료·홍보 소식 {len(news)}건 (신청할 것 없음)", ""]
        for n in news:
            lines.append(f"· [{n.get('channel') or '채널'}] {n.get('title')} — {n.get('url')}")
        lines.append("")
    lines.append("— 마감이 (https://github.com/DJU-Chronos/MAGAMI)")
    msg.set_content("\n".join(lines))
    return msg


def send(
    new_notices: list[dict],
    settings: dict | None = None,
    smtp_factory=smtplib.SMTP_SSL,
    *,
    keywords: list[str] | None = None,
    keywords_only: bool | None = None,
) -> bool:
    """보냈으면 True. 보낼 공지가 없거나 설정이 없으면 보내지 않고 False."""
    keywords = keywords_from_env() if keywords is None else keywords
    keywords_only = keywords_only_from_env() if keywords_only is None else keywords_only
    if keywords and keywords_only:
        new_notices = [n for n in new_notices if title_rules.matched_keywords(n.get("title"), keywords)]
    if not new_notices:
        return False
    settings = settings or settings_from_env()
    if settings is None:
        print("이메일 설정(SMTP_USER, SMTP_PASSWORD, ALERT_EMAIL_TO)이 없어 알림을 건너뜁니다.")
        return False
    msg = build_message(new_notices, sender=settings["user"], to=settings["to"], keywords=keywords)
    with smtp_factory(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.login(settings["user"], settings["password"])
        smtp.send_message(msg)
    return True
