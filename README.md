# AI Requirement Router — Community Edition

**IDE-agnostic · Multi-project · Agent-Skill-native · Git-first · Local-first**

---

### ⚡ Dùng Nhanh (Quick Start Commands)

Chạy trực tiếp qua `uvx` trên bất kỳ dự án nào (không cần clone repo hay cài đặt môi trường):

```bash
# 1. Đăng ký dự án hiện tại (tự động quét codebase và phát hiện module đưa vào modules.json)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr register .

# 2. Xem danh sách các module có trong dự án
uvx --from git+https://github.com/phuongsky/ai-agent-router arr list-modules

# 3. Tìm kiếm các requirement đã lưu
uvx --from git+https://github.com/phuongsky/ai-agent-router arr search --query "học viên"

# 4. Tự lưu một requirement bằng tay
uvx --from git+https://github.com/phuongsky/ai-agent-router arr save --module students --title "Thêm ngày sinh" --criteria "Hiển thị ngày sinh dd/mm/yyyy" --criteria "Cho phép lọc theo năm sinh"

# 5. Quét cấu trúc codebase dự án để tự phát hiện module (lưu vào .requirement-router/new_modules.json)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr scan

# 6. Đăng ký thêm module vào cấu hình (tự động đọc .requirement-router/new_modules.json, thêm --dry-run nếu muốn xem trước)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr add-modules

# 7. Kiểm tra trạng thái Git chia sẻ và phát hiện trùng lặp ID giữa các nhánh
uvx --from git+https://github.com/phuongsky/ai-agent-router arr sync status

# 8. Đồng bộ mục lục module vào ngữ cảnh của các AI Agent (AGENTS.md / CLAUDE.md / GEMINI.md)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr sync context

# 9. Gom toàn bộ requirement thành 1 file bundle để gửi cho BA/PM hoặc upload cloud
uvx --from git+https://github.com/phuongsky/ai-agent-router arr export --bundle
```

---

AI Requirement Router captures natural-language software requirements, classifies them
into registered business modules, checks duplicates, and appends structured Markdown
requirements. It works out of the box with any Agent Skills-compatible coding assistant
via the `requirement-router` skill and the `arr` JSON CLI (run with `uvx` without cloning),
and also supports optional MCP stdio integration.

- No Docker
- No database server
- No hosted API required by the router
- No source-code modification
- No automatic Git commit/push
- Markdown files remain in your own repository

## Architecture

```text
User chat
   |
   v
IDE / Coding Agent (semantic understanding)
   |  Agent Skill (SKILL.md) + AGENTS.md
   v
arr JSON CLI (via uvx or local install)   [or Optional MCP stdio server]
   |
   v
Python Router Core
   |-- project registry (outside repositories)
   |-- module registry (.requirement-router/modules.json)
   |-- rule validation + confidence gate
   |-- duplicate fingerprint
   |-- safe relative-path validation
   v
.requirement-router/requirements/<module>/*.md
   |
   v
Git ignored (.requirement-router/ added to .gitignore)
```

**Important:** Agent Skills (`SKILL.md`) provides the portable instruction workflow and
drives the `arr` JSON CLI (with MCP stdio available as an optional transport). The
model/IDE performs semantic understanding; the Python router validates the selected module
against the project's registered module list and local aliases. It never calls an external
LLM or sends project data over the network.

## Requirements

- Windows 11, macOS, or Linux
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/) (recommended for zero-clone `uvx` execution) and/or Python 3.11+
- Node.js / `npx` (for installing the universal Agent Skill via `npx skills add`)
- Git (recommended)
- An Agent Skills-compatible or MCP-compatible coding assistant

## Quick Start (Universal Agent Skill + `uvx`)

### 1. Install the Universal Agent Skill

**Option A: Install for the current project only (Local, recommended for project repos):**
Run inside your project directory (e.g., `E:\Web\HAM>`):
```bash
npx skills add phuongsky/ai-agent-router --skill requirement-router -y
```
*(Installs directly to `<your-project>/.agents/skills/requirement-router`)*

