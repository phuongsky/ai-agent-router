# Hướng dẫn phát triển Governance Packs cho `ai-agent-router`

> Mục tiêu: biến "Cấu trúc nâng cấp" của `investigation` thành **một cơ chế chung**.
> Chạy một lệnh `arr` là sinh ra thư mục `.investigation` trong `governance/`, kèm các file dùng chung
> (`README.md`, `AGENTS.md`...), và áp dụng cho **mọi module** trong `modules.json`, không chỉ `class` hay `student`.
> Cùng cơ chế này dùng lại được cho các pack sau (`.forensics`, `.audit`, `.diagnostics`...).

Phiên bản repo được khảo sát: `ai-agent-router` 2.1.0 (đã clone và đọc `cli.py`, `core.py`, `AGENTS.md`, `skills/`, `tests/`).
Phần engine ở mục 8 đã được chạy thử độc lập (xem file `engine.py` đi kèm), chưa tích hợp vào repo.

---

## 1. Tóm tắt quyết định

| # | Quyết định | Lý do |
|---|---|---|
| 1 | Giữ `arr governance` làm cửa vào, thêm `pack add`, `pack list`, `sync`, `validate` | Khớp CLI hiện có, không thêm lệnh cấp cao nhất |
| 2 | **Business module** (trong `modules.json`) = **domain** của pack. Mỗi module tự có thư mục domain | Thêm module mới chỉ cần `arr governance sync` |
| 3 | Mỗi pack là **một thư mục tự chứa** `.investigation/` có README, AGENTS, manifest riêng | Người đọc và Agent chỉ cần mở một chỗ |
| 4 | Ứng xử chung (guardrails, chuẩn bằng chứng, mức tin cậy, định dạng đầu ra) nằm ở `governance/.ai/common/` | Một nơi duy nhất cho mọi pack, đúng nguyên tắc BRG-01 |
| 5 | Template là **file thật** trong `src/requirement_router/governance/packs/<pack>/templates/`, không thêm chuỗi vào `core.py` | `core.py` đã 3.190 dòng, chứa toàn bộ template dưới dạng chuỗi |
| 6 | Hai loại file sinh ra: **seed** (sinh một lần, người dùng sở hữu) và **managed** (máy sinh lại được), kèm lockfile băm nội dung | `--force` hiện ghi đè cả file người dùng đã sửa, quá nguy hiểm khi nhiều pack |
| 7 | Chỉ mục `manifest.json` **sinh tự động** từ frontmatter + cây thư mục | Không còn hai nơi phải sửa tay cùng lúc |
| 8 | Kiểm tra bằng Python (`arr governance validate`), không thêm script `.ps1` | Chạy mọi hệ điều hành và CI |

---

## 2. Hiện trạng repo và các điểm cần xử lý

| Hiện trạng (đã xác minh trong code) | Hệ quả | Cách xử lý trong hướng dẫn này |
|---|---|---|
| `arr governance init` tạo `.requirement-router/governance/` gồm `.sleuth/`, `.doc/`, `.dbs/`, `business-rules/`, `scripts/brg/`, `.ai/brg/` | `.investigation/` nên theo cùng quy ước thư mục dấu chấm | Thêm `.investigation/` ngang hàng |
| Một pack bị rải nhiều nơi (BRG nằm ở `business-rules/`, `scripts/brg/`, `.ai/brg/`) | Khó thêm/gỡ pack | Pack mới tự chứa trong một thư mục |
| Toàn bộ template là chuỗi Python trong `core.py` | Thêm pack = phình `core.py` | Template là file thật, engine riêng |
| `init_governance(force=True)` ghi đè mọi file đã tồn tại | Mất nội dung người dùng đã sửa | Lockfile + `seed`/`managed`, chỉ ghi đè file chưa bị sửa |
| Script kiểm tra chỉ có PowerShell | Không chạy trên macOS/Linux/CI | `arr governance validate` bằng Python |
| Dependency chỉ có `mcp`; manifest toàn JSON | Không nên thêm PyYAML | Manifest là JSON; frontmatter dùng một tập con YAML (mục 6.3) |
| `arr sync context` đã quản lý khối `<!-- arr:begin v1 -->` trong `AGENTS.md`, giới hạn dưới 2 KiB | Đã có cơ chế "khối được quản lý" | Tái sử dụng, chỉ thêm 2-3 dòng trỏ tới governance |
| `.sleuth/` đã tồn tại (khám phá, ý tưởng) và trùng tên với capability `sleuth` | Agent và người đọc dễ nhầm | Mục 7.4 |

