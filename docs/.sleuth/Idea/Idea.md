BRG 1.0 – BUSINESS RULE GOVERNANCE
CRM Platform · Architecture & Implementation Specification · Version 1.0 · 19/11/2026
Platform-wide
Hybrid: Markdown + YAML + Tests
Flexible Approval
AI Agent Ready

I. Mục tiêu và quyết định kiến trúc
Tôi sẽ thiết kế BRG 1.0 như một thành phần quản trị cấp Platform, tích hợp với Company.Framework và Module Generator hiện tại.

Điểm quan trọng: BRG không phải một Business Rule Engine thay thế nghiệp vụ hiện tại. BRG là cơ chế quản trị, truy xuất, kiểm soát và bảo vệ những quy tắc nghiệp vụ mà CRM đang thực thi.

Không xây dựng lại CRM, không chuyển ASP.NET Core MVC sang kiến trúc khác, không thay đổi ApplicationDbContext, không bắt buộc đưa toàn bộ nghiệp vụ vào một Engine mới.
1.1. Các mục tiêu bắt buộc
Mã	Mục tiêu	Kết quả
BRG-01	Single Source of Truth	Có nguồn chuẩn nghiệp vụ duy nhất
BRG-02	Rule Identification	Mỗi quy tắc có BR-ID
BRG-03	Rule Protection	Bảo vệ Core Rules
BRG-04	Impact Analysis	Phân tích ảnh hưởng trước khi sửa code
BRG-05	Automated Testing	Tự động kiểm tra nghiệp vụ
BRG-06	Change Governance	Quản lý lịch sử và phê duyệt
BRG-07	AI Compliance	AI Agent bắt buộc tuân thủ
BRG-08	Module Integration	Module Generator tích hợp BRG

1.2. Nguyên tắc kiến trúc
Tôi đề xuất 7 nguyên tắc:
1. Platform Rule có phạm vi ưu tiên cao hơn Module Rule.
2. Không có Developer nào được tự ý sửa Core Rule.
3. Không có AI Agent nào được tự diễn giải một quy tắc chưa rõ thành nghiệp vụ chính thức.
4. Một Business Rule quan trọng phải có ít nhất một kiểm thử bảo vệ.
5. Mỗi thay đổi phải truy xuất được người đề xuất, người thực hiện và người phê duyệt.
6. Không được thay đổi kiến trúc hiện tại chỉ để phục vụ BRG.
7. Không tạo thêm tầng abstraction nếu chưa có nhu cầu nghiệp vụ thực tế.

II. Kiến trúc tổng thể BRG 1.0
BRG 1.0
Business Rule Governance Platform

1. Governance Layer
Rule Registry

Markdown / YAML

Change Management

Proposal / Approval

Protection Policy

Protected Rules

Version History

Git / Changelog



2. Integration Layer

Module Generator

Template / Scaffolding

AI Agent

Antigravity / Claude

CI/CD

Validation / Gate

MCP

Rule Retrieval


3. Existing CRM

ASP.NET Core MVC + Company.Framework

Core · Infrastructure · Modules · SQL Server · Existing Services

Business Rule Regression Tests

Kiểm tra trước khi Merge / Release


BRG có thể bắt đầu hoàn toàn bằng file trong Git. Không cần thêm bảng Database, không cần thêm API hay màn hình quản trị trong giai đoạn đầu.
III. Cấu trúc thư mục chuẩn
Cấu trúc quản trị dự án toàn diện được khởi tạo tự động thông qua công cụ `arr governance init` (hoặc `uvx --from git+https://github.com/phuongsky/ai-agent-router arr governance init`) và đặt trong thư mục `.requirement-router/` tại gốc dự án (CRM Platform).

```text
CRM/
│
├── .requirement-router/
│   │
│   ├── modules.json                     # Danh mục đăng ký phân hệ (modules) dự án
│   │
│   ├── requirements/                    # Quản lý yêu cầu & kế hoạch thực hiện
│   │   ├── students/
│   │   │   ├── student-requirement.md               # Đặc tả danh sách yêu cầu
│   │   │   └── student-requirement-analysis-plan.md # Kế hoạch phân tích & checklist triển khai
│   │   └── ...
│   │
│   └── governance/                      # Nền tảng Quản trị Hệ thống Toàn diện
│       │
│       ├── README.md                    # Tổng quan kiến trúc Quản trị Governance
│       │
│       ├── .sleuth/                     # [Trụ cột 1] Khảo sát, Điều tra & Ý tưởng Kiến trúc
│       │   └── README.md                # Định nghĩa vai trò lưu vết điều tra, ý tưởng, blueprint
│       │
│       ├── .doc/                        # [Trụ cột 2] Tài liệu Kỹ thuật, Kiến trúc & Hướng dẫn
│       │   └── README.md                # Định nghĩa tài liệu hóa hệ thống, specs phân hệ
│       │
│       ├── .dbs/                        # [Trụ cột 3] Quản trị Cơ sở Dữ liệu & Data Dictionary
│       │   └── README.md                # Định nghĩa cấu trúc bảng, diagram, ràng buộc dữ liệu
│       │
│       ├── business-rules/              # [Trụ cột 4] BRG 1.0 - Single Source of Truth
│       │   │
│       │   ├── README.md                # Hướng dẫn vận hành BRG
│       │   ├── GOVERNANCE.md            # Nguyên tắc quản trị, vai trò và chuẩn BR-ID
│       │   ├── RULE-INDEX.md            # Danh mục Master tra cứu toàn bộ Business Rules
│       │   ├── RULE-CHANGE-POLICY.md    # 7 bước quy trình Change Request & phê duyệt
│       │   ├── RULE-PRIORITY.md         # Thứ tự ưu tiên 4 cấp & cơ chế giải quyết xung đột
│       │   │
│       │   ├── schemas/                 # JSON Schemas (Draft-2020-12) xác thực YAML
│       │   │   ├── business-rule.schema.json
│       │   │   ├── change-request.schema.json
│       │   │   └── impact-report.schema.json
│       │   │
│       │   ├── rules/                   # Kho lưu trữ Rules phân theo Domain
│       │   │   ├── core/                # Quy tắc cốt lõi Platform (BR-CORE-001, ...)
│       │   │   │   └── BR-CORE-001/
│       │   │   │       ├── rule.yaml    # Dữ liệu chuẩn cho máy và AI
│       │   │   │       └── rule.md      # Diễn giải cho Developer & Business Owner
│       │   │   ├── students/            # Phân hệ Học viên (dựa theo modules.json)
│       │   │   ├── sales/               # Phân hệ Bán hàng
│       │   │   ├── finance/             # Phân hệ Tài chính
│       │   │   ├── teachers/            # Phân hệ Giáo viên
│       │   │   ├── employees/           # Phân hệ Nhân sự
│       │   │   └── reports/             # Phân hệ Báo cáo
│       │   │
│       │   ├── changes/                 # Quản lý vòng đời đề xuất thay đổi
│       │   │   ├── proposals/           # Đề xuất đang chờ xử lý
│       │   │   ├── approved/            # Đề xuất đã được duyệt
│       │   │   └── rejected/            # Đề xuất bị từ chối
│       │   │
│       │   ├── changelog/               # Lịch sử phiên bản
│       │   │   └── CHANGELOG.md         # Nhật ký thay đổi quy tắc chi tiết
│       │   │
│       │   └── templates/               # Biểu mẫu chuẩn tác nghiệp
│       │       ├── rule.template.yaml
│       │       ├── rule.template.md
│       │       ├── change.template.yaml
│       │       └── impact.template.yaml
│       │
│       ├── scripts/                     # Automation & CI/CD Scripts
│       │   └── brg/
│       │       ├── validate-rules.ps1       # Kiểm tra hợp lệ schema
│       │       ├── validate-links.ps1       # Kiểm tra liên kết chéo
│       │       ├── check-protected-rules.ps1# Bảo vệ Core Rules
│       │       ├── analyze-impact.ps1       # Phân tích tác động thay đổi
│       │       └── generate-report.ps1      # Sinh báo cáo tổng hợp
│       │
│       └── .ai/                         # Chỉ dẫn tuân thủ dành cho AI Agent
│           └── brg/
│               ├── BRG-MASTER.md            # Quy tắc chỉ huy tối cao của AI
│               ├── AI-WORKFLOW.md           # 5 bước làm việc chuẩn của AI
│               ├── IMPACT-ANALYSIS.md       # Ma trận phân tích ảnh hưởng
│               └── DEVELOPMENT-CHECKLIST.md # Checklist trước khi hoàn thành task
│
├── Modules/                             # Mã nguồn ứng dụng theo phân hệ
│   ├── Students/
│   ├── Sales/
│   ├── Finance/
│   └── ...
│
├── Tests/                               # Kiểm thử tự động bảo vệ nghiệp vụ
│   └── BusinessRules/
│       ├── BusinessRules.Tests.csproj
│       ├── Core/
│       ├── Students/
│       └── ...
│
├── AGENTS.md                            # Đồng bộ ngữ cảnh cho các Coding Agents
└── .github/workflows/brg-validation.yml # Pipeline CI/CD xác thực tự động
```

