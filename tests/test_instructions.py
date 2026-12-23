import argparse
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import instructions_harness as instructions


class InstructionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "harness_cli.py"), "instructions",
             "--root", str(self.root), "--json", *args],
            capture_output=True, text=True, timeout=10,
        )

    def test_explicit_names_never_list_siblings(self):
        for name in ("api", "web app", "unrelated"):
            (self.root / name / ".git").mkdir(parents=True)
        with patch.object(Path, "iterdir", side_effect=AssertionError("unexpected listing")):
            result = instructions.inventory(self.root, ["web app", "api", "api"])
        self.assertEqual([r["repository"] for r in result["repositories"]], ["api", "web app"])
        run = self.cli("--repo", "api", "--repo", "web app")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), result)

    def test_selected_missing_or_non_git_directory_is_reported(self):
        (self.root / "api/.git").mkdir(parents=True)
        (self.root / "docs").mkdir()
        run = self.cli("--repo", "api", "--repo", "docs", "--repo", "typo")
        self.assertEqual(run.returncode, 1)
        self.assertEqual(json.loads(run.stdout)["skipped"], ["docs", "typo"])

    def test_invalid_selectors_do_not_fall_back_to_workspace_scan(self):
        for name in ("", ".", "..", "../api", r"..\api", "C:outside", "/tmp", "NUL", "api."):
            with self.subTest(name=name):
                self.assertEqual(self.cli("--repo", name).returncode, 2)

    def test_portable_device_names(self):
        for name in ("NUL.txt", "con .log", "aux", "Lpt9", "com\xb2.bin", "CONIN$", "conout$"):
            with self.subTest(name=name), self.assertRaises(argparse.ArgumentTypeError):
                instructions.repository_name(name)
        for name in ("console", "auxiliary", "com10", "app.v2", ".config", "web app"):
            self.assertEqual(instructions.repository_name(name), name)

    def test_direct_children_and_worktree_marker(self):
        for name in ("api", "web", "other"):
            (self.root / name).mkdir()
        (self.root / "api/.git").mkdir()
        (self.root / "web/.git").touch()
        (self.root / "other/nested/.git").mkdir(parents=True)
        (self.root / "api/AGENTS.override.md").write_bytes(b"private-example")
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("private-example", result.stdout)
        api, web = json.loads(result.stdout)["repositories"]
        self.assertEqual(api["repository"], "api")
        self.assertEqual(api["files"]["AGENTS.override.md"], "file")
        self.assertEqual(set(web["files"].values()), {"missing"})

    def test_empty(self):
        self.assertEqual(self.cli().returncode, 1)

    def test_denied_metadata(self):
        with patch.object(Path, "lstat", side_effect=PermissionError):
            self.assertEqual(instructions.kind(self.root), "unknown")

    def test_linked_or_unavailable_directory_never_descended(self):
        for state in ("link", "unknown"):
            (self.root / "api").mkdir(exist_ok=True)
            with patch.object(instructions, "kind", return_value=state) as lookup:
                self.assertEqual(instructions.inventory(self.root)["skipped"], ["api"])
                lookup.assert_called_once_with(self.root / "api")

    def test_directory_is_not_a_rule_file(self):
        (self.root / "api/.git").mkdir(parents=True)
        (self.root / "api/CLAUDE.md").mkdir()
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn('"CLAUDE.md": "directory"', result.stdout)
