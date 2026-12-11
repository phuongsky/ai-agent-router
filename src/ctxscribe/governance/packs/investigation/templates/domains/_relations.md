# Cross-Module Domain Relations

Document canonical join keys, ownership boundaries, and shared entities across modules here.
*(Seed file owned by the project team; preserved across `ctxscribe governance sync`.)*

| Source Domain | Target Domain | Join Key / Shared Entity | Notes |
|---|---|---|---|
| `students` | `teachers` | `AssignedTeacherId` | Check assignment history rules before concluding ownership |