**Rủi ro cần biết về thư mục dấu chấm:** nhiều công cụ tìm kiếm (ví dụ `ripgrep` mặc định) bỏ qua thư mục ẩn,
nên Agent có thể không thấy `.investigation/` khi tìm theo từ khóa. Cách giảm thiểu: khối `AGENTS.md` ở gốc dự án
và `governance/AGENTS.md` luôn ghi **đường dẫn tường minh**, và Agent đi theo `manifest.json` thay vì tìm kiếm.

---

## 3. Mô hình khái niệm

```
Business Module   = business area trong modules.json         (students, teachers, reports...)   [đã có]
Governance Pack   = một nhóm chức năng quản trị tự chứa      (.investigation, .dbs, .doc...)    [mở rộng]
Domain            = hồ sơ kiến thức của MỘT module trong pack (.investigation/domains/students/) [mới]
Workflow          = kịch bản theo tình huống, liên kết domain + capability                      [mới]
Capability        = phương pháp dùng chung, không biết gì về module cụ thể                      [mới]
```

Quy tắc ghép nối: Workflow khai báo `domains` và `capabilities` trong frontmatter. Capability không bao giờ chứa tên module.
Domain không chứa cách điều tra. Nhờ vậy thêm module (employee, branch...) chỉ sinh thêm một thư mục domain.

---

## 4. Cấu trúc thư mục đích

Sau `arr governance init` rồi `arr governance pack add investigation`:

```text
.requirement-router/
├── modules.json
├── requirements/<module>/...
└── governance/
    ├── README.md                    # [có sẵn] + khối chỉ mục pack tự sinh
    ├── AGENTS.md                    # [MỚI] cửa vào cho Agent trong governance (≤60 dòng)
    ├── governance.json              # [MỚI, managed] danh sách pack đã cài + phiên bản + module
    │
    ├── .ai/
    │   ├── brg/                     # [có sẵn] chỉ thị AI cho Business Rule Governance
    │   └── common/                  # [MỚI] ỨNG XỬ CHUNG cho mọi pack
    │       ├── GUARDRAILS.md        #   chỉ đọc, bảo mật PII, không kết luận khi thiếu bằng chứng
    │       ├── EVIDENCE-STANDARD.md #   loại và chất lượng bằng chứng
    │       ├── CONFIDENCE-LEVELS.md #   thang mức tin cậy
    │       ├── OUTPUT-STANDARD.md   #   cấu trúc báo cáo, ngôn ngữ, trích nguồn
    │       ├── PACK-CONTRACT.md     #   hợp đồng mọi pack phải tuân theo (mục 6)
    │       └── GLOSSARY.md
    │
    ├── .sleuth/  .doc/  .dbs/       # [có sẵn] giữ nguyên
    ├── business-rules/              # [có sẵn] nguồn chuẩn của business rules
    ├── scripts/brg/                 # [có sẵn]
    │
    └── .investigation/              # [MỚI] pack điều tra
        ├── README.md                # cho người: mục đích, sơ đồ, cách thêm mới
        ├── AGENTS.md                # cho Agent: ≤60 dòng, thứ tự nạp file
        ├── SKILL.md                 # router, skill duy nhất đăng ký với IDE
        ├── manifest.json            # [managed] chỉ mục sinh tự động
        ├── .arr-lock.json           # [managed] băm nội dung lúc sinh
        ├── CHANGELOG.md
        ├── methodology.md           # vòng đời Explore→Inquiry→Sleuth→Probe→Report
        │
        ├── workflows/
        │   ├── _template.md
        │   └── <module>-<vấn-đề>.md     # do bạn hoặc Agent thêm
        ├── capabilities/
        │   ├── README.md                # bảng "dùng khi / không dùng khi"
        │   ├── explore/method.md        # phase 1
        │   ├── inquiry/method.md        # phase 2
        │   ├── sleuth/method.md         # phase 3
        │   ├── probe/method.md          # phase 4
        │   └── research/method.md       # phase 5
        ├── domains/
        │   ├── _modules.md              # [managed] danh sách module, sinh từ modules.json
        │   ├── _relations.md            # [seed] bản đồ join giữa các module
        │   └── <module-id>/             # MỘT thư mục cho MỖI module trong modules.json
        │       ├── context.md
        │       ├── entities.md
        │       ├── metrics.md
        │       ├── business-rules.md    # chỉ con trỏ tới business-rules/rules/<module-id>/
        │       ├── data-sources.md      # con trỏ tới .dbs/ và requirements/<module-id>/
        │       └── red-flags.md
        ├── templates/                   # mẫu báo cáo
        ├── cases/                       # ĐẦU RA: hồ sơ điều tra <YYYY-MM-DD>-<slug>/report.md
        └── evals/                       # ca kiểm thử: <workflow>/<case>/{input.md, expected.md}
```

