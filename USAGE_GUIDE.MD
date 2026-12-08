# Hướng Dẫn Sử Dụng Nhanh — AI Requirement Router (`arr`)

> **Dành cho mọi thành viên dự án (BA, PO, PM, QA/Tester & Developer)**  
> Công cụ giúp bạn **biến câu chat bình thường thành tài liệu yêu cầu chuẩn, kế hoạch phân tích, kho quy tắc nghiệp vụ và báo cáo điều tra** ngay trong thư mục dự án — không cần Docker, không cần database, không tự sửa code ứng dụng.

---

## 1. Công cụ này giúp được gì?

- **Ghi chép yêu cầu tự động từ khung chat:** Bạn mô tả tính năng hoặc lỗi bằng tiếng Việt/Anh, AI tự phân loại đúng phân hệ (`students`, `teachers`, `finance`...), kiểm tra trùng lặp và lưu vào file Markdown gọn gàng.
- **Tự lập bảng phân tích & checklist kiểm thử:** Mỗi phân hệ luôn có đủ file danh sách yêu cầu và file kế hoạch triển khai đi kèm.
- **Quản trị quy tắc nghiệp vụ & điều tra lỗi (Governance Packs):** Lưu các quy tắc "bất khả xâm phạm" của công ty và bộ hướng dẫn giúp AI điều tra nguyên nhân lỗi có bằng chứng rõ ràng, không suy đoán bừa.
- **Lưu & dùng lại kết quả phân tích luồng code (`arr analysis`):** Khi hỏi AI về luồng xử lý của màn hình/menu, AI tra bộ nhớ phân tích sẵn (`.doc/modules/`) và chỉ đọc lại phần code vừa thay đổi — dùng chung cho mọi phiên chat, không tạo nhiều file `report.md` rác.
- **Tiết kiệm token cho AI (UTO):** Nén log lỗi dài (giữ nguyên lỗi quan trọng), tìm nhanh đúng đoạn cần đọc, kiểm toán file mật không bị lộ.
- **Kết nối đa công cụ AI (Adapter):** Tự nhận diện và cấu hình an toàn cho **Antigravity**, **Claude Code**, **Codex** mà không ghi đè thiết lập cũ của bạn.

---

## 2. Cài đặt 1 lần duy nhất