**Option B: Install globally for all projects on your machine (Global):**
```bash
npx skills add phuongsky/ai-agent-router --skill requirement-router -g -y
```
*(Installs to `~/.agents/skills/requirement-router`)*

*(Note: The `-y` flag skips interactive confirmation prompts.)*

### 2. Verify the No-Clone `uvx` Runtime

Run `arr` directly from GitHub without cloning the repository or creating a virtualenv:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr --help
```

### 3. Auto-Bootstrap Project Registration (Tự Động Quét & Đăng Ký Module)

From the root of any project repository, run:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr register .
```

This single command registers the project in your local registry, automatically scans
the project codebase (`arr scan`), discovers business modules (from models, controllers,
features), generates `.requirement-router/new_modules.json`, and appends them directly into
`.requirement-router/modules.json` (`arr add-modules`) all at once! (Existing custom modules
are never overwritten). Use `--no-scan` if you wish to register without automatic scanning.

You can also register multiple projects with explicit IDs and paths:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr register --id demo-crm --name "Demo CRM" --path "/path/to/demo-crm"
uvx --from git+https://github.com/phuongsky/ai-agent-router arr list-projects
```

Registry location:
- Windows: `%LOCALAPPDATA%\AIRequirementRouter\projects.json` (unless `ARR_HOME` is set)
- macOS/Linux: set `ARR_HOME` to choose a custom directory (defaults to `~/AppData/Local/AIRequirementRouter/projects.json` when `LOCALAPPDATA` is unset)

Edit `.requirement-router/modules.json` in each project to customize business modules,
aliases, and target Markdown paths. See `examples/modules.json`.

### 4. Optional Portable Instructions

Copy `AGENTS.md` into your project root if your coding assistant reads `AGENTS.md`.

## JSON CLI Commands

All `arr` subcommands emit a single JSON envelope on `stdout` (`--json` is accepted before
or after subcommands and JSON output is always enabled):

- Success (`exit 0`): `{"success": true, "data": {...}, "error": null}`
- Failure (`exit 1`): `{"success": false, "data": null, "error": {"code": "...", "message": "..."}}`

Prefix commands below with `uvx --from git+https://github.com/phuongsky/ai-agent-router `
when running without a local install.

| Command | Alias | Purpose | Example |
| --- | --- | --- | --- |
| `register` | — | Register a local project and initialize `.requirement-router/modules.json` if missing | `arr register . --json` |
| `list-projects` | `list` | List all registered projects and directory availability | `arr list-projects --json` |
| `list-modules` | `modules` | List modules, target files, and aliases (auto-resolves project from CWD unless `--project` is passed) | `arr list-modules --json` |
| `scan` | — | Read-only scan of workspace structure to help infer business modules | `arr scan --json` |
| `add-modules` | — | Append-only batch registration of new modules into `modules.json` | `arr add-modules --modules-file new_modules.json --json` |
| `classify` | — | Validate semantic `--module` and `--type` against registered modules and local rules | `arr classify --request "Add birth-date column" --module students --type ui --json` |
| `save` | — | Validate classification, check duplicates, and atomically append Markdown requirement | `arr save --module students --title "Add birth-date column" --type ui --criteria "Column visible" --json` |
| `search` | — | Diacritic- and case-insensitive search across saved project requirement files | `arr search --query "birth-date" --limit 20 --json` |
| `sync status` | — | Inspect Git sharing state, uncommitted files, and duplicate requirement IDs | `arr sync status --json` |
| `sync context` | — | Inject/refresh managed requirements index into `AGENTS.md` (and `@AGENTS.md` into `CLAUDE.md`, `GEMINI.md`) | `arr sync context --json` |
| `export` | — | Consolidate all module requirements into a single Markdown bundle for cloud/docs | `arr export --bundle --json` |

### Command Options

- **`arr register [path] [--path PATH] [--id ID] [--name NAME] [--no-scan] [--json]`**
  Registers `path` (default `.`) in `projects.json`, creates `.requirement-router/modules.json` if absent, and automatically scans codebase and registers discovered modules.
- **`arr list-projects [--json]`**
  Lists all registered projects (`id`, `name`, `root`, `enabled`, `exists`) and registry path.