Hai file `README.md` và `AGENTS.md` xuất hiện ở **ba cấp** với vai trò khác nhau:

| Cấp | File | Vai trò |
|---|---|---|
| Gốc dự án | `AGENTS.md` (khối `arr:begin v1`) | Trỏ tới `governance/AGENTS.md` và liệt kê pack đã cài (≤2 KiB) |
| `governance/` | `README.md`, `AGENTS.md` | Tổng quan mọi pack; luật chung; thứ tự nạp |
| `governance/.investigation/` | `README.md`, `AGENTS.md`, `SKILL.md` | Riêng pack điều tra |

---

## 5. Lệnh `arr`: sinh ra cái gì

JSON envelope và exit code giữ nguyên như mọi lệnh hiện có (`{"success", "data", "error"}`, không hỏi tương tác).

| Lệnh | Trạng thái | Sinh/ làm gì |
|---|---|---|
| `arr register . --json` | có sẵn | Đăng ký dự án, quét module. Gợi ý thêm: `arr governance init` |
| `arr governance init` | có sẵn, **mở rộng** | Như cũ, cộng thêm: `governance/AGENTS.md`, `governance.json`, `.ai/common/*` |
| `arr governance pack list` | mới | Liệt kê pack có sẵn trong package và pack đã cài |
| `arr governance pack add <pack>` | mới | Cài pack: sinh `.investigation/` và một thư mục domain cho **mỗi** module |
| `arr governance sync [--pack <pack>]` | mới | Sau khi `modules.json` đổi: thêm domain còn thiếu, sinh lại file `managed` (`manifest.json`, `_modules.md`, khối chỉ mục trong README), cập nhật khối `AGENTS.md` gốc |
| `arr governance validate [--pack <pack>]` | mới | Kiểm tra liên kết, tham chiếu, kích thước file, module thiếu domain |
| `arr governance status` | có sẵn, **mở rộng** | Thêm danh sách pack đã cài và số file bị người dùng sửa |

Cờ chung cho `init`, `pack add`, `sync`: `--project`, `--dry-run` (xem trước, không ghi gì),
`--force` (ghi đè cả file người dùng đã sửa; chỉ dùng khi người dùng cho phép rõ ràng).

### 5.1 Phiên làm việc mẫu

```bash
# 1. Đăng ký dự án (quét module: students, teachers, reports)
arr register . --json

# 2. Nền tảng governance dùng chung (BRG + AGENTS + .ai/common + governance.json)
arr governance init --json

# 3. Xem trước pack điều tra
arr governance pack add investigation --dry-run --json

# 4. Cài thật
arr governance pack add investigation --json

# 5. Sau này có thêm module mới (ví dụ "branches")
arr register . --json            # quét lại, modules.json có thêm "branches"
arr governance sync --json       # tự tạo .investigation/domains/branches/ + cập nhật chỉ mục

# 6. Kiểm tra trước khi commit
arr governance validate --json
```

Phản hồi mẫu của bước 4:

