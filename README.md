<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="examples/">Examples</a> · <a href="tests/">Tests</a></p>

<p align="center"><img src="assets/banner.svg" alt="A plot saved to disk with git add -N has no image content in the next commit." width="960"></p>

<h1 align="center">DocImageIndexHook</h1>

<p align="center"><strong>Find broken image links in the Markdown you are about to commit.</strong></p>

**One minute in a fresh checkout** · Git is required. Check the eight image references in the two READMEs, including the HTML banners. This command leaves the index unchanged.

```bash
python docimageindexhook.py --root . --summary
```

```text
PASS  checked=8  errors=0
```

The numbers apply to this checkout. An image saved to disk without being staged will still fail. Remote URLs are skipped.

<p align="center"><img src="assets/badges.svg" alt="Python 3.11+ · Dependencies 0 · Version 0.1.0 · Ruff 0.17.8 · License 0BSD" width="635"></p>

[Quick start](#quick-start) · [Integration](#integration) · [Data contract](#data-contract) · [CLI reference](#cli-reference) · [Scope and limits](#scope-and-limits) · [Development and verification](#development-and-verification)

## Why DocImageIndexHook?

A developer stages a Markdown page and forgets its SVG. The page previews correctly from disk, yet a fresh checkout would have no image. Read both files from the index to reproduce what the commit will contain.

- An image exists only in the working tree.
- A malformed SVG is already staged while a local fix is still unstaged.
- Spaces or a relative directory in the link resolve to the wrong file.

![A full git add stages the image. Removing the working copy afterward leaves the staged bytes intact.](assets/concept.svg)

## Quick start

From the repository root, use Python 3.11+ · standard library only.

Git is required. Start with a fresh `sample-repo`. The last command deliberately exits `1`. The image is still on disk, but only `git add -N` follows its removal from the index. A normal commit would omit it.

```bash
python -m pip install .
git init -q sample-repo
python -c "from pathlib import Path; p = Path('sample-repo'); (p / 'README.md').write_text(chr(33) + '[plot](plot.svg)'); (p / 'plot.svg').write_text('<svg/>')"
git -C sample-repo add README.md plot.svg
docimageindexhook --root sample-repo --summary
git -C sample-repo update-index --force-remove plot.svg
git -C sample-repo add -N plot.svg
docimageindexhook --root sample-repo --json
```

![First review the missing staged target, then stage plot.svg and repeat. Both project READMEs pass.](assets/demo.svg)

See the [integration receipt](examples/integration-receipt.json) for the original example.

## Integration

`git diff --cached --ita-invisible-in-index <empty-tree-id> --` compares the index with the empty tree to list the files a normal commit would contain. This includes unchanged tracked files, excludes intent-only paths and works before the first commit. The checker reads Markdown blobs, skips fenced examples and resolves local image paths relative to each document. For SVG targets it parses the indexed XML and checks the root element.

```python
from docimageindexhook import check
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    subprocess.run(["git", "init", "-q", tmp], check=True)
    (root / "README.md").write_text("![plot](plot.svg)", encoding="utf-8")
    subprocess.run(["git", "-C", tmp, "add", "README.md"], check=True)
    assert check(root)["errors"][0]["target"] == "plot.svg"
    (root / "plot.svg").write_text("<svg/>", encoding="utf-8")
    subprocess.run(["git", "-C", tmp, "add", "-N", "plot.svg"], check=True)
    assert check(root)["errors"][0]["error"] == "missing staged target"
    subprocess.run(["git", "-C", tmp, "add", "plot.svg"], check=True)
    (root / "plot.svg").unlink()
    assert check(root) == {"checked": 1, "errors": []}
```

Editing or deleting the working copy leaves the staged version intact. Use `git add plot.svg` to stage the actual content. A genuinely staged zero-byte PNG passes the path check because the tool does not decode pixels. An empty SVG fails XML validation.

Review [hooks/pre-commit](hooks/pre-commit) and merge its command into your existing hook. Keep the installed CLI on the hook PATH. To run directly from the checkout, use `python docimageindexhook.py --root sample-repo`.

After installation, add this step to your workflow.

```yaml
- name: Check committed image targets
  run: python -m docimageindexhook --root . --summary
```

### Follow a shared reference

```markdown
![Architecture][plot]
[plot]: <assets/concept.svg> "Architecture"
<img src="assets/banner.svg" alt="Overview">
```

References can appear before or after their definition. Full, collapsed and defined shortcut forms work. Labels ignore case and repeated whitespace. The first definition wins. Undefined explicit references report the image line and normalized label. A successful SVG check is reused within that audit, while each reference still counts.

## Data contract

| Field | Contract |
|---|---|
| `--root` | Git repository root. Defaults to the current directory. |
| `.md, .markdown` | UTF-8 regular blobs. Each Markdown or parsed SVG blob may contain up to 5,000,000 bytes. |
| `target` | Inline or reference Markdown images and single-line HTML `img src`. Remote and fragment-only links are skipped. |
| `checked, errors` | Count references and list document, line, resolved target and reason when available. |

```json
{
  "checked": 1,
  "errors": [
    {
      "doc": "README.md",
      "line": 1,
      "target": "plot.svg",
      "error": "missing staged target"
    }
  ]
}
```

## CLI reference

| Argument | Behavior |
|---|---|
| `--root DIR` | Read the given repository index. |
| `--summary` | Print reference and error counts on one line. |
| `--json` | Print the full report. This is the default. |
| `--version` | Show the release version. |
| `-h, --help` | List options and usage. |

| Exit | Meaning |
|---|---|
| `0` | No findings. |
| `1` | One or more staged references or documents need review. |
| `2` | Invalid invocation, Git failure or unreadable input. |

## Scope and limits

The scanner handles single-line definitions, inline code and fences. Multiline HTML, `srcset`, nested link syntax and full Markdown parsing are outside scope. The SVG check rejects DTD and entity declarations. It cannot judge visual correctness or certify safe rendering.

## Development and verification

Use a fresh environment and a clean `dist/` directory. [CI](.github/workflows/ci.yml) covers Python 3.11 and 3.12 on Linux, Windows and macOS.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

The wheel wildcard above uses Bash. In PowerShell pass the full path to the built wheel.

[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/DocImageIndexHook/actions/workflows/ci.yml)

## License

[0BSD](LICENSE)