Quy tắc tổ chức & 4 Trụ Cột Quản Trị:
1. **Trụ cột Khảo sát & Điều tra (`.requirement-router/governance/.sleuth/`)**: Nơi ghi nhận các hoạt động điều tra kỹ thuật sâu (codebase discovery, bug investigations, root cause analyses) và các bản phác thảo ý tưởng (Idea, Blueprints) trước khi hình thành yêu cầu chính thức.
2. **Trụ cột Tài liệu hóa tổng thể (`.requirement-router/governance/.doc/`)**: Nguồn tài liệu kỹ thuật chuẩn mực, kiến trúc tổng thể, tài liệu tích hợp API và cẩm nang vận hành module dành cho đội ngũ phát triển và người dùng.
3. **Trụ cột Quản trị Cơ sở Dữ liệu (`.requirement-router/governance/.dbs/`)**: Nơi kiểm soát cấu trúc cơ sở dữ liệu, Data Dictionary chi tiết, sơ đồ quan hệ ER Diagrams, ràng buộc toàn vẹn và kế hoạch migration dữ liệu.
4. **Trụ cột Quản trị Quy tắc Nghiệp vụ (`.requirement-router/governance/business-rules/`)**: Nguồn chuẩn nghiệp vụ duy nhất (Single Source of Truth), quản lý các ràng buộc bất biến dưới định dạng song hành `rule.yaml` (máy đọc) và `rule.md` (người đọc), bảo vệ Core Rules, quản lý Change Requests và phiên bản qua Git.
- `scripts/brg/`: Các kịch bản tự động hóa kiểm tra, bảo vệ và sinh báo cáo tuân thủ.
- `.ai/brg/`: Bộ chỉ dẫn bắt buộc giúp AI Agent (Antigravity, Claude, Codex, Cursor...) làm việc an toàn, không vi phạm các quy tắc nghiệp vụ đã ban hành.
- `AGENTS.md` và `.claude/rules/`: Điểm tích hợp chỉ thị trực tiếp cho Agent.

Không đưa BRG vào Infrastructure hoặc tạo một BusinessRuleEngine riêng ở thời điểm này. Đây là một hệ thống governance trước, không phải một hệ thống thực thi nghiệp vụ mới.
IV. Chuẩn dữ liệu Business Rule – YAML Schema
Đây là phần trung tâm của BRG.

Tôi chọn YAML làm định dạng dữ liệu chuẩn vì:
- Dễ đọc và chỉnh sửa.
- AI Agent dễ truy xuất.
- Git dễ so sánh sự thay đổi.
- PowerShell và Python dễ kiểm tra.
- Có thể chuyển sang Database sau này nếu cần.
4.1. Quy định cấu trúc một Rule
Mỗi Rule có hai file:
File	Chức năng
rule.yaml	Dữ liệu chuẩn để hệ thống xử lý
rule.md	Giải thích đầy đủ cho Developer và Business Owner

Ví dụ:

.requirement-router/governance/business-rules/rules/students/BR-STU-001/rule.yaml

id: BR-STU-001

title: Preserve Student Sale Assignment History

version: 1.0.0

domain: Students

scope: PLATFORM

category: CORE

priority: CRITICAL

status: ACTIVE

protection:
  level: STRICT
  allow_override: false
  approval_required: true

description: >
  Khi thay đổi nhân viên Sale phụ trách học viên,
  hệ thống phải bảo toàn toàn bộ lịch sử phân công.

business_constraints:
  - Không xóa lịch sử phân công cũ.
  - Không ghi đè lịch sử bằng SaleUserId mới.
  - Phải ghi nhận Sale cũ và Sale mới.
  - Phải ghi nhận người thực hiện.
  - Phải ghi nhận thời điểm thay đổi.

preconditions:
  - Student must exist.
  - New Sale must be valid.
  - User must have assignment permission.

postconditions:
  - Student has the new SaleUserId.
  - Previous assignment remains available.
  - New assignment history is recorded.

implementation:
  modules:
    - Students
    - Sales
  services:
    - StudentAssignmentService
  entities:
    - Student
    - StudentAssignmentHistory

dependencies:
  rules:
    - BR-CORE-001
  modules:
    - Sales