```json
{
  "success": true,
  "data": {
    "pack": "investigation",
    "version": "0.1.0",
    "dry_run": false,
    "created": [
      ".requirement-router/governance/.investigation/README.md",
      ".requirement-router/governance/.investigation/domains/students/context.md",
      ".requirement-router/governance/.investigation/manifest.json"
    ],
    "updated": [],
    "unchanged": [],
    "skipped_modified": []
  },
  "error": null
}
```

`skipped_modified` liệt kê file seed mà người dùng đã sửa nên **không** bị ghi đè. Agent phải báo danh sách này cho người dùng.

### 5.2 Quy tắc Agent khi chạy lệnh scaffold

Khớp mục "Safety boundaries" của `AGENTS.md` hiện có:

- `pack list`, `status`, `validate`, `--dry-run`: chạy tự do (chỉ đọc).
- `init`, `pack add`, `sync` không `--force`: chỉ tạo file mới, không ghi đè nội dung người dùng; được chạy sau khi báo người dùng.
- Bất kỳ lệnh nào có `--force`: **bắt buộc** có đồng ý rõ ràng của người dùng, giống `arr adapter apply --confirm`.
- Không tự commit, push hay xóa. Chỉ gợi ý danh sách file cần `git add`.

---

## 6. Quy tắc sinh file và hợp đồng pack

### 6.1 Hai loại file

| Loại | Ví dụ | Khi chạy lại |
|---|---|---|
| `seed` | `domains/*/context.md`, `workflows/*.md`, `README.md` | Chỉ tạo nếu chưa có. Nếu nội dung hiện tại **trùng băm lúc sinh** (người dùng chưa sửa) thì nâng cấp theo template mới; nếu đã sửa thì bỏ qua và báo `skipped_modified` |
| `managed` | `manifest.json`, `domains/_modules.md`, khối chỉ mục trong README | Luôn sinh lại. Đầu file ghi "sinh tự động, không sửa tay" |

`.arr-lock.json` lưu SHA-256 của từng file tại lần sinh gần nhất. Nhờ đó nâng cấp phiên bản pack an toàn
mà không cần `--force`.

Khối được quản lý bên trong file người dùng (như README) dùng cặp marker `<!-- arr-gov:begin <tên> -->` ... `<!-- arr-gov:end -->`.
**Không** dùng `arr:begin`, vì regex của `sync_context` khớp mọi chuỗi bắt đầu bằng `<!-- arr:begin`.

### 6.2 Hợp đồng bắt buộc cho mọi pack (`PACK-CONTRACT.md`)

1. Nằm trong `governance/<.tên-pack>/` (kebab-case, bắt đầu bằng dấu chấm theo quy ước `.dbs`, `.doc`).
2. Có đủ: `README.md` (cho người), `AGENTS.md` (≤60 dòng), `manifest.json` (managed), `CHANGELOG.md`.
3. Khai báo `mode`: `read-only` (mặc định) hoặc liệt kê rõ thư mục được ghi (ví dụ `cases/`).
4. **Không sao chép** business rule, schema, requirement. Chỉ trỏ tới `business-rules/`, `.dbs/`, `requirements/<module>/`.
5. Tuân thủ `.ai/common/*`; pack chỉ bổ sung, không nới lỏng guardrails.
6. Mỗi file `.md` ≤300 dòng (validate cảnh báo). Mỗi file một trách nhiệm.
7. Đường dẫn trong template luôn tương đối và nằm trong thư mục dự án.
8. Thêm pack không được sửa `core.py`; chỉ thêm thư mục trong `governance/packs/`.

### 6.3 Frontmatter: tập con YAML được hỗ trợ

Vì repo chỉ phụ thuộc `mcp`, parser của `arr` chỉ hiểu: `key: value`, danh sách dạng dòng `key: [a, b]`,
và giá trị gấp dòng bằng `>`. **Không** dùng danh sách nhiều dòng (`- item`) và không ghi chú `#` trong frontmatter.

Workflow:

```yaml
---
name: class-low-attendance
description: Điều tra nguyên nhân lớp có tỷ lệ chuyên cần thấp.
triggers: [chuyên cần thấp, lớp vắng nhiều]
inputs: [class_id, period]
domains: [students, teachers]
capabilities: [explore, inquiry, sleuth, probe]
output: templates/investigation-report.md
---
```

Capability (`method.md`):

