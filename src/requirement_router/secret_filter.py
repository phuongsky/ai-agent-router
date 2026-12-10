"""Single source of truth for secret-file detection and content redaction."""
from __future__ import annotations

import fnmatch
import re

SECRET_NAMES: frozenset[str] = frozenset({
    ".env", ".npmrc", ".pypirc", ".netrc", ".git-credentials", ".htpasswd", ".pgpass",
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "terraform.tfstate",
})

SECRET_GLOBS: tuple[str, ...] = (
    ".env.*", "*.pem", "*.key", "*.pfx", "*.p12", "*.ppk", "*.jks", "*.keystore", "*.kdbx",
    "*.tfvars", "id_rsa*", "id_ed25519*", "service-account*.json",
    *(f"*{word}*{ext}" for word in ("secret", "credential")
      for ext in (".json", ".yaml", ".yml", ".toml", ".ini", ".txt", ".env", ".xml")),
    "secrets", "credentials", "secrets.*", "credentials.*",
)

# Names that look secret-ish but are safe templates.
_SAFE_SUFFIXES = (".example", ".sample", ".template", ".dist")

_REDACTED = "[REDACTED]"
_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]+"),
    re.compile(r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)"),
)
_KEY_VALUE = re.compile(
    r"(?i)\b([A-Za-z0-9_.-]*(?:password|passwd|secret|api[_-]?key|access[_-]?key|"
    r"private[_-]?key|auth[_-]?token|token)[A-Za-z0-9_.-]*)(\s*[:=]\s*)([\"']?)"
    r"([A-Za-z0-9+/_\-.~=]{8,})\3"
)


def is_secret_name(name: str) -> bool:
    low = name.lower()
    if low.endswith(_SAFE_SUFFIXES):
        return False
    return low in SECRET_NAMES or any(fnmatch.fnmatch(low, pat) for pat in SECRET_GLOBS)


def redact_text(text: str) -> tuple[str, int]:
    """Mask likely secrets in text. Returns (redacted_text, number_of_redactions)."""
    count = 0

    def _kv(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        quote = match.group(3)
        return f"{match.group(1)}{match.group(2)}{quote}{_REDACTED}{quote}"

    out = _KEY_VALUE.sub(_kv, text)
    for pattern in _PATTERNS:
        out, n = pattern.subn(_REDACTED, out)
        count += n
    return out, count
