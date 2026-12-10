# BUSINESS RULE GOVERNANCE (BRG 1.0)
## Quy Chuẩn Quản Trị Quy Tắc Nghiệp Vụ Nền Tảng CRM

> **Tài liệu chuẩn mực cấp Platform**  
> **Áp dụng cho:** Toàn bộ Developers, AI Agents, Business Owners và Technical Leads  
> **Nguồn chuẩn (Source of Truth):** `Data/Docs/business-rules/`

---

## 1. Mục Đích (Purpose)
Bảo vệ, chuẩn hóa và kiểm soát toàn bộ logic nghiệp vụ của hệ thống CRM. Đảm bảo mọi thay đổi về mã nguồn hoặc quy trình không làm phá vỡ các bất biến cốt lõi, không gây sai lệch dữ liệu tài chính, học viên hoặc phân quyền hệ thống.

---

## 2. Phạm Vi Áp Dụng (Scope)
Áp dụng cho toàn bộ các module hiện tại và tương lai của hệ thống CRM (`Modules/*`), các Controller, Service, Repository, Database Entity và cả Module Generator V4.

---

## 3. Các Mục Tiêu Cốt Lõi (Mandatory Objectives)

| Mã | Mục tiêu | Kết quả bắt buộc |
|---|---|---|
| **BRG-01** | **Single Source of Truth** | Toàn bộ quy tắc nằm tại `Data/Docs/business-rules/`, không phân tán tùy tiện. |
| **BRG-02** | **Rule Identification** | Mỗi quy tắc có mã định danh `BR-ID` duy nhất toàn hệ thống. |
| **BRG-03** | **Rule Protection** | Quy tắc cấp CORE được bảo vệ nghiêm ngặt, cấm tự ý sửa đổi. |
| **BRG-04** | **Impact Analysis** | Bắt buộc phân tích ảnh hưởng tới Business Rules trước khi sửa code. |
| **BRG-05** | **Automated Testing** | Mỗi Core Rule phải có ít nhất một bài kiểm thử bảo vệ tương ứng. |
| **BRG-06** | **Change Governance** | Mọi thay đổi đều được lưu vết qua Change Request và kiểm soát phiên bản Git. |
| **BRG-07** | **AI Compliance** | AI Agent (Antigravity, Claude Code) bắt buộc tuân thủ giao thức BRG. |
| **BRG-08** | **Module Integration** | Tích hợp liên kết tham chiếu BRG vào từng module phần mềm. |

---

## 4. Bảy Nguyên Tắc Kiến Trúc Bất Biến (Architectural Principles)

1. **Thứ bậc ưu tiên:** Platform Rule có phạm vi ưu tiên cao hơn Module Rule. Không một module nào được phép đặt ra quy tắc vô hiệu hóa Platform Rule.
2. **Quyền hạn Core Rule:** Không có Developer hoặc AI Agent nào được tự ý sửa đổi Core Rule nếu chưa có phê duyệt.
3. **Cấm suy diễn vô căn cứ:** Không có AI Agent nào được tự diễn giải một quy tắc chưa rõ thành nghiệp vụ chính thức. Khi gặp tình huống chưa rõ, phải đặt câu hỏi hoặc lập đề xuất.
4. **Kiểm thử bảo vệ:** Một Business Rule quan trọng bắt buộc phải có ít nhất một kiểm thử tự động (Unit Test / Integration Test) bảo vệ.
5. **Truy xuất nguồn gốc (Traceability):** Mỗi thay đổi nghiệp vụ phải truy xuất được người đề xuất, người thực hiện và người phê duyệt.
6. **Bảo toàn kiến trúc:** Không được thay đổi kiến trúc hiện tại của CRM (ASP.NET Core MVC, Vertical Slice Module, `Company.Framework`, Database-First) chỉ để phục vụ BRG.
7. **Tránh trừu tượng hóa thừa (No Over-engineering):** Không tạo thêm tầng abstraction hoặc Business Rule Engine phức tạp nếu chưa có nhu cầu nghiệp vụ thực tế.

