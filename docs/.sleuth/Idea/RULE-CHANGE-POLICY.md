# RULE CHANGE POLICY — Chính Sách Quản Trị Thay Đổi Nghiệp Vụ
## Quy Trình Phê Duyệt Linh Hoạt (Flexible Approval Workflow) — BRG 1.0

> **Áp dụng cho:** Tất cả lập trình viên và AI Agent khi có nhu cầu sửa đổi, bổ sung hoặc loại bỏ Business Rule.  
> **Tài liệu tham chiếu:** [`GOVERNANCE.md`](GOVERNANCE.md)

---

## 1. Nguyên Tắc Cốt Lõi Về Thay Đổi Nghiệp Vụ

Hệ thống áp dụng mô hình **Flexible Approval (Phê duyệt linh hoạt)**:
- Developer và AI Agent được quyền chủ động đề xuất và phát triển thay đổi trên **nhánh làm việc riêng (Feature Branch)**.
- Người quản lý / Business Owner review sau khi đã có kết quả kiểm thử đầy đủ, **nhưng bắt buộc phải trước khi Merge vào nhánh chính (Main/Develop) hoặc phát hành Release**.
- Tuyệt đối không cho phép tự ý đưa thay đổi Core Rule chưa qua phê duyệt vào Production.

---

## 2. Phân Quyền Theo Loại Thay Đổi

| Loại Thay Đổi | Phạm Vi & Mức Bảo Vệ | Quyền Hạn Thực Hiện | Yêu Cầu Phê Duyệt |
|---|---|---|---|
| **Tính Năng Mới** | Không chạm hoặc vi phạm các Rule hiện có | Developer chủ động triển khai | Code Review tiêu chuẩn |
| **Thay Đổi Process / Config Rule** | Danh mục `PROCESS` (CONTROLLED) hoặc `CONFIG` (FLEXIBLE) | Developer đề xuất và triển khai | Tech Lead / Manager review trước merge |
| **Thay Đổi Core Rule** | Danh mục `CORE` (STRICT) | Bắt buộc lập Change Request YAML | **Business Owner & Tech Lead duyệt trước khi Merge** |

---

## 3. Quy Trình 7 Bước Quản Trị Thay Đổi (Change Workflow)

```
[1. PROPOSE] ──────> [2. AI IMPACT ANALYSIS] ──────> [3. DEVELOPMENT]
                                                               │
[6. APPROVAL & MERGE] <─── [5. MANAGER REVIEW] <─── [4. AUTOMATED VALIDATION]
        │
        v
[7. RULE VERSIONING & CHANGELOG]
```

### Bước 1: Developer Proposes (Khởi tạo đề xuất)
Tạo file yêu cầu thay đổi dạng YAML tại `Data/Docs/business-rules/changes/proposals/BR-CHANGE-{XXX}.yaml` (theo mẫu `templates/change.template.yaml`), khai báo rõ các mã `affected_rules`.

### Bước 2: AI Impact Analysis (Phân tích ảnh hưởng)
AI Agent hoặc lập trình viên thực hiện phân tích:
- Xác định quy tắc nào bị ảnh hưởng trực tiếp và gián tiếp.
- Xác định Entity, Service, Controller và Database liên quan.
- Xác định các ràng buộc (Constraints) không được phép vi phạm.
- Lập báo cáo Impact Analysis tại `templates/impact.template.yaml`.

### Bước 3: Development (Phát triển tính năng)
Triển khai mã nguồn trên nhánh làm việc riêng, không tác động trực tiếp lên nhánh chính.

### Bước 4: Automated Validation (Kiểm thử tự động)
Chạy bộ kiểm thử Business Rule Tests và Regression Tests để đảm bảo logic mới không làm phá vỡ các nghiệp vụ cũ.

### Bước 5: Manager Review (Xem xét đánh giá)
Người quản lý / Tech Lead xem xét báo cáo tác động, mã nguồn và kết quả kiểm thử.

### Bước 6: Approval & Merge (Phê duyệt và hòa nhập mã)
Khi tất cả kiểm thử PASS và được phê duyệt chính thức, cập nhật trạng thái Change Request thành `APPROVED` và thực hiện Merge vào nhánh chính.

### Bước 7: Rule Versioning (Cập nhật phiên bản)
Cập nhật phiên bản trong `rule.yaml`, diễn giải trong `rule.md`, ghi nhận lịch sử vào [changelog/CHANGELOG.md](changelog/CHANGELOG.md).

---

## 4. Các Trạng Thái Vòng Đời Của Change Request

- `DRAFT`: Đang soạn thảo đề xuất.
- `PROPOSED`: Đã gửi đề xuất chính thức.
- `ANALYZING`: Đang trong quá trình phân tích ảnh hưởng.
- `IN_DEVELOPMENT`: Đang triển khai code trên branch tính năng.
- `VALIDATING`: Đang chạy bộ kiểm thử tự động.
- `PENDING_REVIEW`: Đã sẵn sàng để người quản lý review.
- `APPROVED`: Đã được Business Owner / Tech Lead phê duyệt.
- `REJECTED`: Bị từ chối do vi phạm quy tắc cốt lõi hoặc không hợp lý.
- `BLOCKED`: Tạm dừng do phát hiện xung đột quy tắc nghiêm trọng.
- `NEEDS_REVISION`: Cần chỉnh sửa thêm theo ý kiến đóng góp.
- `CANCELLED`: Người đề xuất chủ động hủy.
- `MERGED`: Đã hòa vào nhánh chính.
- `RELEASED`: Đã triển khai lên môi trường sản phẩm.

