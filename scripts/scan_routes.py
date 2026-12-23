"""Find candidate GET callers of OpenAPI JSON or Spring controllers in local JS/TS trees."""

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


def sources(root, suffixes):
    if linked(root) or not root.is_dir():
        raise ValueError(f"expected a local source directory: {root}")
    for base, dirs, files in os.walk(root, onerror=fail):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP
                         and not linked(Path(base, d)))
        for name in sorted(files):
            path = Path(base, name)
            if path.suffix in suffixes and not name.startswith("."):
                if not linked(path) and path.is_file():
                    yield path


def routes(spec):
    data = json.loads(spec.read_text(encoding="utf-8-sig"))
    if not (isinstance(data, dict) and str(data.get("openapi")).startswith("3.")
            and isinstance(data.get("paths"), dict)):
        raise ValueError("expected OpenAPI 3 JSON with paths")
    for route, item in sorted(data["paths"].items()):
        if route.startswith("/") and isinstance(item, dict) and isinstance(item.get("get"), dict):
            yield route


JAVA_TOKEN = re.compile(
    r'""".*?(?:"""|\Z)|"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?(?:\*/|\Z)', re.S
)
MAPPING = re.compile(
    r'@(RequestMapping|GetMapping)(?:\s*\(\s*(?:(?:value|path)\s*=\s*)?'
    r'"([/\w.{}~-]*)"\s*\))?'
)


def spring_routes(root):
    """Recognize standalone annotations on a single controller per Java file."""
    for path in sources(root, {".java"}):
        text = path.read_text(encoding="utf-8-sig")
        clean = JAVA_TOKEN.sub(
            lambda m: m[0] if m[0].startswith('"') and not m[0].startswith('"""')
            else " " + "\n" * m[0].count("\n"), text
        )
        # A split argument list must never look like a bare @GetMapping.
        clean = re.sub(r"(@(?:Get|Request)Mapping)\s+(?=\()", r"\1", clean)
        lines = [line.strip() for line in clean.splitlines() if line.strip()]
        classes = [i for i, line in enumerate(lines)
                   if re.match(r"(?:(?:public|final|abstract|static)\s+)*class\s+", line)]
        if len(classes) != 1:
            continue
        header = lines[:classes[0]]
        if not any(line in {"@RestController", "@Controller"} for line in header):
            continue
        prefixes = [line for line in header if line.startswith("@RequestMapping")]
        prefix = ""
        if prefixes:
            match = MAPPING.fullmatch(prefixes[0])
            if len(prefixes) != 1 or not match:
                continue
            prefix = (match[2] or "").strip("/")
        for line in lines[classes[0] + 1:]:
            match = MAPPING.fullmatch(line)
            if match and match[1] == "GetMapping":
                suffix = (match[2] or "").lstrip("/")
                yield "/" + "/".join(part for part in (prefix, suffix) if part)


REQUEST_START = re.compile(r"(?:return\s+)?request\s*\(\s*\{")
REQUEST_URL = re.compile(
    r"""url\s*:\s*(['"])(/[^'"\s\\]*)\1(?:\s*\+\s*([a-zA-Z_$][\w$]*))?,?"""
)
REQUEST_GET = re.compile(r"""method\s*:\s*(['"])get\1,?""", re.I)


def client_paths(source):
    """Yield source line, literal path and template flag without evaluating JS."""
    pending = None
    for number, raw in enumerate(source, 1):
        line = raw.strip()
        if not line or line.startswith(("//", "/*", "*")):
            continue
        if REQUEST_START.fullmatch(line):
            pending = {}
            continue
        if pending is not None:
            if re.fullmatch(r"\}\s*\);?", line):
                if pending.get("get") and "url" in pending:
                    yield pending["url"]
                pending = None
                continue
            url = REQUEST_URL.fullmatch(line)
            if url and "url" not in pending and (not url[3] or url[2].endswith("/")):
                path = url[2] + ("${" + url[3] + "}" if url[3] else "")
                pending["url"] = (number, path, bool(url[3]))
                continue
            if REQUEST_GET.fullmatch(line) and "get" not in pending:
                pending["get"] = True
                continue
            if re.fullmatch(r"(?:params|headers|timeout)\s*:\s*[\w$]+,?", line):
                continue
            # Unknown fields, spreads and duplicate keys can override the method or URL.
            pending = None
        for call in TOKEN.finditer(line):
            if call["path"]:
                yield number, call["path"], call["quote"] == "`"


def prefix_pair(value):
    prefixes = value.split("=")
    if len(prefixes) != 2 or any(
        not re.fullmatch(r"/(?:[A-Za-z0-9_~-]+(?:/[A-Za-z0-9_~-]+)*)?", prefix)
        for prefix in prefixes
    ):
        raise argparse.ArgumentTypeError("expected CLIENT=SERVER, e.g. /gateway=/api")
    return tuple(prefix.rstrip("/") for prefix in prefixes)


def scan(spec, clients, backend=None, mapping=None):
    paths = routes(spec) if spec else spring_routes(backend)
    index = {}
    for route in sorted(set(paths)):
        parts = route.split("/")
        index.setdefault(len(parts), []).append((route, parts))
    if backend and not index:
        raise ValueError("no supported Spring GET mappings found; try --spec with OpenAPI JSON")
    hits = []
    count = 0
    for client in clients:
        for path in sources(client, {".js", ".jsx", ".ts", ".tsx"}):
            count += 1
            with path.open(encoding="utf-8-sig") as source:
                for number, literal, template in client_paths(source):
                    url = re.split(r"[?#]", literal, 1)[0]
                    if url.startswith("//"):
                        continue
                    if mapping:
                        client_prefix, server_prefix = mapping
                        if url != client_prefix and not url.startswith(client_prefix + "/"):
                            continue
                        if "//" in url or any(part in (".", "..") for part in url.split("/")):
                            continue
                        url = server_prefix + url[len(client_prefix):] or "/"
                    parts = url.split("/")
                    if template and any(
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
    provider = parser.add_mutually_exclusive_group(required=True)
    provider.add_argument("--spec", type=Path, help="OpenAPI 3 JSON file")
    provider.add_argument("--backend", type=Path, help="Spring Java source directory")
    parser.add_argument("--client", required=True, action="append", type=Path,
                        help="client directory (repeatable)")
    parser.add_argument("--map-prefix", type=prefix_pair, metavar="CLIENT=SERVER",
                        help="scan only this client path prefix and replace it before matching")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = scan(args.spec, args.client, args.backend, args.map_prefix)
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
