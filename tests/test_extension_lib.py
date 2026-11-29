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


if __name__ == "__main__":
    unittest.main()
