# Agentic Cross-Repository Harness

**English** · [简体中文](README.zh-CN.md) · [Example](examples/java-api-web/README.md) · [Contributing](CONTRIBUTING.md)

**Which repos need a second look when an API field changes?** Harness gives you and your coding agent one place to check contract ownership, write boundaries and verification commands before editing.

![Adding deliveryWindow connects the catalog-api provider to the storefront-web consumer. Harness lists their verification commands and leaves both repositories unchanged.](docs/assets/contract-impact.gif)

[Find two frontend calls to one Spring endpoint](examples/java-api-web/README.md#scan-the-sample-code) with Python alone.

## Run the two-repo demo

> Run this demo from the `main` source checkout. The `v0.3.0` binaries support `discover`, `init`, `check` and `doctor`. Both can report `0.3.0`. For `impact` or `instructions`, check the command list with `python scripts/harness_cli.py --help` from the source root.

Requires Python 3.10+ and Git. Already cloned the project? Run the last line from the repo root.

```bash
git clone https://github.com/tomcatlixiaoyao/agentic-cross-repo-harness.git
cd agentic-cross-repo-harness
python examples/java-api-web/demo.py
```

The demo creates two temporary Git repositories and reads their roles from the example manifest. It lists the checks for `catalog-api` and `storefront-web` without running them, compares the files byte for byte, then cleans up. After cloning, it runs offline without an API key, Maven or npm.

### Check your workspace before editing

```bash
python scripts/harness_cli.py instructions --root .. --repo api --repo web
```

Replace api and web with authorized direct child names. Repeat `--repo` to check only those folders without listing siblings. Missing folders or missing `.git` markers appear in `skipped` and cause exit 1. Omit all `--repo` options to scan the entire parent directory.

Point --root at the parent of your Git repositories. Only direct children with a .git file or directory are counted. This checks root file metadata only. It cannot verify contents, nested rules or agent behavior. Add --json for automation. Exit 1 means empty or incomplete coverage. Missing rules alone are informational.

### Before an agent edits two repositories

The demo directories disappear on exit. In your own workspace, run this prompt
after reviewing the repositories listed by `impact`:

> Stay read-only. For each affected repository, name the files you expect to
> change. Check the repository root and the path down to each target directory
> for applicable AGENTS.md and CLAUDE.md files. List the relative paths you
> actually read, one relevant rule per repository, and the proposed verification
> command. Distinguish missing files from inaccessible ones. Stop for review
> if instructions conflict or access is missing. Do not run the commands.

`check --verify-paths` checks paths. A passing check cannot tell you which
instructions an agent loaded.

## Inspect the generated files

Run these commands from the root of a fresh clone with Python 3.10+. Use a new target directory. No API key or application repos required.

```bash
python scripts/harness_cli.py init --manifest examples/manifest.json --target .demo/control
python scripts/harness_cli.py check --root .demo/control
```

After `Harness validation passed`, open `.demo/control/repos.yaml`. Look for the `api` provider and the `web` consumer of `sample-api-v1`.

**See a failure.** Temporarily rename `.demo/control/.cursor/rules/harness-control.mdc` in the demo and rerun the second command. The checker reports `missing cursor adapter`. Restore the filename and check again. This validates the control repo structure without launching an agent or running participant tests.

This project generates a lightweight **control repository** that makes cross-repository work explicit: which repositories an agent may change, who owns contract truth, how every repository is verified, and where execution can safely resume.

It is provider-neutral, generates adapters for Codex, Cursor, Claude Code, and GitHub Copilot,
uses only the Python standard library when run from source, and never modifies participant repositories during initialization.

## What you get

- an explicit registry of participating repositories and their responsibilities;
- an ExecPlan template that acts as a per-task write boundary;
- provider/consumer rules that prevent copied contracts from becoming competing truth;
- repository-local verification and rollback units;
- a read-only structural checker;
- thin coding-agent adapters backed by one canonical `AGENTS.md`;
- a doctor command that explains adapter and verification readiness;
- a read-only workspace discovery command that drafts a manifest from sibling Git repositories;
- public-content scanning for common private-data indicators.

Repository verification commands are opaque strings, so participants can use Maven, Gradle, npm,
Go, Cargo, or any other repository-owned toolchain.

## Who it is for

Use this Harness when an AI-assisted change can span an API, frontend, generated client, infrastructure, documentation, or another independently owned repository.

It is especially useful for:

- platform and architecture teams coordinating several repositories;
- teams adopting Codex, Claude Code, Cursor, or other coding agents;
- provider/consumer systems that need clear contract ownership;
- long-running tasks that need durable recovery points and decision records.

It is probably unnecessary for a small task contained entirely within one repository.

## How it works

```mermaid
flowchart LR
    I[Issue or request] --> C[Control repository]
    C --> P[Provider repository]
    C --> W[Consumer repository]
    C --> O[Other participants]
    P --> V[Independent verification]
    W --> V
    O --> V
    V --> R[Review and writeback]
```

The operating sequence is:

```text
collect → gate → freeze → slice → implement
        → verify-<repo-id> → verify-integration
        → review → writeback → notify
```

The control repository coordinates work. It does not become a third copy of implementation or contract truth.

## Which repos should I review before changing an API?

```bash
python scripts/harness_cli.py impact --root .demo/control --contract sample-api-v1
```

```text
Declared references for 'sample-api-v1' (no commands executed)
provider     api              'python -m unittest'
consumer     web              'npm test && npm run build'
```

Add `--json` for scripts. Only direct registry references are listed. This does not inspect source code or grant write access. An unknown contract exits with code 1. If `provider_count` differs from 1, confirm ownership before editing.

### Find possible callers before declaring a contract

From a source checkout, point scan at an OpenAPI 3 JSON file and one or more client directories (repeat --client). For a GET /products/{id} route, a line containing fetch('/products/42') produces the example below. Add --json for scripts.

Search JS, JSX, TS and TSX for single-line `fetch(path)` and `axios.get(path[, config])` calls. Use root-relative URLs. Template segments like `${row.id}` match path parameters. Concatenation, custom clients and complex expressions are unsupported. This text search can miss calls or match examples in block comments. Review candidates before editing the registry.

The scanner also recognizes a narrow multiline wrapper pattern. Start with `request({` or `return request({` and end with `})` on its own line. Put `method: 'get'` and `url: '/products/' + id` on separate lines. A literal URL also works. The report points to the URL line. Spreads, nested options and unknown fields are skipped.

~~~bash
python scripts/harness_cli.py scan --spec ../api/openapi.json --client ../web
~~~

~~~text
Files scanned = 1, candidate calls = 1
GET /products/{id}  web/app.ts:2
~~~

### Scan Spring controllers without exporting OpenAPI

~~~bash
python scripts/harness_cli.py scan --backend ../api/src/main/java --client ../web
~~~

Use --backend instead of --spec. A @RestController or @Controller with @RequestMapping("/api") and a method with @GetMapping("/products/{id}") can match /api/products/42 without starting the app.

Use one controller class per file and standalone single-line annotations with literal paths. Constants, arrays, inherited mappings, context paths and composed annotations may be missed. No supported GET routes gives exit code 2. Prefer an OpenAPI export for complex mappings.

### When a proxy changes the path

If the browser calls `/gateway/products/42` and the service exposes `/api/products/{id}`, supply the known proxy rule. The scanner considers only calls under `/gateway` (including that exact path), replaces that prefix once and reports the service route. Use `/gateway=/` to strip it. Run separately for direct calls or other proxies. This is a local text comparison. It does not read environment variables, infer hosts or send HTTP requests.

~~~bash
python scripts/harness_cli.py scan --spec ../api/openapi.json --client ../web --map-prefix /gateway=/api
~~~

## Three-minute example

Requirements when running from source: Git and Python 3.10 or newer. No third-party Python packages are required.

Download your binary and `SHA256SUMS.txt` from [v0.3.0](https://github.com/tomcatlixiaoyao/agentic-cross-repo-harness/releases/tag/v0.3.0). Verify its SHA-256 checksum before running it. On Linux or macOS, use `chmod +x` with the downloaded filename if needed. From the download directory, run the command for your platform.

| Platform | Command |
|---|---|
| Windows x64 (PowerShell) | `.\harness-windows-x64.exe --help` |
| Linux x64 | `./harness-linux-x64 --help` |
| macOS ARM64 | `./harness-macos-arm64 --help` |

To run directly from source instead:

```bash
git clone https://github.com/tomcatlixiaoyao/agentic-cross-repo-harness.git
cd agentic-cross-repo-harness

python scripts/harness_cli.py discover \
  --root .. \
  --product sample-product \
  --exclude agentic-cross-repo-harness \
  --output ../sample-manifest.json

python scripts/harness_cli.py init \
  --manifest ../sample-manifest.json \
  --target ../sample-product-harness \
  --tools auto \
  --dry-run

python scripts/harness_cli.py init \
  --manifest ../sample-manifest.json \
  --target ../sample-product-harness \
  --tools auto

python scripts/harness_cli.py check --root ../sample-product-harness
python scripts/harness_cli.py doctor --root ../sample-product-harness
```

Expected validation message:

```text
Harness validation passed
```

Doctor then reports each configured adapter and finishes with a structural-check result.

`discover` scans only direct child Git repositories, never executes the suggested verification commands,
and writes nothing unless `--output` is supplied. It cannot infer architecture ownership: review every
draft role, duty, contract, and verification command before initialization.

The generated control repository contains:

```text
sample-product-harness/
├── AGENTS.md
├── CLAUDE.md
├── README.md
├── repos.yaml
├── sample-product.code-workspace
├── .agents/
│   ├── PLANS.md
│   └── plans/
│       ├── TEMPLATE-cross-repo.md
│       └── TEMPLATE-register-repo.md
├── .cursor/rules/harness-control.mdc
├── .github/copilot-instructions.md
├── scripts/
│   ├── check_harness.py
│   ├── doctor_harness.py
│   └── harness_lib.py
├── contracts/INDEX.md
└── docs/harness/
    ├── inventory.md
    ├── verification.md
    └── PARTICIPANT_AGENTS_TEMPLATE.md
```

The initializer writes only inside `--target`. It does not edit `../sample-api`, `../sample-web`, or any other sibling.

`AGENTS.md` is the only authoritative agent policy. Claude imports it, while Cursor and Copilot
adapters point back to it. See [Coding-Agent Compatibility](docs/agent-tool-compatibility.md).

For Windows PowerShell instructions and a field-by-field manifest guide, see the [full quick start](docs/quick-start.md).

For a concrete contract change across a Java API provider and web consumer, follow the
[end-to-end example](examples/java-api-web/README.md). It includes a filled, pre-execution
ExecPlan, expected generated output, independent Maven/npm validation, and rollback boundaries.

Teams that already use a local code graph can also follow the optional
[Codebase Memory integration](docs/codebase-memory-integration.md). Structural analysis may
suggest impact, but it never grants Harness write authority.

## The safety boundary

For every cross-repository task, copy the generated ExecPlan template and list every registered repository:

```markdown
| Repository | Allowed paths | Excluded paths |
| --- | --- | --- |
| harness | .agents/plans/2026-08-31/example.md | all other paths |
| api | src/contracts/openapi.yaml | all other paths |
| web | none | all |
```

`none` means no write authority. A repository or path absent from the allowed column is not authorized for modification.

## Important guarantees

- Exactly one registered repository has role `control` and path `.`.
- Participants use explicit paths beneath the direct parent; absolute paths and parent traversal are rejected.
- The checker is read-only and never runs participant verification commands.
- Provider repositories own contract truth. Consumer snapshots do not replace it.
- Commits, verification, and rollback remain repository-local.
- Publishing, deployment, permission changes, deletion, and other external effects remain separately confirmed actions.

See [Concepts](docs/concepts.md) and the [Security Model](docs/security-model.md) for the rationale.

## Project status

Version `0.3.0` adds read-only sibling-repository discovery and conservative verification-command
suggestions on top of the multi-agent adapters, unified CLI, doctor diagnostics, and portable executables.
It deliberately does not orchestrate deployments, merges, issue trackers, or arbitrary commands across
sibling repositories.

- [Roadmap](ROADMAP.md)
- [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Latest release](https://github.com/tomcatlixiaoyao/agentic-cross-repo-harness/releases/latest)

## Development

```bash
python -m unittest discover -s tests -p "test_*.py"
python scripts/scan_public.py --root .
```

## License

MIT. See [LICENSE](LICENSE).
