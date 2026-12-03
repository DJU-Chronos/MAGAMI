"""공지 체크 화면(app/streamlit_app.py) 테스트. 인터넷에는 접속하지 않는다."""

import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

APP_PATH = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_calendar_sync import FakeService  # noqa: E402  가짜 구글 캘린더

spec = importlib.util.spec_from_file_location("streamlit_app", APP_PATH)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)  # __name__이 '__main__'이 아니라 화면은 그리지 않는다


def notice(id, **fields):
    base = {
        "id": id,
        "source": "auto",
        "channel": "SW중심대학사업단",
        "url": f"https://www.dju.ac.kr/sw/na/ntt/selectNttInfo.do?nttSn={id}",
        "posted_at": "2026-11-20",
        "is_notice": None,
        "title": f"공지 {id}",
        "deadline": None,
        "deadline_time": None,
    }
    base.update(fields)
    return base


class ParseUploadTest(unittest.TestCase):
    def test_single_object(self):
        raw = json.dumps(notice("a", deadline="2026-12-05")).encode()
        self.assertEqual([n["id"] for n in app.parse_upload(raw)], ["a"])

    def test_array_and_bom(self):
        raw = "﻿".encode() + json.dumps([notice("a"), notice("b")]).encode()
        self.assertEqual([n["id"] for n in app.parse_upload(raw)], ["a", "b"])

    def test_items_without_id_are_dropped(self):
        raw = json.dumps([notice("a"), {"title": "id 없음"}]).encode()
        self.assertEqual([n["id"] for n in app.parse_upload(raw)], ["a"])

    def test_bad_files(self):
        for raw in (b"not json", b'"text"', b"[1, 2]", b'{"title": "no id"}',"한글".encode("cp949")):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                app.parse_upload(raw)


class ParsePromptTest(unittest.TestCase):
    ANSWER = '''정리했습니다.
```json
{"is_notice": true, "title": "서포터즈 모집", "apply_start": null, "apply_end": "2026.12.5", "deadline": null,
 "deadline_time": "18시", "target": "재학생", "how_to_apply": "신청 링크"}
```'''
    URL = "https://www.instagram.com/p/ABC123/"

    def test_answer_becomes_notice(self):
        n = app.parse_prompt(self.ANSWER, f" {self.URL} ", "2026-11-20")
        self.assertEqual((n["id"], n["source"], n["url"]), ("instagram_ABC123", "prompt", self.URL))
        self.assertEqual((n["deadline"], n["deadline_time"], n["posted_at"]), ("2026-12-05", "18:00", "2026-11-20"))

    def test_fills_deadline_of_collected_notice(self):
        base = [{**notice("7"), "id": "homepage_sw_7"}]
        pasted = app.parse_prompt(self.ANSWER, base[0]["url"], channels=ChannelNameTest.CHANNELS)
        merged = app.combine(base, [[pasted]])
        self.assertEqual(len(merged), 1)
        self.assertEqual((merged[0]["deadline"], merged[0]["posted_at"]), ("2026-12-05", "2026-11-20"))
        self.assertEqual(merged[0]["channel"], "SW중심대학사업단")

    def test_bad_input(self):
        for text, url, posted in (
            ("JSON 없음", self.URL, ""),
            ('{"is_notice": true, "title": }', self.URL, ""),
            ('{"is_notice": true, "title": null}', self.URL, ""),
            (self.ANSWER, "", ""),
            (self.ANSWER, "instagram.com/p/ABC", ""),
            (self.ANSWER, "https://", ""),
            (self.ANSWER, self.URL, "어제"),
        ):
            with self.subTest(text=text, url=url, posted=posted), self.assertRaises(ValueError):
                app.parse_prompt(text, url, posted)