tests:
  required: true
  test_ids:
    - BR-STU-001-T01
    - BR-STU-001-T02
    - BR-STU-001-T03

ownership:
  business_owner: BusinessManager
  technical_owner: CRMTechnicalLead

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "2026-11-19"
  created_by: BRG_SYSTEM
  last_updated: "2026-11-19"
  tags:
    - student
    - sale
    - assignment
    - history



Đây là một bản mẫu. Tên Entity, Service và quan hệ lịch sử phải được đối chiếu với Database thực tế trước khi xác nhận Rule chính thức.
4.2. Các trường bắt buộc
Trường	Ý nghĩa
id	Mã định danh không thay đổi
version	Phiên bản Rule
domain	Module nghiệp vụ
scope	PLATFORM hoặc MODULE
category	CORE / PROCESS / CONFIG / TECH
priority	Mức độ quan trọng
status	Trạng thái hoạt động
protection	Chính sách bảo vệ
business_constraints	Điều kiện không được vi phạm
implementation	Liên kết code thực thi
dependencies	Rule liên quan
tests	Kiểm thử bảo vệ
ownership	Người chịu trách nhiệm
change_policy	Quy định thay đổi

4.3. Phân loại mức độ bảo vệ
Level	Ý nghĩa	Chính sách
STRICT	Bảo vệ tuyệt đối trong quy trình thông thường	Phải phê duyệt trước Merge
CONTROLLED	Có thể thay đổi qua Change Request	Review và phê duyệt
FLEXIBLE	Có thể điều chỉnh theo yêu cầu	Developer đề xuất, quản lý review

Tôi đề xuất mặc định:
- CORE: STRICT.
- PROCESS: CONTROLLED.
- CONFIG: FLEXIBLE.
- TECH: CONTROLLED.
Một Rule thuộc CORE không nhất thiết phải có allow_override: false vĩnh viễn. Nếu doanh nghiệp cần thay đổi, phải tạo phiên bản Rule mới, có phê duyệt và kiểm thử chuyển đổi.
4.4. JSON Schema để xác thực YAML
Để tránh Developer tùy ý thêm hoặc xóa các trường, nên có JSON Schema.

Ví dụ business-rule.schema.json:

{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BRG Business Rule",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "id",
    "title",
    "version",
    "domain",
    "scope",
    "category",
    "priority",
    "status",
    "protection",
    "business_constraints",
    "tests",
    "ownership"
  ],
  "properties": {
    "id": {
      "type": "string",
      "pattern": "^BR-[A-Z]+-[0-9]{3,}$"
    },
    "title": {
      "type": "string",
      "minLength": 5
    },
    "version": {
      "type": "string",
      "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$"
    },
    "domain": {
      "type": "string"
    },
    "scope": {
      "enum": ["PLATFORM", "MODULE"]
    },
    "category": {
      "enum": [
        "CORE",
        "PROCESS",
        "CONFIG",
        "TECH"
      ]
    },
    "priority": {
      "enum": [
        "CRITICAL",
        "HIGH",
        "MEDIUM",
        "LOW"
      ]
    },
    "status": {
      "enum": [
        "DRAFT",
        "ACTIVE",
        "DEPRECATED",
        "RETIRED"
      ]
    },
    "protection": {
      "type": "object",
      "required": [
        "level",
        "allow_override",
        "approval_required"
      ],
      "properties": {
        "level": {
          "enum": [
            "STRICT",
            "CONTROLLED",
            "FLEXIBLE"
          ]
        },
        "allow_override": {
          "type": "boolean"
        },
        "approval_required": {
          "type": "boolean"
        }
      },
      "additionalProperties": false
    },
    "business_constraints": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "string",
        "minLength": 5
      }
    },
    "tests": {
      "type": "object",
      "required": ["required", "test_ids"],
      "properties": {
        "required": {
          "type": "boolean"
        },
        "test_ids": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "type": "string"
          }
        }
      }
    },
    "ownership": {
      "type": "object",
      "required": [
        "business_owner",
        "technical_owner"
      ],
      "properties": {
        "business_owner": {
          "type": "string"
        },
        "technical_owner": {
          "type": "string"
        }
      }
    }
  }
}



Đây là schema nền tảng cho các trường cốt lõi. Khi triển khai thật, cần bổ sung các thuộc tính preconditions, postconditions, implementation, dependencies, change_policy và metadata theo cấu trúc YAML đầy đủ ở trên.

Lưu ý kỹ thuật: JSON Schema không tự đọc YAML. Công cụ BRG cần parse YAML thành object rồi mới validate bằng JSON Schema. Đồng thời phải kiểm tra quy tắc nghiệp vụ chéo như trùng BR-ID, thiếu Test và sai chính sách bảo vệ.

V. Chuẩn tài liệu Markdown
Tài liệu Markdown là nơi Business Owner và Developer hiểu chính xác quy tắc.

Ví dụ rule.md:

# BR-STU-001
## Preserve Student Sale Assignment History

### 1. Business Objective
Bảo đảm toàn bộ lịch sử phân công nhân viên Sale
của học viên được lưu trữ đầy đủ và có thể truy xuất.

### 2. Business Rule
Khi thay đổi Sale phụ trách, hệ thống phải ghi nhận
một lần thay đổi mới và giữ nguyên lịch sử trước đó.

### 3. Mandatory Constraints
- Không xóa lịch sử phân công.
- Không ghi đè lịch sử cũ.
- Phải ghi nhận Sale cũ và Sale mới.
- Phải ghi nhận người thực hiện.
- Phải ghi nhận thời gian.

### 4. Allowed Operations
- Thêm mới phân công.
- Chuyển Sale phụ trách.
- Truy vấn lịch sử.
- Xuất báo cáo lịch sử.

### 5. Forbidden Operations
- Xóa lịch sử cũ.
- Cập nhật lịch sử để thay thế người phụ trách cũ.
- Bỏ qua bước ghi nhận lịch sử.

### 6. Affected Modules
- Students
- Sales
- Reports

### 7. Implementation Reference
- StudentAssignmentService
- StudentAssignmentHistory

### 8. Test Requirements
- BR-STU-001-T01
- BR-STU-001-T02
- BR-STU-001-T03

### 9. Change Policy
Mọi thay đổi phải được đề xuất và đánh giá ảnh hưởng.
Core Rule phải được phê duyệt trước khi Merge.

### 10. Version History
- 1.0.0: Initial approved rule.



5.1. RULE-INDEX.md
Đây là danh mục tra cứu toàn hệ thống.

