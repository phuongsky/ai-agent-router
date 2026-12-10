# Business Rules Index — Chỉ Mục Quy Tắc Nghiệp Vụ

> Tài liệu chỉ mục tập trung cho toàn bộ quy tắc nghiệp vụ (Business Rules) của hệ thống CRM.  
> Được đồng bộ và cập nhật theo tiêu chuẩn quản trị BRG 1.0 tại [`GOVERNANCE.md`](GOVERNANCE.md).  
> Danh mục chuẩn máy đọc và người đọc: [`RULE-INDEX.md`](RULE-INDEX.md).

---

## Danh Sách Quy Tắc Nghiệp Vụ

| Mã Quy Tắc | Tên Quy Tắc | Module | Độ Ưu Tiên | Mức Bảo Vệ | Trạng Thái | Định Nghĩa Chuẩn |
|---|---|:---:|:---:|:---:|:---:|---|
| **BR-FIN-001** | Điều kiện hợp lệ để tạo Phiếu cọc và Phiếu thu học phí | Finance | Critical | STRICT | Active | [`rules/finance/BR-FIN-001/`](rules/finance/BR-FIN-001/rule.md) |
| **BR-STU-001** | Bảo toàn lịch sử phân công nhân viên Sale | Students | Critical | STRICT | Active | [`rules/students/BR-STU-001/`](rules/students/BR-STU-001/rule.md) |
| **BR-STU-002** | Khởi tạo dữ liệu học viên, ma trận xử lý trùng lặp và phân bổ Data | Students | Critical | STRICT | Active | [`rules/students/BR-STU-002/`](rules/students/BR-STU-002/rule.md) |
| **BR-CORE-001** | Nguyên tắc bất biến phân quyền vai trò người dùng (RBAC) | Platform | Critical | STRICT | Active | [`rules/core/BR-CORE-001/`](rules/core/BR-CORE-001/rule.md) |
| **BR-SAL-001** | Quy tắc bất biến ghi nhận doanh số và chuyển giao Lead | Sales | High | STRICT | Active | [`rules/sales/BR-SAL-001/`](rules/sales/BR-SAL-001/rule.md) |

---

## Cấu Trúc Phân Hệ Quy Tắc Chuẩn (BRG 1.0)

- **`rules/core/`**: Các quy tắc dùng chung toàn hệ thống
- **`rules/students/`**: Quy tắc nghiệp vụ phân hệ Quản lý học viên
- **`rules/sales/`**: Quy tắc nghiệp vụ phân hệ Bán hàng / Tư vấn
- **`rules/finance/`**: Quy tắc nghiệp vụ phân hệ Tài chính / Thu chi / Học phí
- **`rules/teachers/`**: Quy tắc nghiệp vụ phân hệ Giáo viên / Đào tạo
- **`rules/employees/`**: Quy tắc nghiệp vụ phân hệ Nhân sự / Phân quyền
- **`rules/reports/`**: Quy tắc nghiệp vụ phân hệ Báo cáo
- **`changelog/`**: Lịch sử thay đổi và phiên bản quy tắc nghiệp vụ
