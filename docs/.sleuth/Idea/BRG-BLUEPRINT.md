# 🏛️ BRG 1.0 – Kiến Trúc Tinh Gọn & Bản Đồ Trực Quan Hóa (Visual Blueprint)
## Business Rule Governance Platform Specification & System Architecture

> **Nguồn tài liệu gốc:** [Idea.md](file:///d:/Hero%20Chinese%20Dev/CRM_app/governance/brg/Idea.md) | **Phiên bản:** `BRG 1.0.0`  
> **Phạm vi áp dụng:** Toàn bộ hệ thống Hero English CRM / CRM Platform  
> **Mục tiêu tài liệu:** Giản lược toàn bộ 19 chương lý thuyết của `Idea.md` thành một bản thiết kế trực quan hóa 100% bằng biểu đồ Mermaid (`flowchart`, `sequenceDiagram`, `mindmap`), giúp Developer, Tech Lead và Quản trị viên nắm bắt trọn vẹn kiến trúc trong 5 phút.

---

## 🎯 1. Bản Chất Cốt Lõi: BRG Không Phải Rule Engine

```mermaid
flowchart TD
    subgraph NonGoals["❌ Những gì BRG 1.0 TUYỆT ĐỐI KHÔNG LÀM"]
        NG1["Không viết lại mã nguồn CRM"]
        NG2["Không đổi ASP.NET Core MVC sang Clean Architecture 3 tầng"]
        NG3["Không tạo Migration / Đổi cấu trúc ApplicationDbContext"]
        NG4["Không ép buộc gom logic vào một Business Rule Engine nặng nề"]
    end

    subgraph CoreGoals["✅ Sứ mệnh thực tế của BRG 1.0"]
        G1["Thiết lập nguồn chuẩn quy tắc duy nhất (Single Source of Truth)"]
        G2["Định danh mỗi quy tắc bằng mã chuẩn (BR-ID)"]
        G3["Khóa cứng và bảo vệ các Core Rules bằng mức STRICT"]
        G4["Phân tích tác động (Impact Analysis) trước khi sửa code"]
        G5["Bảo vệ quy tắc bằng kiểm thử tự động (Business Rule Tests)"]
        G6["Ràng buộc AI Agent phải tuân thủ nghiêm ngặt 5 bước"]
    end

    classDef redBox fill:#fce8e6,stroke:#c5221f,stroke-width:2px,color:#a50e0e;
    classDef greenBox fill:#e6f4ea,stroke:#137333,stroke-width:2px,color:#0d652d;
    class NG1,NG2,NG3,NG4 redBox;
    class G1,G2,G3,G4,G5,G6 greenBox;
```

---

## 🏗️ 2. Kiến Trúc 3 Tầng BRG 1.0 (Three-Layer Architecture)

```mermaid
flowchart TB
    subgraph L1["1. GOVERNANCE LAYER (Tầng Quản Trị Quy Tắc)"]
        direction TB
        Registry["📁 Rule Registry (Triple-Format)<br/>YAML + Markdown + Visual Guide"]
        Protection["🛡️ Protection Policy<br/>STRICT (Core) / CONTROLLED / FLEXIBLE"]
        Approval["⚖️ Approval Matrix<br/>Business Owner + Tech Lead Sign-off"]
        Changes["📝 Change Management<br/>CR-YYYYMMDD-XXX & Impact Analysis"]
    end

    subgraph L2["2. INTEGRATION LAYER (Tầng Tích Hợp & Công Cụ)"]
        direction TB
        AIGov["🤖 AI Agent Protocol (AGENTS.md)<br/>5-Step Workflow & Boundaries"]
        Scripts["⚙️ PowerShell Tooling<br/>validate-rules, validate-links, check-protected"]
        VisualGen["📊 Visual Guide Engine<br/>generate-visual-guides.ps1 (Mermaid)"]
        Generator["⚡ Module Generator V4<br/>Tự động gán rule khi sinh module"]
    end

    subgraph L3["3. EXECUTION & VERIFICATION LAYER (Hệ Thống CRM & Kiểm Thử)"]
        direction TB
        CRMApp["🏢 Existing CRM Solution<br/>ASP.NET Core MVC + Vertical Slice (Modules/<Name>/)"]
        DB["💾 SQL Server (Database-First)<br/>EF Core + Dapper, Schema DBA quản lý"]
        RuleTests["🧪 Automated Business Rule Tests<br/>(Tests/BusinessRules/*.cs)"]
    end

    Registry --> Protection --> Approval --> Changes
    Changes --> Scripts
    AIGov --> CRMApp
    Scripts --> RuleTests
    RuleTests --> CRMApp
    CRMApp --> DB

    classDef layer1 fill:#e8f0fe,stroke:#1a73e8,stroke-width:2px,color:#174ea6;
    classDef layer2 fill:#fef7e0,stroke:#f2994a,stroke-width:2px,color:#b06000;
    classDef layer3 fill:#e6f4ea,stroke:#137333,stroke-width:2px,color:#0d652d;

    class Registry,Protection,Approval,Changes layer1;
    class AIGov,Scripts,VisualGen,Generator layer2;
    class CRMApp,DB,RuleTests layer3;
```

---

## 📁 3. Cấu Trúc Gói Quản Trị `governance/brg/`

```mermaid
mindmap
  root((governance/brg/))
    VERSION["VERSION (v1.0.0)"]
    GovernanceDocs["Tài liệu quản trị"]
      README["README.md"]
      GOVERNANCE["GOVERNANCE.md (7 Nguyên tắc)"]
      RULE_INDEX["RULE-INDEX.md (Master Catalog)"]
      rulebook["rulebook.md (Quy chuẩn CRM & Quyền duyệt)"]
      AGENTS["AGENTS.md (Clean code & AI Protocol)"]
    schemas["schemas/ (JSON Schema Draft-07)"]
      schema_rule["business-rule.schema.json"]
      schema_cr["change-request.schema.json"]
      schema_impact["impact-report.schema.json"]
    rules["rules/ (Triple-Format)"]
      rule_yaml["rule.yaml (Máy đọc, validate)"]
      rule_md["rule.md (Người đọc, đặc tả)"]
      rule_guide["rule-visual-guide.md (Sơ đồ trực quan Mermaid)"]
    scripts["scripts/brg/ (PowerShell Tooling)"]
      val_rules["validate-rules.ps1"]
      val_links["validate-links.ps1"]
      check_prot["check-protected-rules.ps1"]
      gen_report["generate-report.ps1"]
      gen_compliance["generate-compliance-report.ps1"]
      gen_visual["generate-visual-guides.ps1"]
    ai["ai/ (Giao thức AI Agent)"]
      BRG_MASTER["BRG-MASTER.md"]
      AI_WORKFLOW["AI-WORKFLOW.md"]
      IMPACT_ANALYSIS["IMPACT-ANALYSIS.md"]
      CHECKLIST["DEVELOPMENT-CHECKLIST.md"]
    docs["docs/ (Chính sách)"]
      CHANGE_POLICY["CHANGE-POLICY.md (7 Bước CR)"]
      PRIORITY["PRIORITY.md (Phân cấp ưu tiên)"]
```

---

## 🛡️ 4. Ma Trận Thẩm Quyền Phê Duyệt (Approval Authority Matrix)

```mermaid
flowchart TD
    Req(["Phát sinh yêu cầu thay đổi logic nghiệp vụ"]) --> CheckType{"Phân loại cấp độ bảo vệ của Rule?"}

    CheckType -- "STRICT (Core Rules)" --> GateStrict["🔒 Bắt buộc: Business Owner + Technical Lead"]
    GateStrict --> EvidenceStrict["Bằng chứng bắt buộc:<br/>Phê duyệt trên Git PR Review / Decision Log trước khi Merge"]

    CheckType -- "CONTROLLED (Process Rules)" --> GateControlled["⚖️ Bắt buộc: CRM Manager / PO + Technical Lead"]
    GateControlled --> EvidenceControlled["Bằng chứng bắt buộc:<br/>Change Request (YAML) + PR Review"]

    CheckType -- "FLEXIBLE (Config Rules)" --> GateFlexible["🔓 Quyền hạn: Tech Lead hoặc Senior Dev phụ trách module"]
    GateFlexible --> EvidenceFlexible["Ghi nhận trong commit message & mô tả PR"]

    subgraph AIBoundary["🤖 Ranh Giới Bất Biến Của AI Agent"]
        AI1["❌ KHÔNG có thẩm quyền tự phê duyệt"]
        AI2["❌ KHÔNG tự ý sửa đổi Core Rules"]
        AI3["❌ KHÔNG tự suy diễn quy tắc chưa rõ"]
        AI4["✅ Chỉ đóng vai trò đề xuất Change Request và tự động hóa kiểm định"]
    end

    classDef strictBox fill:#fce8e6,stroke:#c5221f,stroke-width:2px,color:#a50e0e;
    classDef controlBox fill:#fef7e0,stroke:#f2994a,stroke-width:2px,color:#b06000;
    classDef flexBox fill:#e6f4ea,stroke:#137333,stroke-width:2px,color:#0d652d;

    class GateStrict,EvidenceStrict strictBox;
    class GateControlled,EvidenceControlled controlBox;
    class GateFlexible,EvidenceFlexible flexBox;
```

---

## ⚡ 5. Quy Trình Vận Hành 5 Bước Của AI Agent (5-Phase Workflow)

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer / User
    participant AI as AI Agent
    participant BRG as BRG Registry (RULE-INDEX & rules/)
    participant Test as Test Suite & Scripts
    actor Approver as Tech Lead / Business Owner

    Dev->>AI: Yêu cầu sửa đổi logic hoặc thêm tính năng
    rect rgb(240, 248, 255)
        note over AI,BRG: Bước 1: DISCOVER RULES
        AI->>BRG: Quét RULE-INDEX.md xác định mã quy tắc liên quan (BR-xxx)
    end
    rect rgb(255, 250, 240)
        note over AI,BRG: Bước 2: ANALYZE IMPACT
        AI->>AI: Đánh giá Invariants, Preconditions, Entities, Services bị ảnh hưởng
    end
    rect rgb(255, 245, 245)
        note over AI,Approver: Bước 3: PLAN DEVELOPMENT & APPROVAL GATE
        alt Chạm vào Core Rule (STRICT)
            AI->>Dev: Cảnh báo vi phạm & Đề xuất Change Request (YAML)
            Dev->>Approver: Trình duyệt thay đổi
            Approver-->>AI: Phê duyệt chính thức
        end
    end
    rect rgb(240, 255, 240)
        note over AI,Test: Bước 4: IMPLEMENT & VALIDATE
        AI->>AI: Viết code (Vertical Slice) & Business Rule Test
        AI->>Test: Chạy validate-rules.ps1 & check-protected-rules.ps1
    end
    rect rgb(245, 240, 255)
        note over AI,Dev: Bước 5: COMPLIANCE AUDIT & REPORT
        AI->>Test: Chạy generate-compliance-report.ps1 (Audit 12 AC)
        AI->>Dev: Báo cáo kết quả và xác nhận hoàn thành
    end
```

---

## 🔄 6. Chu Trình Xử Lý Change Request (7 Bước Chuẩn)

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Developer / AI tạo đề xuất (CR-YYYYMMDD-XXX.yaml)
    DRAFT --> PROPOSED: Hoàn tất phân tích tác động (Impact Analysis)
    PROPOSED --> IN_REVIEW: Gửi Tech Lead & Business Owner thẩm định
    IN_REVIEW --> APPROVED: Thỏa mãn nghiệp vụ & có giải pháp test
    IN_REVIEW --> REJECTED: Vi phạm kiến trúc hoặc không an toàn tài chính
    REJECTED --> [*]
    APPROVED --> IMPLEMENTING: Thực thi code & cập nhật bộ 3 tệp Rule
    IMPLEMENTING --> VALIDATING: Chạy bộ scripts kiểm định tự động
    VALIDATING --> MERGED: Pass 100% tests & Merge PR vào nhánh chính
    MERGED --> ACTIVE: Rule mới chính thức có hiệu lực
    ACTIVE --> [*]
```

---

## 🌐 7. Mô Hình Quản Trị Git & Đồng Bộ Giữa Các Nhánh

```mermaid
gitGraph
    commit id: "Init CRM"
    branch develop
    checkout develop
    commit id: "CRM baseline"
    branch feature/brg-1.0
    checkout feature/brg-1.0
    commit id: "feat: governance/brg structure"
    commit id: "feat: triple-format rules"
    commit id: "feat: ps1 automation scripts"
    checkout develop
    merge feature/brg-1.0 id: "Merge PR: BRG 1.0 (Single Source of Truth)"
    branch release/hero-english
    checkout release/hero-english
    merge develop id: "Sync BRG to English"
    checkout develop
    branch release/hero-chinese
    checkout release/hero-chinese
    merge develop id: "Sync BRG to Chinese"
```

> [!TIP]
> **Quy tắc vàng:** Chỉ duy trì duy nhất một nguồn chuẩn BRG tại `governance/brg/`. Khi cập nhật ở nhánh `develop`, các nhánh phát hành (`release/hero-english`, `release/hero-chinese`) chỉ việc merge hoặc cherry-pick commit tương ứng. Không tạo bản sao phân tán.

---

## 📊 8. Danh Mục Scripts Tự Động Hóa Trong `scripts/brg/`

| Tên Script | Mục đích kiểm định | Tiêu chí bảo đảm |
| :--- | :--- | :--- |
| **`validate-rules.ps1`** | Quét cấu trúc thư mục, đối chiếu `rule.yaml` với JSON Schema | Không lỗi cú pháp, đúng schema, không trùng BR-ID |
| **`validate-links.ps1`** | Đối chiếu 2 chiều giữa [RULE-INDEX.md](RULE-INDEX.md) và files thực tế | Không có broken links, không có orphaned rules |
| **`check-protected-rules.ps1`** | Kiểm tra các quy tắc Core Rules | 100% Core Rules luôn giữ mức `STRICT`, cấm tự ý hạ cấp |
| **`generate-visual-guides.ps1`** | Đọc YAML/MD sinh file trực quan `rule-visual-guide.md` | Chuẩn hóa Mermaid Flowchart, Mindmap, Troubleshooting |
| **`generate-report.ps1`** | Đo độ phủ kiểm thử tự động với test cases | Đạt 100% kiểm thử bảo vệ cho các quy tắc đang hoạt động |
| **`generate-compliance-report.ps1`** | Kiểm toán toàn diện 12 tiêu chuẩn nghiệm thu (AC-01..AC-12) | Đạt Compliance Rating 100% trước khi Release |

---

## 🏆 9. 12 Tiêu Chí Nghiệm Thu Bắt Buộc (Acceptance Criteria AC-01..AC-12)

```mermaid
flowchart LR
    subgraph Structure["Cấu Trúc & Schema"]
        AC01["AC-01: Cấu trúc thư mục chuẩn"]
        AC02["AC-02: Có YAML Schema"]
        AC03["AC-03: Có Rule Template chuẩn"]
        AC04["AC-04: Định danh BR-ID không trùng lặp"]
    end

    subgraph Protection["Bảo Vệ & Quản Trị"]
        AC05["AC-05: Chốt chặn bảo vệ Core Rule"]
        AC06["AC-06: Quy trình Change Request rõ ràng"]
        AC07["AC-07: Khung phân tích tác động"]
        AC08["AC-08: Kiểm thử tự động (Rule Tests)"]
    end

    subgraph Integration["Tích Hợp & Vận Hành"]
        AC09["AC-09: Validation Gates tự động"]
        AC10["AC-10: Giao thức AI Governance"]
        AC11["AC-11: Tương thích Module Generator"]
        AC12["AC-12: Không đổi kiến trúc CRM"]
    end

    Structure --> Protection --> Integration
```

---

## 💡 10. Tóm Tắt Dành Cho Developer & QA Mới

1. **Khi nhận task mới:** Mở [RULE-INDEX.md](RULE-INDEX.md) $\rightarrow$ Tìm BR-ID liên quan $\rightarrow$ Xem nhanh [rule-visual-guide.md](rules/) để nắm sơ đồ trong 30 giây.
2. **Khi viết code:** Giữ nguyên kiến trúc Vertical Slice (`Modules/<Name>/`), không viết SQL phá vỡ ranh giới chi nhánh ([BR-CORE-001](rules/core/BR-CORE-001/rule.md)), không ghi đè lịch sử phân công ([BR-STU-001](rules/students/BR-STU-001/rule.md)).
3. **Trước khi tạo PR:** Chạy lệnh xác thực duy nhất:
   ```powershell
   pwsh governance/brg/scripts/brg/generate-compliance-report.ps1
   ```
   Nếu hiển thị **100% (12/12 Criteria Passed)** và `dotnet build` đạt **0 Error**, bạn đã hoàn toàn sẵn sàng bàn giao!
