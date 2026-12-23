"""Show direct contract references in a control registry, without running commands."""

import argparse
import json
import sys
from pathlib import Path

from check_harness import load_registry
from harness_lib import ALLOWED_ROLES, ID_PATTERN, HarnessError


def report(root: Path, contract: str) -> dict:
    repos = load_registry(root)["repositories"]
    matches = []
    for name, repo in sorted(repos.items()):
        if not ID_PATTERN.fullmatch(name) or not isinstance(repo, dict):
            raise HarnessError(f"invalid repository entry {name!r}")
        role = repo.get("role")
        refs = repo.get("contracts", [])
        if not isinstance(role, str) or role not in ALLOWED_ROLES:
            raise HarnessError(f"invalid role in {name}")
        if not isinstance(refs, list) or not all(isinstance(c, str) and c.strip() for c in refs):
            raise HarnessError(f"invalid contracts in {name}")
        if contract in refs:
            verify = repo.get("verify")
            if not isinstance(verify, str) or not verify.strip():
                raise HarnessError(f"missing verification command in {name}")
            matches.append({"id": name, "role": role, "verify": verify})
    if not matches:
        raise HarnessError(f"no declared references for {contract!r}. Check repos.yaml.")
    matches.sort(key=lambda item: item["role"] != "provider")
    providers = sum(item["role"] == "provider" for item in matches)
    return {"contract": contract, "provider_count": providers, "references": matches}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--contract", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = report(args.root, args.contract)
    except (OSError, ValueError, HarnessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result))
    else:
        print(f"Declared references for {ascii(args.contract)} (no commands executed)")
        for ref in result["references"]:
            print(f"{ref['role']:12} {ref['id']:16} {ascii(ref['verify'])}")
        if result["provider_count"] != 1:
            print(f"Warning: {result['provider_count']} providers. Confirm ownership before editing.")
    return 0
