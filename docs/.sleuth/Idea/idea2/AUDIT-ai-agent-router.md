# Báo cáo đánh giá repo `phuongsky/ai-agent-router`

Phiên bản: `2.2.0` · HEAD `8b5f680` ("Governance Packs 3") · Ngày đánh giá: 2026-12-08

Phương pháp: đọc mã, chạy pytest/ruff/mypy, kiểm tra wheel, và **tái hiện bằng thực nghiệm** (script trong `/tmp/exp`) trước khi kết luận lỗi. Giả thuyết không tái hiện được thì đã loại bỏ và ghi ở mục 6.

---

## 1. Tóm tắt điều hành

Repo có ý tưởng đúng và khác biệt: **CLI JSON + Skill + (tuỳ chọn) MCP** để agent lưu/tra cứu yêu cầu, giảm token, không gọi LLM ngoài. Kiến trúc lớp (core / governance / analysis / token_optimizer / adapters) rõ ràng, có test, có CI, có cơ chế an toàn (safe_path, backup + rollback, dry-run).

Vấn đề chính nằm ở 3 nhóm:

1. **Độ tin cậy dữ liệu**: ghi file không an toàn khi nhiều tiến trình chạy đồng thời (mất dữ liệu nhưng vẫn báo thành công).
2. **Bảo mật / riêng tư**: công cụ tìm kiếm của UTO có thể trả nội dung bí mật; workspace mặc định mở.
3. **Mâu thuẫn thiết kế & tài liệu**: tự thêm `.requirement-router/` vào `.gitignore` trong khi README quảng bá "Git-first, chia sẻ qua Git"; README 546 dòng, trùng lặp với USAGE_GUIDE và SKILL.md — chính điều này đi ngược mục tiêu "tối ưu token".

---

## 2. Điểm mạnh

