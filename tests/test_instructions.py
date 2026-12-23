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

    def cli(self):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "harness_cli.py"), "instructions",
             "--root", str(self.root), "--json"],
            capture_output=True, text=True, timeout=10,
        )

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
