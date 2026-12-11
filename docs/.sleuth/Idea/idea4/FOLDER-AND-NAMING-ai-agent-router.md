# ai-agent-router: tối ưu cây thư mục sinh ra và đặt lại tên

Phạm vi: bản upstream đã gộp 5 patch. Tôi chạy chuỗi lệnh `arr` trong một project mẫu (~10 file code, HOME riêng) rồi đo cây thư mục sinh ra.

## 1. Cây thư mục do các lệnh sinh ra (số đo thực)

Chuỗi lệnh: `register` → `save` → `governance init` → `governance pack add investigation` → `analysis save` → `sync context` → `export --bundle` → `plan --all` → `index`.

| Chỉ số | Kết quả |
|---|---|
| File trong `.requirement-router/` | 168 file, ~153 KB (~38k token nếu đọc hết) |
| File/module | ~10 file boilerplate, rải trên 3 cây |
| Số module mặc định | 11 module, ~110 file boilerplate |
| Nội dung thật do người dùng/AI viết | chỉ chiếm phần nhỏ, còn lại là khung |

Ba cây lặp theo module: `requirements/<m>/` (requirement + analysis-plan), `governance/.investigation/domains/<m>/` (6 file), `business-rules/rules/<m>/BR-XXX-001/` (rule.md + rule.yaml giữ chỗ).

### Các điểm thừa/trùng lặp

| # | Vấn đề | Bằng chứng | Hậu quả |
|---|---|---|---|
| D1 | Sinh khung cho mọi module ngay khi khởi tạo | Sau khi chuẩn hoá tên module, 6 file `domains/` chỉ còn 2 biến thể khác nhau (ví dụ business-rules, data-sources, entities: 2 khác biệt trên 10 file) | Tốn token khi agent quét thư mục; ~2/3 file là rác |
| D2 | Rule giữ chỗ `BR-XXX-001` cho từng module | Gần như giống hệt nhau | Rule giả lẫn với rule thật, agent có thể trích dẫn nhầm |
| D3 | `default_modules()` gieo module giáo dục/bán hàng (students, teachers, sales, reports, permissions, notifications…) vào mọi project | `registry.py:248`, ghi ở `registry.py:155` | Project không liên quan vẫn có 11 module sai |
| D4 | Scan sinh module rác | `https` (từ `app/Http` qua `_pluralize_slug`), `controllers` (không có trong `_TECHNICAL_STEMS`, `scan.py:31`) | Module ma kéo theo ~10 file mỗi cái |
| D5 | Danh sách module lặp ở 6 nơi | `modules.json`, `requirements/_routing-rules.md`, `_index.md`, `domains/_modules.md`, `.investigation/manifest.json`, `governance.json` | Dễ lệch nhau, mỗi lần đổi module phải sửa nhiều chỗ |
| D6 | Nhiều bản file ngữ cảnh | `.agent/AGENTS.md`, `.claude/CLAUDE.md`, `.gemini/GEMINI.md`, `governance/AGENTS.md`, `.investigation/AGENTS.md`, `.investigation/SKILL.md`, cộng README mỗi thư mục | Cùng một chỉ dẫn nạp nhiều lần, tốn token đúng thứ repo muốn tiết kiệm |
| D7 | Thư mục chỉ có README | `governance/.sleuth/`, `.dbs/`, `.doc/` | `.sleuth` chồng lên `.investigation/capabilities/sleuth` |
| D8 | Tên thư mục khó hiểu | `.ai`, `.dbs`, `.doc`, `.sleuth`, `.investigation` | Người đọc và agent phải đoán ý nghĩa |
| D9 | Script chỉ chạy trên Windows | `scripts/brg/*.ps1` trong khi `arr governance validate` đã đa nền tảng | Trùng chức năng, lệch nền tảng |
| D10 | File tạm lẫn vào cây | `*.lock` (đã git-ignore), `new_modules.json` | Nhiễu nhỏ |

## 2. Bố cục đề xuất (không thừa, tạo theo nhu cầu)

Nguyên tắc: (1) chỉ tạo file khi có nội dung thật; (2) mỗi thông tin có đúng một nguồn; (3) tên thư mục tự giải thích; (4) file ngữ cảnh dẫn về một bản duy nhất.

