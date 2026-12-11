# Security policy

Please report vulnerabilities privately through GitHub's "Report a vulnerability" (Security tab) rather
than a public issue. Include the version (`ctxscribe --version`), OS, and reproduction steps.

Scope notes: `ctxscribe` runs locally and makes no network calls except opt-in URL freshness checks in
`ctxscribe analysis`. Path-safety, secret-file filtering (`ctxscribe token search/audit`), and adapter write
safety (backup and rollback) are in scope.
