# Business Rule Master Index — Danh Mục Tra Cứu Quy Tắc Nghiệp Vụ

> **Hệ thống Quản trị Quy tắc Nghiệp vụ CRM (BRG 1.0)**  
> Cập nhật lần cuối: 2026-11-19 | Quản trị: `Data/Docs/business-rules/GOVERNANCE.md`

---

## 1. Bảng Danh Mục Quy Tắc Toàn Hệ Thống

| Mã Rule | Tên Quy Tắc Nghiệp Vụ | Phân Hệ (Domain) | Phân Loại | Độ Ưu Tiên | Mức Bảo Vệ | Trạng Thái | Đặc Tả Kỹ Thuật | Sơ Đồ Trực Quan |
|---|---|:---:|:---:|:---:|:---:|:---:|---|---|
| **BR-FIN-001** | Điều kiện hợp lệ để tạo Phiếu cọc và Phiếu thu học phí | Finance | CORE | CRITICAL | STRICT | `ACTIVE` | [`rule.md`](rules/finance/BR-FIN-001/rule.md) | [📊 Sơ đồ Mermaid](rules/finance/BR-FIN-001/rule-visual-guide.md) |
| **BR-STU-001** | Bảo toàn lịch sử phân công nhân viên Sale phụ trách học viên | Students | CORE | CRITICAL | STRICT | `ACTIVE` | [`rule.md`](rules/students/BR-STU-001/rule.md) | [📊 Sơ đồ Mermaid](rules/students/BR-STU-001/rule-visual-guide.md) |
| **BR-STU-002** | Khởi tạo dữ liệu học viên, ma trận xử lý trùng lặp và phân bổ Data | Students | CORE | CRITICAL | STRICT | `ACTIVE` | [`rule.md`](rules/students/BR-STU-002/rule.md) | [📊 Sơ đồ Mermaid](rules/students/BR-STU-002/rule-visual-guide.md) |
| **BR-CORE-001** | Nguyên tắc bất biến phân quyền vai trò người dùng (RBAC) | Platform | CORE | CRITICAL | STRICT | `ACTIVE` | [`rule.md`](rules/core/BR-CORE-001/rule.md) | [📊 Sơ đồ Mermaid](rules/core/BR-CORE-001/rule-visual-guide.md) |
| **BR-SAL-001** | Quy tắc bất biến ghi nhận doanh số và chuyển giao Lead | Sales | CORE | HIGH | STRICT | `ACTIVE` | [`rule.md`](rules/sales/BR-SAL-001/rule.md) | [📊 Sơ đồ Mermaid](rules/sales/BR-SAL-001/rule-visual-guide.md) |

---

## 2. Thống Kê Phân Hệ & Độ Phủ

- **Tổng số quy tắc đã ban hành:** 5 quy tắc
- **Số quy tắc mức STRICT (Bảo vệ tuyệt đối):** 5 (100%)
- **Số quy tắc đã có kiểm thử hoặc kế hoạch kiểm thử:** 5 (100%)

---

## 3. Phân Nhóm Thư Mục Lưu Trữ

- [`rules/core/`](rules/core/): Các quy tắc cấp Platform dùng chung toàn bộ CRM.
- [`rules/students/`](rules/students/): Quy tắc quản lý học viên, trạng thái, phân công, chuyển chi nhánh.
- [`rules/sales/`](rules/sales/): Quy tắc quản lý khách hàng tiềm năng, cơ hội, doanh số tư vấn.
- [`rules/finance/`](rules/finance/): Quy tắc phiếu cọc, phiếu thu, phiếu chi, tái phí, hoa hồng.
- [`rules/teachers/`](rules/teachers/): Quy tắc xếp lớp, chấm công giảng dạy, tính lương giờ dạy.
- [`rules/employees/`](rules/employees/): Quy tắc quản trị tài khoản, nhân sự và phân quyền.
- [`rules/reports/`](rules/reports/): Quy tắc tính toán số liệu và xuất báo cáo quản trị.
