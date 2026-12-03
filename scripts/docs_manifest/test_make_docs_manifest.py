"""python3 -m unittest discover -s scripts/docs_manifest"""

import datetime as dt
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import make_docs_manifest as m

NOW = dt.datetime(2026, 12, 3, 10, 30, tzinfo=dt.timezone.utc)


def build(root: Path, **kw) -> dict:
    args = dict(folder="Android-SDK-2", platform="android", sdk_version="11.1.23.2.04",
                generator="dokka", generator_version="2.0.0", commit="abc", generated_at=NOW)
    args.update(kw)
    return m.build_manifest(root, **args)


class ManifestTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "index.html").write_text("<html>home</html>")
        (self.root / "pkg").mkdir()
        (self.root / "pkg" / "a.html").write_text("<html>a</html>")

    def tearDown(self):
        self._tmp.cleanup()

    def test_lists_files_with_hashes_sorted_by_posix_path(self):
        files = build(self.root)["files"]
        self.assertEqual([f["path"] for f in files], ["index.html", "pkg/a.html"])
        self.assertEqual(files[0]["sha256"], hashlib.sha256(b"<html>home</html>").hexdigest())
        self.assertEqual(files[0]["bytes"], len("<html>home</html>"))

    def test_metadata(self):
        man = build(self.root)
        self.assertEqual(man["schemaVersion"], 1)
        self.assertEqual(man["folder"], "Android-SDK-2")
        self.assertEqual(man["sdkVersion"], "11.1.23.2.04")
        self.assertEqual(man["generator"], {"name": "dokka", "version": "2.0.0"})
        self.assertEqual(man["generatedAt"], "2026-12-03T10:30:00Z")
        self.assertEqual(man["fileCount"], 2)
        self.assertIsNone(build(self.root, generator=None)["generator"])

    def test_content_hash_ignores_build_time_and_changes_with_any_file(self):
        first = build(self.root)["contentHash"]
        self.assertEqual(build(self.root, generated_at=NOW + dt.timedelta(days=1))["contentHash"], first)

        (self.root / "pkg" / "a.html").write_text("<html>changed</html>")
        changed = build(self.root)["contentHash"]
        self.assertNotEqual(changed, first)

        (self.root / "pkg" / "b.html").write_text("new")
        self.assertNotEqual(build(self.root)["contentHash"], changed)

    def test_renaming_a_file_changes_the_content_hash(self):
        first = build(self.root)["contentHash"]
        (self.root / "pkg" / "a.html").rename(self.root / "pkg" / "c.html")
        self.assertNotEqual(build(self.root)["contentHash"], first)

    def test_skips_manifest_os_clutter_and_hidden_files(self):
        before = build(self.root)["contentHash"]
        m.write_manifest(self.root, build(self.root))
        (self.root / ".DS_Store").write_text("x")
        (self.root / "pkg" / ".hidden").write_text("x")
        (self.root / ".git").mkdir()
        (self.root / ".git" / "HEAD").write_text("x")
        man = build(self.root)
        self.assertEqual([f["path"] for f in man["files"]], ["index.html", "pkg/a.html"])
        self.assertEqual(man["contentHash"], before)

    def test_write_is_valid_json_and_leaves_no_temp_file(self):
        path = m.write_manifest(self.root, build(self.root))
        self.assertEqual(json.loads(path.read_text())["fileCount"], 2)
        self.assertFalse((self.root / ".docs-manifest.json.tmp").exists())

    def test_refuses_folder_without_index_html(self):
        (self.root / "index.html").unlink()
        with self.assertRaises(ValueError):
            build(self.root)

    def test_entry_page(self):
        self.assertEqual(build(self.root)["entry"], "index.html")
        (self.root / "index.html").rename(self.root / "Android-Flutter-Wrapper-2.html")
        with self.assertRaises(ValueError):
            build(self.root)
        man = build(self.root, entry="Android-Flutter-Wrapper-2.html")
        self.assertEqual(man["entry"], "Android-Flutter-Wrapper-2.html")
        with self.assertRaises(ValueError):
            build(self.root, entry="missing.html")

    def test_refuses_symlinks(self):
        (self.root / "link.html").symlink_to(self.root / "index.html")
        with self.assertRaises(ValueError):
            build(self.root)

    def test_cli_writes_manifest(self):
        code = m.main([str(self.root), "--folder", "iOS-SDK-2", "--platform", "ios",
                       "--sdk-version", "2.1.0", "--commit", "deadbeef"])
        self.assertEqual(code, 0)
        man = json.loads((self.root / "docs-manifest.json").read_text())
        self.assertEqual((man["folder"], man["platform"], man["commit"]), ("iOS-SDK-2", "ios", "deadbeef"))


if __name__ == "__main__":
    unittest.main()
