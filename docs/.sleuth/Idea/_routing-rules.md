# AI Requirement Router — Từ Điển Quy Tắc Định Tuyến & Phân Loại

> **Tài liệu cấu hình:** `Docs/.requirement/_routing-rules.md`  
> **Phiên bản:** 1.0  
> **Cập nhật:** 2026-11-06  
> **Mục đích:** Cung cấp từ điển thực thể (Entity Dictionary), từ khóa nhận diện tiếng Việt / tiếng Anh và quy tắc phân loại 4 chiều (*Entity, Module, Feature, Type*) để AI Agent tự động định tuyến yêu cầu người dùng vào đúng file lưu trữ.

---

## 1. Nguyên Tắc Phân Loại 4 Chiều (Classification Dimensions)

Khi người dùng chat một yêu cầu phát triển, Agent cần trích xuất 4 trường thông tin:

1. **Entity (Thực thể kinh doanh):** Đối tượng dữ liệu trọng tâm chịu tác động (ví dụ: `Student`, `Teacher`, `Class`, `PaymentReceipt`, `Report`, `SystemSetting`).
2. **Module (Phân hệ chức năng):** Module đích sở hữu tính năng hoặc màn hình tương tác.
3. **Feature (Chức năng cụ thể):** Tính năng cụ thể thuộc module (ví dụ: `StudentList`, `BulkShare`, `CreateTeacher`, `TeachingHoursReport`, `AutoMailSettings`).
4. **Requirement Type (Loại yêu cầu):**
   - `UI`: Thay đổi giao diện, thêm cột, nút bấm, modal, responsive, cố định thead.
   - `BusinessLogic`: Thay đổi quy tắc tính toán, luồng phê duyệt, chuyển trạng thái, validation.
   - `Database`: Bổ sung trường dữ liệu, quan hệ bảng, đánh chỉ mục (index), migration.
   - `Permission`: Phân quyền vai trò (Role), quyền chi nhánh, menu truy cập.
   - `Integration`: Tích hợp dịch vụ ngoài (SMS, tổng đài thoại, SMTP, cổng thanh toán).

---

## 2. Bảng Ánh Xạ Module & Từ Điển Nhận Diện (Routing Dictionary)

| Module | Tiền tố ID | Thư mục & File đích | Thực thể (Entities) | Từ khóa nhận diện tiếng Việt & tiếng Anh |
|---|---|---|---|---|
| **students** | `STU` | `students/student-requirement.md` | Student, Parent, HocVien, Family, StudentAllocation, StudentNote | học viên, học sinh, phụ huynh, sđt bố, sđt mẹ, thông tin học viên, chia sẻ học viên, phân bổ học viên, nhóm học viên, sinh viên, data học viên, import excel học viên, student, students, parent |
| **teachers** | `TEA` | `teachers/teacher-requirement.md` | Teacher, GiaoVien, GiangVien, TroGiang, TeacherContract | giáo viên, giảng viên, trợ giảng, hồ sơ giáo viên, hợp đồng giáo viên, phân công giảng dạy, giờ dạy giáo viên, teacher, teachers, tutor |
| **classes** | `CLS` | `classes/class-requirement.md` | Class, LopHoc, CaHoc, Schedule, Attendance, StudyMode | lớp học, ca học, lịch học, thời khóa biểu, xếp lớp, chuyển lớp, sĩ số, điểm danh, buổi học, hình thức học, class, classes, schedule, attendance |
| **sales** | `SAL` | `sales/sales-requirement.md` | Customer, Lead, SaleUser, Checkin, SaleGroup | khách hàng, data sale, nhận data, khách hàng tiềm năng, tư vấn, telesale, gọi điện, checkin, chăm sóc khách hàng, lead, customer, customers, sale |
| **finance** | `FIN` | `finance/finance-requirement.md` | PaymentReceipt, DepositReceipt, Invoice, FinancialTransaction, Debt | học phí, phiếu thu, phiếu chi, đặt cọc, hoàn phí, chuyển cọc, hóa đơn, công nợ, giao dịch tài chính, số tiền đã nộp, payment, receipt, invoice, tuition, fee, refund |
| **reports** | `REP` | `reports/report-requirement.md` | Report, BaoCao, Statistic, Dashboard | báo cáo, thống kê, báo cáo doanh thu, báo cáo giờ dạy, thống kê học phí, báo cáo vi phạm, biểu đồ doanh thu, xuất excel báo cáo, report, reports, dashboard, statistic |
| **system** | `SYS` | `system/system-requirement.md` | SystemSetting, AutoMail, BackgroundService, Config | hệ thống, cài đặt hệ thống, tự động gửi mail, thông báo tự động, cấu hình email, background service, dịch vụ tự động, lịch gửi, system, settings, configuration, auto-mail |
| **permissions** | `PER` | `permissions/permission-requirement.md` | Role, ApplicationUser, Permission, BranchPermission, Menu | phân quyền, vai trò, tài khoản nhân viên, đổi mật khẩu, quyền chi nhánh, quản trị người dùng, menu chức năng, role, permission, user management, account |
| **documentation** | `DOC` | `documentation/documentation-requirement.md` | EssentialDocument, VanBan, DocumentDetail, Attachment | văn bản, thông báo quan trọng, công văn, tài liệu trung tâm, tài liệu đính kèm, document, documentation, essential document |

