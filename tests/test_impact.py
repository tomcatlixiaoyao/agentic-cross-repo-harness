import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "harness_cli.py"


class ImpactTests(unittest.TestCase):
    def test_standalone_demo(self):
        with tempfile.TemporaryDirectory() as cwd:
            output = subprocess.check_output(
                [sys.executable, str(ROOT / "examples/java-api-web/demo.py")],
                cwd=cwd, text=True, timeout=30,
            )
            self.assertRegex(output, r"provider\s+catalog-api\s+'mvn test'")
            self.assertRegex(output, r"consumer\s+storefront-web\s+'npm test && npm run build'")
            self.assertIn("Both repositories still have identical file contents.", output)
            self.assertFalse(list(Path(cwd).iterdir()))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.registry = self.root / "repos.yaml"
        self.repos = {
            "app": {"role": "consumer", "contracts": ["v1"], "verify": "echo x > marker"},
            "server": {"role": "provider", "contracts": ["v1"], "verify": "test"},
            "other": {"role": "shared", "contracts": ["v10"], "verify": "test"},
        }

    def invoke(self, contract="v1", *flags):
        original = json.dumps({"version": 1, "repositories": self.repos})
        self.registry.write_text(original, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(CLI), "impact", "--contract", contract, *flags],
            cwd=self.root, text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(list(self.root.iterdir()), [self.registry])
        self.assertEqual(self.registry.read_text(encoding="utf-8"), original)
        return proc

    def test_exact_match_provider_first_and_no_execution(self):
        proc = self.invoke("v1", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual([r["id"] for r in data["references"]], ["server", "app"])
        self.assertEqual(data["provider_count"], 1)

    def test_ambiguous_ownership(self):
        for role, count in [("consumer", 0), ("provider", 2)]:
            self.repos["server" if count == 0 else "app"]["role"] = role
            if count == 2:
                self.repos["server"]["role"] = "provider"
            self.assertIn(f"Warning: {count} providers", self.invoke().stdout)

    def test_unknown_contract(self):
        proc = self.invoke("unknown", "--json")
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(proc.stdout)
        self.assertIn("no declared references", proc.stderr)

    def test_invalid_contract_list_cannot_silently_drop_a_consumer(self):
        self.repos["app"]["contracts"] = "v1"
        proc = self.invoke()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("invalid contracts in app", proc.stderr)