```yaml
---
name: explore
phase: 1
use_when: Chưa rõ có dữ liệu gì hoặc chưa có giả thuyết.
not_when: Đã có giả thuyết cụ thể cần kiểm chứng.
---
```

Giá trị `domains` phải là **module id có thật** trong `modules.json`. `arr governance validate` báo lỗi nếu không.

### 6.4 Thứ tự nạp file (tiết kiệm ngữ cảnh)

```
AGENTS.md (gốc, khối arr)
 → governance/AGENTS.md
 → governance/governance.json                    # biết pack nào đã cài
 → .ai/common/GUARDRAILS.md                      # luôn đọc trước khi truy vấn dữ liệu
 → <pack>/AGENTS.md → <pack>/manifest.json        # chọn workflow theo triggers
 → <pack>/workflows/<tên>.md
 → <pack>/domains/<module>/<chỉ file workflow yêu cầu>
 → <pack>/capabilities/<tên>/method.md            # khi tới bước gọi capability
 → .ai/common/EVIDENCE-STANDARD.md, CONFIDENCE-LEVELS.md, OUTPUT-STANDARD.md
 → <pack>/templates/<output>
```

Agent không nạp cả thư mục. Đây là lý do `manifest.json` tồn tại.

### 6.5 Nội dung tối thiểu của `.ai/common/`

| File | Nội dung bắt buộc |
|---|---|
| `GUARDRAILS.md` | Chỉ đọc; dùng mã định danh thay tên khi không cần; không đưa dữ liệu cá nhân/tài chính ra ngoài repo; dừng và hỏi khi dữ liệu mâu thuẫn; không kết luận khi thiếu bằng chứng; không quy kết cá nhân khi chỉ có bằng chứng gián tiếp |
| `EVIDENCE-STANDARD.md` | Bằng chứng trực tiếp / gián tiếp; ghi nguồn + thời điểm; tách sự kiện, suy luận, giả định |
| `CONFIDENCE-LEVELS.md` | Thang cao / trung bình / thấp / không đủ dữ liệu, kèm tiêu chí từng mức |
| `OUTPUT-STANDARD.md` | Khung báo cáo: kết luận, bằng chứng, mức tin cậy, giới hạn, đề xuất; luôn nêu phần không kiểm tra được |

---

## 7. Pack `.investigation` áp dụng cho mọi module

### 7.1 Module → domain

`arr governance pack add investigation` đọc `modules.json` (qua `core.get_modules`) và với mỗi module sinh
`domains/<module-id>/` gồm 6 file từ template `domains/__module__/*`. Token thay thế:
`{{project_id}}`, `{{module_id}}`, `{{module_name}}`, `{{module_aliases}}`, `{{pack_version}}`.

Ví dụ template `domains/__module__/business-rules.md`:

```markdown
# Business rules của {{module_name}} (`{{module_id}}`)

Nguồn chuẩn (không sao chép vào đây): [rules/{{module_id}}/](../../../business-rules/rules/{{module_id}}/)
Khi điều tra, đọc các rule trên để biết trạng thái "đúng" trước khi kết luận bất thường.
```

### 7.2 Liên kết với phần đã có, không nhân bản

| File domain | Trỏ tới | Đường dẫn tương đối từ `domains/<module>/` |
|---|---|---|
| `business-rules.md` | rule BRG của module | `../../../business-rules/rules/<module>/` |
| `data-sources.md` | từ điển dữ liệu | `../../../.dbs/dictionaries/` |
| `data-sources.md` | lịch sử requirement | `../../../../requirements/<module>/` |
| `entities.md`, `metrics.md`, `red-flags.md` | nội dung riêng của pack (seed: người dùng điền) | — |

`arr governance validate` kiểm tra các liên kết này còn tồn tại.

### 7.3 Đầu ra của điều tra

Báo cáo lưu ở `.investigation/cases/<YYYY-MM-DD>-<slug>/report.md` theo `templates/investigation-report.md`.
Đây là thư mục **duy nhất** pack được ghi (khai báo trong `mode`). Mỗi ca nên có `evidence.md` đi kèm.

### 7.4 Xử lý trùng tên `.sleuth`

