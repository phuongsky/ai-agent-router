# BRG 1.0 — Business Rule Governance Platform

> **Nền Tảng Quản Trị Quy Tắc Nghiệp Vụ Chuẩn Hóa Cho Hệ Thống**  
> *Độc lập - Toàn vẹn - Có khả năng truy xuất nguồn gốc - Tích hợp AI Agent*

---

## 1. Giới Thiệu Tổng Quan

**BRG 1.0 (Business Rule Governance)** là cơ chế quản trị, truy xuất, kiểm soát và bảo vệ những quy tắc nghiệp vụ mà CRM đang thực thi.  
BRG **không phải** là một Business Rule Engine thay thế nghiệp vụ hay thay đổi kiến trúc ASP.NET Core MVC hiện hữu. Nó đóng vai trò là **Single Source of Truth** (Nguồn chuẩn duy nhất) giúp lập trình viên và AI Agent nắm rõ các ràng buộc bất biến của doanh nghiệp trước khi sửa đổi hoặc phát triển tính năng mới.

---

## 2. Cấu Trúc Thư Mục Chuẩn

```
Data/Docs/business-rules/
├── README.md                     # Hướng dẫn tổng quan và vận hành BRG (File này)
├── GOVERNANCE.md                 # Nguyên tắc quản trị, vai trò và quy chuẩn BR-ID
├── RULE-INDEX.md                 # Danh mục tra cứu toàn bộ Business Rules hệ thống
├── RULE-CHANGE-POLICY.md         # Quy trình Change Request và chính sách phê duyệt
├── RULE-PRIORITY.md              # Thứ tự ưu tiên và cơ chế giải quyết xung đột rule
│
├── schemas/                      # JSON Schemas xác thực dữ liệu YAML
│   ├── business-rule.schema.json # Schema cho định nghĩa Rule
│   ├── change-request.schema.json# Schema cho Change Request
│   └── impact-report.schema.json # Schema cho Báo cáo phân tích ảnh hưởng
│
├── rules/                        # Kho lưu trữ các Business Rules (theo Domain)
│   ├── core/                     # Quy tắc cốt lõi Platform
│   ├── students/                 # Phân hệ Quản lý Học viên
│   ├── sales/                    # Phân hệ Bán hàng & Tư vấn
│   ├── finance/                  # Phân hệ Tài chính, Học phí & Đơn hàng
│   ├── teachers/                 # Phân hệ Quản lý Giáo viên & Chấm công
│   ├── employees/                # Phân hệ Nhân sự & Tài khoản
│   └── reports/                  # Phân hệ Báo cáo & Thống kê
│
├── changes/                      # Quản lý đề xuất thay đổi nghiệp vụ
│   ├── proposals/                # Các yêu cầu thay đổi đang chờ xử lý
│   ├── approved/                 # Các yêu cầu đã được phê duyệt
│   └── rejected/                 # Các yêu cầu bị từ chối
│
├── changelog/                    # Lịch sử phiên bản và sửa đổi quy tắc
│   └── CHANGELOG.md              # Nhật ký thay đổi chi tiết
│
└── templates/                    # Biểu mẫu chuẩn để tạo Rule mới
    ├── rule.template.yaml        # Mẫu định nghĩa YAML chuẩn máy đọc
    ├── rule.template.md          # Mẫu tài liệu Markdown chuẩn con người
    ├── change.template.yaml      # Mẫu Change Request
    └── impact.template.yaml      # Mẫu Phân tích ảnh hưởng
```

---

## 3. Cấu Trúc Song Hành: `rule.yaml` & `rule.md`

Mỗi quy tắc nghiệp vụ được lưu trữ trong một thư mục định danh riêng: `rules/{domain}/{BR-ID}/`:
- **`rule.yaml`**: Dữ liệu có cấu trúc phục vụ máy móc, script kiểm tra tự động và AI truy xuất nhanh các ràng buộc cốt lõi.
- **`rule.md`**: Tài liệu diễn giải chi tiết cho Developer, Tech Lead và Business Owner đọc hiểu ngữ cảnh nghiệp vụ.

---

## 4. Quy Ước Mã Định Danh (BR-ID Convention)

Mã định danh quy tắc tuân theo định dạng: `BR-{DOMAIN}-{XXX}`
- `BR`: Tiền tố bắt buộc (Business Rule).
- `{DOMAIN}`: Mã viết tắt phân hệ 3-4 ký tự in hoa:
  - `CORE`: Quy tắc cốt lõi toàn nền tảng (Platform Core)
  - `STU`: Quản lý Học viên (Students)
  - `SAL`: Bán hàng & Tư vấn (Sales)
  - `FIN`: Tài chính, Học phí & Doanh số (Finance)
  - `TEA`: Giáo viên & Đào tạo (Teachers)
  - `EMP`: Nhân sự & Tài khoản (Employees)
  - `REP`: Báo cáo & Phân tích (Reports)
- `{XXX}`: Số thứ tự gồm ít nhất 3 chữ số (001, 002,...).

*Ví dụ:* `BR-CORE-001`, `BR-STU-001`, `BR-FIN-001`.

---

## 5. Quy Trình 5 Bước Cho Lập Trình Viên & AI Agent

Trước khi thay đổi bất kỳ dòng code nghiệp vụ nào:
1. **Discover Rules:** Tra cứu [RULE-INDEX.md](RULE-INDEX.md) để tìm các quy tắc liên quan đến tính năng cần làm.
2. **Impact Analysis:** Đánh giá xem thay đổi có vi phạm các `business_constraints` của Rule hay không.
3. **Plan Development:** Lập kế hoạch giữ nguyên các quy tắc STRICT và bổ sung kiểm thử tương ứng.
4. **Implement & Validate:** Triển khai code và chạy kiểm thử nghiệp vụ.
5. **Change Request:** Nếu cần thay đổi một quy tắc đã ban hành, lập `BR-CHANGE-XXX.yaml` theo [RULE-CHANGE-POLICY.md](RULE-CHANGE-POLICY.md) để trình duyệt.