class ChannelNameTest(unittest.TestCase):
    CHANNELS = [
        {"name": "SW중심대학사업단", "url": "https://www.dju.ac.kr/sw/main.do"},
        {"name": "HRD사업단", "url": "https://www.dju.ac.kr/hrd/main.do"},
    ]

    def test_extension_channel_becomes_site_name(self):
        base = [notice("a")]
        upload = [notice("a", source="extension", channel="www.dju.ac.kr/sw", deadline="2026-12-05")]
        merged = app.name_channels(app.combine(base, [upload]), self.CHANNELS)
        self.assertEqual(merged[0]["channel"], "SW중심대학사업단")
        self.assertEqual(merged[0]["deadline"], "2026-12-05")

    def test_works_without_collected_notice(self):
        upload = notice("x", channel="www.dju.ac.kr/sw")
        self.assertEqual(app.name_channels([upload], self.CHANNELS)[0]["channel"], "SW중심대학사업단")
        self.assertEqual(upload["channel"], "www.dju.ac.kr/sw")  # 원래 값은 바꾸지 않는다

    def test_real_names_are_kept(self):
        self.assertEqual(app.name_channels([notice("x", channel="내가 정한 이름")], self.CHANNELS)[0]["channel"], "내가 정한 이름")

    def test_other_sites(self):
        for url, expected in (
            ("https://www.instagram.com/daejeon_univ/p/ABC/", "@daejeon_univ"),
            ("https://www.instagram.com/p/ABC/", "www.instagram.com"),
            ("https://notinstagram.com/who/p/ABC/", "notinstagram.com"),
            ("https://www.dju.ac.kr/other/x.do", "www.dju.ac.kr"),
            (None, None),
        ):
            with self.subTest(url=url):
                self.assertEqual(app.channel_name(url, self.CHANNELS), expected)

    def test_repo_channels_are_loaded(self):
        self.assertIn("SW중심대학사업단", [c["name"] for c in app.load_channels()])


class CombineTest(unittest.TestCase):
    def test_upload_fills_deadline_and_keeps_base_fields(self):
        base = [notice("a", posted_at="2026-11-20"), notice("b")]
        upload = [{"id": "a", "source": "extension", "deadline": "2026-12-05", "deadline_time": "18:00", "posted_at": None}]
        merged = {n["id"]: n for n in app.combine(base, [upload])}
        self.assertEqual(merged["a"]["deadline"], "2026-12-05")
        self.assertEqual(merged["a"]["deadline_time"], "18:00")
        self.assertEqual(merged["a"]["source"], "extension")  # 업로드한 쪽이 이긴다
        self.assertEqual(merged["a"]["posted_at"], "2026-11-20")  # 빈 칸은 목록에서 채운다
        self.assertEqual(set(merged), {"a", "b"})

    def test_upload_only_notice_is_added(self):
        merged = app.combine([], [[notice("x", deadline="2026-12-01")]])
        self.assertEqual([n["id"] for n in merged], ["x"])

    def test_later_upload_wins(self):
        first = [notice("a", deadline="2026-12-01")]
        second = [notice("a", deadline="2026-12-03")]
        merged = app.combine([notice("a")], [first, second])
        self.assertEqual(merged[0]["deadline"], "2026-12-03")

    def test_base_is_not_changed(self):
        base = [notice("a")]
        app.combine(base, [[notice("a", deadline="2026-12-05")]])
        self.assertIsNone(base[0]["deadline"])


