"""제목 규칙(마감일·관심 키워드·보도자료 구분)과 메일 구성 테스트.

제목 예시는 2026-11 메인 공지 칸에서 실제로 수집된 제목이다.
"""

import sys
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from magami import notify, title_rules  # noqa: E402

D = title_rules.deadline_from_title


class DeadlineFromTitleTest(unittest.TestCase):
    def test_real_titles(self):
        cases = [
            ("[앵커사업단] 「대전시대 상생발전 페스티벌」 학생 진행요원 모집 (~11.22.(일)까지)", "2026-11-12",
             ("2026-11-22", None)),
            ("2026학년도 2학기 사물인터넷 혁신융합대학 지능IoT학과 마이크로디그리 신청안내(★11.9.(월)~11.13.(금),17:00까지★)",
             "2026-11-06", ("2026-11-13", "17:00")),
            ("2026학년도 사물인터넷 혁신융합대학 동계 계절학기 수강신청 안내(★11.3(화) ~ 11.13.(금), 17:00까지★)",
             "2026-11-02", ("2026-11-13", "17:00")),
            ("2026학년도 동계 계절학기 수강신청 안내 11/3(화)~11/5(금) 17시까지", "2026-10-27", ("2026-11-05", "17:00")),
            ("2026학년도 사물인터넷 혁신융합대학 현장견학 프로그램 참여학생 모집 안내 (~11/10(화)까지)", "2026-10-27",
             ("2026-11-10", None)),
            ("『2026학년도 사물인터넷 혁신융합대학 CO-SHOW 경진대회: IoT & AI Innovation 챌린지』 참가자 모집 안내 (★~9/30(수), 18:00까지★)",
             "2026-09-03", ("2026-09-30", "18:00")),
        ]
        for title, posted, expected in cases:
            with self.subTest(title=title):
                self.assertEqual(D(title, posted), expected)

    def test_event_date_without_until_is_not_deadline(self):
        title = "[바이오헬스 혁신융합대학] 한국한의학연구원 및 컨소시엄 참여대학 초청 특별 강연 안내 (11/04 수 14시)"
        self.assertEqual(D(title, "2026-11-03"), (None, None))

    def test_no_date_titles(self):
        for title in [
            "★[SW중심대학사업단] 2026학년도 DJU OSS·AI 해커톤 경진대회 참여자 모집 안내★",
            "2026-2학기 역량강화(자격증, 연구참여) 혁신인재지원금 신청 안내",
            "[2026년 11월]대학혁신사업 기반 프로그램 운영 일정",
        ]:
            with self.subTest(title=title):
                self.assertEqual(D(title, "2026-11-20"), (None, None))

    def test_other_formats(self):
        self.assertEqual(D("12월 5일(금) 오후 5시까지 신청", "2026-11-30"), ("2026-12-05", "17:00"))
        self.assertEqual(D("참가 신청 ~2026.12.10 마감", "2026-11-30"), ("2026-12-10", None))
        self.assertEqual(D("12/31(수) 24:00까지", "2026-11-30"), ("2026-12-31", "23:59"))

    def test_year_rolls_over(self):
        self.assertEqual(D("겨울 캠프 모집 (~1/9(금)까지)", "2026-12-20"), ("2027-01-09", None))

    def test_invalid_date_is_ignored(self):
        self.assertEqual(D("모집 (~2/30까지)", "2026-11-30"), (None, None))
        self.assertEqual(D("모집 (~11/30까지)", None), (None, None))

    def test_apply_keeps_existing_deadline(self):
        n = {"title": "모집 (~11/10까지)", "posted_at": "2026-11-01", "deadline": "2026-11-12", "deadline_time": None}
        self.assertEqual(title_rules.apply(n)["deadline"], "2026-11-12")
        n["deadline"] = None
        out = title_rules.apply(n)
        self.assertEqual(out["deadline"], "2026-11-10")
        self.assertIsNone(n["deadline"])  # 원본은 바꾸지 않음


