"""Inventory root instruction files in direct child Git repositories."""

import argparse
import json
import stat
import sys
from pathlib import Path

FILES = ("AGENTS.md", "AGENTS.override.md", "CLAUDE.md")


def kind(path: Path) -> str:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "unknown"
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        return "link"
    if stat.S_ISDIR(info.st_mode):
        return "directory"
    if stat.S_ISREG(info.st_mode):
        return "file"
    return "special"


def inventory(root: Path) -> dict:
    rows, skipped = [], []
    for child in sorted(root.iterdir(), key=lambda p: p.name):
        entry = kind(child)
        if entry in ("unknown", "link"):
            skipped.append(child.name)
        if entry != "directory":
            continue
        marker = kind(child / ".git")
        if marker == "missing":
            continue
        if marker not in ("file", "directory"):
            skipped.append(child.name)
            continue
        files = {name: kind(child / name) for name in FILES}
        rows.append({"repository": child.name, "files": files})
    return {"repositories": rows, "skipped": skipped}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = inventory(args.root)
    except OSError as exc:
        print(f"Cannot list workspace ({type(exc).__name__})", file=sys.stderr)
        return 1
    rows = result["repositories"]
    if args.json:
        print(json.dumps(result))
    else:
        print("Repository", *FILES, sep="\t")
        for row in rows:
            print(ascii(row["repository"]), *row["files"].values(), sep="\t")
        for name in result["skipped"]:
            print(f"Skipped {ascii(name)} (linked or unavailable entry)")
        missing = sum(set(row["files"].values()) == {"missing"} for row in rows)
        print(f"{len(rows)} repositories inspected, {missing} without root instructions.")
    incomplete = any(value not in ("file", "missing")
                     for row in rows for value in row["files"].values())
    return int(not rows or bool(result["skipped"]) or incomplete)


if __name__ == "__main__":
    raise SystemExit(main())
