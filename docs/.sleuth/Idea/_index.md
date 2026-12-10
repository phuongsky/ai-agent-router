# AI Requirement Router — Bảng Chỉ Mục Tổng Hợp (Master Index)

> **Tài liệu chỉ mục:** Docs/.requirement/_index.md  
> **Cập nhật lần cuối:** 2026-11-19  
> **Tự động đồng bộ bởi:** tools/req-router.ps1 / tools/req_router.py  

---

## 1. Thống Kê Tổng Quan Hệ Thống

| Chỉ Số | Số Lượng | Ghi Chú |
|---|:---:|---|
| **Tổng số Module nghiệp vụ** | **10** | students, teachers, classes, sales, finance, reports, system, permissions, documentation, account |
| **Tổng số Yêu cầu (Requirements)** | **57** | Toàn bộ các module |
| **Chờ xử lý (Pending)** | **3** | Yêu cầu mới ghi nhận |
| **Đang thực hiện (In Progress)** | **0** | Đang trong phiên làm việc |
| **Đã hoàn thành (Completed)** | **54** | Đã triển khai và test xong |

---

## 2. Bảng Theo Dõi Chi Tiết Từng Module

| Module | Tiền tố | Đường dẫn file lưu trữ | Pending | In Progress | Completed | Tổng REQ | Trạng thái Module |
|---|:---:|---|:---:|:---:|:---:|:---:|:---:|
| **students** | `STU` | [`students/student-requirement.md`](students/student-requirement.md) | 0 | 0 | 19 | 19 | 🟢 Hoạt động |
| **teachers** | `TEA` | [`teachers/teacher-requirement.md`](teachers/teacher-requirement.md) | 1 | 0 | 11 | 12 | 🟢 Hoạt động |
| **classes** | `CLS` | [`classes/class-requirement.md`](classes/class-requirement.md) | 0 | 0 | 7 | 7 | 🟢 Hoạt động |
| **sales** | `SAL` | [`sales/sales-requirement.md`](sales/sales-requirement.md) | 0 | 0 | 0 | 0 | 🟢 Hoạt động |
| **finance** | `FIN` | [`finance/finance-requirement.md`](finance/finance-requirement.md) | 2 | 0 | 13 | 15 | 🟢 Hoạt động |
| **reports** | `REP` | [`reports/report-requirement.md`](reports/report-requirement.md) | 0 | 0 | 0 | 0 | 🟢 Hoạt động |
| **system** | `SYS` | [`system/system-requirement.md`](system/system-requirement.md) | 0 | 0 | 0 | 0 | 🟢 Hoạt động |
| **permissions** | `PER` | [`permissions/permission-requirement.md`](permissions/permission-requirement.md) | 0 | 0 | 0 | 0 | 🟢 Hoạt động |
| **documentation** | `DOC` | [`documentation/documentation-requirement.md`](documentation/documentation-requirement.md) | 0 | 0 | 0 | 0 | 🟢 Hoạt động |
| **account** | `ACC` | [`account/account-requirement.md`](account/account-requirement.md) | 0 | 0 | 3 | 3 | 🟢 Hoạt động |

---

## 3. Lịch Sử Yêu Cầu Gần Nhất (Recent Requirements)

