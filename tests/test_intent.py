"""Exercise the commit snapshot using disposable repositories only."""

import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from docimageindexhook import check, main


class TestCommitSnapshot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.doc = self.root / "usage.md"
        self.image = self.root / "demo.png"
        self.doc.write_text("![demo][photo]\n\n[photo]: demo.png\n", encoding="utf8")
        self.image.write_bytes(b"image")
        self.git("add", "usage.md")

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], stderr=subprocess.PIPE)

    def snapshot(self):
        index = self.root / ".git" / "index"
        objects = self.root / ".git" / "objects"
        return index.read_bytes(), index.stat().st_mtime_ns, set(objects.rglob("*"))

    def assert_missing(self):
        self.assertEqual(
            check(self.root),
            {
                "checked": 1,
                "errors": [
                    dict(doc="usage.md", line=1, target="demo.png", error="missing staged target")
                ],
            },
        )

    def test_intent_only_fails_without_writing_the_index_or_objects(self):
        self.git("add", "-N", "demo.png")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), b"usage.md\n")
        before = self.snapshot()
        self.assert_missing()
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--root", str(self.root), "--summary"]), 1)
        self.assertEqual(out.getvalue().strip(), "REVIEW  checked=1  errors=1")
        self.assertEqual(self.snapshot(), before)
        self.image.unlink()
        self.assert_missing()

    def test_legitimate_empty_image_and_intent_share_a_blob_id(self):
        self.image.write_bytes(b"")
        self.git("add", "-N", "demo.png")
        placeholder = self.git("rev-parse", ":demo.png")
        self.assert_missing()
        self.git("add", "demo.png")
        self.assertEqual(self.git("rev-parse", ":demo.png"), placeholder)
        self.assertEqual(check(self.root), {"checked": 1, "errors": []})

    def test_tracked_unchanged_removed_and_readded(self):
        self.git("add", "demo.png")
        self.git(
            "-c",
            "user.name=Example",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "core.hooksPath=disabled-hooks",
            "commit",
            "--no-gpg-sign",
            "-qm",
            "Fixture",
        )
        self.assertEqual(self.git("diff", "--cached", "--name-only"), b"")
        self.assertEqual(check(self.root), {"checked": 1, "errors": []})
        self.git("rm", "--cached", "demo.png")
        self.assertTrue(self.image.is_file())
        self.assert_missing()
        self.git("add", "-N", "demo.png")
        self.assert_missing()
        self.git("add", "demo.png")
        self.image.unlink()
        self.doc.write_text("![local](absent.png)", encoding="utf8")
        self.assertEqual(check(self.root), {"checked": 1, "errors": []})

    def test_empty_svg_is_staged_but_invalid(self):
        self.doc.write_text("![x](<a b.svg>)", encoding="utf8")
        (self.root / "a b.svg").write_bytes(b"")
        self.git("add", "usage.md", "a b.svg")
        error = check(self.root)["errors"][0]
        self.assertEqual(error["target"], "a b.svg")
        self.assertIn("no element found", error["error"])

    def test_intent_only_markdown_is_ignored(self):
        self.git("rm", "--cached", "usage.md")
        self.git("add", "-N", "usage.md")
        self.assertEqual(check(self.root), {"checked": 0, "errors": []})
