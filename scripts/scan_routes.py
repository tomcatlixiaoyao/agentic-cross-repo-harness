"""Find candidate GET callers of an OpenAPI 3 JSON spec in local JS/TS trees."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import sys

SKIP = {"node_modules", "dist", "build", "coverage", "vendor"}
# Consume quoted text and line comments so examples inside them are not calls.
TOKEN = re.compile(
    r"""//.*|(?<![\w$.])(?:(?P<axios>axios\.get)|fetch)\s*\(\s*"""
    r"""(?P<quote>['"`])(?P<path>/[^'"`\s\\]*)(?P=quote)\s*(?(axios)[,)]|\))"""
    r"""|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`"""
)
VARIABLE = re.compile(r"\$\{[a-zA-Z_$][\w$]*(?:\.[a-zA-Z_$][\w$]*)*\}")
PARAM = re.compile(r"\{[^{}]+\}")


def linked(path):
    return path.is_symlink() or bool(
        getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def fail(error):
    raise error


def sources(root):
    if linked(root) or not root.is_dir():
        raise ValueError(f"expected a local client directory: {root}")
    for base, dirs, files in os.walk(root, onerror=fail):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP
                         and not linked(Path(base, d)))
        for name in sorted(files):
            path = Path(base, name)
            if path.suffix in {".js", ".jsx", ".ts", ".tsx"} and not name.startswith("."):
                if not linked(path) and path.is_file():
                    yield path


def routes(spec):
    data = json.loads(spec.read_text(encoding="utf-8-sig"))
    if not (isinstance(data, dict) and str(data.get("openapi")).startswith("3.")
            and isinstance(data.get("paths"), dict)):
        raise ValueError("expected OpenAPI 3 JSON with paths")
    index = {}
    for route, item in sorted(data["paths"].items()):
        if route.startswith("/") and isinstance(item, dict) and isinstance(item.get("get"), dict):
            parts = route.split("/")
            index.setdefault(len(parts), []).append((route, parts))
    return index


def scan(spec, clients):
    index = routes(spec)
    hits = []
    count = 0
    for client in clients:
        for path in sources(client):
            count += 1
            with path.open(encoding="utf-8-sig") as source:
                for number, line in enumerate(source, 1):
                    if line.lstrip().startswith(("//", "/*", "*")):
                        continue
                    for call in TOKEN.finditer(line):
                        if not call["path"]:
                            continue
                        url = re.split(r"[?#]", call["path"], 1)[0]
                        if url.startswith("//"):
                            continue
                        parts = url.split("/")
                        if call["quote"] == "`" and any(
                            "${" in part and not VARIABLE.fullmatch(part) for part in parts
                        ):
                            continue
                        matches = [route for route, pattern in index.get(len(parts), [])
                                   if all(a == b or (b and PARAM.fullmatch(a))
                                          for a, b in zip(pattern, parts))]
                        for route in ([url] if url in matches else matches):
                            hits.append(dict(route=route, client=client.name,
                                             file=path.relative_to(client).as_posix(), line=number))
    return dict(files_scanned=count, candidates=hits)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, type=Path)
    parser.add_argument("--client", required=True, action="append", type=Path,
                        help="client directory (repeatable)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = scan(args.spec, args.client)
    except (OSError, ValueError, RecursionError) as error:
        print(f"scan failed: {ascii(str(error))}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report))
    else:
        print(f"Files scanned = {report['files_scanned']}, candidate calls = {len(report['candidates'])}")
        for hit in report["candidates"]:
            print("GET {route}  {client}/{file}:{line}".format(**hit).encode(
                "unicode_escape").decode("ascii"))
    return 0
