import argparse
import posixpath
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


_LINK = re.compile(
    r'(?<!\\)!\[([^\]\n]*)\](?:\(\s*(<[^>]+>|[^\s)]+)(?:\s+(?:"[^"]*"|\'[^\']*\'|\([^)]*\)))?\s*\)|\[([^\]]*)\])?'
)
_DEFINITION = re.compile(r"^ {0,3}\[([^\]]+)\]:\s*(<[^>]+>|\S+)")


class _Images(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sources = []

    def handle_starttag(self, tag, attrs):
        if tag == "img" and (src := dict(attrs).get("src")):
            self.sources.append(src)


def _label(value):
    return " ".join(value.split()).casefold()


def _references(text):
    definitions = {}
    lines = []
    fence = None
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^\s{0,3}(\x60{3,}|~{3,})", line)
        if m:
            token = m[1]
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and line.strip() == token:
                fence = None
            continue
        if fence:
            continue
        line = re.sub(r"(\x60+).*?\1", "", line)
        if m := _DEFINITION.match(line):
            definitions.setdefault(_label(m[1]), m[2].strip("<>"))
        else:
            lines.append((i, line))
    for i, line in lines:
        for match in _LINK.finditer(line):
            alt, inline, ref = match.groups()
            if inline:
                yield i, inline.strip("<>"), None
            else:
                name = _label(ref or alt)
                if name in definitions:
                    yield i, definitions[name], None
                elif ref is not None:
                    yield i, name, "undefined image reference"
        if "<img" in line.lower():
            parser = _Images()
            parser.feed(line)
            parser.close()
            for source in parser.sources:
                yield i, source, None


def check(root):
    index = {}
    for r in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if not r:
            continue
        meta, path = r.split(b"\t", 1)
        mode, oid, stage = meta.decode().split()
        if stage == "0":
            index[path.decode("utf8")] = (mode, oid)
    errors = []
    checked = 0

    def read(path):
        mode, oid = index[path]
        if mode not in ("100644", "100755"):
            raise ValueError("nonregular target")
        size = int(git(root, "cat-file", "-s", oid))
        if size > 5_000_000:
            raise ValueError("target too large")
        return git(root, "cat-file", "blob", oid)

    checked_svg = set()

    def verify_target(target):
        if target not in index or target.startswith("../") or target.startswith("/"):
            raise ValueError("missing staged target")
        if index[target][0] not in ("100644", "100755"):
            raise ValueError("nonregular target")
        if target.lower().endswith(".svg") and target not in checked_svg:
            data = read(target)
            if b"\0" in data:
                raise ValueError("unsupported SVG encoding")
            if b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
                raise ValueError("DTD/entity unsupported")
            if ElementTree.fromstring(data).tag not in ("svg", "{http://www.w3.org/2000/svg}svg"):
                raise ValueError("not SVG root")
            checked_svg.add(target)

    for doc in sorted(k for k in index if k.lower().endswith((".md", ".markdown"))):
        try:
            text = read(doc).decode("utf8")
        except (ValueError, UnicodeError) as e:
            errors.append({"doc": doc, "error": str(e)})
            continue
        for i, raw, error in _references(text):
            if error:
                errors.append({"doc": doc, "line": i, "target": raw, "error": error})
                continue
            u = urlsplit(raw)
            if u.scheme or u.netloc or not u.path:
                continue
            checked += 1
            target = posixpath.normpath(posixpath.join(posixpath.dirname(doc), unquote(u.path)))
            try:
                verify_target(target)
            except (ValueError, ElementTree.ParseError) as e:
                errors.append({"doc": doc, "line": i, "target": target, "error": str(e)})
    return {"checked": checked, "errors": errors}


def main(argv=None):
    a = argparse.ArgumentParser(
        description="Check staged Markdown local image targets and SVG XML before commit."
    )
    a.add_argument("--version", action="version", version="docimageindexhook 0.1.0")
    a.add_argument("--root", type=Path, default=Path.cwd())
    output = a.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Print full JSON (default)")
    output.add_argument("--summary", action="store_true", help="Print only a one-line summary")
    ns = a.parse_args(argv)
    try:
        import json

        r = check(ns.root)
        if ns.summary:
            verdict = "REVIEW" if r["errors"] else "PASS"
            print(f"{verdict}  checked={r['checked']}  errors={len(r['errors'])}")
        else:
            print(json.dumps(r, indent=2))
        return int(bool(r["errors"]))
    except (ValueError, OSError, subprocess.CalledProcessError) as e:
        print("input error", e)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
