"""End-to-end CLI checks and edge cases for docimageindexhook."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from docimageindexhook import check, main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def cli(*args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(ROOT / "docimageindexhook.py"), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )


class TestCLI(unittest.TestCase):
    def test_version_and_module_entry(self):
        direct = cli("--version")
        module = subprocess.run(
            [sys.executable, "-m", "docimageindexhook", "--version"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf8",
            timeout=60,
        )
        for result in (direct, module):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "docimageindexhook 0.1.0")

    def test_usage_error(self):
        result = cli("--invalid-option")
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage:", result.stderr.lower())

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], stderr=subprocess.PIPE)

    def stage(self, doc, image=b"<svg/>"):
        self.git("init", "-q")
        (self.root / "a b.svg").write_bytes(image)
        (self.root / "doc.markdown").write_bytes(doc)
        self.git("add", ".")

    def test_encoded_paths_queries_and_fences(self):
        self.stage(
            b"![a](a%20b.svg?rev=1#abc)\n~~~md\n![ignored](none.png)\n~~~\n![link](#section)\n![x](//example.org/image.png)"
        )
        self.assertEqual(check(self.root), {"checked": 1, "errors": []})
        self.assertEqual(
            cli("--root", self.root, "--summary").stdout.strip(), "PASS  checked=1  errors=0"
        )

    def test_bad_svg_diagnostics(self):
        for payload, reason in [
            (b"<html/>", "not SVG root"),
            (b"<!DOCTYPE svg><svg/>", "DTD/entity"),
            (b"<!ENTITY x 'a'><svg/>", "DTD/entity"),
            (b"\0<svg/>", "encoding"),
        ]:
            self.stage(b"\n![plot](<a b.svg>)", payload)
            info = check(self.root)["errors"][0]
            self.assertEqual(info["line"], 2)
            self.assertIn(reason, info["error"])

    def test_nonregular_index_mode(self):
        self.stage(b"![plot](<a b.svg>)")
        oid = self.git("rev-parse", ":a b.svg").decode().strip()
        self.git("update-index", "--cacheinfo", f"120000,{oid},a b.svg")
        self.assertIn("nonregular", check(self.root)["errors"][0]["error"])
        self.git("update-index", "--cacheinfo", f"120000,{oid},doc.markdown")
        self.assertIn("nonregular", check(self.root)["errors"][0]["error"])

    def test_invalid_document_and_missing_target(self):
        self.stage(b"\xff")
        self.assertTrue(check(self.root)["errors"])
        self.stage(b"![a](../secret)\n![b](/absolute.svg)")
        args = ["--root", str(self.root)]
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(args + ["--json"]), 1)
        self.assertEqual(json.loads(out.getvalue())["checked"], 2)
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(args + ["--summary"]), 1)
        self.assertEqual(out.getvalue().strip(), "REVIEW  checked=2  errors=2")

    def test_size_limit_and_bad_repository(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--root", str(self.root / "missing")]), 2)
        self.stage(b"![plot](<a b.svg>)")
        with (self.root / "a b.svg").open("wb") as f:
            f.truncate(5_000_001)
        self.git("add", "a b.svg")
        self.assertIn("too large", check(self.root)["errors"][0]["error"])
