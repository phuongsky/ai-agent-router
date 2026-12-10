# AI Requirement Router (`arr`)

> Lưu yêu cầu nghiệp vụ, quy tắc và kết quả phân tích **một lần**, để mọi AI agent (Claude Code, Codex, Antigravity, Cursor…) tái sử dụng thay vì đọc lại cả codebase — **ít token hơn, ít file báo cáo trùng lặp hơn**.

IDE-agnostic · Local-first (không gọi LLM, không gửi dữ liệu ra ngoài) · Git-first · CLI JSON + Agent Skill + MCP tuỳ chọn

[Bắt đầu nhanh](#bắt-đầu-nhanh) · [Lệnh](#lệnh-chính) · [Cách hoạt động](#cách-hoạt-động) · [Bảo mật](#bảo-mật) · [Tài liệu](#tài-liệu) · [Đóng góp](#đóng-góp)

---

## Bắt đầu nhanh

Yêu cầu: Python 3.11+ hoặc [`uv`](https://docs.astral.sh/uv/), Git. Hỗ trợ Windows, macOS, Linux.

```bash
# 1. Cài Skill cho project hiện tại (thêm -g để cài toàn cục)
npx skills add phuongsky/ai-agent-router --skill requirement-router arr-investigation -y

# 2. Chạy arr không cần clone
uvx --from git+https://github.com/phuongsky/ai-agent-router arr --help

# 3. Đăng ký project (tự quét và đề xuất module)
arr register . --json

# 4. Lưu một yêu cầu
arr save --module students --title "Add birth-date column" --type ui \
  --criteria "Column visible" --json
```

> Dùng `uvx --from git+https://github.com/phuongsky/ai-agent-router` làm tiền tố nếu chưa cài `arr`.
> Mọi lệnh trả về đúng một JSON: `{"success": true, "data": {...}, "error": null}`, lỗi thì `exit 1` kèm `error.code`.

## Lệnh chính

| Nhóm | Lệnh | Mục đích |
| --- | --- | --- |
| Dự án | `register`, `list-projects`, `list-modules`, `scan`, `add-modules` | Đăng ký project, quản lý module |
| Yêu cầu | `classify`, `save`, `search`, `export` | Phân loại, lưu (kiểm tra trùng), tìm, xuất bundle |
| Đồng bộ | `sync status`, `sync context` | Trạng thái chia sẻ qua Git; cập nhật AGENTS.md / CLAUDE.md / GEMINI.md |
| Governance | `governance init`, `pack list/add`, `sync`, `validate`, `status` | Bộ quy tắc nghiệp vụ và Pack (vd. `investigation`) |
| Phân tích | `analysis find`, `check`, `save` | Cache phân tích: **mỗi chủ đề một file chuẩn**, kiểm tra độ mới theo Git/hash/TTL |
| Token (UTO) | `token estimate`, `optimize`, `search`, `memory`, `stats`, `inventory`, `audit`, `doctor` | Ước lượng, nén log, tìm ngữ cảnh, thống kê |
| Adapter | `adapter detect`, `generate`, `apply`, `rollback`, `status` | Cấu hình MCP cho IDE (mặc định `--dry-run`, ghi cần `--confirm`) |

Danh sách đầy đủ và tuỳ chọn: [docs/cli-reference.md](docs/cli-reference.md) hoặc `arr <lệnh> --help`.

## Cách hoạt động

```text
Chat ─► Agent (hiểu ngữ nghĩa) ─► Skill/AGENTS.md ─► arr (CLI JSON hoặc MCP)
                                                     │
                      ┌──────────────────────────────┴───────────────┐
                      ▼ Chia sẻ qua Git (commit)                     ▼ Cục bộ (git-ignore)
        .requirement-router/modules.json                .requirement-router/stats/, *.arr-tmp
        .requirement-router/requirements/<module>/      ~/…/UTO (SQLite, memory)
        .requirement-router/governance/ (+ .doc/ cache phân tích)
```

- Agent hiểu yêu cầu; `arr` chỉ **xác thực module, chống trùng, ghi file an toàn**.
- Trước khi phân tích, agent chạy `arr analysis find`: có kết quả còn mới thì dùng lại, không tạo `report.md` mới cho mỗi khung chat.
- Nguồn mã được tham chiếu bằng Git (commit/blob), tài liệu `.docx/.pdf` bằng hash, liên kết web bằng TTL — **không sao chép nội dung**.

## Ví dụ: tránh phân tích lặp

```bash
arr analysis find --query "menu X display flow" --json   # đã có? → use_cached
arr analysis check --subject menu-x-display --json       # còn mới? → use_cached / update_incremental
arr analysis save  --module menu --subject menu-x-display ... --json   # chỉ khi cần
```

## Bảo mật

- Không gọi LLM ngoài, không gửi dữ liệu qua mạng (phân tích URL là tuỳ chọn, mặc định tắt).
- Đường dẫn được kiểm tra (`UNSAFE_PATH`); adapter luôn backup và có `rollback`.
- `arr token search` chỉ tìm trong workspace được phép và bỏ qua tệp bí mật; đặt `UTO_WORKSPACES` để mở rộng có chủ đích.
- Báo lỗi bảo mật: xem [SECURITY.md](SECURITY.md).

## Tài liệu

| Chủ đề | Tệp |
| --- | --- |
| Hướng dẫn sử dụng chi tiết | [docs/usage.md](docs/usage.md) |
| Tham chiếu lệnh CLI | [docs/cli-reference.md](docs/cli-reference.md) |
| Governance Pack & Investigation | [docs/governance.md](docs/governance.md) |
| Cache phân tích | [docs/analysis-cache.md](docs/analysis-cache.md) |
| UTO (tối ưu token) | [docs/token-optimizer.md](docs/token-optimizer.md) |
| Adapter cho IDE | [docs/adapters.md](docs/adapters.md) |
| Lịch sử thay đổi | [CHANGELOG.md](CHANGELOG.md) |

## Đóng góp

```bash
pip install -e ".[dev]"
pytest && ruff check . && mypy src
```

Xem [CONTRIBUTING.md](CONTRIBUTING.md). Giấy phép: Apache-2.0.
