"""공지 체크 화면: 공지 목록을 원문 링크와 함께 보여 주고, 캘린더에 넣을 공지를 체크한다.

실행:
    streamlit run app/streamlit_app.py

- 목록: 내 컴퓨터 data/notices.json(기본, 매일 실행 결과) 또는 GitHub data 브랜치
- 크롬 확장에서 저장한 JSON을 올리면 같은 id 공지의 마감일이 채워진다.
- 프롬프트 방식(AI 채팅) 결과는 원문 링크와 함께 붙여넣어 추가한다.
- 마감일이 없는 공지는 "미확인"으로 보여 준다.
- 기본은 "추천만 보기": 지금 신청할 수 있어 보이는 공지만 카테고리별로 묶어 보여 준다.
  (카테고리는 제목 단어 규칙 src/magami/categories.py, 추천 기준은 magami.pick.candidates와 같다)
- 관심 키워드(.env의 ALERT_KEYWORDS 또는 왼쪽 입력)가 제목에 있으면 ★로 표시하고 카테고리 안에서 위로 올린다.
- 올린 JSON은 버튼 한 번으로 내 컴퓨터 data/notices.json에 합쳐 저장할 수 있다.
- 체크한 공지는 버튼 한 번으로 내 구글 캘린더에 등록한다 (src/magami/calendar_sync.py).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
try:
    from magami import calendar_sync, categories, pick, store, title_rules
except ImportError:  # pip install -e . 을 하지 않고 실행한 경우
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from magami import calendar_sync, categories, pick, store, title_rules

DEFAULT_URL = "https://raw.githubusercontent.com/DJU-Chronos/MAGAMI/data/notices.json"
DEFAULT_LOCAL = REPO_ROOT / "data" / "notices.json"
SOURCE_GITHUB = "GitHub data 브랜치 (수동 실행 결과)"
SOURCE_LOCAL = "내 컴퓨터 파일"
KST = timezone(timedelta(hours=9))
UNKNOWN = "미확인"

# ---------------------------------------------------------------- 화면과 상관없는 처리 (테스트 대상)


def today_kst() -> date:
    return datetime.now(KST).date()


def parse_upload(raw: bytes) -> list[dict]:
    """크롬 확장 JSON 한 파일을 공지 목록으로 바꾼다.

    공지 1건(객체)과 여러 건(배열) 모두 받는다. id가 없는 항목은 뺀다.
    형식이 틀리면 ValueError.
    """
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"JSON 파일이 아닙니다 ({exc})") from exc
    items = data if isinstance(data, list) else [data]
    if not all(isinstance(n, dict) for n in items):
        raise ValueError("공지(객체) 또는 공지 목록(배열)이어야 합니다")
    notices = [n for n in items if n.get("id")]
    if not notices:
        raise ValueError("id가 있는 공지가 없습니다")
    return notices


def parse_prompt(text: str, url: str, posted_at: str = "", channels: list[dict] | None = None) -> dict:
    """프롬프트 방식(AI 채팅)의 답을 공지 1건으로 바꾼다. 원문 링크로 id를 만든다.

    답이 JSON이 아니거나 행사명·링크가 없으면 ValueError.
    """
    from magami import extract

    url, posted_at = url.strip(), posted_at.strip()
    if not url.startswith(("https://", "http://")) or not site_of(url)[0]:
        raise ValueError("원문 링크를 https://부터 넣어 주세요")
    if posted_at and not extract.normalize_date(posted_at):
        raise ValueError("게시일은 2026-11-20처럼 넣어 주세요")
    try:
        fields = extract.parse_response(text)
    except json.JSONDecodeError as exc:
        raise ValueError("AI 답의 JSON 형식이 깨졌습니다. 중괄호 { } 전체를 다시 복사해 주세요") from exc
    if not fields["title"]:
        raise ValueError("AI 답에 행사명(title)이 없습니다")
    return extract.make_notice(
        fields, url=url, source="prompt", channel=channel_name(url, channels or []), posted_at=posted_at or None)


def load_channels() -> list[dict]:
    """config/channels.yaml의 채널 목록. 읽을 수 없으면 빈 목록 (이름만 덜 예쁘게 보인다)."""
    from magami import daily

    try:
        return daily.load_channels()
    except Exception:  # noqa: BLE001
        return []


def channel_name(url: str | None, channels: list[dict]) -> str | None:
    """원문 링크로 채널 이름을 찾는다. 모르는 사이트면 주소의 사이트 부분, 링크가 없으면 None."""
    host, first = site_of(url)
    if not host:
        return None
    for c in channels:
        if site_of(c.get("url")) == (host, first):
            return c.get("name") or host
    if (host == "instagram.com" or host.endswith(".instagram.com")) and first not in ("", "p", "reel", "reels", "tv"):
        return f"@{first}"
    return host


def site_of(url: str | None) -> tuple[str, str]:
    """링크의 (사이트, 경로 첫 칸). 예: https://www.dju.ac.kr/sw/main.do → ('www.dju.ac.kr', 'sw')"""
    from urllib.parse import urlparse

    parsed = urlparse(url or "")
    parts = [p for p in parsed.path.split("/") if p]
    return parsed.netloc.lower(), parts[0] if parts else ""