```
.ctxscribe/                      # trước đây .requirement-router/ (đổi tên ở patch 7)
├── config.json                  # nguồn duy nhất: danh sách module + cấu hình governance
├── AGENTS.md                    # bản ngữ cảnh duy nhất (khối được quản lý)
├── requirements/<module>/       # chỉ tạo khi có `arr save` đầu tiên
│   └── REQ-<id>.md
├── rules/<module>/BR-<id>.md    # 1 file/rule, frontmatter thay cho rule.yaml; tạo khi có rule thật
├── analysis/<module>/           # trước đây governance/.doc/modules/
│   ├── <subject>.md
│   └── <subject>.sources.json
├── packs/investigation/         # chỉ có khi chạy `pack add investigation`
└── _generated/                  # index, routing, export: tái tạo được, có thể git-ignore
```

File ngữ cảnh của từng agent chỉ còn một dòng trỏ về bản chung, ví dụ `.claude/CLAUDE.md`: `@.ctxscribe/AGENTS.md`.

### Bảng di chuyển

| Hiện tại | Đề xuất | Ghi chú |
|---|---|---|
| `modules.json`, `governance.json`, `.investigation/manifest.json`, `domains/_modules.md`, `requirements/_routing-rules.md` | gộp vào `config.json`, phần còn lại sinh ra vào `_generated/` | Giải quyết D5 |
| `governance/.investigation/domains/<m>/` (6 file) | bỏ khung; tạo `packs/investigation/<m>.md` khi thật sự cần | Giải quyết D1 |
| `business-rules/rules/<m>/BR-XXX-001/{rule.md,rule.yaml}` | bỏ rule giữ chỗ; rule thật vào `rules/<m>/BR-<id>.md` | Giải quyết D2 |
| `governance/.doc/modules/<m>/` | `analysis/<m>/` | Đổi tên cho rõ nghĩa, giữ nguyên cơ chế cache Git/hash/TTL |
| `governance/.sleuth/`, `.dbs/`, `.doc/` (chỉ README) | xoá; `.sleuth` gộp vào pack investigation | Giải quyết D7, D8 |
| `.agent/AGENTS.md`, `.claude/CLAUDE.md`, `.gemini/GEMINI.md`, `governance/AGENTS.md`, `.investigation/AGENTS.md`, `.investigation/SKILL.md` | một `AGENTS.md`, các file kia chỉ là con trỏ | Giải quyết D6 |
| `default_modules()` (education/sales) | chỉ `general`; module khác đến từ `scan` hoặc `arr module add` | Giải quyết D3 |
| `scan.py` `_TECHNICAL_STEMS` | thêm `http`, `controllers`, `middleware`, `requests`, `resources`, `providers`… | Giải quyết D4 |
| `scripts/brg/*.ps1` | xoá, dùng `arr governance validate` | Giải quyết D9 |

**Kết quả đo sau patch 6** (cùng chuỗi lệnh, cùng project mẫu): từ **168 file xuống 72 file** (giảm 57%). Module scan ra là `general`, `students`, `teachers`, `invoices`, `reports`; không còn `https`, `controllers`. Phần còn lại chủ yếu là khung cố định của hai pack (`.ai/`, `business-rules/`, `.investigation/` khoảng 50 file) và 2 file kế hoạch/yêu cầu cho mỗi module do `plan --all`. Mục tiêu 15 đến 25 file cần thêm bước gộp file ngữ cảnh và rút gọn pack (xem mục 4). Con số 85% ước tính ở bản trước là quá lạc quan; đây là số đo thật.

Tương thích: patch 6 không xoá hay di chuyển file nào của cây cũ (cây cũ vẫn chạy; chỉ project mới nhận bố cục gọn). Việc đổi tên thư mục dữ liệu sang `.ctxscribe/` đi cùng lệnh `migrate` ở patch 7, giữ đường dẫn cũ làm fallback một phiên bản minor, giống cách đã làm với `_paths.py`.

## 3. Đặt lại tên để thu hút tải/fork/star

### Vấn đề của tên hiện tại