Ví dụ:
BR-ID	Domain	Category	Priority	Status
BR-CORE-001	Platform	CORE	CRITICAL	ACTIVE
BR-CORE-002	Platform	CORE	CRITICAL	ACTIVE
BR-STU-001	Students	CORE	CRITICAL	ACTIVE
BR-STU-002	Students	PROCESS	HIGH	ACTIVE
BR-SAL-001	Sales	CORE	HIGH	ACTIVE
BR-FIN-001	Finance	CORE	CRITICAL	ACTIVE

RULE-INDEX nên được sinh tự động từ các file YAML, không để Developer cập nhật thủ công.

VI. Change Governance – Quản trị thay đổi linh hoạt
Bạn chọn Flexible Approval. Tôi đề xuất mô hình:

Developer được quyền đề xuất và triển khai thay đổi trên nhánh riêng; người quản lý review sau khi có kết quả kiểm thử, nhưng trước khi Merge vào nhánh chính hoặc Release.

Điều này tạo sự linh hoạt mà vẫn bảo vệ được Core Rule.
6.1. Phân biệt ba trường hợp
Loại thay đổi	Quyền thực hiện
Tạo tính năng mới, không ảnh hưởng Rule	Developer chủ động
Thay đổi Process / Config Rule	Developer đề xuất, quản lý review
Thay đổi Core Rule	Bắt buộc phê duyệt trước Merge

Không được hiểu Flexible là cho phép đưa thay đổi Core lên Production trước khi có phê duyệt.
6.2. Quy trình Change Request
1. DEVELOPER PROPOSES
   
   Tạo yêu cầu thay đổi, khai báo BR-ID liên quan.
2. AI IMPACT ANALYSIS
   
   AI phân tích Rule, module, database, service và test liên quan.
3. DEVELOPMENT
   
   Developer triển khai trên branch riêng.
4. AUTOMATED VALIDATION
   
   Chạy Business Rule Tests và Regression Tests.
5. MANAGER REVIEW
   
   Người quản lý xem xét tác động và kết quả.
6. APPROVAL & MERGE
   
   Được duyệt mới được Merge vào nhánh bảo vệ.
7. RULE VERSIONING
   
   Cập nhật YAML, Markdown, Change Log nếu cần.

6.3. Mẫu Change Request YAML
changes/proposals/BR-CHANGE-001.yaml

change_id: BR-CHANGE-001

title: Update Student Sale Assignment Workflow

change_type: MODIFY

requester:
  developer: developer01
  department: IT

created_at: "2026-11-19"

affected_rules:
  - BR-STU-001
  - BR-CORE-001

affected_modules:
  - Students
  - Sales

reason: >
  Bổ sung khả năng chuyển Sale phụ trách
  theo quy trình phân quyền mới.

impact_level: HIGH

implementation:
  branch: feature/student-sale-assignment
  files: []

validation:
  business_rule_tests: PENDING
  regression_tests: PENDING

approval:
  required: true
  status: PENDING
  reviewer: CRMManager

workflow:
  status: PROPOSED

decision:
  approved_by: null
  approved_at: null
  comments: null



6.4. Trạng thái Change Request
DRAFT
  |
  v
PROPOSED
  |
  v
ANALYZING
  |
  v
IN_DEVELOPMENT
  |
  v
VALIDATING
  |
  v
PENDING_REVIEW
  |
  +------> REJECTED
  |
  v
APPROVED
  |
  v
MERGED
  |
  v
RELEASED


Các trạng thái bổ sung:
- BLOCKED: không thể triển khai do vi phạm Rule.
- CANCELLED: người đề xuất hủy.
- NEEDS_REVISION: cần chỉnh sửa trước khi duyệt.
Một Change Request phải lưu được trạng thái, người thực hiện và lịch sử quyết định. Không cho phép chỉ sửa trường status: APPROVED trong YAML mà không có bằng chứng phê duyệt tương ứng trong Git/PR.
VII. AI Agent Governance – Tích hợp Antigravity và Claude Code
Đây là phần rất quan trọng vì bạn đang phát triển hệ thống AI Agent hỗ trợ CRM.

Tôi đề xuất tạo một quy trình có tên:

BRG-AI Protocol – Business Rule Compliance Protocol

Mục tiêu: bất kể Developer sử dụng Antigravity, Claude Code hay AI Agent khác, tất cả đều phải đi qua cùng một quy trình.
7.1. Cấu trúc AI Rules
AGENTS.md tại thư mục gốc:

# CRM DEVELOPMENT GOVERNANCE

## 1. Mandatory Rules
Before modifying CRM source code, the Agent MUST:

1. Read the project architecture rules.
2. Read BRG-MASTER.md.
3. Identify the affected modules.
4. Search relevant Business Rules.
5. Perform Business Rule Impact Analysis.
6. Identify required tests.

## 2. Core Business Rules

- Never modify an ACTIVE CORE rule without approval.
- Never silently change existing business behavior.
- Never remove a business constraint to make tests pass.
- Never bypass Business Rule Tests.
- Never invent missing business requirements.

## 3. Development Constraints

- Preserve existing ASP.NET Core MVC architecture.
- Preserve Company.Framework conventions.
- Follow existing Module Generator standards.
- Do not introduce a new architecture without approval.
- Avoid unnecessary modifications to existing large files.

## 4. Required Deliverables

For every requirement, generate:

- Requirement Analysis
- Business Rule Impact Report
- Development Plan
- Test Report
- Change Request when required

## 5. Validation

Before completion:

- Run relevant Unit Tests.
- Run Business Rule Tests.
- Run Regression Tests.
- Check affected modules.
- Report all unresolved violations.

## 6. Failure Policy

If a required Business Rule is violated:

STOP implementation of the violating change.

Report:
- Rule ID
- Violating operation
- Affected files
- Risk level
- Suggested correction

Never report success when validation has not completed.



7.2. BRG-MASTER.md
File này là chỉ thị trung tâm cho AI.
.ai/brg/BRG-MASTER.md


Nội dung cần có:
1. BRG là nguồn chuẩn quản trị nghiệp vụ.
2. Thứ tự ưu tiên Rule.
3. Cách tìm kiếm Rule theo module.
4. Cách đọc YAML và Markdown.
5. Quy trình Impact Analysis.
6. Quy định không được tự ý sửa Core Rule.
7. Quy trình tạo Change Request.
8. Quy định tạo và chạy Test.
9. Quy trình xuất báo cáo.
AI phải đọc tài liệu này trước khi xử lý yêu cầu liên quan đến CRM.
7.3. AI phải thực hiện 5 bước bắt buộc
STEP 01
DISCOVER RULES

Tìm kiếm Rule liên quan đến Requirement, module, service, entity và dữ liệu.


STEP 02
ANALYZE IMPACT

Xác định Rule bị ảnh hưởng, mức độ rủi ro và các phụ thuộc.


STEP 03
PLAN DEVELOPMENT

