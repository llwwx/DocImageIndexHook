# DocImageIndexHook

> Check staged Markdown local image targets and SVG XML before commit.

![Actual verification receipt](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Tests](tests/) · [License](LICENSE)

## Install

Python 3.11+.

```sh
python -m pip install .
```

## Use

Install, run `docimageindexhook` inside a Git repo. To use the supplied hook, copy hooks/pre-commit into an existing hook directory only after reviewing other hooks, or set a dedicated core.hooksPath in a test repository. The hook invokes the installed CLI.

## Scope and limits

Checks inline Markdown ![alt](path) and ![alt](<path with spaces>) outside simple fenced blocks. Skips remote URLs and fragment-only links. Only staged Git paths are used, not working tree. SVG XML well-formedness only, not visual or security audit; refuses DTD/entity declarations.

## Verification

```sh
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```



License: 0BSD.

See [actual local integration receipt](examples/integration-receipt.json).
