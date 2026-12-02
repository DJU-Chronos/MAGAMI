"""정답 자료와 AI 정리 결과를 비교해 마감일 정확도를 잰다.

    python tests/eval_accuracy.py --check                  # 정답 파일 형식만 검사 (API 호출 없음)
    python tests/eval_accuracy.py --set tuning             # 튜닝용: 프롬프트 고칠 때
    python tests/eval_accuracy.py                          # 평가용(eval) 30건: 최종 측정
    python tests/eval_accuracy.py --predictions pred.json  # 이미 받은 AI 결과로만 채점 (API 호출 없음)

입력
    data/ground_truth/<set>/<id>.json   정답 (docs/schema.md 형식, 원문과 대조해 확정)
    data/raw/<id>.txt                   공지 본문 (각자 컴퓨터에만, 레포에 올리지 않음)
    data/raw/<id>.png / .jpg            (선택) 포스터 이미지

출력
    화면 요약 + reports/accuracy/<set>-<날짜시각>.md (틀린 공지 목록 포함, 본문은 넣지 않음)
    AI 결과는 data/raw/<set>_predictions.json에 저장 (레포에 올리지 않음, --predictions로 다시 채점 가능)

정확도 기준 (docs/schema.md)
    주 지표  마감일 정확도 = deadline 완전 일치 건수 / 전체 (정답 null + AI null 도 일치)
    보조     공지 판별(is_notice), 신청 시작일(apply_start), 마감 시각(deadline_time) 정확도
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from magami import extract as ex  # noqa: E402

GT_DIR = ROOT / "data" / "ground_truth"
RAW_DIR = ROOT / "data" / "raw"
REPORT_DIR = ROOT / "reports" / "accuracy"
SETS = ("eval", "tuning")
METRICS = (
    ("deadline", "**마감일 정확도**", "90% 이상"),
    ("is_notice", "공지 판별 정확도", "-"),
    ("apply_start", "신청 시작일 정확도", "-"),
    ("deadline_time", "마감 시각 정확도", "-"),
)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^\d{2}:\d{2}$")


# ---------------------------------------------------------------- 정답 읽기·검사

def load_truth(set_name: str, gt_dir: Path = GT_DIR) -> list[dict]:
    folder = gt_dir / set_name
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def check_truth(truth: dict, file_name: str | None = None) -> list[str]:
    """정답 1건의 형식 문제를 돌려준다. 문제가 없으면 빈 목록."""
    problems = []
    missing = [k for k in ex.SCHEMA_ORDER if k not in truth]
    if missing:
        problems.append(f"빠진 항목: {', '.join(missing)}")
    if file_name and truth.get("id") and file_name != f"{truth['id']}.json":
        problems.append(f"파일 이름이 id와 다름: {file_name}")
    if truth.get("url") and truth.get("id") != ex.make_id(truth["url"]):
        problems.append(f"id가 원문 링크로 만든 값({ex.make_id(truth['url'])})과 다름")
    if truth.get("source") not in ex.SOURCES:
        problems.append(f"source는 {'/'.join(ex.SOURCES)} 중 하나")
    if not isinstance(truth.get("is_notice"), bool):
        problems.append("is_notice는 true/false")
    for key in ("posted_at", "apply_start", "apply_end", "deadline"):
        value = truth.get(key)
        if value is not None and not DATE_RE.match(str(value)):
            problems.append(f"{key} 형식은 YYYY-MM-DD 또는 null: {value}")
    value = truth.get("deadline_time")
    if value is not None and not TIME_RE.match(str(value)):
        problems.append(f"deadline_time 형식은 HH:MM 또는 null: {value}")
    if truth.get("is_notice") is False and any(truth.get(k) for k in ("apply_start", "apply_end", "deadline", "deadline_time")):
        problems.append("공지가 아닌 글(is_notice false)은 일정 항목이 모두 null")
    if truth.get("deadline_time") and not truth.get("deadline"):
        problems.append("deadline_time만 있고 deadline이 없음")
    return problems


def check_all(gt_dir: Path = GT_DIR) -> dict[str, list[str]]:
    """모든 정답 파일 검사. {파일: [문제...]} (문제 있는 파일만). 같은 id가 두 세트에 있어도 문제."""
    result: dict[str, list[str]] = {}
    seen: dict[str, str] = {}
    for set_name in SETS:
        for path in sorted((gt_dir / set_name).glob("*.json")):
            rel = f"{set_name}/{path.name}"
            try:
                truth = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                result[rel] = [f"JSON 형식 오류: {exc}"]
                continue
            problems = check_truth(truth, path.name)
            if truth.get("id") in seen:
                problems.append(f"같은 공지가 {seen[truth['id']]}에도 있음")
            seen.setdefault(truth.get("id"), rel)
            if problems:
                result[rel] = problems
    return result


# ---------------------------------------------------------------- AI 결과 받기

def find_image(notice_id: str, raw_dir: Path = RAW_DIR) -> tuple[bytes | None, str]:
    for ext, mime in ((".png", "image/png"), (".jpg", "image/jpeg"), (".jpeg", "image/jpeg")):
        path = raw_dir / f"{notice_id}{ext}"
        if path.exists():
            return path.read_bytes(), mime
    return None, "image/png"


def predict(truth: dict, *, raw_dir: Path = RAW_DIR, extract=ex.extract, retries: int = 3, wait: float = 20) -> dict:
    """본문(+포스터)을 AI에 넣어 결과를 받는다. 사용량 한도(429)면 기다렸다가 다시 시도한다."""
    text_path = raw_dir / f"{truth['id']}.txt"
    text = text_path.read_text(encoding="utf-8") if text_path.exists() else ""
    image, mime = find_image(truth["id"], raw_dir)
    if not text.strip() and image is None:
        raise FileNotFoundError(f"본문·포스터 파일이 없습니다: {text_path}")
    for attempt in range(retries):
        try:
            return extract(text, url=truth.get("url"), posted_at=truth.get("posted_at"), channel=truth.get("channel"),
                           image=image, image_mime=mime, today=truth.get("posted_at"))
        except Exception as exc:  # noqa: BLE001 - 한도 초과만 다시 시도
            if attempt + 1 < retries and ("429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc)):
                time.sleep(wait * (attempt + 1))
                continue
            raise
    raise RuntimeError("unreachable")


# ---------------------------------------------------------------- 채점·보고서

def score(pairs: list[tuple[dict, dict]]) -> dict:
    """(정답, AI) 쌍들을 채점한다. AI 결과가 없거나 오류면 빈 dict로 두어 틀린 것으로 센다."""
    result: dict = {"total": len(pairs)}
    for key, _, _ in METRICS:
        result[key] = sum(1 for t, p in pairs if p and t.get(key) == p.get(key))
    result["wrong"] = [
        {"id": t["id"], "title": t.get("title"), "truth": t.get("deadline"), "ai": p.get("deadline") if p else None,
         "error": p.get("_error") if p else "결과 없음"}
        for t, p in pairs if not p or t.get("deadline") != p.get("deadline")
    ]
    result["notice_wrong"] = [
        {"id": t["id"], "title": t.get("title"), "truth": t.get("is_notice"), "ai": p.get("is_notice") if p else None}
        for t, p in pairs if p and t.get("is_notice") != p.get("is_notice")
    ]
    return result


def pct(ok: int, total: int) -> str:
    return f"{ok}/{total} ({ok / total * 100:.1f}%)" if total else "-"


def to_markdown(set_name: str, result: dict, *, model: str, measured_at: datetime) -> str:
    total = result["total"]
    lines = [
        f"# 정확도 평가 — {'평가용' if set_name == 'eval' else '튜닝용'} ({set_name}) {total}건",
        "",
        f"- 측정 시각: {measured_at:%Y-%m-%d %H:%M} (한국 시간)",
        f"- 모델: `{model}`",
        "- 프롬프트: [`prompts/extract_notice.md`](../../prompts/extract_notice.md)",
        "- 정답 자료: [`data/ground_truth/" + set_name + "/`](../../data/ground_truth/" + set_name + "/)",
        "",
        "| 지표 | 결과 | 목표 |",
        "|---|---|---|",
    ]
    for key, label, goal in METRICS:
        value = pct(result[key], total)
        lines.append(f"| {label} | {'**' + value + '**' if key == 'deadline' else value} | {goal} |")
    lines += ["", "## 마감일이 틀린 공지", ""]
    if result["wrong"]:
        lines += ["| id | 제목 | 정답 | AI | 비고 |", "|---|---|---|---|---|"]
        lines += [f"| {w['id']} | {w['title']} | {w['truth']} | {w['ai']} | {w['error'] or ''} |" for w in result["wrong"]]
    else:
        lines.append("없음")
    lines += ["", "## 공지 판별이 틀린 글", ""]
    if result["notice_wrong"]:
        lines += ["| id | 제목 | 정답 | AI |", "|---|---|---|---|"]
        lines += [f"| {w['id']} | {w['title']} | {w['truth']} | {w['ai']} |" for w in result["notice_wrong"]]
    else:
        lines.append("없음")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- 명령줄

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="마감일 정확도를 측정합니다.")
    parser.add_argument("--set", default="eval", choices=SETS)
    parser.add_argument("--check", action="store_true", help="정답 파일 형식만 검사")
    parser.add_argument("--predictions", help="AI 결과 JSON 목록 파일 (있으면 API를 부르지 않음)")
    parser.add_argument("--save-predictions", help="이번 AI 결과를 저장할 파일 (기본: data/raw/<set>_predictions.json)")
    parser.add_argument("--delay", type=float, default=4.0, help="AI 호출 사이 대기 초 (무료 사용량 한도 대비)")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    problems = check_all()
    if problems:
        for name, items in problems.items():
            print(f"[형식 오류] {name}: " + " / ".join(items))
        return 1
    if args.check:
        counts = {s: len(list((GT_DIR / s).glob("*.json"))) for s in SETS}
        print(f"정답 파일 형식 이상 없음 (eval {counts['eval']}건, tuning {counts['tuning']}건)")
        return 0

    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
    except ImportError:
        pass

    truths = load_truth(args.set)
    if not truths:
        print(f"data/ground_truth/{args.set}/ 에 정답 파일이 없습니다.")
        return 1

    if args.predictions:
        by_id = {p["id"]: p for p in json.loads(Path(args.predictions).read_text(encoding="utf-8"))}
        preds = [by_id.get(t["id"], {}) for t in truths]
    else:
        preds = []
        for i, t in enumerate(truths, 1):
            print(f"[{i}/{len(truths)}] {t['id']}", flush=True)
            try:
                preds.append(predict(t))
            except Exception as exc:  # noqa: BLE001 - 한 건 실패해도 나머지는 계속
                print(f"   실패: {exc}")
                preds.append({"id": t["id"], "_error": str(exc)[:120]})
            if i < len(truths):
                time.sleep(args.delay)
        save = Path(args.save_predictions) if args.save_predictions else RAW_DIR / f"{args.set}_predictions.json"
        save.parent.mkdir(parents=True, exist_ok=True)
        save.write_text(json.dumps(preds, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"AI 결과 저장: {save}")

    result = score(list(zip(truths, preds)))
    model = os.environ.get("GEMINI_MODEL") or ex.DEFAULT_MODEL
    now = datetime.now(ex.KST)
    report = to_markdown(args.set, result, model=model, measured_at=now)
    out = REPORT_DIR / f"{args.set}-{now:%Y%m%d-%H%M}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(report)
    print(f"보고서 저장: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
