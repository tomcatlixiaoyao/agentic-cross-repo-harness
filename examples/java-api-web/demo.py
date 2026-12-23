"""Exercise the source CLI in a disposable two-repository workspace."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
CLI = HERE.parents[1] / "scripts" / "harness_cli.py"


def snapshot(paths):
    return {f: f.read_bytes() for path in paths for f in path.rglob("*") if f.is_file()}


def demo(root: Path):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env["PYTHONIOENCODING"] = "utf-8"

    def run(*args):
        return subprocess.check_output(
            [sys.executable, str(CLI), *args], cwd=root, env=env, encoding="utf-8"
        )

    api, web = root / "catalog-api", root / "storefront-web"
    for path in (api, web):
        subprocess.run(
            ["git", "init", "--quiet", "--template=", str(path)], cwd=root, env=env, check=True
        )
    (api / "pom.xml").touch()
    (web / "package.json").write_text(
        json.dumps({"scripts": {"test": "example-test", "build": "example-build"}}),
        encoding="utf-8",
    )
    before = snapshot((api, web))
    print("Change request: show deliveryWindow on the storefront.")
    draft = json.loads(run("discover", "--root", ".", "--product", "catalog"))
    participants = [r for r in draft["repositories"] if r["role"] != "control"]
    if {r["path"] for r in participants} != {"../catalog-api", "../storefront-web"}:
        raise RuntimeError("Expected exactly two sibling repositories")
    print("1. Discovered", ", ".join(r["id"] for r in participants))
    print("2. Apply ownership explicitly from the example manifest.")
    example = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    by_path = {r["path"]: r for r in example["repositories"]}
    for repo in participants:
        for field in ("role", "contracts", "duty"):
            repo[field] = by_path[repo["path"]][field]
    (root / "draft.json").write_text(json.dumps(draft), encoding="utf-8")
    run("init", "--manifest", "draft.json", "--target", "control")
    print("3.", run("check", "--root", "control", "--verify-paths").strip())
    print("4.", run("impact", "--root", "control", "--contract", "catalog-api-v1").strip())
    if snapshot((api, web)) != before:
        raise RuntimeError("Participant files changed")
    print("Both repositories still have identical file contents.")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="harness-demo-") as folder:
        demo(Path(folder))