Liệt kê file cần thay đổi, file không được thay đổi, Test cần bổ sung.


STEP 04
IMPLEMENT & VALIDATE

Viết code, chạy Test, xác minh hành vi nghiệp vụ.


STEP 05
GENERATE COMPLIANCE REPORT

Xuất kết quả kiểm tra và các Rule chưa được xác minh.


7.4. Ví dụ tình huống thực tế
Developer yêu cầu AI:
Bổ sung tính năng cho phép Sale chuyển học viên sang Sale khác, đồng thời cập nhật báo cáo doanh số.

AI phải trả về phân tích trước khi sửa code:
BRG Impact Analysis
HIGH RISK
Affected Rules
Rule	Nội dung	Đánh giá
BR-STU-001	Lịch sử phân công Sale	Critical
BR-SAL-001	Quy tắc ghi nhận doanh số	High
BR-CORE-001	Phân quyền người dùng	Critical

Affected Modules
- Students
- Sales
- Reports
Development Constraints
- Không xóa lịch sử Sale cũ.
- Không tự động thay đổi doanh số quá khứ.
- Phải xác định quy tắc tính doanh số trước và sau khi chuyển Sale.
- Phải giữ nguyên kiểm soát phân quyền.
Required Tests
- Sale Assignment History Test.
- Sales Revenue Calculation Test.
- Permission Validation Test.
- Regression Test.
Development Plan Required

AI chưa được phép tự quyết định doanh số thuộc Sale cũ hay Sale mới nếu Rule hiện tại chưa quy định rõ. Phải đưa ra câu hỏi hoặc đề xuất Change Request.
7.5. Tích hợp MCP
Ở giai đoạn đầu, không cần xây dựng MCP Server phức tạp.

Có thể xây dựng 5 công cụ logic:
Tool	Chức năng
brg.search_rules	Tìm kiếm Business Rule
brg.get_rule	Lấy chi tiết Rule
brg.analyze_impact	Phân tích ảnh hưởng
brg.validate_compliance	Kiểm tra tuân thủ
brg.create_change_request	Tạo yêu cầu thay đổi

Ví dụ:
{
  "tool": "brg.search_rules",
  "arguments": {
    "module": "Students",
    "keywords": [
      "Sale Assignment",
      "Assignment History"
    ],
    "include_dependencies": true
  }
}


Đầu ra mong muốn:
{
  "rules": [
    {
      "id": "BR-STU-001",
      "priority": "CRITICAL",
      "status": "ACTIVE",
      "protection": "STRICT"
    }
  ]
}


MCP chỉ là giao diện truy xuất và hỗ trợ thao tác. Quyền phê duyệt cuối cùng vẫn phải được kiểm tra ở hệ thống quản lý thay đổi, không được tin vào kết quả do AI tự khai báo.

VIII. Business Rule Testing – Cơ chế bảo vệ tự động
Tôi đề xuất dùng xUnit kết hợp Moq và FluentAssertions theo hệ sinh thái kiểm thử hiện có.

Không bắt buộc đưa Business Rule vào một framework mới.
8.1. Phân loại Test
Loại Test	Mục đích
BR Unit Test	Kiểm tra từng quy tắc
BR Integration Test	Kiểm tra Service và Database
BR Regression Test	Phát hiện lỗi nghiệp vụ cũ
BR Contract Test	Kiểm tra hợp đồng giữa module
BR Data Integrity Test	Kiểm tra tính toàn vẹn dữ liệu

8.2. Quy tắc liên kết Test với BR-ID
Mỗi Test phải có thể truy xuất về Rule.

Ví dụ:

Tests/BusinessRules/Students/BR_STU_001_Tests.cs

using Xunit;
using FluentAssertions;

namespace BusinessRules.Tests.Students;

[Trait("Category", "BusinessRule")]
[Trait("BusinessRule", "BR-STU-001")]
public class BR_STU_001_Tests
{
    [Fact]
    [Trait("TestId", "BR-STU-001-T01")]
    public void AssignmentHistory_ShouldPreservePreviousSale()
    {
        // Arrange
        var previousSaleId = "SALE_A";
        var newSaleId = "SALE_B";

        var history = new List<string>
        {
            previousSaleId
        };

        // Act
        history.Add(newSaleId);

        // Assert
        history.Should().Contain(previousSaleId);
        history.Should().Contain(newSaleId);
        history.Should().HaveCount(2);
    }
}



Đây là ví dụ minh họa cho quy tắc bảo toàn lịch sử, chưa phải Integration Test thực tế với Database CRM.

Test production phải kiểm tra Service hiện có và dữ liệu thật trong môi trường test, không chỉ kiểm tra một List<string> độc lập.
8.3. Các trường hợp bắt buộc
Với một Core Rule, tối thiểu cần:
- Happy Path: nghiệp vụ hợp lệ.
- Invalid Path: nghiệp vụ không hợp lệ.
- Permission Path: người dùng không đủ quyền.
- Data Integrity: dữ liệu không bị mất hoặc sai.
- Regression Path: chức năng cũ vẫn hoạt động.
8.4. Kiểm tra độ bao phủ
Không nên chỉ dựa vào Code Coverage.

BRG phải có thêm Rule Coverage:
\[
RuleCoverage =
\frac{Số\ Rule\ có\ Test\ hợp\ lệ}
{Tổng\ số\ Rule\ bắt\ buộc\ có\ Test}
\times 100\%
\]

Ví dụ:
Business Rule Coverage
100%


10 Core Rules

10 có Test hợp lệ

Số liệu minh họa, không phải kết quả đo từ CRM hiện tại.
Một Rule chỉ được tính là có Test hợp lệ khi Test tồn tại, được liên kết chính xác với BR-ID và chạy thành công trong pipeline.
8.5. Quy tắc chặn Merge
Tôi đề xuất:
Điều kiện	Kết quả
YAML không hợp lệ	Block
BR-ID trùng	Block
Core Rule bị sửa trái phép	Block
Core Test thất bại	Block
Thiếu Test cho Core Rule mới	Block
Có vi phạm dependency	Block
Thiếu Impact Report	Block
Process Rule thay đổi, chưa review	Cảnh báo / chờ review
Tính năng mới không ảnh hưởng Rule	Cho phép tiếp tục

Không được để AI tự đặt trạng thái PASS nếu pipeline chưa thực sự chạy.

IX. Tích hợp vào Company.Framework và Module Generator
Đây là phần cần chú ý để BRG trở thành tiêu chuẩn lâu dài chứ không phải một bộ tài liệu độc lập.

Tôi khuyên không thay đổi Generator V4 hiện tại. Chỉ bổ sung một bước kiểm tra BRG sau khi Generator tạo module.
9.1. Quy trình Generator mới
Existing Module Generator V4
          |
          v
