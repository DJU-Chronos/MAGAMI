"""하루 1회 자동 실행: 메인 공지 칸 수집 → 목록 저장 → 새 공지 이메일 알림.

내 컴퓨터의 작업 스케줄러(scripts/setup_daily_windows.ps1)가 하루 1번 실행한다 (docs/decisions.md D8).
GitHub Actions(.github/workflows/daily.yml)는 연결 확인용 수동 실행만 남아 있다. 직접 실행할 때:
    python -m magami.daily --store data/notices.json --dry-run

수집기는 src/magami/collect_homepage.py의 collect(channel) 함수를 쓴다.
    collect(channel: dict) -> list[dict]
    - channel: config/channels.yaml의 homepages 항목 하나 (name, url, ...)
    - 돌려주는 값: docs/schema.md 형식의 공지 목록 (source="auto", 제목·날짜·링크만)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import notify, store, title_rules

REPO_ROOT = Path(__file__).resolve().parents[2]
CHANNELS_PATH = REPO_ROOT / "config" / "channels.yaml"


def load_channels(path: Path = CHANNELS_PATH) -> list[dict]:
    import yaml

    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    homepages = data.get("homepages") or []
    return [c for c in homepages if c.get("enabled") and c.get("robots_allowed")]


def collect_all(channels: list[dict], collect) -> tuple[list[dict], list[str]]:
    """채널 하나가 실패해도 나머지는 계속 수집한다."""
    notices, errors = [], []
    for channel in channels:
        try:
            notices.extend(collect(channel))
        except Exception as exc:  # noqa: BLE001 - 채널별 오류를 기록하고 계속
            errors.append(f"{channel.get('name')}: {exc}")
    return notices, errors


def run(store_path: Path, *, dry_run: bool = False, collect=None, channels=None) -> int:
    if collect is None:
        try:
            from .collect_homepage import collect
        except ImportError:
            print("수집기(src/magami/collect_homepage.py)가 아직 없습니다. 수집을 건너뜁니다.")
            return 0
    channels = load_channels() if channels is None else channels
    if not channels:
        print("수집할 채널이 없습니다. config/channels.yaml에서 enabled·robots_allowed를 확인하세요.")
        return 0

    incoming, errors = collect_all(channels, collect)
    # 제목에 적힌 마감일은 원문을 열지 않고 채운다 (이미 저장된 공지의 빈 마감일도 merge가 채움)
    incoming = [title_rules.apply(n) for n in incoming]
    merged, new = store.merge(store.load(store_path), incoming)
    from_title = sum(1 for n in incoming if n.get("deadline"))
    print(f"채널 {len(channels)}곳 · 가져온 공지 {len(incoming)}건 · 새 공지 {len(new)}건 · 제목에서 마감일 확인 {from_title}건")
    for err in errors:
        print(f"[오류] {err}")

    if dry_run:
        keywords = notify.keywords_from_env()
        for n in new:
            mark = "★" if title_rules.matched_keywords(n.get("title"), keywords) else " "
            due = f" | 마감 {n['deadline']}" + (f" {n['deadline_time']}" if n.get("deadline_time") else "") if n.get("deadline") else ""
            print(f"  NEW{mark} {n.get('channel')} | {n.get('title')}{due} | {n.get('url')}")
        return 0

    # 메일을 먼저 보낸다. 실패하면 저장하지 않아서 다음 실행 때 같은 공지를 다시 알린다
    if notify.send(new):
        print("새 공지 이메일을 보냈습니다.")
    store.save(store_path, merged)
    # 모든 채널이 실패했을 때만 실패로 끝내서 Actions에 빨간 표시가 나게 한다
    return 1 if errors and len(errors) == len(channels) else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="메인 공지 칸을 수집하고 새 공지를 알립니다.")
    parser.add_argument("--store", default=str(REPO_ROOT / "data" / "notices.json"))
    parser.add_argument("--dry-run", action="store_true", help="저장·알림 없이 결과만 출력")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        from dotenv import load_dotenv

        load_dotenv(REPO_ROOT / ".env")  # 이미 있는 환경 변수(Actions 수동 실행 때의 Secrets 등)는 덮어쓰지 않는다
    except ImportError:
        pass
    return run(Path(args.store), dry_run=args.dry_run)


if __name__ == "__main__":
    raise SystemExit(main())