---

## 3. Quy Tắc Giải Quyết Xung Đột & Đa Module (Cross-cutting Rules)

1. **Ưu tiên Entity chính (Primary Entity Priority):**
   - Nếu câu lệnh có nhiều từ khóa thuộc các module khác nhau, module nào là **nơi thực hiện giao diện hoặc quản lý dữ liệu chính** sẽ được chọn làm Primary Module.
   - *Ví dụ 1:* *"Danh sách học viên: hãy thêm cột giáo viên phụ trách"* $\rightarrow$ Primary Module: `students` (file: `students/student-requirement.md`), Related Modules: `teachers`.
   - *Ví dụ 2:* *"Báo cáo giờ dạy: thêm bộ lọc theo học viên"* $\rightarrow$ Primary Module: `reports` (file: `reports/report-requirement.md`), Related Modules: `students`, `teachers`.

2. **Yêu cầu Báo cáo luôn ưu tiên `reports`:**
   - Mọi yêu cầu bắt đầu bằng từ khóa *"Báo cáo..."*, *"Thống kê..."*, *"Biểu đồ..."* hoặc nằm trên các màn hình Report (`/TeacherReport`, `/StudentDebtReport`, `/RevenueReport`,...) đều thuộc module `reports`.

3. **Yêu cầu Cài đặt & Tự động gửi mail luôn thuộc `system`:**
   - Mọi yêu cầu liên quan đến cấu hình hệ thống (`/SystemSettings`), Cron Job, Mail Service tự động đều thuộc module `system`.

4. **Yêu cầu phân quyền / vai trò luôn thuộc `permissions`:**
   - Mọi yêu cầu liên quan đến cấp quyền xem, sửa, xóa, phân quyền theo chi nhánh (`RoleBranchPermissions`) đều thuộc module `permissions`.

5. **Ngưỡng tin cậy (Confidence Threshold):**
   - Nếu mức độ tự tin nhận diện module $\ge 70\%$: Tự động định tuyến và ghi file.
   - Nếu mức độ tự tin $< 70\%$ (câu lệnh quá ngắn hoặc mơ hồ): Agent phải hỏi người dùng để xác nhận module trước khi lưu.

---

## 4. Định Dạng JSON Phân Loại Chuẩn (Classification Schema)

```json
{
  "entity": "Student",
  "module": "students",
  "module_prefix": "STU",
  "feature": "Student List",
  "type": ["UI", "Filter"],
  "target_file": "Docs/.requirement/students/student-requirement.md",
  "related_modules": [],
  "title": "Thêm cột ngày sinh vào danh sách học viên",
  "description": "Bổ sung cột ngày sinh và bộ lọc chi nhánh",
  "acceptance_criteria": [
    "Hiển thị cột Ngày sinh định dạng dd/MM/yyyy",
    "Bộ lọc chi nhánh hoạt động chính xác"
  ],
  "raw_chat": "Danh sách học viên: hãy thêm cột ngày sinh và lọc theo chi nhánh",
  "confidence": 0.95
}
```

