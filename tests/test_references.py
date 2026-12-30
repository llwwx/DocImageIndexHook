import subprocess
import tempfile
import unittest
from pathlib import Path

from docimageindexhook import check


class References(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        (self.root / "docs").mkdir()
        self.doc = self.root / "docs" / "guide.md"
        self.svg = self.root / "a b.svg"
        self.svg.write_text("<svg/>", encoding="utf8")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def stage(self, text):
        self.doc.write_text(text, encoding="utf8")
        self.git("add", ".")
        return check(self.root)

    def test_forward_definition_first_wins(self):
        report = self.stage(
            '![x][ A  B ]\n![a b][]\n![A B]\n[a b]: <../a b.svg> "plot"\n[A B]: missing.svg'
        )
        self.assertEqual(report, {"checked": 3, "errors": []})

    def test_html_and_encoded_links(self):
        report = self.stage("""<IMG class="p" SRC='../a%20b.svg?x=1&amp;y=2' />
![alt](../a%20b.svg "title")
![alt](<../a b.svg> 'caption')
<img src="https://example.com/remote.svg">""")
        self.assertEqual(report, {"checked": 3, "errors": []})

    def test_undefined_label_is_localized_to_image(self):
        r = self.stage("unrelated\n![x][ Missing  Label ]\n![caption without reference]")
        self.assertEqual(
            r["errors"],
            [
                dict(
                    doc="docs/guide.md",
                    line=2,
                    target="missing label",
                    error="undefined image reference",
                )
            ],
        )

    def test_code_and_fences_do_not_define_references(self):
        r = self.stage(
            "\x60![alt][broken]\x60\n~~~\n[link]: missing.svg\n~~~\n![x][link]\n\x60<img src='no'>\x60"
        )
        self.assertEqual(len(r["errors"]), 1)
        self.assertEqual(r["errors"][0]["line"], 5)
        self.assertEqual(r["errors"][0]["error"], "undefined image reference")

    def test_target_uses_staged_bytes_and_each_reference_keeps_its_line(self):
        self.stage('![x][m]\n<img src="../a%20b.svg">\n[m]: ../a%20b.svg')
        self.svg.write_text("<svg>", encoding="utf8")
        self.assertEqual(check(self.root)["errors"], [])
        self.git("add", "a b.svg")
        self.assertEqual([e["line"] for e in check(self.root)["errors"]], [1, 2])
