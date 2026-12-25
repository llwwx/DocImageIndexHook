"""Run a smoke check against the installed distribution from a clean directory."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
COMMAND = shutil.which("docimageindexhook")
if not COMMAND:
    raise SystemExit("Install this project's wheel before running the smoke check.")


def run(root, argv, expected=0):
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        argv, cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60
    )
    if result.returncode != expected:
        raise SystemExit(
            f"{argv[0]} returned {result.returncode}: {result.stderr or result.stdout}"
        )
    return result.stdout


def check(root):
    run(root, [COMMAND, "--version"])
    run(root, ["git", "init", "-q"])
    (root / "README.md").write_text("![plot](plot.svg)", encoding="utf8")
    (root / "plot.svg").write_text("<svg/>", encoding="utf8")
    run(root, ["git", "add", "README.md", "plot.svg"])
    if json.loads(run(root, [COMMAND])) != {"checked": 1, "errors": []}:
        raise SystemExit("valid staged image rejected")
    run(root, ["git", "update-index", "--force-remove", "plot.svg"])
    if json.loads(run(root, [COMMAND], 1))["errors"][0]["target"] != "plot.svg":
        raise SystemExit("missing indexed image was not identified")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
    print("Installed CLI checked both index states in a real Git repository.")