---

## 5. Phân Loại Quy Tắc & Mức Độ Bảo Vệ

### 5.1. Phân Loại Danh Mục (Category)
- **CORE:** Các quy tắc cốt lõi về bảo toàn dữ liệu, an toàn tài chính, phân quyền RBAC và chu trình nghiệp vụ sống còn.
- **PROCESS:** Các quy trình nghiệp vụ luân chuyển công việc (Workflow, bước duyệt, gửi thông báo).
- **CONFIG:** Các tham số cấu hình linh hoạt (ngưỡng số lượng, thời gian hết hạn, tỷ lệ hoa hồng).
- **TECH:** Các tiêu chuẩn kỹ thuật nền tảng, mã hóa ký tự Unicode UTF-8, transaction database.

### 5.2. Mức Độ Bảo Vệ (Protection Levels)

| Mức Độ | Ý Nghĩa Nghiệp Vụ | Chính Sách Kiểm Soát |
|---|---|---|
| **STRICT** | Bảo vệ tuyệt đối trong quy trình thông thường | Bắt buộc phải có Change Request và được **Reviewer/Manager phê duyệt trước khi Merge** vào nhánh chính. Mặc định áp dụng cho nhóm `CORE`. |
| **CONTROLLED** | Có thể điều chỉnh theo quy trình | Developer tạo Change Request, thực hiện trên branch riêng, chạy test và yêu cầu Tech Lead review. Mặc định áp dụng cho nhóm `PROCESS` và `TECH`. |
| **FLEXIBLE** | Có thể tinh chỉnh theo nhu cầu kinh doanh | Developer chủ động đề xuất cấu hình, cập nhật qua quy trình làm việc thường lệ. Mặc định áp dụng cho nhóm `CONFIG`. |

---

## 6. Phân Định Trách Nhiệm & Quyền Hạn (Owners & Roles)

Mỗi quy tắc khi ban hành phải định rõ 2 chủ sở hữu:
1. **Business Owner (Chủ quản Nghiệp vụ):**
   - Chức danh: Giám đốc trung tâm / Trưởng bộ phận nghiệp vụ (Business Manager, Finance Manager, Training Manager).
   - Quyền hạn: Xác nhận tính đúng đắn của logic nghiệp vụ, phê duyệt các đề xuất thay đổi Core Rule.
2. **Technical Owner (Chủ quản Kỹ thuật):**
   - Chức danh: CRM Technical Lead / Architecture Owner.
   - Quyền hạn: Phụ trách cấu trúc dữ liệu, liên kết mã nguồn (Implementation Mapping), kiểm tra tính khả thi và bao phủ kiểm thử (Test Coverage).

---

## 7. Quy Ước Đặt Tên Mã Quy Tắc (BR-ID Convention)

- Định dạng: `BR-{DOMAIN}-{XXX}`
  - `BR`: Tiền tố viết tắt của **Business Rule**.
  - `{DOMAIN}`: Viết tắt 3 đến 4 ký tự in hoa của phân hệ quản lý:
    - `CORE`: Toàn hệ thống nền tảng
    - `STU`: Phân hệ Học viên (Students)
    - `SAL`: Phân hệ Bán hàng (Sales)
    - `FIN`: Phân hệ Tài chính - Thu chi (Finance)
    - `TEA`: Phân hệ Giáo viên (Teachers)
    - `EMP`: Phân hệ Nhân viên & Phân quyền (Employees)
    - `REP`: Phân hệ Báo cáo (Reports)
  - `{XXX}`: Số thứ tự tăng dần từ `001`.
- Quy tắc: Mã `BR-ID` một khi đã ban hành thì **vĩnh viễn không thay đổi**. Nếu quy tắc hết hiệu lực, chuyển trạng thái sang `RETIRED`, không tái sử dụng mã định danh đó cho quy tắc khác.