| # | Điểm mạnh | Bằng chứng |
|---|-----------|-----------|
| 1 | Định hướng rõ: local-first, không gửi dữ liệu ra ngoài, không gọi LLM | README, kiến trúc |
| 2 | Giao diện CLI thống nhất dạng envelope `{"success","data","error"}` với mã lỗi ổn định | `cli.py`, `core.py` |
| 3 | An toàn đường dẫn (`safe_path`, `UNSAFE_PATH`) | `core.py` |
| 4 | Adapter dùng mẫu ghi file tốt: `mkstemp` + `fsync` + backup + rollback + audit journal | `agent_adapters.py: atomic_write` |
| 5 | Cơ chế hai chế độ cho Governance Pack: file *seed* (người dùng sửa) và *managed* (có hash trong `.arr-lock.json`) | `governance/engine.py` |
| 6 | Khối AGENTS.md có marker `arr:begin/end`, giới hạn <2 KiB → đúng tinh thần tiết kiệm token | `core.py` |
| 7 | UTO có lọc log giữ lại lỗi/stack trace, thống kê SQLite, `doctor`, `inventory` | `token_optimizer.py` |
| 8 | Có test, CI, CHANGELOG, giấy phép Apache-2.0, đóng gói hatchling + 4 entry point | `pyproject.toml`, `.github/` |
| 9 | Hiệu năng `arr save` tốt: 7 ms (REQ #1) → 44 ms (REQ #300), file ~134 KB | `perf.py` |

---

## 3. Lỗi và rủi ro — xếp theo mức độ

Ký hiệu: 🔴 nghiêm trọng · 🟠 cao · 🟡 trung bình · 🔵 thấp. Mục có **[TH]** đã được tái hiện bằng thực nghiệm.

### 🔴 B1. Mất dữ liệu khi `arr save` chạy đồng thời — báo thành công giả **[TH]**

- Vị trí: `core.py::save_requirement` (đọc → sửa → `os.replace` không có khoá). Tương tự `register_project` (registry) và lockfile trong `governance/engine.py`.
- Tái hiện: 12 tiến trình `arr save` khởi động đồng bộ (start-gate) cùng một module → tất cả trả `success: true` nhưng file kết quả chỉ chứa một phần số yêu cầu (các lần ghi sau đè lần trước).
- Ảnh hưởng: đúng tình huống mà repo hướng tới (nhiều agent/khung chat dùng chung một project) sẽ mất yêu cầu mà không có cảnh báo.
- Cách sửa: khoá file (`fcntl.flock` / `msvcrt.locking`, hoặc thư viện nhỏ như `portalocker`) quanh read-modify-write; thêm kiểm tra phiên bản (đã có `VERSION_CONFLICT` ở analysis → dùng lại cho save).

### 🔴 B2. Rò rỉ bí mật qua `uto_search_context` và workspace mặc định mở **[TH]**

- `search_context` trả đoạn ±3 dòng **không lọc nội dung**; danh sách `SECRET_NAMES/SECRET_GLOBS` còn hở (thử với workspace giả lập `bigws`: các tệp kiểu `*.pem`-biến thể, `.npmrc`, `credentials*`, `secrets.*` không đồng đều giữa hai danh sách).
- `safe_workspace` không có allow-list mặc định → khi MCP chạy, agent có thể tìm trong bất kỳ thư mục nào truyền vào.
- Có **hai danh sách bí mật khác nhau** (`token_optimizer.py` và `core._is_secret_file`) → hành vi không nhất quán.
- Cách sửa: một module `secrets.py` duy nhất (tên file + regex nội dung: `AKIA…`, `-----BEGIN … PRIVATE KEY-----`, `password\s*=`, JWT…); redact dòng khớp trước khi trả về; mặc định workspace = thư mục project đã đăng ký, `UTO_WORKSPACES` chỉ để mở rộng.

### 🟠 B3. `.gitignore` tự động thêm `.requirement-router/` mâu thuẫn với "Git-first" **[TH]**

- `ensure_gitignore_entry` thêm `.requirement-router/` vào `.gitignore` của dự án; trong khi README nói yêu cầu/governance được chia sẻ qua Git và có lệnh "Check Git sharing status / duplicate IDs across branches".
- Hệ quả: người dùng làm theo README sẽ không bao giờ commit được yêu cầu, governance pack hay analysis cache (tính năng cache cũng bị vô hiệu khi clone mới).
- Cách sửa: tách theo loại — **ignore** `*.arr-tmp`, `.arr-lock.json.lock`, `stats/`, cache cục bộ; **track** `modules.json`, `requirements/`, `governance/`. Cho phép `arr register --share|--private`.

### 🟠 B4. Va chạm ID `REQ-{3 chữ cái đầu}-NNNN` giữa các module **[TH]**

- ID lấy 3 chữ cái đầu tên module: `student-attendance` và `student-grade` đều ra `REQ-STU-…` với bộ đếm riêng → trùng ID khi gộp/ export.
- Cách sửa: dùng toàn bộ module slug hoặc băm ngắn (`REQ-STUATT-0001`), và kiểm tra trùng khi `register`.

### 🟠 B5. Phát hiện trùng lặp sai với yêu cầu ngắn **[TH]**

- `possible_duplicate` dùng `normalized_source in normalize(current)` (so khớp chuỗi con). Yêu cầu ngắn như "Thêm cột lớp" bị coi là trùng với mọi yêu cầu dài chứa cụm đó → agent bỏ qua yêu cầu hợp lệ.
- Cách sửa: yêu cầu độ dài tối thiểu + so Jaccard trên token / so fingerprint đầy đủ, trả `similar` kèm điểm thay vì chặn cứng.

### 🟡 B6. Tên file tạm cố định `.arr-tmp` / `.tmp` **[TH]**

- `core.py` dòng ~82, 418, 1436, 1559, 1761, 1895 và `governance/engine.py:47` dùng tên cố định → hai tiến trình đồng thời ghi đè tạm của nhau, có thể `os.replace` nội dung của tiến trình kia. (`analysis.py` và `agent_adapters.py` đã dùng tên duy nhất — làm theo mẫu đó.)
- Gom thành **một** hàm `atomic_write()` dùng chung (hiện có ít nhất 3 bản sao).

### 🟡 B7. Thư mục dữ liệu tách đôi trên POSIX

- `data_home()` → `~/.local/share/UTO/data`, còn `local_appdata()` (adapter) → `~/AppData/Local` trên Linux/macOS → hai nơi lưu dữ liệu khác nhau, thư mục `AppData` lạ trên máy POSIX. Dùng `platformdirs` hoặc XDG chuẩn, một hàm duy nhất.

### 🟡 B8. `core.py` 3.371 dòng, ~830 dòng là chuỗi template

- Khó test/bảo trì, xung đột merge cao. Tách: `registry.py`, `requirements.py`, `scan.py`, `brg_templates/` (đưa template ra file `.md` trong `packs/` thay vì chuỗi Python), `export.py`.

### 🟡 B9. CI chưa đủ

- Chỉ chạy ubuntu; repo hướng tới Windows 11 (có `.ps1`) nhưng không có job Windows/macOS. Chưa chạy `mypy`, chưa đo coverage, chưa kiểm tra wheel (packs/`.ai` có vào wheel hay không), chưa test với `mcp` ghim cận trên.
- Cách sửa: matrix `[ubuntu, windows, macos] × [3.11, 3.12, 3.13]`; thêm `mypy`, `python -m build && twine check`, cài wheel rồi chạy `arr --help`.

### 🟡 B10. `.gitignore` chứa `*docs`

- Mẫu quá rộng: bất kỳ thư mục/tệp nào kết thúc bằng `docs` (vd. `docs/`, `api-docs`, `mydocs`) đều bị bỏ qua → sau này thêm `docs/` sẽ không được theo dõi mà không có cảnh báo. Đổi thành mẫu cụ thể.

### 🔵 B11. Lỗi kiểu trong `analysis.py` (phần tôi thêm)

- `meta.update(version=…, analyzed_at=…, …)` quanh dòng ~727 bị mypy phàn nàn. Sửa: khai báo `meta: dict[str, Any]`.

### 🔵 B12. Khác

- `requirements.txt` trùng với `pyproject.toml` (chỉ `mcp>=1.28,<2`); dễ lệch.
- Không có tag/release nào (`git tag` rỗng) dù đã ở v2.2.0 và có CHANGELOG.
- 4 entry point, trong đó `arr-mcp` và `uto-mcp` trỏ cùng một hàm → gây nhầm.
- `SUPPORTED_AGENTS` chỉ có 3 trong khi `adapters/` có 8 thư mục (5 cái chỉ là README + ví dụ) → người dùng khó biết cái nào được hỗ trợ tự động.

---

## 4. Điểm yếu về thiết kế và tài liệu

1. **README 546 dòng** — phần "Quick Start Commands" ở đầu đã có 13 mục lệnh, rồi lại lặp trong "JSON CLI Commands" và "UTO End-to-End" (~100 dòng comment trang trí). Người dùng mới phải đọc cuộn dài mới biết "cài thế nào, chạy lệnh đầu tiên là gì".
2. **Mâu thuẫn nội dung**: sơ đồ kiến trúc kết thúc bằng "Git ignored", trong khi mô tả Git sharing; ghi "Windows 11, macOS, Linux" nhưng đường dẫn UTO chỉ viết `%LOCALAPPDATA%`; đếm "5 uto_* và 8 arr_* tools" nhưng `server.py` hiện có thêm `arr_analysis_*`.
3. **Trùng lặp ba nơi**: README ↔ USAGE_GUIDE.MD (189 dòng) ↔ `skills/requirement-router/SKILL.md` (281 dòng) + `references/*` cùng mô tả lệnh. Mỗi lần thêm lệnh phải sửa 3–4 chỗ → dễ lệch. SKILL.md 281 dòng cũng **tốn token mỗi lần agent nạp** — chính xung đột với mục tiêu repo.
4. **Tên không nhất quán**: "AI Requirement Router" (README) / `ai-agent-router` (repo, PyPI) / `requirement_router` (package) / `arr` / `uto`. Chọn một tên chính và giải thích viết tắt một lần.
5. **Phần "Community Edition"** gợi ý có bản trả phí nhưng không có mô tả.
6. **Adapter README**: 8 README gần giống nhau (cùng khuôn "cài → cấu hình → kiểm tra"). Gộp thành `docs/adapters.md` (bảng) + giữ lại các `mcp.json.example` thực sự khác nhau.
7. **Tên tệp lệch chuẩn**: `USAGE_GUIDE.MD` (đuôi hoa) trong khi mọi tệp khác `.md`.
8. **Thiếu**: `SECURITY.md` (cách báo lỗi; mô hình đe doạ UTO), `docs/` kiến trúc ngắn, huy hiệu CI/PyPI, ví dụ đầu-cuối 60 giây.

---

## 5. Đề xuất cải tiến (lộ trình ưu tiên)

### Giai đoạn 0 — Sửa gấp (1–2 ngày)
1. B1 + B6: một `atomic_write()` + khoá file; áp dụng cho `save`, `register`, lockfile; thêm test đa tiến trình (start-gate).
2. B2: gộp danh sách bí mật, redact nội dung, workspace mặc định = project.
3. B3: thay đổi chiến lược `.gitignore` (ignore phần cục bộ, track phần chia sẻ), cập nhật README.
4. B11, B10: sửa nhanh.

### Giai đoạn 1 — Chất lượng (1 tuần)
5. B4, B5: ID dài hơn + duplicate dùng token similarity.
6. B7: một `data_dir()` theo XDG/`platformdirs`.
7. B9: CI matrix + mypy + build wheel + coverage.
8. Gắn tag `v2.2.0`, tạo GitHub Release, đăng PyPI.

### Giai đoạn 2 — Cấu trúc (2–3 tuần)
9. B8: tách `core.py`; đưa template BRG ra file.
10. Tài liệu: README ngắn (≤120 dòng) + `docs/` theo chủ đề; **một nguồn sự thật** cho danh sách lệnh (sinh `docs/cli-reference.md` từ `arr --help` hoặc từ argparse).
11. SKILL.md: giữ ≤ ~80 dòng làm "router", chuyển phần dài sang `references/` chỉ nạp khi cần (progressive disclosure) — đúng mục tiêu tiết kiệm token.

### Số đo để chứng minh mục tiêu "tối ưu token"
Chạy `arr token inventory` trên chính repo này trước/sau; theo dõi token của `AGENTS.md` block, `SKILL.md`, và README.

---

## 6. Giả thuyết đã kiểm chứng và **loại bỏ** (không phải vấn đề)

- "`arr save` chậm theo O(n²)": không đúng — 7 ms → 44 ms với 300 yêu cầu.
- "`rglob` trên `node_modules` làm quét chậm": không tái hiện được ở quy mô thử nghiệm.
- Race ban đầu không xuất hiện khi khởi động tiến trình lệch nhau; chỉ lộ ra với start-gate đồng bộ (nên cần test có cổng đồng bộ).

---

## 7. Danh sách tệp: giữ / gộp / xoá

| Tệp / thư mục | Quyết định | Lý do |
|---|---|---|
| `requirements.txt` | **Xoá** | Trùng `pyproject.toml`; dùng `pip install -e .[dev]` |
| `run-tests.ps1` (4 dòng) | **Xoá** hoặc chuyển vào CONTRIBUTING | Chỉ một lệnh `pytest` |
| `install-windows.ps1` (11 dòng) | **Gộp** vào `scripts/` hoặc README mục Windows | Bao bọc `uv tool install` |
| `scripts/uto-adapter.ps1` | **Giữ nếu còn dùng**, nếu không xoá | Có sẵn `uto-adapter` entry point |
| `USAGE_GUIDE.MD` | **Đổi tên** `docs/usage.md`, rút gọn; README trỏ tới | Trùng README; đuôi `.MD` |
| `adapters/*/README.md` (8) | **Gộp** → `docs/adapters.md` (bảng) | Cùng khuôn mẫu |
| `adapters/*/mcp.json.example` (5) | **Giữ**, gom vào `adapters/examples/` | Khác nhau thật sự về đường dẫn/khoá |
| `adapters/codex`, `gemini-cli`, `generic` | **Gộp** vào `docs/adapters.md` | Chỉ có README |
| `arr-mcp` vs `uto-mcp` entry point | **Giữ một** (khuyên `arr-mcp`), giữ cái còn lại làm alias có cảnh báo deprecated | Cùng hàm |
| `examples/modules.json` | **Giữ** | Dùng làm mẫu; thêm 1 ví dụ ngoài giáo dục/bán hàng |
| `AGENTS.md` gốc (43 dòng) | **Giữ**, chỉ giữ quy ước cho người đóng góp | Không trùng với khối managed |
| `CONTRIBUTING.md` (9 dòng) | **Giữ** + mở rộng (cách chạy test, ruff, mypy) | Quá sơ sài |
| `.gitignore` `*docs` | **Sửa** | B10 |
| `skills/requirement-router/SKILL.md` (281) | **Rút gọn** ≤80 dòng + `references/` | Tiết kiệm token |
| `skills/arr-investigation/SKILL.md` | **Giữ** | Phục vụ investigation pack |
| `CHANGELOG.md` | **Giữ** | Thêm tag/release tương ứng |
| Mới: `SECURITY.md`, `docs/architecture.md` | **Thêm** | Mục 4.8 |

Ước tính giảm: ~15 tệp → ~7 tệp ở gốc/`adapters`; README 546 → ≤120 dòng; SKILL.md 281 → ~80 dòng.

---

## 8. Đề xuất README mới

Xem `README.proposed.md` đính kèm (≈110 dòng, có mục lục, bảng lệnh, một đường đi "60 giây", khu vực bảo mật, liên kết tới `docs/`). Các điểm thay đổi chính:

- Mở đầu 3 dòng: repo làm gì, vì sao tiết kiệm token.
- "Bắt đầu nhanh" đúng 4 lệnh.
- Bảng lệnh (nhóm theo `arr`, `arr gov`, `arr analysis`, `arr token`) thay vì 13 khối mã dài.
- Sơ đồ kiến trúc sửa lại: tách *phần chia sẻ qua Git* và *phần cục bộ*.
- Xoá phần trang trí `# ====` và mô tả lặp; chi tiết chuyển sang `docs/`.
- Đồng nhất tên (AI Requirement Router = `arr`; UTO = Universal Token Optimizer).

> Lưu ý: tôi không có quyền đẩy lên repo của bạn; mọi thay đổi ở trên là đề xuất. Một số lệnh trong README mới cần bạn đối chiếu lại với `arr --help` trước khi áp dụng.
