# Local memory format

Create `<project>.jsonl` in this folder. One JSON object per line, e.g.:

```json
{"title":"Project architecture","content":"ASP.NET Core MVC; preserve existing Company.Framework module structure.","tags":["architecture","rulebook"],"updated_at":"2026-12-05T10:00:00+07:00","source":"user-approved"}
```

Do not store credentials, secrets, personal data, or production records. `uto_get_memory` is read-only in v1.1.
