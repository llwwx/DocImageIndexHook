import subprocess
import tempfile
import unittest
from pathlib import Path

from docimageindexhook import check


class TestGitImages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name)
        self.g("init", "-q")
        (self.p / "docs").mkdir()
        (self.p / "docs/readme.md").write_text(
            "![plot](<a b.svg>)\n```md\n![example](bad.svg)\n```\n![web](https://example.org/x.png)\n"
        )
        (self.p / "docs/a b.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
        self.g("add", ".")

    def tearDown(self):
        self.tmp.cleanup()

    def g(self, *args):
        subprocess.check_call(["git", "-C", str(self.p), *args])

    def test_clean(self):
        self.assertEqual(check(self.p), {"checked": 1, "errors": []})

    def test_bad_svg(self):
        (self.p / "docs/a b.svg").write_text("<svg>")
        self.assertFalse(check(self.p)["errors"])
        self.g("add", ".")
        self.assertEqual(len(check(self.p)["errors"]), 1)

    def test_missing(self):
        self.g("rm", "-f", "docs/a b.svg")
        self.assertIn("missing", check(self.p)["errors"][0]["error"])