class SaveMergedTest(unittest.TestCase):
    def test_new_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "data" / "notices.json"
            self.assertEqual(app.save_merged(path, [notice("a"), notice("b")]), (2, 2))
            self.assertEqual({n["id"] for n in json.loads(path.read_text(encoding="utf-8"))}, {"a", "b"})

    def test_keeps_existing_and_screen_value_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notices.json"
            path.write_text(json.dumps([
                notice("old"),
                notice("a", deadline="2026-12-01", target="재학생"),
            ]), encoding="utf-8")
            total, added = app.save_merged(path, [notice("a", deadline="2026-12-05"), notice("new")])
            self.assertEqual((total, added), (3, 1))
            saved = {n["id"]: n for n in json.loads(path.read_text(encoding="utf-8"))}
            self.assertEqual(set(saved), {"old", "a", "new"})  # 파일에 있던 공지는 남는다
            self.assertEqual(saved["a"]["deadline"], "2026-12-05")  # 화면(올린 JSON) 쪽이 이긴다
            self.assertEqual(saved["a"]["target"], "재학생")  # 빈 칸은 파일 쪽에서 채운다

    def test_broken_file_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notices.json"
            path.write_text('{"not": "a list"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                app.save_merged(path, [notice("a")])
            self.assertEqual(path.read_text(encoding="utf-8"), '{"not": "a list"}')

    def test_display_path(self):
        self.assertEqual(app.display_path(app.DEFAULT_LOCAL), "data/notices.json")
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(app.display_path(Path(tmp) / "내공지.json"), "내공지.json")


class RegisterTest(unittest.TestCase):
    def test_added_then_exists(self):
        service = FakeService()
        targets = [notice("a", deadline="2026-12-05", deadline_time="18:00"), notice("b", deadline="2026-12-07")]
        first = app.register(targets, lambda: service)
        self.assertEqual([(n["id"], s) for n, s, _ in first], [("a", app.ADDED), ("b", app.ADDED)])
        self.assertEqual(first[0][2], "2026-12-05 18:00")
        self.assertEqual(first[1][2], "2026-12-07 (하루 종일)")
        second = app.register(targets, lambda: service)
        self.assertEqual([s for _, s, _ in second], [app.EXISTS, app.EXISTS])
        self.assertEqual(len(service.store["events"]), 2)  # 두 번 눌러도 일정은 2개

    def test_no_deadline_is_skipped(self):
        service = FakeService()
        results = app.register([notice("unknown"), notice("a", deadline="2026-12-05")], lambda: service)
        self.assertEqual([(n["id"], s) for n, s, _ in results], [("a", app.ADDED), ("unknown", app.SKIPPED)])
        self.assertEqual(len(service.store["events"]), 1)

    def test_no_login_when_nothing_to_register(self):
        get_service = mock.Mock()
        results = app.register([notice("unknown")], get_service)
        get_service.assert_not_called()
        self.assertEqual(results[0][1], app.SKIPPED)

    def test_one_failure_does_not_stop_others(self):
        service = FakeService()
        results = app.register([notice("bad", deadline="2026-12-05", deadline_time="25:00"), notice("a", deadline="2026-12-05")], lambda: service)
        self.assertEqual([(n["id"], s) for n, s, _ in results], [("a", app.ADDED), ("bad", app.FAILED)])

    def test_login_error_is_raised(self):
        def no_credentials():
            raise FileNotFoundError("credentials.json 가 없습니다")

        with self.assertRaises(FileNotFoundError):
            app.register([notice("a", deadline="2026-12-05")], no_credentials)


class VisibleTest(unittest.TestCase):
    TODAY = date(2026, 11, 28)
    NOTICES = [
        notice("unknown_old", posted_at="2026-11-01"),
        notice("later", deadline="2026-12-10"),
        notice("past", deadline="2026-11-27"),
        notice("today", deadline="2026-11-28", deadline_time="18:00"),
        notice("today_early", deadline="2026-11-28", deadline_time="09:00"),
        notice("unknown_new", posted_at="2026-11-25"),
        notice("not_notice", is_notice=False, deadline="2026-12-01"),
    ]

    def ids(self, **kw):
        return [n["id"] for n in app.visible(self.NOTICES, today=self.TODAY, **kw)]

    def test_order_and_not_notice_hidden(self):
        self.assertEqual(self.ids(), ["past", "today_early", "today", "later", "unknown_new", "unknown_old"])

    def test_only_deadline(self):
        self.assertEqual(self.ids(only_deadline=True), ["past", "today_early", "today", "later"])

    def test_hide_past_keeps_today_and_unknown(self):
        self.assertEqual(self.ids(hide_past=True), ["today_early", "today", "later", "unknown_new", "unknown_old"])

    def test_counts_skip_not_notice(self):
        self.assertEqual(app.counts(self.NOTICES), (6, 4, 2))


class RecommendTest(unittest.TestCase):
    """추천만 보기·카테고리·관심 키워드. 제목은 2026-11 메인 공지 칸에서 수집된 제목을 줄인 것."""

    TODAY = date(2026, 11, 28)
    NOTICES = [
        notice("job", title="[앵커사업단] 동계 현장실습학기제 참여학생 모집 안내", posted_at="2026-11-20"),
        notice("hack", title="★[SW중심대학사업단] DJU OSS·AI 해커톤 경진대회 참여자 모집 안내★", deadline="2026-12-10"),
        notice("idea", title="충청권 SW중심대학 아이디어 공모전 개최 안내", deadline="2026-12-01"),
        notice("news", title="[보도자료] 대전대 HRD사업단, 지역 인재 양성", posted_at="2026-11-25"),
        notice("past", title="동계 계절학기 수강신청 안내 (~11/5까지)", deadline="2026-11-05"),
        notice("old", title="자격증 특강 안내", posted_at="2026-09-01"),
        notice("money", title="혁신인재지원금 신청 안내", posted_at="2026-11-23"),
    ]

    def ids(self, notices):
        return [n["id"] for n in notices]

    def test_recommended_ids_match_pick_candidates(self):
        self.assertEqual(app.recommended_ids(self.NOTICES, self.TODAY), {"job", "hack", "idea", "money"})

    def test_arrange_groups_by_category(self):
        shown = app.visible(self.NOTICES, today=self.TODAY)
        rec = app.arrange(shown, recommend_ids=app.recommended_ids(self.NOTICES, self.TODAY))
        # 공모전·경진대회(마감 가까운 순) → 현장실습·취업 → 장학·지원금
        self.assertEqual(self.ids(rec), ["idea", "hack", "job", "money"])
        everything = app.arrange(shown)
        self.assertEqual(self.ids(everything), ["idea", "hack", "job", "past", "money", "old", "news"])

    def test_selected_categories(self):
        shown = app.visible(self.NOTICES, today=self.TODAY)
        self.assertEqual(self.ids(app.arrange(shown, selected=["현장실습·취업", "장학·지원금"])), ["job", "money"])
        self.assertEqual(app.arrange(shown, selected=[]), [])

    def test_interest_first_within_category(self):
        shown = app.visible(self.NOTICES, today=self.TODAY)
        rec = app.arrange(shown, selected=["공모전·경진대회"], keywords=["해커톤"])
        self.assertEqual(self.ids(rec), ["hack", "idea"])
        rows = app.table_rows(rec, set(), ["해커톤"])
        self.assertEqual((rows[0]["관심"], rows[1]["관심"]), ("★ 해커톤", ""))

    def test_category_counts(self):
        shown = app.arrange(app.visible(self.NOTICES, today=self.TODAY))
        self.assertEqual(app.category_counts(shown), [
            ("공모전·경진대회", 2), ("현장실습·취업", 1), ("수업·학사", 1), ("장학·지원금", 1), ("비교과·교육", 1), ("소식", 1)])


class TableRowsTest(unittest.TestCase):
    def test_unknown_deadline_and_checked(self):
        rows = app.table_rows([notice("a"), notice("b", deadline="2026-12-05", deadline_time="18:00")], {"b"})
        self.assertEqual(rows[0]["마감일"], "미확인")
        self.assertFalse(rows[0]["등록"])
        self.assertEqual((rows[1]["마감일"], rows[1]["시각"], rows[1]["등록"]), ("2026-12-05", "18:00", True))
        self.assertEqual((rows[0]["카테고리"], rows[0]["관심"]), ("기타 신청", ""))
        self.assertEqual(list(rows[0]), ["id", "등록", "카테고리", "관심", "마감일", "시각", "제목", "채널", "게시일", "원문"])


class FakeResponse:
    def __init__(self, status_code, data=None):
        self.status_code = status_code
        self.content = json.dumps(data, ensure_ascii=False).encode() if data is not None else b""

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def AppTest_from_file():
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(str(APP_PATH), default_timeout=30)


class ScreenTest(unittest.TestCase):
    """streamlit.testing의 AppTest로 화면 전체를 돌려 본다. requests.get은 가짜로 바꾼다."""

    GITHUB_DATA = [
        notice("a", deadline="2099-12-05"),
        notice("b"),
        notice("c", deadline="2020-01-01"),
        notice("d", is_notice=False),
    ]

    def setUp(self):
        import streamlit as st
        import streamlit.logger
        from streamlit.testing.v1 import AppTest

        streamlit.logger.set_log_level("error")  # 화면 밖에서 캐시를 지울 때 나오는 경고 끄기
        st.cache_data.clear()
        self.at = AppTest.from_file(str(APP_PATH), default_timeout=30)
        # 아래 화면 테스트는 GitHub 목록(가짜 응답)으로 시작한다. 기본값(내 컴퓨터 파일)은 test_default_source_is_local
        self.at.session_state["source"] = app.SOURCE_GITHUB
        # 기존 화면 테스트는 전체 목록 기준. 추천 보기(기본 켜짐)는 test_recommend_view
        self.at.session_state["recommend"] = False

    def run_app(self, response):
        with mock.patch("requests.get", return_value=response) as get:
            self.at.run()
        self.assertFalse(self.at.exception, [e.value for e in self.at.exception])
        return get

    def metrics(self):
        return [m.value for m in self.at.metric]

    def test_default_source_is_local(self):
        from streamlit.testing.v1 import AppTest

        at = AppTest.from_file(str(APP_PATH), default_timeout=30)
        with mock.patch("requests.get") as get:
            at.run()
        self.assertEqual(at.radio(key="source").value, app.SOURCE_LOCAL)
        get.assert_not_called()  # 기본 화면에서는 GitHub에 접속하지 않는다

    def test_github_source(self):
        get = self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertEqual(get.call_args.args[0], app.DEFAULT_URL)
        self.assertIn("원문과 꼭 대조하세요", self.at.warning[0].value)
        self.assertEqual(self.metrics(), ["3", "2", "1"])
        self.assertIn("표에 3건", self.at.caption[0].value)

    def test_recommend_view(self):
        # 날짜는 오늘과 상관없이 결과가 같도록 아주 먼 과거·미래로
        data = [
            notice("hack", title="DJU OSS·AI 해커톤 경진대회 참여자 모집", deadline="2099-12-05"),
            notice("job", title="동계 현장실습학기제 참여학생 모집", posted_at="2099-01-01"),
            notice("news", title="[보도자료] HRD사업단 소식", posted_at="2099-01-01"),
            notice("past", title="장학금 신청 안내", deadline="2020-01-01"),
            notice("old", title="자격증 특강 안내", posted_at="2020-01-01"),
        ]
        at = AppTest_from_file()
        at.session_state["source"] = app.SOURCE_GITHUB
        with mock.patch("requests.get", return_value=FakeResponse(200, data)), \
                mock.patch.dict("os.environ", {"ALERT_KEYWORDS": "현장실습"}):
            at.run()
            self.assertFalse(at.exception)
            self.assertTrue(at.checkbox(key="recommend").value)  # 기본은 추천만
            self.assertEqual(at.text_input(key="keywords").value, "현장실습")  # .env 관심 키워드가 기본값
            self.assertIn("표에 2건", at.caption[0].value)
            self.assertEqual(at.caption[1].value, "추천 카테고리: 공모전·경진대회 1 · 현장실습·취업 1")
            self.assertEqual([m.value for m in at.metric], ["5", "2", "3"])  # 위쪽 숫자는 전체

            at.multiselect(key="categories").set_value(["현장실습·취업"])
            at.run()
            self.assertIn("표에 1건", at.caption[0].value)

            at.multiselect(key="categories").set_value(list(app.categories.ORDER))
            at.checkbox(key="recommend").uncheck()
            at.run()
            self.assertIn("표에 5건", at.caption[0].value)
            self.assertIn("소식 1", at.caption[1].value)

    def test_github_not_collected_yet(self):
        self.run_app(FakeResponse(404))
        self.assertIn("아직 자동 수집 결과가 없습니다", self.at.info[0].value)
        self.assertEqual(self.metrics(), ["0", "0", "0"])

    def test_paste_prompt_answer(self):
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.at.text_area(key="prompt_text").set_value(ParsePromptTest.ANSWER)
        self.at.text_input(key="prompt_url").set_value(ParsePromptTest.URL)
        self.at.button[[b.label for b in self.at.button].index("목록에 추가")].click()
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertEqual(self.metrics(), ["4", "3", "1"])
        self.run_app(FakeResponse(200, self.GITHUB_DATA))  # 다시 그려도 남아 있다
        self.assertEqual(self.metrics(), ["4", "3", "1"])
        self.at.button(key="clear_pasted").click()
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertEqual(self.metrics(), ["3", "2", "1"])

    def test_paste_error_is_shown(self):
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.at.text_area(key="prompt_text").set_value(ParsePromptTest.ANSWER)
        self.at.button[[b.label for b in self.at.button].index("목록에 추가")].click()
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertIn("원문 링크", self.at.error[0].value)
        self.assertEqual(self.metrics(), ["3", "2", "1"])

    def test_github_error_is_shown(self):
        self.run_app(FakeResponse(500))
        self.assertIn("불러오지 못했습니다", self.at.error[0].value)

    def test_filters(self):
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.at.checkbox(key="hide_past").check()
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertIn("표에 2건", self.at.caption[0].value)
        self.at.checkbox(key="only_deadline").check()
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertIn("표에 1건", self.at.caption[0].value)
        self.assertEqual(self.metrics(), ["3", "2", "1"])  # 위쪽 숫자는 필터와 상관없이 전체

    def test_register_button_disabled_without_checks(self):
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        button = self.at.button(key="register")
        self.assertTrue(button.disabled)
        self.assertIn("체크한 0건", button.label)

    def test_register_checked(self):
        service = FakeService()
        self.at.session_state["checked"] = {"a", "b"}  # a: 마감일 있음, b: 미확인
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertIn("체크한 2건", self.at.button(key="register").label)

        with mock.patch("magami.calendar_sync.get_service", return_value=service):
            self.at.button(key="register").click()
            self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertIn("등록 1건 · 이미 등록됨 0건", self.at.success[0].value)
        self.assertIn("마감일 미확인", self.at.warning[1].value)  # [0]은 원문 대조 안내
        self.assertEqual(len(service.store["events"]), 1)

        with mock.patch("magami.calendar_sync.get_service", return_value=service):
            self.at.button(key="register").click()
            self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertIn("등록 0건 · 이미 등록됨 1건", self.at.success[0].value)
        self.assertEqual(len(service.store["events"]), 1)

    def test_register_without_credentials(self):
        self.at.session_state["checked"] = {"a"}
        self.run_app(FakeResponse(200, self.GITHUB_DATA))
        with mock.patch("magami.calendar_sync.get_service", side_effect=FileNotFoundError("credentials.json 가 없습니다.")):
            self.at.button(key="register").click()
            self.run_app(FakeResponse(200, self.GITHUB_DATA))
        self.assertIn("구글 로그인 준비가 안 됐습니다", self.at.error[0].value)

    def test_local_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notices.json"
            path.write_text(json.dumps([notice("x", deadline="2099-01-01")]), encoding="utf-8")
            self.run_app(FakeResponse(404))
            self.at.radio(key="source").set_value(app.SOURCE_LOCAL)
            self.run_app(FakeResponse(404))
            self.at.text_input(key="local_path").set_value(str(path))
            get = self.run_app(FakeResponse(404))
            get.assert_not_called()
            self.assertEqual(self.metrics(), ["1", "1", "0"])

            self.at.text_input(key="local_path").set_value(str(Path(tmp) / "없는파일.json"))
            self.run_app(FakeResponse(404))
            self.assertIn("파일이 없습니다", self.at.info[0].value)


if __name__ == "__main__":
    unittest.main()