- **`arr list-modules [--project PROJECT_ID] [--json]`**
  Lists configured modules for the current workspace project or `--project`.
- **`arr scan [--project PROJECT_ID] [--max-depth N] [--max-entries N] [--json]`**
  Scans workspace structure (manifests, candidate folders, routes, models, docs) respecting `.gitignore` and skipping secrets.
- **`arr add-modules [PATH] [--modules-file PATH] [--project PROJECT_ID] [--dry-run] [--json]`**
  Validates and appends new modules to `.requirement-router/modules.json`. Rejects alias collisions and skips existing IDs without modifying registered modules.
- **`arr classify --request TEXT [--project PROJECT_ID] [--module MODULE] [--type TYPE] [--json]`**
  Validates `--module` against the project's module registry and keyword evidence (`--text` is an alias for `--request`). Returns `status: "classified"` or `status: "needs_clarification"`.
- **`arr save --module MODULE --title TITLE [--request TEXT] [--description DESC] [--type TYPE] [--criteria CRITERIA ...] [--related RELATED ...] [--project PROJECT_ID] [--json]`**
  Repeatable `--criteria` and `--related` flags are recommended across PowerShell, CMD, and POSIX shells (JSON arrays and semicolon-separated strings are also supported; `--criteria` preserves natural commas, while `--related` also accepts comma-separated IDs). Returns `status: "saved"`, `"duplicate"`, `"possible_duplicate"`, or `"needs_clarification"`.
- **`arr search --query QUERY [--project PROJECT_ID] [--limit LIMIT] [--json]`**
  Searches all configured module Markdown files (clamped `--limit` `1..100`, default `20`).
- **`arr sync status [--project PROJECT_ID] [--json]`**
  Reports Git tracking status of requirements files, duplicate sequence IDs between branches, and agent context block freshness.
- **`arr sync context [--project PROJECT_ID] [--targets TARGETS] [--inline] [--dry-run] [--json]`**
  Updates the deterministic managed block `<!-- arr:begin v1 --> ... <!-- arr:end -->` in `AGENTS.md` (and imports for `CLAUDE.md`, `GEMINI.md`).
- **`arr export [--project PROJECT_ID] [--bundle] [--output PATH] [--dry-run] [--json]`**
  Consolidates all module requirements into `.requirement-router/export/requirements-bundle.md` (or custom `--output`).

For complete payload schemas and error codes (`PROJECT_UNRESOLVED`, `PROJECT_NOT_FOUND`,
`INVALID_ARGUMENT`, `UNSAFE_PATH`, `INVALID_CONFIGURATION`, `ROUTER_ERROR`), see
`skills/requirement-router/references/cli-reference.md`.

## Example Agent Workflow

User:
> Danh sách học viên: hãy thêm cột ngày sinh và lọc theo chi nhánh.

Agent:
1. Resolve current workspace and read modules:
   `arr list-modules --json` (or `arr register . --json` if unregistered).
2. Search for duplicates:
   `arr search --query "ngày sinh" --json`.
3. Semantically choose `students` as primary module.
4. Validate classification:
   `arr classify --request "Danh sách học viên: hãy thêm cột ngày sinh và lọc theo chi nhánh." --module students --type ui --json`.
5. If `data.status == "classified"`, run `arr save` with a concise `--title`, faithful
   `--description`, testable `--criteria`, and optional `--related` modules.
6. Report `REQ-STU-0001` and the target Markdown file path (`data.file`).

A request "add teacher-in-charge column to student list" remains primarily `students`;
`teachers` can be included via `--related teachers`.

## Codebase Scanning & Automatic Module Discovery

When working in an existing codebase, the `requirement-router` skill can discover business modules automatically instead of requiring you to write `.requirement-router/modules.json` by hand:

