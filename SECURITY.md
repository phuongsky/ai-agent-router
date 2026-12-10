# Security policy

Please report vulnerabilities privately through GitHub's "Report a vulnerability" (Security tab) rather
than a public issue. Include the version (`arr --version`), OS, and reproduction steps.

Scope notes: `arr` runs locally and makes no network calls except opt-in URL freshness checks in
`arr analysis`. Path-safety, secret-file filtering (`arr token search/audit`), and adapter write
safety (backup and rollback) are in scope.