- Giữ nguyên `governance/.sleuth/` (khám phá thủ công, ý tưởng). Không đổi để khỏi vỡ dự án đang dùng.
- Thêm vào `.sleuth/README.md` một dòng: "Điều tra có cấu trúc dùng `.investigation/`".
- Capability `sleuth` nằm trong `.investigation/capabilities/sleuth/`. Đường dẫn đủ để phân biệt, và
  `capabilities/README.md` ghi rõ ý nghĩa "truy vết bằng chứng".

### 7.5 Điều chỉnh so với bộ khung bản trước

Bộ khung `manifest.yaml` / `AGENTS.md` / `SKILL.md` / `class-low-attendance.md` đã gửi trước đó cần sửa nhẹ khi đưa vào pack:

| Bản trước | Chuyển thành | Lý do |
|---|---|---|
| `manifest.yaml` viết tay, là nguồn sự thật | `manifest.json` **sinh tự động** từ frontmatter | Khớp repo (JSON, không PyYAML) và không bị lệch |
| `inputs:` dạng danh sách nhiều dòng có ghi chú `#` | `inputs: [class_id, period]` | Parser chỉ hỗ trợ tập con (6.3) |
| Domain `class` cố định | Domain = module id (`students`, `teachers`...) | Tổng quát hóa cho mọi module |
| `shared/` trong pack | Dùng `governance/.ai/common/` | Ứng xử chung cho mọi pack |
| `tests/` | `evals/` | Các file là chỉ dẫn cho Agent nên kiểm bằng ca đánh giá, không phải unit test |

Muốn tôi chuyển bốn file đó sang template pack, chỉ cần nói.

---

## 8. Triển khai trong code

### 8.1 Bố cục

```text
src/requirement_router/
├── cli.py                           # thêm parser/handler (8.3)
├── core.py                          # KHÔNG thêm template vào đây
└── governance/                      # MỚI
    ├── __init__.py
    ├── engine.py                    # file engine.py đi kèm (đã chạy thử)
    └── packs/
        ├── _base/                   # luôn cài bởi `governance init`
        │   ├── pack.json            #   {"id":"_base","dir":".","version":"0.1.0","managed":["governance.json"]}
        │   └── templates/{AGENTS.md, .ai/common/*.md}
        └── investigation/
            ├── pack.json            #   {"id":"investigation","dir":".investigation","version":"0.1.0","managed":[]}
            └── templates/           #   cây đúng như mục 4, domains/__module__/ được nhân theo module
```

`pack.json` (JSON, không YAML):

```json
{
  "schema_version": 1,
  "id": "investigation",
  "version": "0.1.0",
  "dir": ".investigation",
  "description": "Điều tra nguyên nhân và bằng chứng cho mọi business module",
  "mode": "read-only",
  "writable": ["cases"],
  "managed": []
}
```

### 8.2 Engine (tóm tắt, mã đầy đủ trong `engine.py`)

| Hàm | Việc làm |
|---|---|
| `load_pack(pack_id)` | Đọc `pack.json`, kiểm tra id hợp lệ |
| `plan_pack(pack_id, project_id, modules)` | Duyệt template, nhân `__module__` theo từng module, thay token, trả danh sách `Planned(dest, content, kind)` |
| `apply_plan(root, pack_dir, plan, dry_run, overwrite_modified)` | Ghi nguyên tử (tệp tạm rồi `replace`), qua `safe_path`, so băm với lockfile; trả `created / updated / unchanged / skipped_modified` |
| `build_manifest(pack_root, pack)` | Quét frontmatter và cây thư mục, dựng `manifest.json` |
| `validate_pack(root, pack_id, modules)` | Trả danh sách `{level, path, message}`: domain/capability không tồn tại, thiếu template đầu ra, module chưa có domain, file quá dài, liên kết hỏng |
| `pack_add(...)` | Tổng hợp: lập kế hoạch, áp dụng, rồi sinh `manifest.json` (vì manifest dựa trên đĩa) |

Kết quả chạy thử (project giả, 2 module rồi thêm module thứ 3):