Generate Module Structure
          |
          v
BRG Integration
          |
          +--> Generate BRG Reference
          |
          +--> Generate Test Template
          |
          +--> Generate Module Rule Index
          |
          v
BRG Validation
          |
          v
Module Ready


9.2. Ví dụ cấu trúc module sau khi sinh
Modules/
└── Students/
    ├── StudentsModule.cs
    ├── Controllers/
    ├── Services/
    ├── Models/
    ├── Validators/
    │
    └── Docs/
        └── business-rules.md


File business-rules.md:
# Students Module – Business Rules

## Platform Rules

- BR-CORE-001
- BR-CORE-002

## Module Rules

- BR-STU-001
- BR-STU-002

## Mandatory Requirements

1. Follow all ACTIVE rules.
2. Do not modify STRICT rules.
3. Perform Impact Analysis before changes.
4. Run related Business Rule Tests.

## Rule Source

.requirement-router/governance/business-rules/rules/


Generator không nên sao chép toàn bộ Rule YAML vào từng module vì dễ phát sinh nhiều bản khác nhau.

Chỉ sinh file tham chiếu đến nguồn chuẩn.
9.3. Bổ sung vào PowerShell Generator V4
Tôi đề xuất tạo một script độc lập:

init-brg-v1.ps1

Nhiệm vụ:
1. Kiểm tra cấu trúc BRG.
2. Tạo thư mục nếu chưa có.
3. Sinh các file mẫu còn thiếu.
4. Kiểm tra trùng BR-ID.
5. Kiểm tra Rule Index.
6. Kiểm tra các module đã có tham chiếu BRG.
7. Báo cáo kết quả.
Lệnh sử dụng dự kiến:
# Kiểm tra trạng thái BRG
.\init-brg-v1.ps1 -Mode Validate

# Khởi tạo cấu trúc BRG
.\init-brg-v1.ps1 -Mode Init

# Kiểm tra module
.\init-brg-v1.ps1 -Mode Module -Module Students

# Tạo báo cáo
.\init-brg-v1.ps1 -Mode Report


Các lệnh trên là giao diện thiết kế đề xuất, chưa phải script đã được triển khai.

Nguyên tắc an toàn: Init phải idempotent, không ghi đè file đã tồn tại. Chỉ tạo mới hoặc báo cần cập nhật. Không sửa các file Generator V4 hiện hữu khi chưa kiểm tra nội dung và điểm mở rộng.

X. CI/CD – Tự động bảo vệ Business Rule
Đề xuất sử dụng GitHub Actions nếu CRM đang sử dụng GitHub Actions; nếu đang dùng pipeline khác thì giữ nguyên nền tảng đó và tích hợp các bước BRG tương ứng.
10.1. Pipeline BRG
name: BRG Validation

on:
  pull_request:
    branches:
      - main
      - develop

jobs:
  brg-validation:
    runs-on: windows-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.13"

      - name: Install BRG Dependencies
        run: |
          pip install PyYAML jsonschema

      - name: Validate Business Rules
        shell: pwsh
        run: |
          ./scripts/brg/validate-rules.ps1

      - name: Validate Protected Rules
        shell: pwsh
        run: |
          ./scripts/brg/check-protected-rules.ps1

      - name: Run Business Rule Tests
        shell: pwsh
        run: |
          dotnet test Tests/BusinessRules/BusinessRules.Tests.csproj

      - name: Generate BRG Report
        shell: pwsh
        if: always()
        run: |
          ./scripts/brg/generate-report.ps1


Đây là skeleton pipeline. Khi triển khai phải bổ sung so sánh BRG với base branch, kiểm tra quyền phê duyệt, cấu hình .NET SDK phù hợp và xuất artifact báo cáo.

Không nên dùng windows-latest một cách mặc định nếu pipeline hiện tại đã có môi trường build Windows hoặc self-hosted phù hợp. Có thể tái sử dụng runner hiện có.
10.2. Cơ chế bảo vệ Rule
Một điểm rất quan trọng: không chỉ kiểm tra nội dung YAML hiện tại mà phải so sánh với phiên bản ở nhánh đích.

Ví dụ:
Base Branch:
BR-STU-001 v1.0.0

Pull Request:
BR-STU-001 v1.0.0
         |
         +-- business_constraints bị xóa


Pipeline phải phát hiện:
BRG VIOLATION

Rule: BR-STU-001
Type: PROTECTED_RULE_MODIFIED

Changed:
- business_constraints

Protection: STRICT

Approval: NOT VERIFIED

Result: BLOCK MERGE


Để tránh giả mạo trạng thái duyệt bằng YAML, pipeline phải kiểm tra PR review hoặc cơ chế phê duyệt đáng tin cậy của Git provider.

XI. Impact Analysis – Phân tích ảnh hưởng
Đây là thành phần quan trọng để ngăn việc một tính năng mới làm hỏng các nghiệp vụ cũ.

Tôi đề xuất mỗi Requirement phải tạo được một Impact Report.

Ví dụ:

changes/proposals/BR-CHANGE-001-impact.yaml

report_id: BRG-IMPACT-001

requirement: >
  Add student transfer between Sale employees.

analysis_status: COMPLETED

affected_rules:
  - id: BR-STU-001
    impact: DIRECT
    risk: CRITICAL

  - id: BR-SAL-001
    impact: INDIRECT
    risk: HIGH

  - id: BR-CORE-001
    impact: INDIRECT
    risk: HIGH

affected_modules:
  - Students
  - Sales
  - Reports

affected_components:
  database:
    - Students
    - StudentAssignmentHistory

  services:
    - StudentAssignmentService

  reports:
    - SalesRevenueReport

risk_assessment:
  data_integrity: HIGH
  authorization: HIGH
  backward_compatibility: MEDIUM
  financial_impact: HIGH

required_tests:
  - BR-STU-001-T01
  - BR-STU-001-T02
  - BR-SAL-001-T01

violations: []

unresolved_questions:
  - id: Q01
    question: >
      How should historical revenue be attributed
      after Sale reassignment?
    status: OPEN

recommendation: NEEDS_BUSINESS_CLARIFICATION

approval:
  required: true
  status: PENDING



11.1. Mức độ rủi ro
Mức	Ý nghĩa	Hành động
CRITICAL	Ảnh hưởng Core / dữ liệu tài chính	Dừng để review
HIGH	Ảnh hưởng nhiều module	Review bắt buộc
MEDIUM	Ảnh hưởng một module	Test và review
LOW	Thay đổi giao diện / không ảnh hưởng Rule	Quy trình thông thường