- **`ai-agent-router`**: chữ "router" gợi LLM gateway/proxy (LiteLLM, OpenRouter…), không nói tới điều repo thực sự làm.
- **`arr`**: trùng bộ *arr (Sonarr/Radarr/Lidarr/Prowlarr), khó tìm kiếm, và dễ nhầm.
- **`requirement-router`**: chữ "requirement" làm nhỏ giá trị; repo còn có business rules, cache phân tích một bản duy nhất cho mỗi chủ đề, tối ưu token, adapter nhiều agent.
- **Chưa có trên PyPI**: `ai-agent-router` và `requirement-router` đều trả về 404. Hiện chỉ cài được bằng `uvx --from git+https://...`. Đây là đòn bẩy tăng lượt tải lớn nhất, quan trọng hơn cả việc đổi tên.

### Bối cảnh cạnh tranh

Nhóm "bộ nhớ bền vững cho coding agent" rất đông: agentmemory, mex, saga, greplica, ctxify, ai-memory, OpenLore, repowise, RepoCtx… Các tên chứa memory/recall/brief/cairn/canon/waypoint/lore đã bị chiếm (ví dụ waypoint có ít nhất 4 repo, lore có OpenLore, repolore, relore). Đặt tên theo các từ này sẽ chìm trong kết quả tìm kiếm.

Điểm khác biệt thật của repo, nên đưa lên đầu: **một bản phân tích chuẩn cho mỗi chủ đề** (kiểm tra độ mới bằng Git/hash/TTL) nên nhiều agent không tạo lại `report.md` trùng lặp; cộng thêm quản trị yêu cầu và quy tắc nghiệp vụ, chạy cục bộ, gắn với Git.

### Quyết định tên (theo yêu cầu của bạn)

Hai tầng tên: **thương hiệu** (bên ngoài, thứ người ta tìm và cài) và **tên kỹ thuật** (bên trong, thứ người dùng gõ hằng ngày).

| Tầng | Tên | Dùng ở đâu |
|---|---|---|
| Thương hiệu | **ctxaiscribe** | Tên repo GitHub, thư mục ngoài cùng, gói PyPI, gói npm, tiêu đề README, About, tên trên các danh sách awesome |
| Kỹ thuật | **ctxscribe** | Lệnh CLI, gói import Python, thư mục dữ liệu `.ctxscribe/`, tên MCP server, file/thư mục con bên trong |

Kiểm tra ngày 2026-12-10 (HTTP 404 nghĩa là tên còn trống): `ctxaiscribe` trống trên PyPI và npm; `ctxscribe` trống trên PyPI và npm. Chưa kiểm tra được tên GitHub (công cụ `gh` bị chặn trong môi trường này) và nhãn hiệu; hãy tự kiểm tra github.com/search, USPTO/EUIPO và đặt chỗ tên ngay.

**Lưu ý về `uvx ctxscribe`.** `uvx` tìm gói theo tên PyPI, nên với gói tên `ctxaiscribe` thì lệnh đúng là:

```bash
uvx --from ctxaiscribe ctxscribe      # chạy không cần cài
pipx install ctxaiscribe              # cài; sau đó gõ: ctxscribe
```

Để `uvx ctxscribe` chạy được như ví dụ của bạn và để không ai chiếm tên `ctxscribe`, hãy đăng ký thêm trên PyPI một gói mỏng `ctxscribe` phụ thuộc `ctxaiscribe` và khai báo cùng console script `ctxscribe`. Cách này chỉ làm được nếu bạn kiểm soát cả hai tên; nếu chỉ giữ một gói thì dùng dạng `--from`.

Các tên phụ đã loại: `agent-cairn`, `projectlore` (gần các repo đã có), và nhóm waypoint/brief/recall/canon (đã bị chiếm).

Lộ trình giữ tương thích: lệnh `arr`/`uto` giữ làm bí danh cũ hai phiên bản minor; gói import `requirement_router` giữ một shim re-export; thư mục `.requirement-router/` đọc được như fallback cho tới khi chạy `ctxscribe migrate`.

### Định vị và hiển thị (ảnh hưởng star nhiều hơn tên)

