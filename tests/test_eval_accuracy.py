"""정확도 평가 스크립트(tests/eval_accuracy.py) 단위 테스트. Gemini를 부르지 않는다."""

import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import eval_accuracy as ev  # noqa: E402

URL = "https://www.dju.ac.kr/sw/na/ntt/selectNttInfo.do?nttSn=555443&mi=7358&bbsId=2758"


def truth(**kw):
    base = {
        "id": "homepage_sw_555443", "source": "prompt", "channel": "SW중심대학사업단", "url": URL,
        "posted_at": "2026-11-13", "is_notice": True, "title": "해커톤 참여자 모집",
        "apply_start": "2026-11-13", "apply_end": "2026-11-28", "deadline": "2026-11-28", "deadline_time": "23:59",
        "target": "재학생", "how_to_apply": "구글폼", "collected_at": "2026-11-30T10:00:00+09:00",
    }
    base.update(kw)
    return base


class ScoreTest(unittest.TestCase):
    def test_counts_and_null_match(self):
        pairs = [
            (truth(), truth()),
            (truth(id="a", deadline=None, deadline_time=None), truth(id="a", deadline=None, deadline_time=None)),
            (truth(id="b"), truth(id="b", deadline="2026-11-27")),
            (truth(id="c"), {}),  # AI 결과 없음 = 틀림
        ]
        r = ev.score(pairs)
        self.assertEqual(r["total"], 4)
        self.assertEqual(r["deadline"], 2)
        self.assertEqual([w["id"] for w in r["wrong"]], ["b", "c"])
        self.assertEqual(r["wrong"][1]["error"], "결과 없음")

    def test_notice_wrong_listed(self):
        r = ev.score([(truth(is_notice=False, deadline=None, deadline_time=None, apply_start=None, apply_end=None),
                       truth(is_notice=True, deadline=None, deadline_time=None))])
        self.assertEqual(r["is_notice"], 0)
        self.assertEqual(len(r["notice_wrong"]), 1)

    def test_markdown_has_goal_and_wrong_table(self):
        r = ev.score([(truth(), truth(deadline="2026-11-27"))])
        md = ev.to_markdown("eval", r, model="m", measured_at=datetime(2026, 11, 30, 10, 0))
        self.assertIn("0/1 (0.0%)", md)
        self.assertIn("90% 이상", md)
        self.assertIn("| homepage_sw_555443 | 해커톤 참여자 모집 | 2026-11-28 | 2026-11-27 |", md)


class CheckTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(ev.check_truth(truth(), "homepage_sw_555443.json"), [])

    def test_problems(self):
        bad = truth(deadline="11월 28일", deadline_time="오후 5시")
        problems = " ".join(ev.check_truth(bad, "x.json"))
        self.assertIn("파일 이름", problems)
        self.assertIn("deadline 형식", problems)
        self.assertIn("deadline_time 형식", problems)

    def test_id_must_match_url(self):
        self.assertTrue(any("원문 링크" in p for p in ev.check_truth(truth(id="homepage_sw_1"))))

    def test_not_notice_has_no_schedule(self):
        problems = ev.check_truth(truth(is_notice=False), "homepage_sw_555443.json")
        self.assertTrue(any("is_notice false" in p for p in problems))

    def test_duplicate_across_sets(self):
        with tempfile.TemporaryDirectory() as d:
            for s in ev.SETS:
                (Path(d) / s).mkdir()
                (Path(d) / s / "homepage_sw_555443.json").write_text(json.dumps(truth()), encoding="utf-8")
            result = ev.check_all(Path(d))
            self.assertTrue(any("같은 공지" in p for items in result.values() for p in items))

    def test_repo_ground_truth_files_are_valid(self):
        # 레포에 올라간 정답 파일은 항상 형식이 맞아야 한다
        self.assertEqual(ev.check_all(), {})


class PredictTest(unittest.TestCase):
    def test_uses_text_image_and_posted_at(self):
        seen = {}

        def fake_extract(text, **kw):
            seen.update(kw, text=text)
            return {"id": "x"}

        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "homepage_sw_555443.txt").write_text("본문", encoding="utf-8")
            (Path(d) / "homepage_sw_555443.jpg").write_bytes(b"img")
            ev.predict(truth(), raw_dir=Path(d), extract=fake_extract)
        self.assertEqual(seen["text"], "본문")
        self.assertEqual(seen["image"], b"img")
        self.assertEqual(seen["image_mime"], "image/jpeg")
        self.assertEqual(seen["today"], "2026-11-13")

    def test_retries_on_rate_limit(self):
        calls = []

        def flaky(text, **kw):
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("429 RESOURCE_EXHAUSTED")
            return {"ok": True}

        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "homepage_sw_555443.txt").write_text("본문", encoding="utf-8")
            self.assertEqual(ev.predict(truth(), raw_dir=Path(d), extract=flaky, wait=0), {"ok": True})
        self.assertEqual(len(calls), 2)

    def test_missing_raw_file(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(FileNotFoundError):
            ev.predict(truth(), raw_dir=Path(d), extract=lambda *a, **k: {})


if __name__ == "__main__":
    unittest.main()
