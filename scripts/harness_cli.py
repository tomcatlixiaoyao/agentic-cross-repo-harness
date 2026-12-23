#!/usr/bin/env python3
"""Single entry point for initializing, checking, and diagnosing a Harness."""

from __future__ import annotations

import sys

import check_harness
import discover_harness
import doctor_harness
import impact_harness
import init_harness
import instructions_harness
import scan_routes
from harness_lib import HARNESS_VERSION


USAGE = """usage: harness <command> [options]

commands:
  instructions  list root instruction files in sibling Git repositories
  scan      find candidate GET callers in JS/TS using OpenAPI JSON or Spring Java
  discover  scan sibling Git repositories and draft a manifest
  init      generate a control repository
  check     validate a generated control repository
  doctor    explain coding-agent and repository readiness
  impact    list declared contract users and verification commands without executing them

Run 'harness <command> --help' for command-specific options.
"""


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h", "--help"}:
        print(USAGE)
        return 0
    if args[0] == "--version":
        print(f"harness {HARNESS_VERSION}")
        return 0
    command, command_args = args[0], args[1:]
    handlers = {
        "instructions": instructions_harness.main,
        "discover": discover_harness.main,
        "init": init_harness.main,
        "check": check_harness.main,
        "doctor": doctor_harness.main,
        "scan": scan_routes.main,
        "impact": impact_harness.main,
    }
    handler = handlers.get(command)
    if handler is None:
        print(f"error: unknown command: {command}\n", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        return 2
    return handler(command_args)


if __name__ == "__main__":
    raise SystemExit(main())
