# Agentic Cross-Repository Harness

[English](README.md) · **简体中文** · [双仓示例](examples/java-api-web/README.md) · [贡献指南](CONTRIBUTING.md)

**改一个 API 字段，哪些仓库要跟着检查？** Harness 把接口归属、仓库写入范围和验证命令放在一份清单里，方便你和编程助手在动手前核对。

![新增配送时间字段。catalog-api 提供接口，storefront-web 使用接口。演示列出两个仓库的验证命令，文件内容保持不变。](docs/assets/contract-impact.gif)

[试跑 Spring 接口扫描](examples/java-api-web/README.md#scan-the-sample-code)，只需 Python 即可定位两处前端调用。

## 运行双仓示例

> 请从 `main` 源码运行本示例。`v0.3.0` 独立程序仅支持 `discover`、`init`、`check` 和 `doctor`。两者的版本号都可能显示为 `0.3.0`。使用 `impact` 或 `instructions` 时，请在源码根目录运行 `python scripts/harness_cli.py --help` 确认命令列表。

需要 Python 3.10+ 和 Git。已克隆项目的用户在仓库根目录运行最后一行即可。

```bash
git clone https://github.com/tomcatlixiaoyao/agentic-cross-repo-harness.git
cd agentic-cross-repo-harness
python examples/java-api-web/demo.py
```

示例创建两个临时 Git 仓库，按示例清单展示 `catalog-api` 和 `storefront-web` 的关系。它只列出验证命令，退出前逐字节比对仓库文件并清理临时目录。克隆后可以离线运行，无需 API 密钥、Maven 或 npm。

### 修改前检查工作区

```bash
python scripts/harness_cli.py instructions --root .. --repo api --repo web
```

将 api 和 web 换成已获准检查的直接子目录名。重复使用 `--repo` 可逐个指定仓库，工具不会列出其他同级目录。指定目录不存在或缺少 `.git` 时会列入 `skipped` 并返回 1。省略所有 `--repo` 才会枚举整个父目录。

将 --root 指向多个 Git 仓库的父目录。只统计含 .git 文件或目录的直接子目录，仅检查仓库根目录的文件元数据，无法确认内容、下级规则或助手加载情况。可加 --json。无仓库或检查不完整时退出码为 1，单纯缺少规则文件只提示。

### 让 AI 跨仓库修改前先核对规则

演示结束会清理临时目录。在自己的工作区核对 `impact` 列出的仓库后，可以把下面这段发给编程助手。

> 先只读检查。逐个列出受影响仓库和预计修改的文件。从每个仓库根目录逐级检查到目标目录，查找适用的 AGENTS.md 和 CLAUDE.md。列出实际读过的规则文件相对路径、每个仓库一条与任务相关的规则和建议的验证命令。区分文件不存在和没有读取权限。遇到规则冲突或权限不足，停下来让我确认。不要执行验证命令。

`check --verify-paths` 通过只能说明路径检查通过，无法证明助手已加载各仓库的规则。

## 保留生成文件供检查

在刚克隆的项目根目录运行以下命令。只需 Python 3.10+，无需模型密钥或真实业务仓库。请使用全新的目标目录。

```bash
python scripts/harness_cli.py init --manifest examples/manifest.json --target .demo/control
python scripts/harness_cli.py check --root .demo/control
```

看到 `Harness validation passed` 后，打开 `.demo/control/repos.yaml`，查看 `api` 如何提供 `sample-api-v1`，以及 `web` 如何使用它。

**试一次失败检查。** 在示例目录中把 `.demo/control/.cursor/rules/harness-control.mdc` 临时改名，再运行第二条命令。检查器会指出 `missing cursor adapter`。改回原名后再次检查即可通过。这里检查的是控制仓库的结构，不会启动智能体或执行参与仓库的测试。

本项目用于生成一个轻量级的**控制仓库（Control Repository）**，把跨仓任务中的关键边界写清楚：智能体可以修改哪些仓库、谁拥有契约真相、每个仓库如何独立验证，以及任务中断后从哪里安全恢复。

它不绑定特定 AI 工具，可为 Codex、Cursor、Claude Code 和 GitHub Copilot 生成适配文件；
从源码运行时只依赖 Python 标准库，并且初始化时绝不会修改参与项目的仓库。

## 它解决什么问题

当一个 AI 任务同时涉及 API、前端、生成客户端、基础设施或文档仓库时，常见风险包括：

- 智能体修改了错误的仓库或未登记的目录；
- 消费方保存的快照反过来覆盖了提供方的契约真相；
- 多个仓库混在一个回滚单元中；
- 只运行一个仓库的测试，却宣称集成验证成功；
- 会话中断后，范围、决策、恢复点和下一步丢失。

Harness 将这些约束落成可审查的仓库文件和确定性检查。

## 你会得到什么

- 明确记录仓库职责的注册表；
- 作为单次任务写入边界的 ExecPlan 模板；
- 防止契约出现多份真相的 Provider/Consumer 规则；
- 每个仓库独立的验证和回滚单元；
- 不执行任何业务命令的只读结构校验器；
- 由同一份 `AGENTS.md` 驱动的轻量 AI 工具适配层；
- 用于说明适配状态和验证配置的 doctor 命令；
- 从相邻 Git 仓库生成 manifest 草稿的只读工作区发现命令；
- 面向公开发布的常见敏感信息扫描器。

各仓库的验证命令会被视为不透明字符串，因此参与项目可以使用 Maven、Gradle、npm、Go、Cargo
或任意仓库自带的工具链。

## 适合谁

当一次 AI 辅助变更可能跨越多个独立仓库时，建议使用本 Harness，例如：

- 需要协调多个仓库的平台或架构团队；
- 正在引入 Codex、Claude Code、Cursor 等编码智能体的团队；
- 需要明确 API 或数据契约归属的 Provider/Consumer 系统；
- 需要持续记录决策、恢复点和下一步的长任务。

如果任务始终只发生在一个小型仓库内，通常不需要引入它。

## 工作方式

```mermaid
flowchart LR
    I[需求或 Issue] --> C[控制仓库]
    C --> P[Provider 仓库]
    C --> W[Consumer 仓库]
    C --> O[其他参与仓库]
    P --> V[各仓独立验证]
    W --> V
    O --> V
    V --> R[评审与结果回写]
```

标准流程为：

```text
收集 → 准入判断 → 冻结契约 → 拆分任务 → 实现
     → 各仓验证 → 集成验证 → 评审 → 回写 → 通知
```

控制仓库只负责协调，不复制业务实现，也不成为契约的另一份真相。

## 修改接口前，先找出需要复核的仓库

```bash
python scripts/harness_cli.py impact --root .demo/control --contract sample-api-v1
```

```text
Declared references for 'sample-api-v1' (no commands executed)
provider     api              'python -m unittest'
consumer     web              'npm test && npm run build'
```

加上 `--json` 可供脚本读取。命令只列出登记的直接引用，不分析源码或授予写权限。未找到契约时退出码为 1。若 `provider_count` 不等于 1，先确认归属。

### 声明契约前先找潜在调用方

在源码目录中指定 OpenAPI 3 JSON 文件和前端目录。多个目录可重复传入 --client。假设接口为 GET /products/{id}，第 2 行出现 fetch('/products/42') 时会得到下方结果。加 --json 可供脚本处理。

只读搜索 JS、JSX、TS 和 TSX 中的单行 `fetch(path)` 和 `axios.get(path[, config])` 调用。路径从 / 开始，模板中独占一段的 `${row.id}` 可匹配路径参数。暂不支持字符串拼接、自定义客户端和复杂表达式。文本搜索可能漏报，也可能匹配块注释中的示例，请复核后再修改契约登记。

另支持一种多行封装写法。首行为 `request({` 或 `return request({`，末行单独写 `})`。将 `method: 'get'` 和 `url: '/products/' + id` 分行写，URL 也可直接使用字符串字面量。报告定位到 URL 所在行。含展开语法、嵌套配置或未知字段的请求会跳过。

~~~bash
python scripts/harness_cli.py scan --spec ../api/openapi.json --client ../web
~~~

~~~text
Files scanned = 1, candidate calls = 1
GET /products/{id}  web/app.ts:2
~~~

### 直接扫描 Spring 控制器

~~~bash
python scripts/harness_cli.py scan --backend ../api/src/main/java --client ../web
~~~

用 --backend 指向 Java 源码目录，和 --spec 二选一。带 @RestController 或 @Controller 的类声明 @RequestMapping("/api")，方法声明 @GetMapping("/products/{id}") 时，可匹配 /api/products/42，无需启动服务。

每个文件只放一个控制器类，注解单独占一行，路径写成字符串字面量。常量、数组、继承映射、上下文路径和组合注解可能漏报。未发现可识别的 GET 路由时返回退出码 2。复杂映射建议使用导出的 OpenAPI 文件。

### 代理改写了路径怎么办

浏览器调用 `/gateway/products/42`，后端声明 `/api/products/{id}` 时，可传入已知的代理规则。扫描器仅处理 `/gateway` 本身和其下的路径，替换一次前缀并输出后端路由。`/gateway=/` 表示去掉此前缀。直连请求和其他代理请分开扫描。该选项仅在本地比较路径，不读取环境变量、不推断主机、不发送 HTTP 请求。

~~~bash
python scripts/harness_cli.py scan --spec ../api/openapi.json --client ../web --map-prefix /gateway=/api
~~~

## 三分钟体验

从源码运行的前置条件：Git、Python 3.10 或更高版本，不需要安装第三方 Python 依赖。

从 [v0.3.0](https://github.com/tomcatlixiaoyao/agentic-cross-repo-harness/releases/tag/v0.3.0) 下载对应平台的文件和 `SHA256SUMS.txt`。先核对文件的 SHA-256，再在下载目录中执行对应命令。Linux 和 macOS 用户如需添加执行权限，可运行 `chmod +x` 并指定下载的文件名。

| 平台 | 命令 |
|---|---|
| Windows x64 (PowerShell) | `.\harness-windows-x64.exe --help` |
| Linux x64 | `./harness-linux-x64 --help` |
| macOS ARM64 | `./harness-macos-arm64 --help` |

如果希望直接从源码运行：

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

校验成功时会看到：

```text
Harness validation passed
```

随后 doctor 会列出各适配器状态，并给出结构检查结果。

`discover` 只扫描工作区根目录下的直接子 Git 仓库，不会执行推测出的验证命令；只有显式提供
`--output` 时才会写入一个 manifest 文件。它无法判断真实架构归属，初始化前必须人工确认草稿中的
角色、职责、契约和验证命令。

生成结果如下：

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

初始化器只会写入 `--target`，不会修改 `../sample-api`、`../sample-web` 或其他兄弟仓库。

`AGENTS.md` 是唯一权威的智能体规则。Claude Code 导入它，Cursor 和 Copilot 的适配文件只负责
将工具引导回该文件，详见[AI 编程工具兼容说明](docs/agent-tool-compatibility.zh-CN.md)。

Windows PowerShell 命令和 manifest 字段说明请查看[完整快速开始](docs/quick-start.md)。

如需查看 Java API Provider 与 Web Consumer 之间一次完整的契约变更，请使用
[端到端示例](examples/java-api-web/README.md)。示例包含填写好的执行前 ExecPlan、预期生成结果、
独立的 Maven/npm 验证和回滚边界。

已经使用本地代码图谱的团队还可以参考[Codebase Memory 可选集成](docs/codebase-memory-integration.zh-CN.md)。
结构分析可以建议影响范围，但不能授予 Harness 写入权限。

## 写入边界示例

每次跨仓任务都要复制生成的 ExecPlan 模板，并列出所有已注册仓库：

```markdown
| Repository | Allowed paths | Excluded paths |
| --- | --- | --- |
| harness | .agents/plans/2026-08-31/example.md | all other paths |
| api | src/contracts/openapi.yaml | all other paths |
| web | none | all |
```

`none` 表示没有写入权限。未出现在允许列中的仓库或路径，智能体不得修改。

## 重要安全保证

- 只能有一个角色为 `control`、路径为 `.` 的仓库；
- 参与仓库必须使用父目录下的显式相对路径，绝对路径和越级目录穿越会被拒绝；
- 校验器只读，不会执行参与仓库的验证命令；
- Provider 仓库拥有契约真相，Consumer 快照不能替代它；
- 提交、验证和回滚都保持仓库级独立；
- 发布、部署、权限变更、删除及其他外部副作用仍需独立确认。

设计原因请查看[核心概念](docs/concepts.md)和[安全模型](docs/security-model.md)。

## 项目状态

`0.3.0` 在多 AI 工具适配、统一命令入口、doctor 诊断和独立程序的基础上，增加了只读的相邻仓库
发现与保守验证命令建议。它仍不会自动执行部署、合并 PR、操作 Issue 系统或跨仓运行任意命令。

- [路线图](ROADMAP.md)
- [版本记录](CHANGELOG.md)
- [参与贡献](CONTRIBUTING.md)
- [安全策略](SECURITY.md)
- [最新版本](https://github.com/tomcatlixiaoyao/agentic-cross-repo-harness/releases/latest)

## 本地开发验证

```bash
python -m unittest discover -s tests -p "test_*.py"
python scripts/scan_public.py --root .
```

## 开源协议

MIT，详见 [LICENSE](LICENSE)。
