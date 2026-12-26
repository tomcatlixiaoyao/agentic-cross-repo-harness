import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parents[1] / "scripts" / "harness_cli.py"


class RouteScan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.spec = root / "openapi.json"
        self.spec.write_text(json.dumps({"openapi": "3.0.3", "paths": {
            "/products/{id}": {"get": {}}, "/products/new": {"get": {}},
            "/orders": {"post": {}}
        }}))
        self.web = root / "web"
        self.web.mkdir()
        self.other = root / "other"
        self.other.mkdir()

    def cli(self, *args):
        return subprocess.run([sys.executable, CLI, "scan", "--spec", self.spec,
                               "--client", self.web, "--client", self.other, *args],
                              capture_output=True, text=True)

    def test_candidates(self):
        (self.web / "app.ts").write_text("""// fetch('/products/fake')
fetch('/products/42?key=redacted')
fetch("/products/new")
fetch('/orders')
fetch('/products/')
fetch('/products/42/details')
fetch('/products/42', {method: 'DELETE'})
""")
        (self.other / "app.js").write_text("fetch('/products-archive')")
        dep = self.web / "node_modules"
        dep.mkdir()
        (dep / "lib.js").write_text("fetch('/products/123')")
        result = self.cli("--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), dict(files_scanned=2, candidates=[
            dict(route="/products/{id}", client="web", file="app.ts", line=2),
            dict(route="/products/new", client="web", file="app.ts", line=3),
        ]))
        self.assertIn("GET /products/{id}  web/app.ts:2", self.cli().stdout)

    def test_template_segments_and_axios(self):
        (self.web / "page.tsx").write_text("""axios.get(`/products/${row.id}`)
fetch(`/products/${id}?view=small`)
axios.get('/products/new', { params: { limit: 1 } })
axios.post('/products/42')
fetch(`/products/${fn()}`)
fetch(`/products/prefix-${id}`)
fetch(`/products/${a/b}`)
const x = 1; // axios.get('/products/42')
const note = "fetch('/products/42')"
other.axios.get('/products/42')
""")
        result = self.cli("--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        hits = json.loads(result.stdout)["candidates"]
        self.assertEqual([(h["line"], h["route"]) for h in hits], [
            (1, "/products/{id}"), (2, "/products/{id}"), (3, "/products/new")
        ])

    def test_bad_spec(self):
        self.spec.write_text("[]")
        self.assertEqual(self.cli().returncode, 2)

    def test_link(self):
        outside = self.web.parent / "outside.js"
        outside.write_text("fetch('/products/123')")
        try:
            (self.other / "link.js").symlink_to(outside)
        except OSError:
            self.skipTest("symlink creation unavailable")
        self.assertEqual(json.loads(self.cli("--json").stdout)["files_scanned"], 0)