def name_channels(notices: list[dict], channels: list[dict]) -> list[dict]:
    """채널이 비었거나 주소로 적힌 공지(크롬 확장: 'www.dju.ac.kr/sw')에 채널 이름을 넣는다."""
    result = []
    for n in notices:
        host, first = site_of(n.get("url"))
        name = channel_name(n.get("url"), channels)
        if name and (n.get("channel") or "") in ("", host, f"{host}/{first}"):
            n = {**n, "channel": name}
        result.append(n)
    return result


def combine(base: list[dict], uploads: list[list[dict]]) -> list[dict]:
    """목록과 업로드한 파일들을 id 기준으로 합친다.

    업로드한 쪽 값이 이긴다(나중에 올린 파일일수록 우선). 비어 있는 칸만 다른 쪽에서 채운다.
    """
    extension: list[dict] = []
    for notices in uploads:
        extension = store.merge(notices, extension)[0]
    return store.merge(extension, base)[0]


def display_path(path: Path) -> str:
    """레포 안의 파일은 data/notices.json처럼, 밖의 파일은 파일 이름만 짧게 보여 준다."""
    try:
        return Path(path).resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return Path(path).name


def save_merged(path: Path, notices: list[dict]) -> tuple[int, int]:
    """notices를 path 파일에 합쳐 저장한다. 파일에 있던 공지는 지우지 않는다.

    같은 공지는 notices 쪽 값이 이기고, 비어 있는 칸만 파일 쪽에서 채운다.
    (저장 후 공지 수, 파일에 새로 들어간 공지 수)를 돌려준다.
    """
    path = Path(path)
    existing = store.load(path)
    old_ids = {n["id"] for n in existing}
    merged = store.merge(notices, existing)[0]
    store.save(path, merged)
    return len(merged), sum(1 for n in merged if n["id"] not in old_ids)


ADDED, EXISTS, SKIPPED, FAILED = "등록함", "이미 등록됨", "건너뜀", "실패"


def register(notices: list[dict], get_service) -> list[tuple[dict, str, str]]:
    """체크한 공지를 캘린더에 등록하고 공지별 (공지, 결과, 설명)을 돌려준다.

    마감일이 없는 공지는 건너뛴다. 등록할 공지가 하나도 없으면 구글 로그인도 하지 않는다.
    get_service()의 오류(credentials.json 없음 등)는 그대로 올려 보낸다.
    """
    results = [(n, SKIPPED, "마감일 미확인 — 크롬 확장으로 마감일을 채운 뒤 등록하세요") for n in notices if not n.get("deadline")]
    targets = [n for n in notices if n.get("deadline")]
    if not targets:
        return results
    service = get_service()
    for n in targets:
        try:
            status = calendar_sync.add_notice(service, n)
        except Exception as exc:  # noqa: BLE001 - 공지별로 알리고 계속
            results.append((n, FAILED, str(exc)))
        else:
            when = f"{n['deadline']} {n.get('deadline_time') or '(하루 종일)'}"
            results.append((n, ADDED if status == "added" else EXISTS, when))
    order = {ADDED: 0, EXISTS: 1, SKIPPED: 2, FAILED: 3}
    return sorted(results, key=lambda r: order[r[1]])


def visible(notices: list[dict], *, only_deadline: bool = False, hide_past: bool = False, today: date | None = None) -> list[dict]:
    """표에 보일 공지. 공지가 아니라고 정리된 글(is_notice false)은 항상 숨긴다."""
    today_iso = (today or today_kst()).isoformat()
    shown = []
    for n in notices:
        if n.get("is_notice") is False:
            continue
        deadline = n.get("deadline")
        if only_deadline and not deadline:
            continue
        if hide_past and deadline and deadline < today_iso:
            continue
        shown.append(n)
    # 마감이 가까운 순, 마감일 미확인은 아래에 최근 게시일 순
    with_deadline = sorted((n for n in shown if n.get("deadline")), key=lambda n: (n["deadline"], n.get("deadline_time") or "99:99"))
    without = sorted((n for n in shown if not n.get("deadline")), key=lambda n: n.get("posted_at") or "", reverse=True)
    return with_deadline + without


