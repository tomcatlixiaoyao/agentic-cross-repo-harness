# Java API + Web Consumer Example

If the catalog API adds `deliveryWindow`, which repositories need review? The API owns the contract and the storefront consumes it. Try the example before creating a permanent workspace.

## Scan the sample code

Which clients might break if we rename `/api/products/{id}`? Run this from the repository root with Python 3.10+. No Java, Node, server or API key is needed. The scanner reads the sample files without executing them.

```bash
python scripts/harness_cli.py scan --backend examples/java-api-web/api --client examples/java-api-web/clients
```

```text
Files scanned = 3, candidate calls = 2
GET /api/products/{id}  clients/admin/preview.js:3
GET /api/products/{id}  clients/storefront/product.ts:2
```

```mermaid
flowchart LR
    A["Admin · axios.get"] --> P["GET /api/products/{id}"]
    S["Storefront · fetch"] --> P
```

[ProductController](api/ProductController.java#L9) combines a class prefix and a method path. [Admin](clients/admin/preview.js#L3) uses a literal ID and [Storefront](clients/storefront/product.ts#L2) uses a template variable. [Archive](clients/archive/history.js#L1) calls `/api/products-archive`, a different route.

These are candidates based on paths. Check the host and deployment prefix before recording a dependency. The next demo shows how to review declared contract ownership.

## Run the temporary demo

Use Git and Python 3.10+ in a fresh directory. Already cloned the project? Run the last line from the repository root. Use `python3` if needed.

```bash
git clone https://github.com/tomcatlixiaoyao/agentic-cross-repo-harness.git
cd agentic-cross-repo-harness
python examples/java-api-web/demo.py
```

[The demo](demo.py) creates two temporary Git repositories, applies the roles and contract declared in [manifest.json](manifest.json), and checks the generated workspace. Look for these final lines:

```text
provider     catalog-api      'mvn test'
consumer     storefront-web   'npm test && npm run build'
Both repositories still have identical file contents.
```

The demo lists commands without executing them. It derives the Maven suggestion from a temporary project with a `pom.xml` and no wrapper. The manual setup below uses the manifest's explicit `./mvnw test` instead. Neither Maven nor npm is needed to run the demo.

The temporary workspace is removed on exit. Continue below only if you want to keep a control repository. [Back to the CLI guide](../../README.md)

## Scenario

The storefront needs to display an optional delivery window returned by the catalog API:

```json
{
  "productId": "demo-123",
  "deliveryWindow": "2-3 business days"
}
```

The provider owns `catalog-api-v1` and its OpenAPI source. The consumer may regenerate a client or snapshot, but that generated copy never becomes contract truth.

The illustrative workspace is arranged as siblings:

```text
workspace-parent/
├── agentic-cross-repo-harness/
├── catalog-api/
├── storefront-web/
└── catalog-change-harness/       # generated control repository
```

## Generate the control repository

From the generator checkout on Linux or macOS:

```bash
python3 scripts/harness_cli.py init \
  --manifest examples/java-api-web/manifest.json \
  --target ../catalog-change-harness \
  --tools auto \
  --dry-run

python3 scripts/harness_cli.py init \
  --manifest examples/java-api-web/manifest.json \
  --target ../catalog-change-harness \
  --tools auto
```

From Windows PowerShell:

```powershell
python scripts/harness_cli.py init `
  --manifest examples/java-api-web/manifest.json `
  --target ../catalog-change-harness `
  --tools auto `
  --dry-run

python scripts/harness_cli.py init `
  --manifest examples/java-api-web/manifest.json `
  --target ../catalog-change-harness `
  --tools auto
```

The initializer writes only to `catalog-change-harness`. It does not create or modify `catalog-api` or `storefront-web`.

Validate the generated structure and list the declared users of the contract:

```bash
python ../catalog-change-harness/scripts/check_harness.py --root ../catalog-change-harness
python ../catalog-change-harness/scripts/doctor_harness.py --root ../catalog-change-harness
python scripts/harness_cli.py impact --root ../catalog-change-harness --contract catalog-api-v1
```

Add `--verify-paths` to the checker only after both participant repositories exist as registered siblings. The checker never executes Maven or npm commands.

## Start the first task

Copy [`plans/add-delivery-window.md`](plans/add-delivery-window.md) into the generated control repository under a dated filename such as:

```text
.agents/plans/2026-08-31-add-delivery-window.md
```

Before implementation, replace every `TBD` with reviewed repository evidence. The example plan demonstrates:

- path-level write authority for every registered repository;
- provider-owned contract truth and consumer snapshot rules;
- independent Maven, npm, and Harness validation;
- repository-level commits and rollback;
- explicit stop conditions and a recoverable next action.

The plan is intentionally not marked complete: it is a reusable walkthrough, not fabricated execution evidence.

## Expected generated result

See [`expected-output.md`](expected-output.md) for the files and boundaries that should be inspected before committing the generated control repository.