1. **Scan workspace**: `arr scan --json` inspects manifests (`package.json`, `pyproject.toml`, etc.), candidate directories (`src/features/*`, `app/*`, `controllers`, `models`, `routes`), and documentation, while strictly ignoring secret files (`.env*`, keys, tokens) and build outputs.
2. **Propose modules**: The agent groups discovered features into 5–15 business areas (Orders, Reports, Calendar, etc.) with relevant multilingual aliases.
3. **Register modules atomically**: `arr add-modules --modules-file <file> --json` validates schema and alias uniqueness, skipping existing IDs and preventing collisions without modifying registered modules. All requirements are configured to reside safely inside `.requirement-router/requirements/<id>/`.

See `skills/requirement-router/references/module-discovery.md` for full discovery heuristics.

## Classification and Confidence

The AI agent provides semantic module selection. The router verifies:
- the module exists in the project's module registry
- destination path is relative and stays inside the project root
- deterministic aliases/rules do not strongly contradict the selection
- confidence/ambiguity gates (`MIN_RULE_CONFIDENCE = 0.45`)

The router never trusts an arbitrary filesystem path from the agent.

## Requirement Format

Each saved item includes:
- unique module-scoped ID (e.g., `REQ-STU-0001`)
- timestamp
- project, module, type, status
- related modules
- description
- acceptance criteria
- original user request
- duplicate fingerprint marker

Files are append-only. For changes to an existing requirement, add a follow-up requirement
that references the previous ID.

## Optional MCP Integration

If your IDE or agent prefers MCP stdio tools instead of shell CLI execution, the package
also ships an MCP stdio server (`arr-mcp` / `requirement_router.server`).

Run directly via `uvx`:

```bash
uvx --from git+https://github.com/phuongsky/ai-agent-router arr-mcp
```

Or configure an MCP host using a local virtual environment:
- command: absolute path to the project's virtual-environment Python executable
- args: `["-m", "requirement_router.server"]`

The project pins the maintained MCP Python SDK v1 API line (`mcp>=1.28,<2`) to avoid
breaking v2 SDK API changes; the MCP wire protocol remains standard across compatible
clients.

The examples in `adapters/` are starting points. Merge the entry into your IDE's existing
MCP configuration without overwriting unrelated servers, then restart/reload the MCP host.

Available MCP tools:
- `arr_list_projects`
- `arr_list_modules`
- `arr_classify`
- `arr_save`
- `arr_search`

## Git Workflow

```bash
git add .requirement-router/modules.json requirements AGENTS.md
git commit -m "docs(requirements): capture new requirements"
```

The router never commits or pushes automatically.

## Install from Source & Development

For contributors or users who prefer a local editable installation:

```bash
git clone https://github.com/phuongsky/ai-agent-router
cd ai-agent-router
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

macOS/Linux:

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Run tests and linter:

```bash
python -m unittest discover tests
pytest
ruff check .
```

## Security Model

- Local-only file operations
- Registered projects only
- Module destinations must be relative to project root
- Path traversal is rejected
- Writes are atomic
- No auto commit/push/delete
- No telemetry
- Review MCP configuration before enabling write-capable tools in an IDE

## Compatibility

- **Agent Skills clients:** Install globally with `npx skills add phuongsky/ai-agent-router --skill requirement-router -g -y` or copy `skills/requirement-router/`.
- **CLI / `uvx` workflows:** Invoke `arr` directly via `uvx` or local install with structured JSON output.
- **MCP clients:** Connect to `arr-mcp` or `python -m requirement_router.server`; see `adapters/` for client-specific examples.

# Cách sử dụng skill requirement-router là gì?
Cách sử dụng skill requirement-router rất đơn giản và hoàn toàn tự động. Bạn không cần phải nhớ các câu lệnh phức tạp, vì AI Agent sẽ tự động thực hiện quy trình ngầm qua shell.

Dưới đây là hướng dẫn từ cách dùng cơ bản đến nâng cao:

1. Cách dùng chính: Chat tự nhiên với Agent trong IDE (Khuyến nghị)

Trong bất kỳ Agent IDE nào (Antigravity, Cursor, Claude Code, Windsurf...), bạn chỉ cần mở dự án của mình và chat yêu cầu ghi nhận tính năng, bug hoặc thay đổi nghiệp vụ:

Ví dụ câu lệnh bạn chat với Agent:

"Ghi nhận yêu cầu: Thêm cột ngày sinh vào danh sách học viên, cho phép lọc và sắp xếp theo ngày sinh."

hoặc:

"Tạo requirement mới: Khi xuất hóa đơn học phí, hệ thống phải tự động gửi thông báo qua Zalo cho phụ huynh."

hoặc:

"Tìm xem trong dự án đã có yêu cầu nào liên quan đến 'ngày sinh học viên' chưa?"

2. Agent sẽ tự động làm gì ở phía sau?

Ngay khi bạn ra lệnh, Agent sẽ đọc hướng dẫn từ SKILL.md và tự động thực hiện quy trình chuẩn:


# Requirement Router Workflow

```mermaid
flowchart TD
    A["1. Bạn chat yêu cầu"] --> B["2. Agent tự kiểm tra/đăng ký dự án: arr register"]
    B --> C["3. Agent đọc danh sách module: arr list-modules"]
    C --> D["4. Agent tìm xem có trùng lặp không: arr search --query '...'"]
    D --> E["5. Agent chọn module & kiểm tra: arr classify"]
    E --> F["6. Agent lưu yêu cầu: arr save"]
    F --> G["7. Báo cáo Requirement ID & File Markdown đã lưu"]

    class A,B,C,D,E,F,G default
