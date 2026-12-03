"""categories.py 테스트. 실제 메인 공지 칸 제목(2026-11 수집분 27건)으로 확인한다."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from magami import categories as cat  # noqa: E402

# 2026-12-03 수집한 메인 공지 칸 제목 27건과 기대 카테고리 (사람이 확인한 값)
REAL_TITLES = [
    ("★[SW중심대학사업단] 「디지털 사이니지 공간」사용 신청서 양식★", "기타 신청"),
    ("★ ★[앵커사업단 현장실습지원센터]2026학년도 상반기 현장실습기관 박람회 개최 및 사전신청 안내 ★ ★", "현장실습·취업"),
    ("2026-2학기 역량강화(자격증, 연구참여) 혁신인재지원금 신청 안내", "장학·지원금"),
    ("[2026년 11월]대학혁신사업 기반 프로그램 운영 일정", "기타 신청"),
    ("[2026년 11월]리버럴아츠교육실, 교양 교과 연계 비교과 프로그램 운영으로 학생들의 학습경험 확대", "비교과·교육"),
    ("★★[앵커사업단 현장실습지원센터]2026학년도 동계 현장실습학기제 참여학생 모집 안내★★", "현장실습·취업"),
    ("[앵커사업단 현장실습지원센터]의료·화장품·품질·환경경영 ISO 내부심사원 자격증 취득 교육과정 운영 안내", "비교과·교육"),
    ("[SW중심대학사업단] 2026년 제2회 충청권 SW중심대학 인공지능 활용 아이디어 공모전 개최 안내", "공모전·경진대회"),
    ("★[SW중심대학사업단] 2026학년도 DJU OSS·AI 해커톤 경진대회 참여자 모집 안내★", "공모전·경진대회"),
    ("[앵커사업단] 「대전시대 상생발전 페스티벌」 학생 진행요원 모집 (~11.22.(일)까지)", "모집·참여"),
    ("(기간연장)_★★[앵커사업단 현장실습지원센터]2026학년도 하반기 <The : 성장> 공모전 개최 안내★★", "공모전·경진대회"),
    ("2026학년도 2학기 사물인터넷 혁신융합대학 지능IoT학과 마이크로디그리 신청안내(★11.9.(월)~11.13.(금),17:00까지★)", "수업·학사"),
    ("[보도자료] 대전대 HRD사업단, 성심당 재직자 대상 직무능력 향상과정 운영", "소식"),
    ("[보도자료] 대전대 HRD사업단, 지역 산업 맞춤형 인재 양성", "소식"),
    ("[앵커사업단 창업교육센터] 2026학년도 지식재산권 출원 지원 사업 신청자 모집 안내", "장학·지원금"),
    ("▶▶ [SW중심대학사업단] 2027년 SW·AI 융합 분야 UNLV 해외 연수 프로그램 참여자 모집 안내", "모집·참여"),
    ("[바이오헬스 혁신융합대학] 한국한의학연구원 및 컨소시엄 참여대학 초청 특별 강연 안내 (11/04 수 14시)", "비교과·교육"),
    ("2026학년도 초중고대 연합 창업경진대회 참가자 추가 모집 안내", "공모전·경진대회"),
    ("2026학년도 사물인터넷 혁신융합대학 동계 계절학기 수강신청 안내(★11.3(화) ~ 11.13.(금), 17:00까지★)", "수업·학사"),
    ("[바이오헬스 혁신융합대학사업단] 2026학년도 CO-SHOW 현장체험 참여 안내", "모집·참여"),
    ("2026학년도 동계 계절학기 수강신청 안내 11/3(화)~11/5(금) 17시까지", "수업·학사"),
    ("2026학년도 사물인터넷 혁신융합대학 현장견학 프로그램 참여학생 모집 안내 (~11/10(화)까지)", "모집·참여"),
    ("2026학년도 사물인터넷 혁신융합대학 융복합 특강 안내 (재학생 신청)", "비교과·교육"),
    ("『2026학년도 사물인터넷 혁신융합대학 CO-SHOW 경진대회: IoT & AI Innovation 챌린지』 참가자 모집 안내 (★~9/30(수), 18:00까지★)", "공모전·경진대회"),
    ("[홍보자료] 대전문화재단, 생성형 AI 활용 디지털 역량강화 교육 실시", "소식"),
    ("[홍보안내] 대전대 HRD사업단 대전대학교 신문 기획 기사(3)", "소식"),
    ("[홍보안내] 대전대 HRD사업단 대전대학교 신문 기획 기사(2)", "소식"),
]


class RealTitlesTest(unittest.TestCase):
    def test_real_titles(self):
        for title, expected in REAL_TITLES:
            with self.subTest(title=title):
                self.assertEqual(cat.categorize(title), expected)

    def test_counts(self):
        got = {}
        for title, _ in REAL_TITLES:
            name = cat.categorize(title)
            got[name] = got.get(name, 0) + 1
        self.assertEqual(sum(got.values()), 27)
        self.assertEqual(got["소식"], 5)


class RuleTest(unittest.TestCase):
    def test_lead_tags_are_not_used(self):
        # 말머리의 '현장실습지원센터'·'창업교육센터'는 기관 이름이라 분류에 쓰지 않는다
        self.assertEqual(cat.strip_tags("(기간연장)_★★[앵커사업단 현장실습지원센터]2026 공모전"), "2026 공모전")
        self.assertEqual(cat.categorize("[앵커사업단 현장실습지원센터] ISO 자격증 과정 안내"), "비교과·교육")
        self.assertEqual(cat.categorize("[창업교육센터] 공간 사용 안내"), "기타 신청")

    def test_order_wins(self):
        self.assertEqual(cat.categorize("현장실습학기제 참여학생 모집"), "현장실습·취업")
        self.assertEqual(cat.categorize("해커톤 참가자 모집"), "공모전·경진대회")
        self.assertEqual(cat.categorize("자격증 취득 지원금 신청"), "장학·지원금")

    def test_spacing_and_case(self):
        self.assertEqual(cat.categorize("수강 신청 안내"), "수업·학사")
        self.assertEqual(cat.categorize("AI CAMP 캠프 참가"), "비교과·교육")

    def test_empty_and_unknown(self):
        self.assertEqual(cat.categorize(None), "기타 신청")
        self.assertEqual(cat.categorize(""), "기타 신청")
        self.assertEqual(cat.categorize("운영 일정 안내"), "기타 신청")

    def test_rank(self):
        self.assertEqual([cat.rank(n) for n in cat.ORDER], list(range(len(cat.ORDER))))
        self.assertEqual(cat.rank("없는 카테고리"), len(cat.ORDER))
        self.assertEqual(cat.ORDER[-1], "소식")

    def test_names_match_pick_prompt(self):
        # /magami-pick 프롬프트와 같은 카테고리 이름을 쓴다
        prompt = (ROOT / "prompts" / "pick_notices.md").read_text(encoding="utf-8")
        for name in cat.ORDER[:-1]:
            with self.subTest(name=name):
                self.assertIn(name, prompt)


if __name__ == "__main__":
    unittest.main()
