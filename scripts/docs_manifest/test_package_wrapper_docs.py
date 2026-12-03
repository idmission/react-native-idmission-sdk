"""python3 -I -m unittest discover -s scripts/docs_manifest"""

import json
import tempfile
import unittest
from pathlib import Path

import package_wrapper_docs as p

PAGE = ('<body><h1>Android Flutter Wrapper</h1>\n'
        '            <p class="page-subtitle">Integrate the SDK.</p>\n<h2>Prerequisites</h2></body>')


class PackageWrapperTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.page = base / "Android-Flutter-Wrapper-2.html"
        self.page.write_text(PAGE, encoding="utf-8")
        self.out = base / "build" / "docs" / "Android-Flutter-Wrapper-2"

    def tearDown(self):
        self._tmp.cleanup()

    def run_package(self, **kw):
        args = dict(folder="Android-Flutter-Wrapper-2", platform="flutter", sdk_version="11.1.19",
                    updated="2026-11-25", commit="abc")
        args.update(kw)
        return p.package(self.page, self.out, **args)

    def test_adds_version_line_under_subtitle_in_the_copy_only(self):
        self.run_package()
        page = (self.out / "Android-Flutter-Wrapper-2.html").read_text(encoding="utf-8")
        self.assertIn('<p class="page-subtitle">Integrate the SDK.</p>\n            <p class="page-version" '
                      f'style="{p.VERSION_STYLE}">Version 11.1.19 · Updated 2026-11-25</p>\n<h2>', page)
        self.assertEqual(self.page.read_text(encoding="utf-8"), PAGE)

    def test_manifest_has_the_page_as_entry(self):
        result = self.run_package()
        self.assertEqual([f["path"] for f in result["files"]], ["Android-Flutter-Wrapper-2.html"])
        saved = json.loads((self.out / "docs-manifest.json").read_text())
        self.assertEqual((saved["folder"], saved["entry"], saved["platform"], saved["sdkVersion"]),
                         ("Android-Flutter-Wrapper-2", "Android-Flutter-Wrapper-2.html", "flutter", "11.1.19"))

    def test_same_inputs_give_the_same_content_hash(self):
        first = self.run_package()["contentHash"]
        self.assertEqual(self.run_package()["contentHash"], first)
        self.assertNotEqual(self.run_package(updated="2026-11-26")["contentHash"], first)
        self.assertNotEqual(self.run_package(sdk_version="11.1.20")["contentHash"], first)

    def test_replaces_an_old_copy(self):
        self.out.mkdir(parents=True)
        (self.out / "stale.html").write_text("old")
        self.run_package()
        self.assertFalse((self.out / "stale.html").exists())

    def test_refuses_page_without_one_subtitle_and_wrong_name(self):
        with self.assertRaises(ValueError):
            self.run_package(folder="iOS-Flutter-Wrapper-2")
        self.page.write_text("<h1>No subtitle</h1>", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.run_package()
        with self.assertRaises(ValueError):
            self.run_package(updated="25-11-2026")


if __name__ == "__main__":
    unittest.main()
