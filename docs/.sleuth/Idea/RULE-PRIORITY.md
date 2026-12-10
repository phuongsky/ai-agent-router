# RULE PRIORITY & CONFLICT RESOLUTION
## Thứ Tự Ưu Tiên & Cơ Chế Giải Quyết Xung Đột Quy Tắc Nghiệp Vụ — BRG 1.0

> **Phạm vi:** Toàn bộ hệ thống CRM Platform  
> **Tài liệu tham chiếu:** [`GOVERNANCE.md`](GOVERNANCE.md)

---

## 1. Bốn Cấp Độ Ưu Tiên Quy Tắc (Hierarchy Levels)

Khi có sự giao thoa hoặc mâu thuẫn giữa các quy định, hệ thống áp dụng thứ tự ưu tiên nghiêm ngặt từ cao xuống thấp:

```
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 1: PLATFORM CORE RULE (Quy tắc cốt lõi toàn Platform) │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 2: PLATFORM TECHNICAL RULE (Tiêu chuẩn kỹ thuật chung)│
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 3: MODULE BUSINESS RULE (Quy tắc từng Module)         │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 4: MODULE CONFIGURATION (Tham số cấu hình nội bộ)     │
└─────────────────────────────────────────────────────────────┘
```

### Chi Tiết Từng Cấp Độ:
1. **LEVEL 1 – PLATFORM CORE RULE:**
   - Các quy tắc bảo toàn dữ liệu sống còn, chu trình phân quyền RBAC và an toàn giao dịch tài chính.
   - *Ví dụ:* `BR-CORE-001` (Không ai được vượt quyền phân quyền), `BR-STU-001` (Không được xóa lịch sử phân công Sale).
2. **LEVEL 2 – PLATFORM TECHNICAL RULE:**
   - Tiêu chuẩn cấu trúc Clean Code, UTF-8 Encoding, Database Transaction, quy chuẩn Vertical Slice.
3. **LEVEL 3 – MODULE BUSINESS RULE:**
   - Các quy trình nghiệp vụ nội bộ của một module cụ thể (học thử, chuyển lớp, tạo đơn hàng).
4. **LEVEL 4 – MODULE CONFIGURATION:**
   - Các tham số linh hoạt có thể thay đổi trong file config hoặc database (thời hạn bảo lưu, số ngày nhắc nợ).

---

## 2. Nguyên Tắc Giải Quyết Xung Đột (Conflict Resolution)

1. **Module Rule không bao giờ được ghi đè Platform Rule:**
   - Nếu Module Students muốn tối ưu hiệu năng bằng cách bỏ qua việc ghi bảng lịch sử phân công, Module này đang vi phạm `BR-STU-001` (Platform Core). Thay đổi này sẽ bị **CHẶN HOÀN TOÀN**.
2. **Không tự ý chọn quy tắc để bỏ qua:**
   - Nếu phát hiện hai quy tắc mâu thuẫn lẫn nhau, lập trình viên và AI Agent **tuyệt đối không được tự ý chọn một bên**.
   - Bắt buộc phải phát sinh báo cáo `RULE_CONFLICT` và gửi tới Architecture Owner / Business Owner để làm rõ.
3. **Quy tắc mới không được làm suy giảm bảo mật hay toàn vẹn dữ liệu:**
   - Mọi đề xuất nới lỏng quy tắc phải có đánh giá rủi ro an toàn thông tin và tài chính.

