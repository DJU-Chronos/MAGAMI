"""공지 고르기 후보·캘린더 일정 값 테스트 (src/magami/pick.py).

제목 예시는 2026-11 메인 공지 칸에서 실제로 수집된 제목이다.
"""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from magami import pick  # noqa: E402

TODAY = date(2026, 12, 3)


def notice(nid, title, posted_at="2026-11-25", deadline=None, deadline_time=None, **extra):
    return {
        "id": nid, "source": "auto", "channel": "SW중심대학사업단", "url": f"https://example.com/{nid}",
        "posted_at": posted_at, "is_notice": None, "title": title, "apply_start": None, "apply_end": None,
        "deadline": deadline, "deadline_time": deadline_time, "target": None, "how_to_apply": None,
        "collected_at": "2026-12-03T09:00:00+09:00", **extra,
    }


class CleanTitleTest(unittest.TestCase):
    def test_removes_decoration(self):
        self.assertEqual(
            pick.clean_title("★ ★[앵커사업단 현장실습지원센터]2026학년도 상반기 현장실습기관 박람회 개최 및 사전신청 안내 ★ ★"),
            "[앵커사업단 현장실습지원센터]2026학년도 상반기 현장실습기관 박람회 개최 및 사전신청 안내",
        )
        self.assertEqual(pick.clean_title("▶▶ [SW중심대학사업단] UNLV 해외 연수 참여자 모집"), "[SW중심대학사업단] UNLV 해외 연수 참여자 모집")
        self.assertEqual(pick.clean_title("마이크로디그리 신청안내(★11.9.(월)~11.13.(금),17:00까지★)"),
                         "마이크로디그리 신청안내(11.9.(월)~11.13.(금),17:00까지)")
        self.assertEqual(pick.clean_title(None), "")


class CandidatesTest(unittest.TestCase):
    def test_filters_news_past_old_and_picked(self):
        items = [
            notice("a", "[SW중심대학사업단] 인공지능 활용 아이디어 공모전 개최 안내", posted_at="2026-11-17"),
            notice("news", "[보도자료] 대전대 HRD사업단, 지역 산업 맞춤형 인재 양성"),
            notice("past", "현장견학 프로그램 참여학생 모집 안내 (~11/10(화)까지)", deadline="2026-11-10"),
            notice("old", "융복합 특강 안내 (재학생 신청)", posted_at="2026-09-16"),
            notice("soon", "진행요원 모집 (~12.10.(목)까지)", deadline="2026-12-10"),
            notice("sooner", "마이크로디그리 신청 (12.5.(토) 17:00까지)", deadline="2026-12-05", deadline_time="17:00"),
            notice("notnotice", "운영 일정", is_notice=False),
            notice("done", "해커톤 경진대회 참여자 모집 안내"),
        ]
        got = [n["id"] for n in pick.candidates(items, {"done": {}}, today=TODAY)]
        # 마감 가까운 순 → 마감일 모르는 것(최근 게시 순)
        self.assertEqual(got, ["sooner", "soon", "a"])

    def test_include_picked_and_today_deadline(self):
        items = [notice("done", "공모전"), notice("today", "오늘 마감 (12.3.까지)", deadline="2026-12-03")]
        self.assertEqual([n["id"] for n in pick.candidates(items, {"done": {}}, today=TODAY, include_picked=True)],
                         ["today", "done"])

    def test_row_has_no_body_and_d_day(self):
        row = pick.to_row(1, notice("x", "★공모전★", deadline="2026-12-10", target="재학생"), today=TODAY)
        self.assertEqual(row["title"], "공모전")
        self.assertEqual(row["d_day"], 7)
        self.assertEqual(row["deadline_from"], "제목")
        self.assertEqual(row["target"], "재학생")
        self.assertNotIn("body", row)


class EventTest(unittest.TestCase):
    def test_all_day_event(self):
        event = pick.event_for(notice("homepage_sw_1", "★공모전★", deadline="2026-12-10"))
        self.assertEqual(event["summary"], "[마감] 공모전")
        self.assertTrue(event["allDay"])
        self.assertEqual((event["startTime"], event["endTime"]), ("2026-12-10T00:00:00", "2026-12-11T00:00:00"))
        self.assertIn("magami_id: homepage_sw_1", event["description"])
        self.assertIn("https://example.com/homepage_sw_1", event["description"])
        self.assertEqual(event["overrideReminders"], [{"method": "popup", "minutes": 24 * 60}])
        self.assertTrue(event["calendar_url"].startswith("https://calendar.google.com/"))

    def test_timed_event_ends_at_deadline(self):
        event = pick.event_for(notice("x", "공모전"), "2026-12-10", "18:00")
        self.assertFalse(event["allDay"])
        self.assertEqual((event["startTime"], event["endTime"]), ("2026-12-10T17:30:00", "2026-12-10T18:00:00"))

    def test_extra_fields_in_description(self):
        event = pick.event_for(notice("x", "교육과정"), "2026-12-11", None, target="재학생", how_to_apply="지능형교육 플랫폼에서 신청")
        self.assertIn("대상: 재학생", event["description"])
        self.assertIn("신청 방법: 지능형교육 플랫폼에서 신청", event["description"])

    def test_no_deadline_raises(self):
        with self.assertRaises(ValueError):
            pick.event_for(notice("x", "공모전"))


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = pick.main(["--store", str(self.store), "--picked", str(self.picked), *args])
        return code, out.getvalue()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Path(self.tmp.name) / "notices.json"
        self.picked = Path(self.tmp.name) / "picked.json"
        posted = date.today().isoformat()
        self.store.write_text(json.dumps([notice("a", "아이디어 공모전 개최 안내", posted_at=posted)], ensure_ascii=False),
                              encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_json_then_done_removes_candidate(self):
        code, out = self.run_cli("--json")
        self.assertEqual(code, 0)
        self.assertEqual([r["id"] for r in json.loads(out)["candidates"]], ["a"])

        code, _ = self.run_cli("--done", "a", "--deadline", "2026.12.20", "--time", "18시")
        self.assertEqual(code, 0)
        saved = json.loads(self.picked.read_text(encoding="utf-8"))
        self.assertEqual((saved["a"]["deadline"], saved["a"]["deadline_time"]), ("2026-12-20", "18:00"))

        _, out = self.run_cli("--json")
        self.assertEqual(json.loads(out)["candidates"], [])

    def test_last_collected_is_file_time(self):
        _, out = self.run_cli("--json")
        self.assertTrue(json.loads(out)["last_collected"].startswith(date.today().isoformat()[:4]))

    def test_event_with_deadline(self):
        code, out = self.run_cli("--event", "a", "--deadline", "2026-12-20")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["startTime"], "2026-12-20T00:00:00")

    def test_empty_store(self):
        self.store.write_text("", encoding="utf-8")
        code, out = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("magami.daily", out)


if __name__ == "__main__":
    unittest.main()
