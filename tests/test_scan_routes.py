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

    def spring(self, source):
        backend = self.web.parent / "java"
        backend.mkdir()
        (backend / "Catalog.java").write_text(source)
        return subprocess.run([sys.executable, CLI, "scan", "--backend", backend,
                               "--client", self.web, "--json"], capture_output=True, text=True)

    def test_spring_controller(self):
        (self.web / "app.ts").write_text("""axios.get(`/api/products/${row.id}`)
fetch('/api/products')
fetch('/api/hidden')
fetch('/api/delete')
fetch('/products/2')
""")
        result = self.spring("""@RestController
@RequestMapping(path = "/api/")
public class Catalog {
    /* ignored
    @GetMapping("/hidden")
    */
    @GetMapping(value = "products/{id}") // detail
    public String detail() { return "ok"; }
    @GetMapping("/products")
    public String list() { return "ok"; }
    @PostMapping("/delete")
    public void remove() {}
}
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        hits = json.loads(result.stdout)["candidates"]
        self.assertEqual([h["route"] for h in hits], ["/api/products/{id}", "/api/products"])

    def test_spring_unknown_prefix_does_not_invent_root_route(self):
        result = self.spring("""@Controller
@RequestMapping(BASE)
class Catalog {
    @GetMapping("/products")
    public String list() { return "ok"; }
}
""")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no supported Spring", result.stderr)

    def test_spring_bare_get(self):
        (self.web / "app.js").write_text("fetch('/products')")
        result = self.spring("""@RestController
@RequestMapping("/products")
public final class Catalog {
    @GetMapping
    public String list() { return "ok"; }
}
""")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["candidates"][0]["route"], "/products")

    def test_split_mapping_is_not_a_bare_get(self):
        result = self.spring("""@RestController
class Catalog {
    @GetMapping
    (
        "/products"
    )
    public String list() { return "ok"; }
}
""")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no supported Spring", result.stderr)

    def test_documented_scan_runs_from_checkout(self):
        root = CLI.parents[1]
        readme = (root / "examples/java-api-web/README.md").read_text(encoding="utf-8")
        args = ["scripts/harness_cli.py", "scan", "--backend", "examples/java-api-web/api",
                "--client", "examples/java-api-web/clients"]
        self.assertIn("python " + " ".join(args), readme)
        result = subprocess.run([sys.executable, *args], cwd=root, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Files scanned = 3, candidate calls = 2", result.stdout)
        self.assertIn("```text\n" + result.stdout + "```", readme)
        for hit in result.stdout.splitlines()[1:]:
            location, number = hit.split()[-1].split(":")
            file = root / "examples/java-api-web" / location
            line = file.read_text(encoding="utf-8").splitlines()[int(number) - 1]
            self.assertIn("/api/products/", line)

    def test_request_wrapper_requires_explicit_get_and_unambiguous_fields(self):
        (self.web / "api.js").write_text("""return request({
  url: '/products/' + key,
  method: 'get',
  params: filters
})
request({
  method: "GET",
  url: "/products/new"
});
request({
  url: '/products/' + key,
  method: 'delete'
})
request({
  url: '/products/new',
  method: 'get',
  ...options
})
request({
  url: '/products/new',
  method: 'get',
  method: 'put'
})
request({
  url: '/products/new'
})
""")
        result = self.cli("--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        hits = json.loads(result.stdout)["candidates"]
        self.assertEqual([(h["line"], h["route"]) for h in hits], [
            (2, "/products/{id}"), (8, "/products/new")
        ])

    def test_proxy_prefix_is_opt_in_and_segment_scoped(self):
        (self.web / "proxy.ts").write_text("""fetch(`/gateway/v2/${id}?view=summary`)
axios.get('/gateway/v2/new')
fetch('/gateway/v20/new')
fetch('/products/42')
fetch('/gateway/v2//new')
""")
        direct = json.loads(self.cli("--json").stdout)
        self.assertEqual([h["line"] for h in direct["candidates"]], [4])
        mapped = self.cli("--json", "--map-prefix", "/gateway/v2=/products")
        self.assertEqual(mapped.returncode, 0, mapped.stderr)
        self.assertEqual([(h["line"], h["route"]) for h in json.loads(mapped.stdout)["candidates"]],
                         [(1, "/products/{id}"), (2, "/products/new")])
        self.assertNotIn("summary", mapped.stdout)

    def test_proxy_root_destination(self):
        (self.web / "client.js").write_text("fetch('/proxy/products/42')")
        result = self.cli("--json", "--map-prefix", "/proxy=/")
        self.assertEqual(json.loads(result.stdout)["candidates"][0]["route"], "/products/{id}")

    def test_invalid_prefixes(self):
        for pair in ("https://site=/", "/proxy=//other", "/proxy=/../x", "/proxy", "/=x"):
            with self.subTest(pair=pair):
                result = self.cli("--map-prefix", pair)
                self.assertEqual(result.returncode, 2)
                self.assertIn("CLIENT=SERVER", result.stderr)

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