- `--dry-run` không ghi gì.
- Cài lần đầu: 12 file được tạo, đúng một thư mục domain cho mỗi module.
- Sửa tay `domains/students/context.md` rồi chạy lại: file đó vào `skipped_modified`, 11 file còn lại `unchanged`.
- Thêm module `reports` rồi chạy lại: chỉ tạo `domains/reports/*`, không đụng file đã sửa.
- `validate` bắt được capability không tồn tại và liên kết hỏng.
- Đường dẫn thoát ra ngoài root bị chặn.

Chưa thử: tích hợp với `core.get_project`, chạy trên Windows, và đóng gói wheel.

### 8.3 Thay đổi `cli.py`

Thêm vào nhánh `governance` hiện có (cùng kiểu `JsonArgumentParser` và `_add_json_flag`):

```python
gov_init_p.add_argument("--dry-run", action="store_true", help="Preview without writing")

pack_p = gov_sub.add_parser("pack", help="Manage governance packs")
pack_sub = pack_p.add_subparsers(dest="pack_command", required=True, parser_class=JsonArgumentParser)

pack_sub.add_parser("list", help="List available and installed packs")  # + --project, _add_json_flag

pack_add_p = pack_sub.add_parser("add", help="Install a governance pack for all registered modules")
pack_add_p.add_argument("pack_id")
pack_add_p.add_argument("--project", default=None)
pack_add_p.add_argument("--dry-run", action="store_true")
pack_add_p.add_argument("--force", action="store_true", help="Overwrite user-modified files (needs user approval)")
_add_json_flag(pack_add_p)

gov_sync_p = gov_sub.add_parser("sync", help="Create missing domains and regenerate managed files")
gov_sync_p.add_argument("--pack", default=None)
gov_sync_p.add_argument("--project", default=None)
gov_sync_p.add_argument("--dry-run", action="store_true")
_add_json_flag(gov_sync_p)

gov_val_p = gov_sub.add_parser("validate", help="Validate governance packs")
gov_val_p.add_argument("--pack", default=None)
gov_val_p.add_argument("--project", default=None)
_add_json_flag(gov_val_p)
```

Handler (mở rộng `_handle_governance`):

```python
from pathlib import Path
from .governance import engine

def _handle_governance(args):
    project = _resolve_project(args.project)
    root, modules = Path(project["root"]), core.get_modules(project)
    cmd = args.gov_command
    if cmd == "init":
        res = core.init_governance(project["id"], force=getattr(args, "force", False))
        res["base"] = engine.pack_add(root, project["id"], modules, "_base", dry_run=args.dry_run)
        return res
    if cmd == "status":
        return core.get_governance_status(project["id"])
    if cmd == "pack" and args.pack_command == "add":
        return engine.pack_add(root, project["id"], modules, args.pack_id,
                               dry_run=args.dry_run, overwrite_modified=args.force)
    if cmd == "validate":
        issues = engine.validate_pack(root, args.pack or "investigation", modules)
        return {"ok": not any(i["level"] == "error" for i in issues), "issues": issues}
    # "sync" gọi lại pack_add cho từng pack đã cài trong governance.json
    raise core.RouterError(f"Unknown governance subcommand: {cmd}")
```

Lưu ý khi tích hợp thật:

- Có `--dry-run` cho `init`: phải truyền xuống `core.init_governance` (hiện chưa hỗ trợ), hoặc chỉ áp dụng cho phần `_base`.
- Lỗi mới dùng `core.RouterError`; thêm `GOVERNANCE_PACK_NOT_FOUND` vào bảng mã lỗi của `cli-reference.md`.
- `sync` đọc `governance.json` để biết pack nào đã cài, rồi gọi `pack_add` cho từng pack và `sync_context` để cập nhật khối `AGENTS.md` gốc.
- `core.get_modules` có thể trả module `general`; quyết định có tạo domain cho `general` không (đề xuất: có, vì nhiều yêu cầu hệ thống thuộc nhóm này).

### 8.4 Đóng gói và CI

- Template là package data: cấu hình hatch hiện tại là `packages = ["src/requirement_router"]`. Sau khi thêm, build thử (`python -m build`) và kiểm tra wheel có chứa `governance/packs/**` (kể cả thư mục bắt đầu bằng dấu chấm như `.ai`).
- `.gitignore` hiện có mẫu `*docs`; đảm bảo không template nào bị bắt nhầm.
- Cập nhật `CHANGELOG.md` (repo đang ghi tới 2.0.0 trong khi `pyproject` là 2.1.0, nên bổ sung luôn) và nâng phiên bản thành 2.2.0.