- **GitHub About (5–15 từ, bắt đầu bằng từ khoá chính):** "Local-first context layer for AI coding agents: one canonical analysis per topic, fewer tokens."
- **Topics (6–10):** `ai-agents`, `coding-agents`, `agents-md`, `mcp`, `claude-code`, `codex`, `gemini-cli`, `context-engineering`, `token-optimization`, `business-rules`.
- **README:** tiêu đề nêu vấn đề trước (mỗi cửa sổ chat tạo một `report.md` trùng, đốt token), có đoạn trước/sau (số file, số token), ảnh động hoặc asciinema 20 giây của chuỗi `register → analysis save → agent thứ hai dùng lại`, rồi mới tới hướng dẫn cài đặt.
- **Cài đặt một dòng:** `uvx --from ctxaiscribe ctxscribe` (hoặc `uvx ctxscribe` nếu đăng ký gói mỏng) và `pipx install ctxaiscribe` sau khi xuất bản lên PyPI. Thêm badge PyPI, phiên bản Python, giấy phép.
- **Phát hành:** GitHub Release có changelog, tag phiên bản, và một đoạn "So sánh với agentmemory/mex/ctxify" nêu rõ chỗ khác (yêu cầu + quy tắc nghiệp vụ + cache có kiểm tra độ mới).
- **Phân phối:** đăng lên danh sách awesome-mcp-servers và các danh sách AGENTS.md/Claude Code; bài viết ngắn (dev.to/Reddit) kèm số đo trước/sau.

## 4. Thứ tự thực hiện

1. **Patch 6 (đã làm, `layout-lean.patch`)**: module mặc định chỉ `general`, bộ lọc scan, khung theo nhu cầu (`--all-modules` để bật hết), bỏ rule giữ chỗ, bỏ thư mục chỉ có README, bỏ script `.ps1`, bỏ danh sách module trùng trong `governance.json`. 119 test đạt.
2. **Patch 7 (đã làm, `rebrand-ctxscribe.patch`, áp sau patch 6)**: gói `ctxaiscribe` 2.3.0; lệnh `ctxscribe`, `ctxscribe-mcp`, `ctxscribe-adapter` (giữ `arr`, `arr-mcp`, `uto-mcp`, `uto-adapter` làm bí danh cũ); gói import `ctxscribe` kèm shim `requirement_router` (cảnh báo deprecated); thư mục dữ liệu `.ctxscribe/`; lệnh `ctxscribe migrate` (có `--dry-run`); `ctxscribe upgrade` tự migrate. Chưa đổi, để giữ tương thích: tên công cụ MCP (`arr_*`, `uto_*`), khoá server MCP `ai-requirement-router`, tên skill (`requirement-router`, `arr-investigation`), dấu đánh dấu khối quản lý (`arr:begin`), `.arr-lock.json`, thư mục registry toàn cục `AIRequirementRouter`/biến `ARR_HOME`, và các URL `phuongsky/ai-agent-router` (GitHub tự chuyển hướng sau khi đổi tên repo).
3. **Patch 8 (đã làm, `layout-analysis.patch`, áp sau patch 7)**: bộ nhớ đệm phân tích chuyển từ `governance/.doc/modules/` sang `.ctxscribe/analysis/` (bỏ thư mục `.doc/` chỉ có README); bỏ bảng `domains/_modules.md` trùng với `modules.json`/`manifest.json`; `ctxscribe migrate` chuyển cả hai (cache, chỉ mục, bảng cũ); các lệnh `analysis` dừng với `MIGRATION_REQUIRED` cho tới khi migrate. Đo lại: cây sinh ra còn khoảng 68 đến 70 file (so với 168 ban đầu).
   - **Đính chính mục D6:** khi kiểm tra lại mã, `sync context` vốn đã chỉ ghi nội dung đầy đủ vào một file chính (`.agent/AGENTS.md`); `CLAUDE.md` và `GEMINI.md` chỉ là con trỏ `@../.agent/AGENTS.md` ba dòng. Vì vậy không cần sửa phần "gộp file ngữ cảnh" như đã đề xuất. Phần còn lại (`governance/AGENTS.md`, `.investigation/AGENTS.md`, `SKILL.md`) có vai trò khác nhau nên giữ.
   - **Không làm:** gộp `modules.json` và `governance.json` thành `config.json`. Hai file có vai trò khác nhau (danh sách module, trạng thái pack), `governance.json` đã không còn lặp danh sách module, và đổi tên `modules.json` sẽ động tới registry, adapter và mọi cấu hình đang chạy với lợi ích rất nhỏ.
4. Xuất bản PyPI (`ctxaiscribe` và gói mỏng `ctxscribe`), đổi tên repo GitHub, cập nhật About/topics, quay demo (mục trên).