Impact Analysis của AI là kết quả phân tích, không phải bằng chứng rằng tất cả ảnh hưởng đã được tìm thấy. Cần kết hợp truy vấn dependency, tìm kiếm code, SQL schema và kiểm thử.
XII. Quy tắc ưu tiên và giải quyết xung đột
Vì BRG áp dụng toàn Platform nên phải xác định rõ khi nào Platform Rule và Module Rule mâu thuẫn.

Tôi đề xuất thứ tự:
LEVEL 1 – PLATFORM CORE RULE

Quy tắc cốt lõi toàn CRM


LEVEL 2 – PLATFORM TECHNICAL RULE

Kiến trúc và tiêu chuẩn kỹ thuật


LEVEL 3 – MODULE BUSINESS RULE

Quy tắc từng module


LEVEL 4 – MODULE CONFIGURATION

Tham số và cấu hình nghiệp vụ


Lưu ý: Đây là thứ tự ưu tiên khi đánh giá xung đột, không có nghĩa Platform Technical Rule được phép ghi đè Platform Core Rule.

Ví dụ:
- Platform Rule quy định phải lưu lịch sử phân công.
- Students Module muốn tối ưu bằng cách chỉ cập nhật SaleUserId.
- Module Rule không được phép vô hiệu hóa Platform Rule.
Nếu có xung đột, hệ thống phải tạo báo cáo RULE_CONFLICT, không tự chọn một quy tắc để bỏ qua.

XIII. Các tài liệu Governance bắt buộc
Để BRG có thể vận hành lâu dài, tôi đề xuất chuẩn hóa 6 tài liệu chính.
File	Vai trò	Người chịu trách nhiệm
README.md	Hướng dẫn sử dụng BRG	Tech Lead
GOVERNANCE.md	Nguyên tắc quản trị	Business Owner + Tech Lead
RULE-INDEX.md	Danh mục Rule	BRG Generator
RULE-CHANGE-POLICY.md	Chính sách thay đổi	Business Owner
RULE-PRIORITY.md	Thứ tự ưu tiên	Architecture Owner
CHANGELOG.md	Lịch sử thay đổi	BRG Process

Nội dung tối thiểu của GOVERNANCE.md:
# BUSINESS RULE GOVERNANCE

## 1. Purpose
Protect the business logic of CRM Platform.

## 2. Scope
All CRM modules and shared components.

## 3. Source of Truth
.requirement-router/governance/business-rules/

## 4. Rule Classification
CORE / PROCESS / CONFIG / TECH

## 5. Rule Identification
Every rule must have a unique BR-ID.

## 6. Protection
CORE rules are protected.

## 7. Development
Every requirement must pass Impact Analysis.

## 8. Testing
Every protected rule must have automated tests.

## 9. Change Management
All changes must be traceable.

## 10. Approval
CORE rule changes require approval before merge.

## 11. AI Compliance
All AI agents must follow BRG protocol.

## 12. Architecture
BRG must preserve existing CRM architecture.


XIV. Kế hoạch triển khai BRG 1.0
Tôi không khuyến nghị triển khai toàn bộ cùng lúc. Nên chia thành 4 Sprint.
Sprint 1 – Foundation
Nền tảng

Dự kiến 3–5 ngày
- Tạo cấu trúc thư mục.
- Tạo Governance Documents.
- Tạo YAML Schema.
- Tạo Rule Templates.
- Tạo BR-ID Convention.
- Xác định Business Owner và Technical Owner.
  
  Deliverable: BRG Registry v1.0


Sprint 2 – Validation & Testing

Dự kiến 3–5 ngày
- Viết PowerShell Validation Scripts.
- Xây dựng YAML Validator.
- Tạo Business Rule Test Project.
- Tạo Rule Coverage Report.
- Kiểm tra Protected Rules.
  
  Deliverable: BRG Validation v1.0


Sprint 3 – AI Governance

Dự kiến 3–5 ngày
- Tích hợp AGENTS.md.
- Tạo BRG-MASTER.md.
- Tích hợp Claude Code Rules.
- Tích hợp Antigravity Rules.
- Xây dựng Impact Analysis.
- Tạo Change Request Workflow.
  
  Deliverable: BRG AI Protocol v1.0


Sprint 4 – Platform Integration

Dự kiến 3–5 ngày
- Tích hợp Module Generator V4.
- Tạo CI/CD Validation.
- Tích hợp Git PR Approval.
- Tạo báo cáo Compliance.
- Chạy thử trên Students và Sales.
  
  Deliverable: BRG Platform v1.0


Tổng thời gian dự kiến
12–20 ngày

Ước lượng cho một Developer đã hiểu hệ thống; chưa bao gồm thời gian Business Owner khảo sát và xác nhận nghiệp vụ thực tế.
XIV.1. Thứ tự áp dụng trong CRM hiện tại
Tôi đề xuất bắt đầu từ 3 nhóm nghiệp vụ:
Ưu tiên	Module	Lý do
1	Students	Nhiều trạng thái và quy trình phân công
2	Sales	Liên quan doanh số, nhân viên và lịch sử
3	Finance	Liên quan học phí, tiền và tính toàn vẹn dữ liệu

Đặc biệt với Students, cần xác minh các nghiệp vụ hiện hữu như:
- Trạng thái học viên.
- Chuyển Sale.
- Chuyển chi nhánh.
- Bảo lưu.
- Chờ duyệt học phí.
- Đã cọc.
- Đang học.
- Lịch sử phân công.
Không tự suy ra các trạng thái được phép chuyển đổi chỉ từ tên trạng thái. Phải khảo sát code và quy trình thực tế trước khi đưa vào Registry.

XV. Tiêu chí nghiệm thu BRG 1.0
BRG chỉ được coi là hoàn thành khi đáp ứng các điều kiện sau:
ID	Tiêu chí nghiệm thu	Bắt buộc
AC-01	Có cấu trúc thư mục chuẩn	Có
AC-02	Có YAML Schema	Có
AC-03	Có Markdown Rule Template	Có
AC-04	Không trùng BR-ID	Có
AC-05	Có cơ chế phát hiện sửa Core Rule	Có
AC-06	Có Change Request	Có
AC-07	Có Impact Analysis	Có
AC-08	Có Business Rule Test	Có
AC-09	Có CI/CD Gate	Có
AC-10	Có AI Governance	Có
AC-11	Generator V4 tương thích	Có
AC-12	Không làm thay đổi kiến trúc CRM	Có