def counts(notices: list[dict]) -> tuple[int, int, int]:
    """(공지 수, 마감일 확인됨, 미확인). is_notice false는 세지 않는다."""
    notices = [n for n in notices if n.get("is_notice") is not False]
    known = sum(1 for n in notices if n.get("deadline"))
    return len(notices), known, len(notices) - known


def recommended_ids(notices: list[dict], today: date | None = None) -> set[str]:
    """추천할 공지 id. /magami-pick 후보와 같은 기준이다 (magami.pick.candidates).

    보도자료·홍보 글, 공지 아님으로 정리된 글, 마감 지난 글은 빼고,
    마감일을 모르는 글은 게시일이 최근 30일 안인 것만 남긴다.
    """
    return {n["id"] for n in pick.candidates(notices, today=today or today_kst())}


def category_of(notice: dict) -> str:
    return categories.categorize(notice.get("title"))


def interest_of(notice: dict, keywords: list[str]) -> list[str]:
    return title_rules.matched_keywords(notice.get("title"), keywords) if keywords else []


def arrange(
    notices: list[dict],
    *,
    recommend_ids: set[str] | None = None,
    selected: list[str] | None = None,
    keywords: list[str] | None = None,
) -> list[dict]:
    """visible()로 거른 목록을 카테고리 순서로 묶는다.

    recommend_ids가 있으면 그 공지만, selected가 있으면 그 카테고리만 남긴다.
    한 카테고리 안에서는 관심 키워드 공지가 먼저, 나머지는 visible()의 순서(마감 가까운 순)를 지킨다.
    """
    keywords = keywords or []
    rows = [n for n in notices if recommend_ids is None or n["id"] in recommend_ids]
    if selected is not None:
        rows = [n for n in rows if category_of(n) in selected]
    return sorted(rows, key=lambda n: (categories.rank(category_of(n)), not interest_of(n, keywords)))


def category_counts(notices: list[dict]) -> list[tuple[str, int]]:
    """카테고리별 공지 수 (카테고리 순서, 0건은 뺌)."""
    found: dict[str, int] = {}
    for n in notices:
        found[category_of(n)] = found.get(category_of(n), 0) + 1
    return sorted(found.items(), key=lambda kv: categories.rank(kv[0]))


def env_keywords() -> str:
    """.env의 ALERT_KEYWORDS (메일 알림과 같은 관심 키워드)."""
    return os.environ.get("ALERT_KEYWORDS", "")


def table_rows(notices: list[dict], checked: set[str], keywords: list[str] | None = None) -> list[dict]:
    return [
        {
            "id": n["id"],
            "등록": n["id"] in checked,
            "카테고리": category_of(n),
            "관심": "★ " + ", ".join(interest_of(n, keywords or [])) if interest_of(n, keywords or []) else "",
            "마감일": n.get("deadline") or UNKNOWN,
            "시각": n.get("deadline_time") or "",
            "제목": n.get("title") or "(제목 없음)",
            "채널": n.get("channel") or "",
            "게시일": n.get("posted_at") or "",
            "원문": n.get("url") or "",
        }
        for n in notices
    ]


# ---------------------------------------------------------------- 목록 불러오기