Bạn chỉ cần máy đã cài [`uv`](https://docs.astral.sh/uv/getting-started/installation/) (và Node.js nếu muốn cài Skill cho AI IDE).

### Cách A: Dùng trực tiếp từ GitHub (không cần tải source)
Thêm tiền tố `uvx --from git+https://github.com/phuongsky/ai-agent-router` trước mọi lệnh `arr`, hoặc cài thành lệnh `arr` dùng mọi nơi:

```powershell
# Cài bộ Skill (ghi yêu cầu + điều tra lỗi nhanh) để Antigravity / Claude / Codex tự hiểu quy trình
npx skills add phuongsky/ai-agent-router --skill requirement-router arr-investigation -g -y

# (Tùy chọn) Cài lệnh `arr` toàn cục trên máy để gõ ngắn gọn
uv tool install --force git+https://github.com/phuongsky/ai-agent-router
```

### Cách B: Dùng bản code mới nhất tại thư mục local (trước khi push GitHub)
```powershell
uv tool install --force --editable "e:\Project\ai-requirement-router-ce"
Copy-Item -Path "e:\Project\ai-requirement-router-ce\skills\requirement-router\*" -Destination "$env:USERPROFILE\.agents\skills\requirement-router\" -Recurse -Force
Copy-Item -Path "e:\Project\ai-requirement-router-ce\skills\arr-investigation\*" -Destination "$env:USERPROFILE\.agents\skills\arr-investigation\" -Recurse -Force
```

### Cách C: Cập nhật bản mới (gồm `arr analysis` & `arr-investigation`) cho dự án khác
*(Sau khi bạn đã commit & push thay đổi lên GitHub `phuongsky/ai-agent-router`)*:

```powershell
# 1. Cập nhật bộ Skill mới nhất từ GitHub (chọn 1 trong 2 dòng):
npx skills add phuongsky/ai-agent-router --skill requirement-router arr-investigation -g -y   # Toàn máy (~/.agents/skills/)
npx skills add phuongsky/ai-agent-router --skill requirement-router arr-investigation -y      # Riêng dự án hiện tại (.agents/skills/)

# 2. Cập nhật CLI `arr` (và MCP server `arr-mcp`) toàn cục lên bản mới nhất trên GitHub:
uv tool install --force git+https://github.com/phuongsky/ai-agent-router

# 3. Đứng tại thư mục gốc dự án khác, chạy đồng bộ:
arr governance sync                                      # Cập nhật Governance Packs (_base/.investigation) + AGENTS.md (nếu đã init governance)
arr sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md # (Tùy chọn) Chèn rule `arr analysis` vào thêm CLAUDE.md / GEMINI.md
```
- **Nếu dự án khác chưa từng cài Governance:** thay dòng `arr governance sync` bằng 3 lệnh ở mục 3 bên dưới (`arr register .`, `arr governance init`, `arr governance pack add investigation`).
- **Nếu có dùng MCP trong IDE:** sau bước 2 hãy **Reload / Restart MCP Server** (hoặc mở lại cửa sổ chat IDE) để nhận đủ 13 tool mới (gồm 3 tool `arr_analysis_*`).

*(Nếu chưa cài `arr` toàn cục, ở các ví dụ dưới bạn chỉ cần thay `arr` bằng `uvx --from git+https://github.com/phuongsky/ai-agent-router arr`.)*

---

## 3. Bắt đầu với một dự án trong 2 phút

Mở PowerShell ngay tại thư mục dự án (ví dụ `cd "D:\Hero CRM Update\CRM-english"`):

```powershell
# 1. Đăng ký dự án — công cụ tự quét thư mục và tạo danh sách phân hệ (modules.json)
arr register .

# 2. Khởi tạo nền tảng quản trị quy tắc nghiệp vụ & quy chuẩn AI
arr governance init

# 3. Cài thêm gói Điều tra lỗi có cấu trúc (.investigation) cho tất cả phân hệ
arr governance pack add investigation
```

**Xong!** Từ lúc này, bạn chỉ cần mở khung chat AI trong dự án và nói tự nhiên — AI sẽ tự gọi các lệnh phía sau.

---

## 4. Toàn bộ tính năng & Lệnh thường dùng

### A. Ghi nhận, tìm kiếm & lập kế hoạch yêu cầu
Mọi tài liệu lưu gọn trong thư mục `.requirement-router/requirements/`.

| Muốn làm gì | Lệnh thực hiện | Kết quả |
|---|---|---|
| Xem danh sách phân hệ của dự án | `arr list-modules` | Hiện ID, tên, file lưu và từ khóa của từng phân hệ |
| Quét lại cấu trúc code tìm phân hệ mới | `arr scan` rồi `arr add-modules` | Đề xuất phân hệ mới và nối thêm vào `modules.json` |
| Lưu thủ công một yêu cầu | `arr save --module students --title "Thêm cột ngày sinh" --criteria "Hiển thị dd/MM/yyyy"` | Tạo mã `REQ-STU-0001`, lưu file yêu cầu & tự cập nhật bảng kế hoạch |
| Tìm yêu cầu cũ xem có bị trùng không | `arr search --query "ngày sinh"` | Tìm không phân biệt dấu tiếng Việt và hoa/thường |
| Tạo/cập nhật file yêu cầu & kế hoạch | `arr plan --module students` (hoặc `--all`) | Đảm bảo đủ `<module>-requirement.md` và `...-analysis-plan.md` |
| Cập nhật bảng chỉ mục tổng hợp | `arr index` | Sinh/cập nhật `_index.md` (thống kê) và `_routing-rules.md` |

### B. Chia sẻ cho nhóm & xuất báo cáo
| Muốn làm gì | Lệnh thực hiện | Kết quả |
|---|---|---|
| Kiểm tra file nào chưa commit / trùng mã | `arr sync status` | Báo trạng thái Git của từng file yêu cầu |
| Đồng bộ bản đồ phân hệ cho mọi AI IDE | `arr sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md` | Tự tìm file trong dự án để cập nhật; nếu chưa có thì tự tạo thư mục `.agent/`, `.claude/`, `.gemini/` (kèm link `@...` tương đối) |
| Gom toàn bộ yêu cầu thành 1 file | `arr export --bundle` | Xuất `.requirement-router/export/requirements-bundle.md` để gửi sếp/đọc trên web AI |

### C. Quản trị quy tắc & Gói điều tra (Governance Packs)
Mọi tài liệu nằm trong `.requirement-router/governance/` (gồm `.sleuth/`, `.doc/`, `.dbs/`, `business-rules/`, `.ai/common/`, và `.investigation/`).

| Muốn làm gì | Lệnh thực hiện | Giải thích đơn giản |
|---|---|---|
| Xem trước khi khởi tạo governance | `arr governance init --dry-run` | Chạy thử để xem danh sách file sẽ tạo (không ghi thật) |
| Xem danh sách các gói (packs) | `arr governance pack list` | Xem gói nào có sẵn (`_base`, `investigation`) và đã cài chưa |
| Cài gói điều tra vào dự án | `arr governance pack add investigation` | Tạo bộ phương pháp điều tra và hồ sơ riêng cho từng phân hệ |
| Cập nhật khi dự án có thêm phân hệ mới | `arr governance sync` | Tự tạo thư mục mới, **giữ nguyên 100% file bạn đã tự sửa** (`skipped_modified`) |
| Kiểm tra xem tài liệu có lỗi link không | `arr governance validate` | Kiểm tra mọi phân hệ, liên kết và độ dài file |
| Xem tổng quan quy tắc & các gói đã cài | `arr governance status` | Báo cáo số lượng rule, pack đã cài và số file đã tùy chỉnh |

> **Mẹo an toàn:** Các file bạn tự ghi kiến thức nghiệp vụ (như `domains/students/context.md`) được bảo vệ bằng mã kiểm tra `.arr-lock.json` — lệnh `sync` hay `pack add` chạy lại sẽ không bao giờ ghi đè mất công sức của bạn (chỉ ghi đè nếu bạn chủ động thêm `--force`).

### D. Bộ nhớ Phân tích luồng code dùng chung (`arr analysis`)
Lưu **1 file phân tích chuẩn duy nhất** cho mỗi chủ đề tại `.requirement-router/governance/.doc/modules/<module>/<subject>.md` kèm kiểm tra độ mới (theo Git hash code, SHA-256 file Word/PDF/Excel và TTL link web).

| Muốn làm gì | Lệnh thực hiện | Giải thích đơn giản |
|---|---|---|
| Tìm phân tích có sẵn trước khi đọc code | `arr analysis find --query "luồng menu điểm danh"` | Trả `use_cached` (dùng luôn TL;DR), `update_incremental` (chỉ đọc phần code đổi), hoặc `analyze_new` |
| Kiểm tra phân tích cũ còn mới không | `arr analysis check --subject menu-x-flow` | Báo `fresh` hoặc `stale` kèm danh sách file đã sửa và lệnh `git diff` |
| Lưu / cập nhật phân tích chuẩn | `arr analysis save --module students --subject menu-x-flow --source src/... --body-file note.md` | Cần có mục `## TL;DR` (tối đa 40 dòng); tự cập nhật bảng chỉ mục `_index.md` |
| Liệt kê / tạo lại bảng mục lục | `arr analysis list --check` / `arr analysis index` | Xem tất cả bài phân tích và tình trạng mới/cũ của chúng |

### E. Tiết kiệm Token & Bảo vệ dữ liệu (UTO)
| Muốn làm gì | Lệnh thực hiện | Tác dụng |
|---|---|---|
| Kiểm tra môi trường & công cụ đi kèm | `arr token doctor --workspace .` | Kiểm tra Python, database thống kê, `rtk`, `repomix`, `git` |
| Kiểm toán file quan trọng & file mật | `arr token audit --workspace .` | Liệt kê file cần bảo vệ (`AGENTS.md`, `.resx`, rules) và file mật (`.env`) |
| Xem file nào tốn nhiều token nhất | `arr token inventory --workspace . --top 20` | Xếp hạng file nặng để tránh cho AI đọc nhầm làm tốn quota |
| Ước lượng số token của 1 file / đoạn chữ | `arr token estimate README.md` | Ước tính nhanh số token (`số ký tự / 4`) |
| Nén log lỗi dài trước khi đưa AI đọc | `arr token optimize --file build.log` | Xóa dòng tiến trình lặp, **giữ nguyên 100% dòng ERROR, SQL & stack trace** |
| Tìm nhanh code theo từ khóa | `arr token search --query "StudentService" --workspace .` | Chỉ trả về vài dòng quanh vị trí khớp, bỏ qua file mật & thư mục rác |
| Đọc ghi chú nhớ dự án & xem thống kê | `arr token memory` / `arr token stats` | Tra cứu file JSONL ghi nhớ cục bộ và số token đã tiết kiệm |

### F. Tự động nối MCP cho nhiều AI IDE (Universal Agent Adapter)
Giúp Antigravity, Claude Code và Codex có sẵn 13 tool trực tiếp (`arr_*` và `uto_*`) trong chat mà không phải gõ lệnh nhiều.

```powershell
# Bước 1: Kiểm tra máy đang có IDE nào (Antigravity, Claude Code, Codex)
arr adapter detect

# Bước 2: Sinh 3 file cấu hình mẫu ra %LOCALAPPDATA%\UTO\generated-configs\ (chưa đụng vào IDE)
arr adapter generate

# Bước 3: Chạy thử để xem điều gì sẽ thay đổi (không ghi thật)
arr adapter apply --dry-run

# Bước 4: Áp dụng an toàn cho IDE bạn dùng (bắt buộc có --confirm; tự backup trước khi sửa, bỏ qua nếu đã có)
arr adapter apply --agent antigravity --confirm
arr adapter apply --agent claude-code --workspace . --confirm
arr adapter apply --agent codex --confirm

# (Nếu muốn hoàn tác riêng phần công cụ này tạo, không đụng tới server khác của bạn):
arr adapter rollback --confirm
```
*(Trên Windows có thể dùng wrapper `.\scripts\uto-adapter.ps1 detect | generate | apply -Confirm | rollback -Confirm`, hoặc chạy server MCP trực tiếp bằng `arr-mcp` / `uto-mcp`.)*

---

## 5. Cách dùng trong khung chat AI (không cần nhớ lệnh)

Sau khi chạy mục 3 ở trên, bạn chỉ cần gõ yêu cầu bình thường vào khung chat AI:

- **Ghi yêu cầu mới:**  
  *"Ở danh sách học viên, thêm cột ngày sinh và cho phép lọc theo chi nhánh."*  
  → AI tự phân loại vào `students`, tạo mã `REQ-STU-...` và cập nhật bảng kế hoạch.
- **Kiểm tra yêu cầu cũ:**  
  *"Kiểm tra xem dự án đã có yêu cầu nào về ngày sinh học viên chưa."*
- **Phân tích luồng hoạt động của màn hình / tính năng (tự dùng lại cache nếu đã phân tích):**  
  *"Phân tích luồng code và logic hiển thị dữ liệu của menu điểm danh."*  
  → AI tự tra `arr analysis find` trước: nếu còn mới thì trả lời ngay từ `TL;DR`; nếu code thay đổi thì chỉ đọc phần diff rồi cập nhật 1 file chuẩn trong `.doc/modules/`.
- **Điều tra lỗi nhanh bằng tiền tố rút gọn (không cần nhắc `.investigation/` hay `cases/`):**  
  `arr-investigation/ tại sao tỷ lệ chuyên cần lớp học hiển thị sai ở module classes`  
  *(hoặc `/arr-investigation tại sao tỷ lệ chuyên cần lớp học hiển thị sai ở module classes`)*  
  → Skill tự nạp `.requirement-router/governance/.investigation/`, chạy điều tra chỉ đọc cho module `classes` và tự lưu báo cáo vào `.requirement-router/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`.
- **Tổng hợp file gửi nhóm:**  
  *"Xuất toàn bộ yêu cầu dự án thành 1 file để tôi gửi cho khách hàng."*

---

## 6. Nguyên tắc an toàn bạn luôn yên tâm

1. **Không tự sửa code ứng dụng:** Ghi nhận yêu cầu hay điều tra lỗi đều chạy ở chế độ **chỉ đọc code**; chỉ sửa code khi bạn ra lệnh riêng.
2. **Không tự ý commit hay push Git:** Mọi thay đổi đều nằm dạng file chữ trên máy bạn; bạn toàn quyền kiểm soát việc đưa lên Git.
3. **Không làm mất cấu hình/tài liệu tự viết:** Mọi thao tác ghi đè cấu hình IDE đều backup trước (`.uto-backup`), cho chạy thử `--dry-run`, có `rollback`, và bảo vệ file bạn đã sửa bằng `.arr-lock.json`.
4. **Bảo mật dữ liệu:** Bỏ qua tự động các file `.env`, key, mật khẩu; không gửi code hay dữ liệu dự án ra máy chủ lạ.