class KeywordAndNewsTest(unittest.TestCase):
    def test_keywords(self):
        self.assertEqual(title_rules.parse_keywords(" 해커톤, 공모전,,현장 실습 "), ["해커톤", "공모전", "현장 실습"])
        title = "★★[앵커사업단 현장실습지원센터]2026학년도 동계 현장실습학기제 참여학생 모집 안내★★"
        self.assertEqual(title_rules.matched_keywords(title, ["현장 실습", "해커톤"]), ["현장 실습"])
        self.assertEqual(title_rules.matched_keywords("DJU OSS·AI 해커톤", ["ai"]), ["ai"])

    def test_news(self):
        self.assertTrue(title_rules.is_news("[보도자료] 대전대 HRD사업단, 지역 산업 맞춤형 인재 양성"))
        self.assertTrue(title_rules.is_news("[홍보안내] 대전대 HRD사업단 대전대학교 신문 기획 기사(2)"))
        self.assertFalse(title_rules.is_news("[SW중심대학사업단] 2026년 제2회 충청권 SW중심대학 인공지능 활용 아이디어 공모전 개최 안내"))


def notice(id_, title, deadline=None, deadline_time=None):
    return {"id": id_, "channel": "SW", "url": f"https://x/{id_}", "posted_at": "2026-11-20",
            "title": title, "deadline": deadline, "deadline_time": deadline_time}


class MailTest(unittest.TestCase):
    notices = [
        notice("a", "DJU OSS·AI 해커톤 참여자 모집 안내"),
        notice("b", "진행요원 모집 (~12.04.(금)까지)", "2026-12-04"),
        notice("c", "[보도자료] HRD사업단 소식"),
        notice("d", "지난 모집 (~11/10까지)", "2026-11-10"),
    ]

    def body(self, **kw):
        msg = notify.build_message(self.notices, sender="bot@gmail.com", to=["me@example.com"],
                                   today=date(2026, 12, 3), **kw)
        return msg["Subject"], msg.get_content()

    def test_groups_and_calendar_link(self):
        subject, body = self.body(keywords=["해커톤"])
        self.assertEqual(subject, "[마감이] 새 공지 4건 · 관심 1건")
        self.assertLess(body.index("해커톤 참여자"), body.index("진행요원"))
        self.assertIn("★해커톤", body)
        self.assertIn("마감: 12/04(금)", body)
        self.assertIn("calendar.google.com", body)
        self.assertIn("이미 지났습니다", body)
        self.assertIn("보도자료·홍보 소식 1건", body)
        self.assertEqual(body.count("캘린더에 추가"), 1)  # 지난 마감·마감일 없는 공지는 링크 없음

    def test_without_keywords(self):
        subject, body = self.body()
        self.assertEqual(subject, "[마감이] 새 공지 4건")
        self.assertNotIn("관심 키워드", body)

    def test_calendar_url_matches_extension(self):
        url = notify.calendar_url(notice("b", "모집", "2026-12-05", "00:10"))
        q = parse_qs(urlparse(url).query)
        self.assertEqual(q["dates"], ["20261204T234000/20261205T001000"])
        self.assertEqual(q["ctz"], ["Asia/Seoul"])
        self.assertEqual(q["text"], ["[마감] 모집"])
        all_day = parse_qs(urlparse(notify.calendar_url(notice("b", "모집", "2026-12-31"))).query)
        self.assertEqual(all_day["dates"], ["20261231/20270101"])

    def test_keywords_only_sends_matches(self):
        sent = []

        class FakeSMTP:
            def __init__(self, *a):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def login(self, *a):
                pass

            def send_message(self, msg):
                sent.append(msg)

        settings = {"user": "bot@gmail.com", "password": "x", "to": ["me@example.com"]}
        self.assertTrue(notify.send(self.notices, settings, FakeSMTP, keywords=["해커톤"], keywords_only=True))
        self.assertIn("새 공지 1건", sent[0]["Subject"])
        self.assertFalse(notify.send(self.notices, settings, FakeSMTP, keywords=["장학금"], keywords_only=True))
        self.assertEqual(len(sent), 1)


if __name__ == "__main__":
    unittest.main()
