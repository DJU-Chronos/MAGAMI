"""크롬 확장 파일 점검: 프롬프트가 공통 프롬프트와 같은지, 권한이 약속한 범위인지."""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ExtensionFilesTest(unittest.TestCase):
    def test_prompt_is_synced(self):
        source = (ROOT / "prompts" / "extract_notice.md").read_bytes()
        target = (ROOT / "extension" / "prompt.md").read_bytes()
        self.assertEqual(source, target, "python scripts/sync_prompt.py 를 실행하세요.")

    def test_permissions_are_minimal(self):
        manifest = json.loads((ROOT / "extension" / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["manifest_version"], 3)
        # 버튼을 누른 탭에만 접근: 모든 사이트 권한이나 자동 콘텐츠 스크립트를 쓰지 않는다
        self.assertEqual(sorted(manifest["permissions"]), ["activeTab", "scripting", "storage"])
        self.assertEqual(manifest["host_permissions"], ["https://generativelanguage.googleapis.com/*"])
        self.assertNotIn("content_scripts", manifest)
        self.assertNotIn("tabs", manifest["permissions"])

    def test_default_model_matches_python(self):
        # 확장·설정 화면·안내 파일의 기본 모델이 src/magami/extract.py와 같아야 한다
        source = (ROOT / "src" / "magami" / "extract.py").read_text(encoding="utf-8")
        model = re.search(r'^DEFAULT_MODEL = "([^"]+)"', source, re.M).group(1)
        popup = (ROOT / "extension" / "popup.js").read_text(encoding="utf-8")
        options = (ROOT / "extension" / "options.html").read_text(encoding="utf-8")
        env = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn(f'const DEFAULT_MODEL = "{model}";', popup)
        self.assertIn(f'placeholder="{model}"', options)
        self.assertIn(f"(비우면 {model})", env)

    def test_vendor_readability_has_license(self):
        vendor = ROOT / "extension" / "vendor"
        source = (vendor / "Readability.js").read_text(encoding="utf-8")
        self.assertIn("Licensed under the Apache License, Version 2.0", source)
        self.assertTrue((vendor / "Readability.LICENSE.md").exists())
        oss = (ROOT / "docs" / "oss-license-check.md").read_text(encoding="utf-8")
        self.assertIn("Mozilla Readability", oss)

    def test_draft_is_kept_only_in_session(self):
        popup = (ROOT / "extension" / "popup.js").read_text(encoding="utf-8")
        self.assertIn("chrome.storage.session.set({ [DRAFT_KEY]", popup)
        self.assertNotIn("chrome.storage.local.set({ [DRAFT_KEY]", popup)

    def test_popup_loads_scripts_in_order(self):
        html = (ROOT / "extension" / "popup.html").read_text(encoding="utf-8")
        self.assertLess(html.index('src="lib.js"'), html.index('src="popup.js"'))
        popup = (ROOT / "extension" / "popup.js").read_text(encoding="utf-8")
        # Readability는 버튼을 눌렀을 때만 현재 탭에 넣는다
        self.assertIn('files: ["vendor/Readability.js"]', popup)
        self.assertIn("cloneNode(true)", popup)


if __name__ == "__main__":
    unittest.main()