| Mã REQ | Tiêu đề | Module | Ngày ghi nhận | Trạng thái | Chi tiết |
|---|---|:---:|:---:|:---:|---|
| **REQ-TEA-014** | Bổ sung liên kết một chạm từ Bảng tổng hợp sang Bảng kê chi tiết từng ca dạy (/Teachers/ParttimePayrollSummary) | `teachers` | 2026-11-25 | ✅ `Completed` | [REQ-TEA-014](teachers/teacher-requirement.md) |
| **REQ-TEA-013** | Bổ sung endpoint backend xuất file Excel chuẩn (.xlsx) sử dụng thư viện EPPlus cho Bảng tổng hợp lương giáo viên trong tháng (/Teachers/ParttimePayrollSummary) | `teachers` | 2026-11-25 | ✅ `Completed` | [REQ-TEA-013](teachers/teacher-requirement.md) |
| **REQ-TEA-012** | Đóng gói truy vấn tổng hợp lương tháng thành Stored Procedure sp_GetShiftPayrollSummary (/Teachers/ParttimePayrollSummary) | `teachers` | 2026-11-25 | ✅ `Completed` | [REQ-TEA-012](teachers/teacher-requirement.md) |
| **REQ-TEA-011** | Đồng bộ logic tính toán và hiển thị cho Bảng Tổng hợp lương giáo viên trong tháng (/Teachers/ParttimePayrollSummary) | `teachers` | 2026-11-25 | ✅ `Completed` | [REQ-TEA-011](teachers/teacher-requirement.md) |
| **REQ-TEA-010** | Tối ưu vị trí hiển thị ô chọn Giáo viên cạnh nút Tìm kiếm và lọc danh sách Giáo viên theo từ khóa Lớp/GV (/Teachers/ParttimePayrollDetails) | `teachers` | 2026-11-25 | ✅ `Completed` | [REQ-TEA-010](teachers/teacher-requirement.md) |
| **REQ-TEA-009** | Bổ sung và chuyển đổi sang Stored Procedure sp_GetShiftTeacherPayrollDetails cho Bảng kê chi tiết từng ca dạy (/Teachers/ParttimePayrollDetails) | `teachers` | 2026-11-25 | ✅ `Completed` | [REQ-TEA-009](teachers/teacher-requirement.md) |
| **REQ-TEA-008** | Bổ sung endpoint backend xuất file Excel chuẩn (.xlsx) sử dụng thư viện EPPlus cho Bảng kê chi tiết từng ca dạy (/Teachers/ParttimePayrollDetails) | `teachers` | 2026-11-25 | ✅ `Completed` | [REQ-TEA-008](teachers/teacher-requirement.md) |
| **REQ-TEA-007** | Mở rộng hiển thị và tính thù lao thông minh cho giáo viên và ca dạy tại Bảng kê chi tiết từng ca dạy (/Teachers/ParttimePayrollDetails) | `teachers` | 2026-11-25 | ✅ `Completed` | [REQ-TEA-007](teachers/teacher-requirement.md) |
| **REQ-PRO-010** | Bổ sung tùy chọn 'Bổ sung lịch quá khứ' cho phép chọn và xếp ca làm việc trong quá khứ tại /WorkSchedule/ArrangeShifts | `proposal-task` | 2026-11-25 | ✅ `Completed` | [REQ-PRO-010](proposal-task/proposal-task-requirement.md) |
| **REQ-PRO-009** | Bổ sung ô lọc tìm kiếm nhân viên theo tên/phone/email kèm debounce 3s tại Xếp ca làm việc (/WorkSchedule/ArrangeShifts) | `proposal-task` | 2026-11-25 | ✅ `Completed` | [REQ-PRO-009](proposal-task/proposal-task-requirement.md) |
| **REQ-PRO-008** | Hiển thị phone và email kèm theo tên nhân viên và lọc isActive = 1 tại Xếp ca làm việc (/WorkSchedule/ArrangeShifts) | `proposal-task` | 2026-11-25 | ✅ `Completed` | [REQ-PRO-008](proposal-task/proposal-task-requirement.md) |
| **REQ-PRO-007** | Hiển thị danh sách ca làm việc theo chi nhánh đã chọn tại Xếp ca làm việc (/WorkSchedule/ArrangeShifts) | `proposal-task` | 2026-11-25 | ✅ `Completed` | [REQ-PRO-007](proposal-task/proposal-task-requirement.md) |
| **REQ-PRO-006** | Hiển thị thời gian ca làm việc trong danh sách chọn ca tại Xếp ca làm việc (/WorkSchedule/ArrangeShifts) | `proposal-task` | 2026-11-25 | ✅ `Completed` | [REQ-PRO-006](proposal-task/proposal-task-requirement.md) |
| **REQ-PRO-005** | Hiển thị số lượng bản ghi (màu đỏ) bên phải text tên submenu 'Phê duyệt sự kiện' trong menu 'Sự kiện' | `proposal-task` | 2026-11-25 | ✅ `Completed` | [REQ-PRO-005](proposal-task/proposal-task-requirement.md) |
| **REQ-PRO-004** | Hiển thị số lượng bản ghi (màu đỏ) bên phải text tên submenu 'Danh sách sự kiện' trong menu 'Sự kiện' | `proposal-task` | 2026-11-25 | ✅ `Completed` | [REQ-PRO-004](proposal-task/proposal-task-requirement.md) |
| **REQ-STU-019** | Chuẩn hóa Business Rule khởi tạo Data học viên, ma trận xử lý trùng lặp và phân bổ Data (BR-STU-002) | `students` | 2026-11-19 | ✅ `Completed` | [REQ-STU-019](students/student-requirement.md) |
| **REQ-STU-018** | Cho phép tài khoản vai trò Training tạo phiếu cọc & phiếu thu học phí thông thường và bổ sung trạng thái Học thử | `students` | 2026-11-19 | ✅ `Completed` | [REQ-STU-018](students/student-requirement.md) |
| **REQ-IDE-003** | Nghiên cứu Codebase & Chuẩn hóa Business Rule: Điều kiện tạo Phiếu cọc và Phiếu thu học phí (BR-FIN-001) | `idea/finance` | 2026-11-19 | ✅ `Completed` | [REQ-IDE-003](idea/idea.md) |
| **REQ-ACC-003** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Thời gian sử dụng CRM | `account` | 2026-11-19 | ✅ `Completed` | [REQ-ACC-003](account/account-requirement.md) |
| **REQ-ACC-002** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Lịch sử phê duyệt | `account` | 2026-11-19 | ✅ `Completed` | [REQ-ACC-002](account/account-requirement.md) |
| **REQ-ACC-001** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Danh sách tài khoản | `account` | 2026-11-19 | ✅ `Completed` | [REQ-ACC-001](account/account-requirement.md) |
| **REQ-FIN-015** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Danh sách đơn ấn phẩm | `finance` | 2026-11-19 | ✅ `Completed` | [REQ-FIN-015](finance/finance-requirement.md) |
| **REQ-FIN-014** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Danh sách nợ học phí | `finance` | 2026-11-19 | ✅ `Completed` | [REQ-FIN-014](finance/finance-requirement.md) |
| **REQ-FIN-013** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Danh sách rút học phí | `finance` | 2026-11-19 | ✅ `Completed` | [REQ-FIN-013](finance/finance-requirement.md) |
| **REQ-FIN-012** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Danh sách phiếu cọc | `finance` | 2026-11-19 | ✅ `Completed` | [REQ-FIN-012](finance/finance-requirement.md) |
| **REQ-FIN-011** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Danh sách phiếu thu | `finance` | 2026-11-19 | ✅ `Completed` | [REQ-FIN-011](finance/finance-requirement.md) |
| **REQ-TEA-006** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Bảng kê chi tiết từng ca dạy | `teachers` | 2026-11-19 | ✅ `Completed` | [REQ-TEA-006](teachers/teacher-requirement.md) |
| **REQ-CLS-007** | Cho phép tất cả vai trò hiển thị danh sách lớp học chờ phê duyệt tại tab pending | `classes` | 2026-11-18 | ✅ `Completed` | [REQ-CLS-007](classes/class-requirement.md) |
| **REQ-TEA-005** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Báo cáo tiến độ lớp | `teachers` | 2026-11-18 | ✅ `Completed` | [REQ-TEA-005](teachers/teacher-requirement.md) |
| **REQ-TEA-004** | Xử lý ngoại lệ ràng buộc dữ liệu liên kết và hiển thị Toast khi xóa giáo viên | `teachers` | 2026-11-18 | ✅ `Completed` | [REQ-TEA-004](teachers/teacher-requirement.md) |
| **REQ-TEA-003** | Cố định thead và thanh trượt ngang phụ .table-top-scrollbar cho Danh sách lịch dạy học | `teachers` | 2026-11-18 | ✅ `Completed` | [REQ-TEA-003](teachers/teacher-requirement.md) |
| **REQ-TEA-002** | Thay thế Năm sinh thành Ngày tháng năm sinh khi thêm giáo viên | `teachers` | 2026-11-18 | ✅ `Completed` | [REQ-TEA-002](teachers/teacher-requirement.md) |
| **REQ-FIN-010** | Bỏ chặn quyền tạo phiếu cho tài khoản có quyền students-search-all hoặc sales-nationwide trong modal Tạo phiếu | `finance` | 2026-11-10 | ✅ `Completed` | [REQ-FIN-010](finance/finance-requirement.md) |
| **REQ-FIN-009** | Hiển thị thêm trạng thái học viên trong danh sách kết quả tìm kiếm theo SĐT ở modal Tạo phiếu | `finance` | 2026-11-10 | ✅ `Completed` | [REQ-FIN-009](finance/finance-requirement.md) |
| **REQ-FIN-008** | Thêm tùy chọn tìm kiếm học viên theo Số điện thoại trong modal Tạo phiếu thu học phí | `finance` | 2026-11-10 | ✅ `Completed` | [REQ-FIN-008](finance/finance-requirement.md) |
| **REQ-FIN-007** | Thêm Tài khoản nhân viên chốt đơn hưởng thụ hoa hồng và tính tỷ lệ hoa hồng dòng tiền | `finance` | 2026-11-09 | ⏳ `Pending` | [REQ-FIN-007](finance/finance-requirement.md) |
| **REQ-FIN-006** | Hiển thị thêm email của Tài khoản Quản lý và Tài khoản duyệt BM trong modal xác nhận | `finance` | 2026-11-09 | ⏳ `Pending` | [REQ-FIN-006](finance/finance-requirement.md) |

---

## 4. Tài Liệu Hướng Dẫn & Cấu Hình

- 📖 [Ý tưởng ban đầu (Idea)](idea/idea.md)
- 📊 [Phân tích khảo sát & Bối cảnh](idea/analising-idea.md)
- 🗺️ [Kế hoạch triển khai kiến trúc](idea/plan-idea.md)
- 🧭 [Từ điển quy tắc định tuyến (_routing-rules.md)](_routing-rules.md)
- 🤖 [Hướng dẫn điều hành AI Agent (.agents/requirement-router.md)](../../.agents/requirement-router.md)