### 8.5 Kiểm thử (`tests/test_governance_packs.py`, cùng kiểu `run_cli` như `test_cli.py`)

1. `init` hai lần: lần hai không tạo gì mới (idempotent).
2. `pack add investigation`: có đúng một thư mục domain cho mỗi module trong `modules.json`.
3. Sửa tay một file seed, chạy lại: file nằm trong `skipped_modified`, nội dung giữ nguyên.
4. Thêm module rồi `sync`: chỉ domain mới được tạo; `manifest.json` cập nhật.
5. `--dry-run`: không file nào được ghi.
6. `validate` báo lỗi với: capability không tồn tại, domain không phải module, liên kết hỏng.
7. `module id` hoặc template cố tình thoát ra ngoài root: bị chặn (`UNSAFE_PATH`).
8. Mọi lệnh trả đúng JSON envelope và exit code.
9. Test cũ `test_init_governance_structure` và `test_governance_cli` vẫn qua (tương thích ngược).

---

## 9. Lộ trình

| Giai đoạn | Việc | Tiêu chí hoàn thành |
|---|---|---|
| P0: nền | Thêm `governance/engine.py`, `packs/_base`; `init` sinh `AGENTS.md`, `governance.json`, `.ai/common/*` | Test 1, 5, 7, 8, 9 qua |
| P1: pack điều tra | `packs/investigation` với 5 capability, template domain, một workflow mẫu; `pack add` | Test 2, 3 qua; cài cho dự án mẫu có ≥3 module |
| P2: đồng bộ và kiểm tra | `sync`, `validate`, khối `arr-gov` trong README, cập nhật khối `AGENTS.md` gốc | Test 4, 6 qua |
| P3: tích hợp Agent | Cập nhật `AGENTS.md` repo và `skills/requirement-router/` (thêm `references/governance-packs.md`); `arr adapter generate` nhắc tới governance | Agent đi đúng thứ tự nạp ở 6.4 trên ca thử |
| P4: pack thứ hai | Thêm một pack khác (ví dụ `.forensics`) **chỉ bằng thư mục template** | Không phải sửa `core.py` hay `engine.py` |

P4 là phép thử: nếu phải sửa engine thì hợp đồng pack ở 6.2 còn thiếu.

---

## 10. Checklist thêm một pack mới

1. Tạo `governance/packs/<tên>/pack.json` (id kebab-case, `dir` bắt đầu bằng `.`, khai báo `mode`).
2. Tạo `templates/` với `README.md`, `AGENTS.md`, `CHANGELOG.md` và cây thư mục; dùng `__module__` nếu cần hồ sơ theo module.
3. Đánh dấu file máy sinh lại được trong `managed`; còn lại mặc định là `seed`.
4. Trỏ tới `.ai/common/*`, `business-rules/`, `.dbs/`; không sao chép nội dung.
5. Frontmatter theo tập con ở 6.3.
6. `arr governance pack add <tên> --dry-run`, rồi cài thật, rồi `arr governance validate --pack <tên>`.
7. Bổ sung ca đánh giá trong `evals/`.

---

## 11. Điểm cần bạn quyết định

1. **`.investigation` có cài mặc định trong `arr governance init` không?** Đề xuất: không. `init` chỉ cài `_base`; pack là tùy chọn qua `pack add`, giữ nguyên hành vi cũ cho dự án đang dùng.
2. **Có tạo domain cho module `general` không?** Đề xuất: có.
3. **Giữ tên capability `sleuth` hay đổi (ví dụ `trace`)?** Đề xuất: giữ, đúng tên bạn đã chọn; xem 7.4. Nếu thấy hay nhầm với `.sleuth/` khi dùng, đổi sớm vì đổi sau sẽ phải sửa mọi workflow.
4. **Pack `.dbs`, `.doc`, `business-rules` có chuyển dần sang cơ chế pack không?** Đề xuất: để sau P4. Trước mắt chỉ pack mới theo cơ chế này.
