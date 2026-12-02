"""크롬 확장 lib.js 테스트. Node로 실제 함수를 돌려 파이썬과 같은 결과인지 본다 (Node가 없으면 건너뜀)."""

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from magami import extract  # noqa: E402

NODE = os.environ.get("MAGAMI_NODE") or shutil.which("node")


def run_js(expression: str):
    """lib.js를 불러온 뒤 식을 계산해 JSON으로 받는다."""
    code = (ROOT / "extension" / "lib.js").read_text(encoding="utf-8")
    code += f"\n(async () => console.log(JSON.stringify(await ({expression}))))();"
    out = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", check=True, timeout=30)
    return json.loads(out.stdout)


@unittest.skipUnless(NODE, "Node가 없어 건너뜁니다")
class LibTest(unittest.TestCase):
    URLS = [
        "https://www.instagram.com/p/ABC123/",
        "https://www.instagram.com/daejeon_univ/p/ABC123/?img_index=2",
        "https://www.instagram.com/daejeon_univ/reel/ABC123/",
        "https://www.instagram.com/reels/ABC123/",
        "https://www.instagram.com/daejeon_univ/",
        "https://www.instagram.com/p/",
        "https://notinstagram.com/p/ABC123/",
        "https://www.dju.ac.kr/sw/na/ntt/selectNttInfo.do?nttSn=12345&mi=1",
        "https://example.com/notice/1",
    ]

    def test_make_id_matches_python(self):
        got = run_js(f"Promise.all({json.dumps(self.URLS)}.map(MAGAMI.makeId))")
        self.assertEqual(got, [extract.make_id(u) for u in self.URLS])

    def test_parse_response_matches_python(self):
        raw = '```json\n{"is_notice": true, "title": " 모집 ", "apply_end": "2026.12.5", "deadline": null, "deadline_time": "24:00"}\n```'
        self.assertEqual(run_js(f"MAGAMI.parseResponse({json.dumps(raw)})"), extract.parse_response(raw))

    def test_gemini_error_is_korean(self):
        for status, reason, expected in (
            (400, "API key not valid. Please pass a valid API key.", "API 키를 확인"),
            (404, "model not found", "모델 이름을 확인"),
            (429, "quota", "사용량 한도"),
            (503, "overloaded", "서버가 바쁩니다"),
            (400, "bad request", "Gemini 호출 실패 (400: bad request)"),
        ):
            with self.subTest(status=status, reason=reason):
                self.assertIn(expected, run_js(f"MAGAMI.geminiError({status}, {json.dumps(reason)})"))

    def test_pick_posted_at(self):
        for candidates, expected in (
            (["2026. 11. 20", "2026-11-01"], "2026-11-20"),
            (["2026-11-27T15:30:00.000Z"], "2026-11-28"),  # 한국 시간
            (["2026-11-27T23:30:00"], "2026-11-27"),
            (["2027-01-01", None, "2026-11-01"], "2026-11-01"),  # 오늘보다 늦은 날짜는 게시일이 아님
            (["어제", "2026-99-99T00:00:00Z"], None),
            ([], None),
        ):
            with self.subTest(candidates=candidates):
                self.assertEqual(run_js(f"MAGAMI.pickPostedAt({json.dumps(candidates)}, '2026-11-29')"), expected)

    def test_calendar_url_matches_calendar_sync(self):
        # 확장의 '구글 캘린더에 추가'와 체크 화면 일괄 등록이 같은 시작·끝을 만든다
        from magami import calendar_sync

        def compact(value):
            return value.replace("-", "").replace(":", "")

        for deadline, time_text in (("2026-12-05", "18:00"), ("2026-12-01", "00:10"), ("2026-12-31", None)):
            with self.subTest(deadline=deadline, time=time_text):
                notice = {"id": "x", "title": "t", "deadline": deadline, "deadline_time": time_text}
                event = calendar_sync.build_event(notice)
                start, end = event["start"], event["end"]
                expected = (f"{compact(start['dateTime'])}/{compact(end['dateTime'])}" if time_text
                            else f"{compact(start['date'])}/{compact(end['date'])}")
                url = run_js(f"MAGAMI.calendarUrl({json.dumps(notice)})")
                self.assertIn("dates=" + expected.replace("/", "%2F"), url)

    def test_posted_at_is_sent_and_editable(self):
        message = run_js("MAGAMI.buildUserMessage('본문', {url: 'https://x', postedAt: '2026-11-20', today: '2026-11-29'})")
        self.assertEqual(message, extract.build_user_message("본문", url="https://x", posted_at="2026-11-20", today="2026-11-29"))
        edited = run_js("MAGAMI.applyEdits({posted_at: '2026-11-20', deadline: null}, {posted_at: ''})")
        self.assertIsNone(edited["posted_at"])


if __name__ == "__main__":
    unittest.main()
