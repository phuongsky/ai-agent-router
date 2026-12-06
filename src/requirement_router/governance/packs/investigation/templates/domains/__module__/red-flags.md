# Domain Red Flags — {{module_name}} (`{{module_id}}`)

Record known failure modes, race conditions, branch-scoping pitfalls, and recurring regression traps in `{{module_name}}`.
*(Seed file owned by the project team.)*

- **Silent permission filtering**: verify role & branch claims before assuming records are missing.
- **Timezone / date truncation**: verify UTC vs. local date boundaries on filter queries.