Các tiêu chí vận hành bổ sung:
- 100% Core Rule đã được phê duyệt có Test.
- 100% Core Rule thay đổi có bằng chứng phê duyệt.
- 100% Change Request có lịch sử truy xuất.
- Không có Rule đang ACTIVE bị thiếu chủ sở hữu.
- Không có lỗi BRG nghiêm trọng còn tồn tại khi Release.
Đặc biệt, trong lần triển khai đầu tiên cần có một giai đoạn kiểm kê và xác nhận nghiệp vụ. Không thể đặt mục tiêu 100% Rule Coverage ngay khi chưa xác định đầy đủ các Rule thực tế.

XVI. Những điều tuyệt đối không nên làm
Tôi muốn nhấn mạnh 6 sai lầm cần tránh:
1. Không để AI tự tạo Core Rule chính thức. AI được đề xuất, Business Owner xác nhận.
2. Không biến mọi dòng code thành Business Rule. Chỉ quản lý những quy tắc có ý nghĩa nghiệp vụ hoặc bảo vệ kiến trúc.
3. Không tạo một Business Rule Engine phức tạp để thay thế toàn bộ Service hiện tại.
4. Không để Rule YAML và Markdown tồn tại hai nội dung mâu thuẫn.
5. Không coi Test PASS là bằng chứng duy nhất rằng nghiệp vụ đúng. Test phải được đối chiếu với quy định đã được Business Owner xác nhận.
6. Không cho phép sửa trực tiếp Rule trong Production hoặc tự động đồng bộ Rule chưa được duyệt.
XVII. Quyết định cuối cùng về kiến trúc BRG 1.0
Tôi đề xuất chốt các quyết định sau để tránh BRG phát triển lệch hướng.
Thành phần	Quyết định
Kiến trúc	Governance độc lập, tích hợp Platform
Framework	Giữ nguyên Company.Framework
CRM	Giữ ASP.NET Core MVC
Database	Không thay đổi
Rule Storage	YAML + Markdown + Git
Test	xUnit + FluentAssertions + Moq
Automation	PowerShell + Python
AI	Antigravity + Claude Code
AI Integration	MCP khi cần
Version Control	Git
Approval	Developer đề xuất, Manager review
Core Protection	Phải duyệt trước Merge
Module Generator	Mở rộng bằng bước tích hợp độc lập

17.1. Một cải tiến tôi khuyên nên đưa vào ngay từ BRG 1.0
Đó là Business Rule Traceability – Truy xuất nguồn gốc nghiệp vụ.

Mỗi quy tắc phải liên kết được theo chuỗi:
Business Requirement

Yêu cầu từ doanh nghiệp


Business Rule – BR-ID

Quy định đã được xác nhận


Implementation

Service / Controller / Entity / Database


Business Rule Tests

Test ID / Test Result


Change History & Approval

Ai đề xuất – Ai thực hiện – Ai phê duyệt


Ví dụ, nếu một Developer sửa StudentAssignmentService, BRG có thể giúp truy ngược:
- Service này thực thi BR-STU-001.
- BR-STU-001 được xác nhận bởi Business Owner.
- BR-STU-001 có ba Test bảo vệ.
- Thay đổi code đã tác động đến Rule nào.
- Thay đổi đó đã được phê duyệt hay chưa.
Đây là nền tảng để sau này xây dựng một hệ thống AI kiểm soát chất lượng phát triển CRM thực sự.

XVIII. Lộ trình phát triển tiếp theo
Tôi khuyên không nên bắt đầu bằng việc viết hàng loạt Business Rule ngay lập tức.

Nên triển khai theo thứ tự:
1. Hoàn thiện bộ khung BRG 1.0.
2. Kiểm tra tương thích với Company.Framework và Generator V4.
3. Thử nghiệm trên Students.
4. Đo khả năng phát hiện vi phạm.
5. Mở rộng sang Sales, Finance và các module còn lại.
Một nguyên tắc cần giữ xuyên suốt: BRG phải bảo vệ được nghiệp vụ hiện tại trước khi được sử dụng để quản lý nghiệp vụ mới.

---

XIX. Hướng dẫn Tích hợp & Chia sẻ BRG qua Git

Để áp dụng BRG cho các nhánh code tương tự và mọi thành viên cùng sử dụng mà không làm ảnh hưởng đến codebase hay vô tình đưa file cá nhân lên Git, giải pháp tối ưu là xây dựng BRG thành một bộ tài nguyên dùng chung (**Shared Governance Package**) tại `governance/brg/`.

### 1. Kiến trúc Git đề xuất (Phương án A - Nằm trong Repo CRM)
``
CRM/
├── .gitignore
├── Modules/
├── Tests/
├── governance/
│   └── brg/
│       ├── VERSION
│       ├── README.md
│       ├── GOVERNANCE.md
│       ├── RULE-INDEX.md
│       ├── rules/
│       ├── schemas/
│       ├── templates/
│       ├── scripts/
│       ├── ai/
│       └── docs/
└── .github/
    └── workflows/
``

### 2. Cấu hình Whitelist trong .gitignore
Để đảm bảo thư mục `governance/brg/` và các file quy tắc được Git quản lý đầy đủ mà không lộ file rác, thêm đoạn whitelist sau vào cuối `.gitignore`:

``gitignore
# ==========================================
# BRG - Shared Governance
# ==========================================
/governance/*
!/governance/brg/
!/governance/brg/**

# Shared AI instructions
!/AGENTS.md
``

### 3. Kiểm tra file có bị Git Ignore không
``powershell
git check-ignore -v governance/brg/README.md
git check-ignore -v governance/brg/rules/core/BR-CORE-001/rule.yaml
git check-ignore -v AGENTS.md
``
- Nếu không trả về kết quả: file không bị ignore (đã whitelist thành công).

### 4. Đồng bộ BRG sang các nhánh khác (develop, release, feature)
Sau khi BRG được Commit và Merge vào nhánh `develop`, các nhánh khác có thể đồng bộ nhanh chóng:
``powershell
# Đồng bộ sang nhánh release/hero-english
git fetch origin
git switch release/hero-english
git merge origin/develop
git push origin release/hero-english
``

Hoặc dùng `cherry-pick` nếu chỉ muốn đưa riêng commit BRG sang nhánh độc lập:
``powershell
git switch release/hero-chinese
git cherry-pick <commit-hash-brg>
git push origin release/hero-chinese
``

### 5. Nguyên tắc cho toàn bộ Developer
Sau khi kéo code (`git pull origin develop`), toàn bộ thành viên đều tự động có:
- Danh mục quy tắc [RULE-INDEX.md](RULE-INDEX.md).
- Bộ 3 tệp chuẩn cho mỗi quy tắc (`rule.yaml`, `rule.md`, `rule-visual-guide.md`).
- Bộ công cụ kiểm định tự động trong `scripts/brg/`.
- Quy chuẩn AI Agent trong `AGENTS.md`.
Không cần cài đặt thủ công thêm bất kỳ phần mềm hay DB table nào.