def fetch_github(url: str) -> list[dict] | None:
    """data 브랜치의 notices.json. 아직 없으면(404) None."""
    import requests

    res = requests.get(url, timeout=15)
    if res.status_code == 404:
        return None
    res.raise_for_status()
    data = json.loads(res.content.decode("utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError("공지 목록(JSON 배열)이 아닙니다")
    return data


# ---------------------------------------------------------------- 화면


def main() -> None:
    import pandas as pd
    import streamlit as st
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")  # GOOGLE_CALENDAR_ID (없으면 기본 캘린더)
    st.set_page_config(page_title="마감이 공지 체크", page_icon="📅", layout="wide")

    @st.cache_data(ttl=600, show_spinner="GitHub에서 공지 목록을 가져오는 중...")
    def cached_github(url: str):
        return fetch_github(url)

    st.title("📅 마감이 공지 체크")
    st.warning("마감일·시각은 AI가 정리한 값이라 틀릴 수 있습니다. 캘린더에 넣기 전에 **원문과 꼭 대조하세요.**")

    # ---- 왼쪽 메뉴
    with st.sidebar:
        st.header("공지 목록")
        # 매일 실행은 각자 컴퓨터에서 하므로(docs/decisions.md D8) 내 컴퓨터 파일이 기본
        source = st.radio("어디서 불러올까요?", [SOURCE_LOCAL, SOURCE_GITHUB], key="source")
        if source == SOURCE_GITHUB:
            url = st.text_input("data 브랜치 notices.json 주소", DEFAULT_URL, key="github_url",
                                help="fork한 레포라면 주소의 DJU-Chronos/MAGAMI를 내 레포로 바꾸세요.")
            if st.button("새로 가져오기"):
                cached_github.clear()
        else:
            local_path = st.text_input("파일 위치", str(DEFAULT_LOCAL), key="local_path")

        st.header("크롬 확장 JSON")
        files = st.file_uploader("확장에서 저장한 JSON (여러 개 가능)", type="json", accept_multiple_files=True)

        st.header("프롬프트 방식 결과")
        with st.form("prompt_form"):
            prompt_text = st.text_area("AI 채팅이 준 JSON", key="prompt_text", height=120)
            prompt_url = st.text_input("원문 링크", key="prompt_url", placeholder="https://www.instagram.com/...")
            prompt_date = st.text_input("게시일 (선택)", key="prompt_date", placeholder="2026-11-20")
            prompt_add = st.form_submit_button("목록에 추가")
        pasted: dict[str, dict] = st.session_state.setdefault("pasted", {})
        if prompt_add:
            try:
                added_notice = parse_prompt(prompt_text, prompt_url, prompt_date, load_channels())
            except ValueError as exc:
                st.error(str(exc))
            else:
                pasted[added_notice["id"]] = added_notice
                if added_notice["is_notice"]:
                    st.success(f"추가했습니다: {added_notice['title']}")
                else:
                    st.info("AI가 '신청할 공지가 아님'으로 정리해서 표에는 보이지 않습니다.")
        if pasted and st.button(f"붙여넣은 {len(pasted)}건 지우기", key="clear_pasted"):
            pasted.clear()

        st.header("보기")
        recommend = st.checkbox(
            "추천만 보기", value=True, key="recommend",
            help="지금 신청할 수 있어 보이는 공지만: 보도자료·홍보 글, 마감 지난 글, "
                 "마감일을 모르면서 30일보다 오래된 글은 뺍니다.")
        selected = st.multiselect("카테고리", list(categories.ORDER), default=list(categories.ORDER), key="categories",
                                  help="공지 제목의 단어로 나눈 카테고리입니다. 원문과 다를 수 있습니다.")
        keyword_text = st.text_input("관심 키워드 (쉼표로 구분)", env_keywords(), key="keywords",
                                     help="제목에 이 단어가 있으면 ★로 표시하고 카테고리 안에서 위로 올립니다. "
                                          "기본값은 .env의 ALERT_KEYWORDS입니다.")
        keywords = title_rules.parse_keywords(keyword_text)
        only_deadline = st.checkbox("마감일 있는 공지만", key="only_deadline")
        hide_past = st.checkbox("마감 지난 공지 숨기기", key="hide_past")

    # ---- 목록 불러오기
    base: list[dict] = []
    try:
        if source == SOURCE_GITHUB:
            fetched = cached_github(url)
            if fetched is None:
                st.info("GitHub에 아직 자동 수집 결과가 없습니다. 레포 Actions에서 '매일 공지 수집'을 한 번 실행하거나, 크롬 확장 JSON을 올려 보세요.")
            else:
                base = fetched
        else:
            path = Path(local_path)
            if path.exists():
                base = store.load(path)
            else:
                st.info(f"{path} 파일이 없습니다. `python -m magami.daily`로 수집하거나, 크롬 확장 JSON을 올려 보세요.")
    except Exception as exc:  # noqa: BLE001 - 화면에 알리고 업로드만으로도 쓸 수 있게
        st.error(f"공지 목록을 불러오지 못했습니다: {exc}")

    uploads = []
    for f in files or []:
        try:
            uploads.append(parse_upload(f.getvalue()))
        except ValueError as exc:
            st.warning(f"{f.name}: {exc} — 이 파일은 건너뜁니다.")
    if pasted:
        uploads.append(list(pasted.values()))
    notices = name_channels(combine(base, uploads), load_channels())
    if uploads:
        st.success(f"올린 자료 {len(uploads)}개 ({sum(len(u) for u in uploads)}건)를 목록에 합쳤습니다. (확장 JSON·프롬프트 결과)")
        save_path = Path(local_path) if source == SOURCE_LOCAL else DEFAULT_LOCAL
        if st.button(f"💾 {display_path(save_path)}에 합쳐 저장", key="save",
                     help="지금 목록(올린 JSON 포함)을 이 파일에 합칩니다. 파일에 있던 공지는 지우지 않습니다."):
            try:
                total, added = save_merged(save_path, notices)
            except Exception as exc:  # noqa: BLE001
                st.error(f"저장하지 못했습니다: {exc}")
            else:
                st.success(f"{display_path(save_path)}에 저장했습니다. 공지 {total}건 (새로 추가 {added}건)")

    # ---- 숫자
    total, known, unknown = counts(notices)
    c1, c2, c3 = st.columns(3)
    c1.metric("공지 수", total)
    c2.metric("마감일 확인됨", known)
    c3.metric("마감일 미확인", unknown)

    # ---- 표
    shown = arrange(
        visible(notices, only_deadline=only_deadline, hide_past=hide_past),
        recommend_ids=recommended_ids(notices) if recommend else None,
        selected=selected,
        keywords=keywords,
    )
    if not shown:
        st.write("보여 줄 공지가 없습니다." + (" 왼쪽 `추천만 보기`를 끄면 전체 공지를 볼 수 있습니다." if recommend else ""))
        return

    checked: set[str] = st.session_state.setdefault("checked", set())
    df = pd.DataFrame(table_rows(shown, checked, keywords)).set_index("id")
    edited = st.data_editor(
        df,
        key="table_" + str(hash(tuple(df.index))),
        hide_index=True,
        disabled=[c for c in df.columns if c != "등록"],
        column_config={
            "등록": st.column_config.CheckboxColumn("등록", help="캘린더에 넣을 공지를 체크하세요", width="small"),
            "카테고리": st.column_config.TextColumn("카테고리", width="medium"),
            "관심": st.column_config.TextColumn("관심", width="small"),
            "시각": st.column_config.TextColumn("시각", width="small"),
            "제목": st.column_config.TextColumn("제목", width="large"),
            "원문": st.column_config.LinkColumn("원문", display_text="열기", width="small"),
        },
    )
    # 필터를 바꿔도 체크가 남도록, 지금 보이는 줄만 갱신한다
    checked -= set(df.index)
    checked |= set(edited.index[edited["등록"]])
    # 필터로 숨긴 공지도 체크했다면 함께 등록한다
    targets = [n for n in notices if n["id"] in checked]

    st.caption(f"표에 {len(shown)}건 · 체크한 공지 {len(targets)}건 · 마감일 미확인 공지는 원문을 열어 크롬 확장으로 정리한 뒤 JSON을 올리세요.")
    st.caption(("추천 " if recommend else "") + "카테고리: " + " · ".join(f"{name} {count}" for name, count in category_counts(shown)))

    # ---- 캘린더 등록
    if st.button(f"📅 체크한 {len(targets)}건 구글 캘린더에 등록", key="register", type="primary", disabled=not targets):
        with st.spinner("구글 캘린더에 등록하는 중... 처음이면 브라우저에 구글 로그인 창이 열립니다."):
            try:
                results = register(targets, calendar_sync.get_service)
            except FileNotFoundError as exc:
                st.error(f"구글 로그인 준비가 안 됐습니다. {exc}\n\n만드는 방법은 `app/README.md`의 '구글 캘린더 등록'을 보세요.")
                return
            except Exception as exc:  # noqa: BLE001
                st.error(f"구글 캘린더에 연결하지 못했습니다: {exc}")
                return
        n_added = sum(1 for r in results if r[1] == ADDED)
        n_exists = sum(1 for r in results if r[1] == EXISTS)
        if n_added or n_exists:
            st.success(f"등록 {n_added}건 · 이미 등록됨 {n_exists}건")
        for notice, status, detail in results:
            line = f"**{status}** · {notice.get('title') or notice['id']} — {detail}"
            if status in (ADDED, EXISTS):
                st.write(line)
            elif status == SKIPPED:
                st.warning(line)
            else:
                st.error(line)


if __name__ == "__main__":
    main()
