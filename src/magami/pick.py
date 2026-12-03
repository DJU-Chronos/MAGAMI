"""고를 공지 후보 만들기 → AI가 분류 → 사용자가 고른 공지만 캘린더에 등록.

매일 자동 수집한 공지(data/notices.json) 중에서 지금 신청할 수 있는 후보만 추려
AI(Claude Code 스킬 /magami-pick 또는 다른 AI 채팅)에게 넘긴다.
AI는 prompts/pick_notices.md 규칙대로 제목만 보고 카테고리를 나눠 보여 주고,
사용자는 번호만 고른다. 고른 공지는 구글 캘린더 커넥터로 등록한다 (docs/decisions.md D11).

    python -m magami.pick                    # 후보 표 (사람용)
    python -m magami.pick --json             # 후보 JSON (AI·스킬용)
    python -m magami.pick --event <id> [--deadline 2026-12-10] [--time 18:00]
                                             # 캘린더 커넥터에 넣을 일정 값
    python -m magami.pick --done <id> [<id> ...] [--deadline ...] [--time ...]
                                             # 캘린더에 넣은 공지 기록 (다음 후보에서 빠짐)

- 공지 원문(본문) 페이지는 열지 않는다. 제목·게시일·링크와 제목 속 마감일만 쓴다(D1, D10).
- 제목에 마감일이 없는 공지를 고르면, 사용자가 본문을 붙여넣거나 크롬 확장 결과를 주고
  AI가 prompts/extract_notice.md 규칙으로 마감일을 정리한 뒤 --deadline으로 넘긴다.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import notify, store, title_rules
from .calendar_sync import EVENT_MINUTES, REMIND_MINUTES, _description
from .extract import normalize_date, normalize_time

REPO_ROOT = Path(__file__).resolve().parents[2]
STORE_PATH = REPO_ROOT / "data" / "notices.json"
PICKED_PATH = REPO_ROOT / "data" / "picked.json"
RECENT_DAYS = 30  # 마감일을 모르는 공지는 게시일이 최근 30일 안인 것만 후보로
KST = timezone(timedelta(hours=9))

# 제목 앞뒤를 꾸미는 기호 (★, ▶ 등)는 표에서 뺀다
_DECORATION = re.compile(r"[★☆▶▷►◀◁■□◆◇●○※♥♡✔✅]+")


def today_kst() -> date:
    return datetime.now(KST).date()


def clean_title(title: str | None) -> str:
    """'★ ★[앵커사업단] 박람회 안내 ★ ★' → '[앵커사업단] 박람회 안내'"""
    text = _DECORATION.sub(" ", title or "")
    text = re.sub(r"\(\s*\)|\[\s*\]", " ", text)  # 기호를 빼고 남은 빈 괄호
    text = re.sub(r"([(\[])\s+", r"\1", re.sub(r"\s+([)\]])", r"\1", text))  # '( 11.9.' → '(11.9.'
    return " ".join(text.split()).strip(" _-")


# ---------------------------------------------------------------- 기록 (picked.json)


def load_picked(path: Path = PICKED_PATH) -> dict:
    path = Path(path)
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}는 {{공지 id: 기록}} 형식이어야 합니다.")
    return data


def save_picked(path: Path, picked: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(picked, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- 후보


def _is_open(notice: dict, today: date, recent_days: int) -> bool:
    """아직 신청할 수 있어 보이는 공지면 True."""
    if notice.get("deadline"):
        return notice["deadline"] >= today.isoformat()
    posted = notice.get("posted_at")
    if not posted:
        return True
    return posted >= (today - timedelta(days=recent_days)).isoformat()


def candidates(
    notices: list[dict],
    picked: dict | None = None,
    *,
    today: date | None = None,
    recent_days: int = RECENT_DAYS,
    include_picked: bool = False,
) -> list[dict]:
    """AI에게 넘길 후보. 보도자료·홍보 글, 공지 아님으로 정리된 글, 마감 지난 글, 이미 등록한 글은 뺀다."""
    today = today or today_kst()
    picked = picked or {}
    out = []
    for n in notices:
        if title_rules.is_news(n.get("title")):
            continue
        if n.get("is_notice") is False:
            continue
        if not _is_open(n, today, recent_days):
            continue
        if n["id"] in picked and not include_picked:
            continue
        out.append(n)
    # 마감이 가까운 것 먼저, 마감일 모르는 것은 최근 게시 순으로 뒤에
    with_due = sorted((n for n in out if n.get("deadline")), key=lambda n: (n["deadline"], n.get("deadline_time") or "23:59"))
    no_due = sorted((n for n in out if not n.get("deadline")), key=lambda n: n.get("posted_at") or "", reverse=True)
    return with_due + no_due


def _due_source(notice: dict) -> str | None:
    if not notice.get("deadline"):
        return None
    return "제목" if notice.get("source") == "auto" else "정리됨"


def to_row(no: int, notice: dict, today: date | None = None) -> dict:
    """AI·사람에게 보여 줄 후보 1건 (원문 본문은 넣지 않는다)."""
    today = today or today_kst()
    deadline = notice.get("deadline")
    row = {
        "no": no,
        "id": notice["id"],
        "channel": notice.get("channel"),
        "posted_at": notice.get("posted_at"),
        "title": clean_title(notice.get("title")),
        "deadline": deadline,
        "deadline_time": notice.get("deadline_time"),
        "deadline_from": _due_source(notice),
        "d_day": (date.fromisoformat(deadline) - today).days if deadline else None,
        "url": notice.get("url"),
    }
    for key in ("target", "how_to_apply", "apply_start", "apply_end"):
        if notice.get(key):
            row[key] = notice[key]
    return row


# ---------------------------------------------------------------- 캘린더 일정


def event_for(notice: dict, deadline: str | None = None, time_text: str | None = None, **extra) -> dict:
    """구글 캘린더 커넥터(create_event)에 넣을 값.

    calendar_sync.build_event와 같은 일정이다: 마감 시각이 있으면 그 시각에 끝나는 30분 일정,
    없으면 마감일 하루 종일 일정. 하루 전 알림. 설명에 원문 링크와 공지 id를 넣어 중복 확인에 쓴다.
    """
    notice = dict(notice)
    notice.update({k: v for k, v in extra.items() if v})  # 본문에서 정리한 대상·신청 방법 등
    if deadline:
        notice["deadline"] = deadline
        notice["deadline_time"] = time_text
    if not notice.get("deadline"):
        raise ValueError(f"마감일이 없습니다. 본문을 정리해 --deadline으로 넘겨 주세요: {notice.get('title')!r}")
    day = date.fromisoformat(notice["deadline"])
    title = clean_title(notice.get("title")) or "제목 없음"
    event = {
        "summary": f"[마감] {title}",
        "description": f"{_description(notice)}\nmagami_id: {notice['id']}",
        "overrideReminders": [{"method": "popup", "minutes": REMIND_MINUTES}],
    }
    if notice.get("deadline_time"):
        hour, minute = (int(x) for x in notice["deadline_time"].split(":"))
        end = datetime(day.year, day.month, day.day, hour, minute)
        start = end - timedelta(minutes=EVENT_MINUTES)
        event.update(startTime=start.isoformat(timespec="seconds"), endTime=end.isoformat(timespec="seconds"), allDay=False)
    else:
        event.update(
            startTime=f"{day.isoformat()}T00:00:00",
            endTime=f"{(day + timedelta(days=1)).isoformat()}T00:00:00",
            allDay=True,
        )
    event["calendar_url"] = notify.calendar_url(notice)  # 커넥터가 없을 때 쓰는 '일정 추가' 링크
    return event


# ---------------------------------------------------------------- 실행


def last_collected(store_path: Path) -> str | None:
    """마지막 수집 시각. magami.daily는 새 공지가 없어도 목록 파일을 다시 저장하므로 파일 저장 시각을 쓴다."""
    path = Path(store_path)
    if not path.exists():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime, KST).isoformat(timespec="seconds")


def _find(notices: list[dict], notice_id: str) -> dict:
    for n in notices:
        if n["id"] == notice_id:
            return n
    raise SystemExit(f"공지 id를 찾지 못했습니다: {notice_id}")


def _print_table(rows: list[dict], last_collected: str | None) -> None:
    print(f"마지막 수집: {last_collected or '없음'} · 후보 {len(rows)}건")
    for r in rows:
        if r["deadline"]:
            due = f"마감 {r['deadline']}" + (f" {r['deadline_time']}" if r["deadline_time"] else "") + f" (D-{r['d_day']})"
        else:
            due = "마감일 원문 확인"
        print(f"{r['no']:>3}. [{r['channel']}] {r['title']} | {due} | {r['url']}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="고를 공지 후보를 만들고, 고른 공지를 캘린더 일정 값으로 바꿉니다.")
    parser.add_argument("--store", default=str(STORE_PATH))
    parser.add_argument("--picked", default=str(PICKED_PATH))
    parser.add_argument("--json", action="store_true", help="후보를 JSON으로 출력 (AI·스킬용)")
    parser.add_argument("--days", type=int, default=RECENT_DAYS, help="마감일 모르는 공지를 게시일 기준 며칠까지 보여 줄지")
    parser.add_argument("--all", action="store_true", help="이미 캘린더에 넣은 공지도 보여 주기")
    parser.add_argument("--event", metavar="ID", help="이 공지의 캘린더 일정 값을 JSON으로 출력")
    parser.add_argument("--done", nargs="+", metavar="ID", help="캘린더에 넣은 공지로 기록")
    parser.add_argument("--deadline", help="본문에서 정리한 마감일 (YYYY-MM-DD)")
    parser.add_argument("--time", help="본문에서 정리한 마감 시각 (HH:MM)")
    parser.add_argument("--target", help="본문에서 정리한 대상 (일정 설명에 넣음)")
    parser.add_argument("--how", help="본문에서 정리한 신청 방법 (일정 설명에 넣음, 개인 연락처 제외)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    notices = store.load(Path(args.store))
    if not notices:
        print("공지 목록이 비어 있습니다. 먼저 `python -m magami.daily`로 메인 공지 칸을 수집하세요. (하루 1회)")
        return 1

    deadline = normalize_date(args.deadline) if args.deadline else None
    time_text = normalize_time(args.time) if args.time else None
    if args.deadline and not deadline:
        raise SystemExit(f"마감일 형식이 아닙니다: {args.deadline} (YYYY-MM-DD)")

    if args.event:
        event = event_for(_find(notices, args.event), deadline, time_text, target=args.target, how_to_apply=args.how)
        print(json.dumps(event, ensure_ascii=False, indent=2))
        return 0

    if args.done:
        picked = load_picked(Path(args.picked))
        now = datetime.now(KST).isoformat(timespec="seconds")
        for notice_id in args.done:
            n = _find(notices, notice_id)
            picked[notice_id] = {
                "title": clean_title(n.get("title")),
                "deadline": deadline or n.get("deadline"),
                "deadline_time": time_text if deadline else n.get("deadline_time"),
                "url": n.get("url"),
                "registered_at": now,
            }
        save_picked(Path(args.picked), picked)
        print(f"캘린더에 넣은 공지 {len(args.done)}건을 기록했습니다. 다음 후보에서는 빠집니다.")
        return 0

    rows = [to_row(i, n) for i, n in enumerate(candidates(
        notices, load_picked(Path(args.picked)), recent_days=args.days, include_picked=args.all), start=1)]
    last = last_collected(Path(args.store))
    if args.json:
        print(json.dumps({"today": today_kst().isoformat(), "last_collected": last, "candidates": rows},
                         ensure_ascii=False, indent=2))
    else:
        _print_table(rows, last)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