```

Tự khởi tạo dự án (nếu là lần đầu): Agent tự chạy arr register . để tạo thư mục .requirement-router/modules.json trong dự án của bạn (nếu chưa có).
Tìm kiếm trùng lặp: Agent kiểm tra các yêu cầu cũ trước. Nếu đã có yêu cầu tương tự, Agent sẽ báo cho bạn thay vì lưu đè.
Phân loại nghiệp vụ: Agent tự động xác định module phù hợp (ví dụ: students, teachers, reports...) và gửi lệnh kiểm tra tính hợp lệ qua arr classify.
Lưu file Markdown: Yêu cầu được lưu vào file Markdown tương ứng trong thư mục an toàn (ví dụ: .requirement-router/requirements/students/student-requirement.md).
Báo cáo kết quả: Agent trả lời bạn thông tin gồm:
Mã yêu cầu (ID): Ví dụ REQ-STU-0001
Module: students
Đường dẫn file: .requirement-router/requirements/students/student-requirement.md
Tiêu chí nghiệm thu (Acceptance Criteria): Danh sách checklist các tiêu chí cần đạt.
3. Cách dùng trực tiếp bằng dòng lệnh (CLI thủ công nếu bạn muốn kiểm tra)

Nếu bạn muốn tự chạy kiểm tra từ PowerShell hoặc Terminal của dự án, bạn có thể gọi thẳng bằng uvx:

bash
# 1. Đăng ký dự án hiện tại (tự động quét codebase và phát hiện module đưa vào modules.json)
uvx --from git+https://github.com/phuongsky/ai-agent-router arr register .
# 2. Xem danh sách các module có trong dự án
uvx --from git+https://github.com/phuongsky/ai-agent-router arr list-modules
# 3. Tìm kiếm các requirement đã lưu
uvx --from git+https://github.com/phuongsky/ai-agent-router arr search --query "học viên"
# 4. Tự lưu một requirement bằng tay
uvx --from git+https://github.com/phuongsky/ai-agent-router arr save --module students --title "Thêm ngày sinh" --criteria "Hiển thị ngày sinh dd/mm/yyyy" --criteria "Cho phép lọc theo năm sinh"
4. Các nguyên tắc an toàn cốt lõi:
Không tự ý sửa code ứng dụng: Ghi nhận requirement chỉ lưu file tài liệu đặc tả Markdown, tuyệt đối không can thiệp vào mã nguồn của bạn trừ khi bạn ra lệnh riêng: "Hãy implement requirement REQ-STU-0001".
Không tự ý commit/push Git: Toàn quyền quản lý Git thuộc về bạn.
Tùy biến module linh hoạt: Bạn có thể mở file .requirement-router/modules.json trong dự án của mình để đổi tên, thêm/bớt các module nghiệp vụ phù hợp với dự án (ví dụ: thêm module courses, orders, billing...).

## License

Apache-2.0. Contributions are welcome.
