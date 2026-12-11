"""Analysis cache: one canonical, freshness-checked analysis document per subject.

Stores "how does X work" analyses under
``.requirement-router/governance/.doc/modules/<module>/<subject>.md`` so every agent session
(Claude Code, Codex, Gemini, ...) reuses one file instead of writing its own ``report.md``.

Freshness is verified locally by hashing the sources an analysis was based on:

* ``code``  - text/source files. Git blob ids when the project is a Git work tree (so the
  line-level delta can be shown with ``git diff <commit> -- <path>``), otherwise sha256.
* ``doc``   - binary documents kept in the codebase (docx, pdf, xlsx, ...). sha256 of the bytes.
* ``url``   - web links. Offline: age vs TTL. Online (opt-in): ETag / Last-Modified / body hash.

The module never calls an LLM. The only network access is the explicit, opt-in URL fetch
(``--fetch-urls`` on save, ``--online`` on check); only a GET request for the recorded URL is sent.
"""

from __future__ import annotations

import contextlib
import hashlib
import ipaddress
import json
import os
import re
import shutil
import socket
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlparse, urlunparse

from . import core, token_optimizer

ANALYSIS_REL = f"{core.CONFIG_NAME}/analysis"
INDEX_NAME = "_index.md"
SUBJECT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,79}$")
MODULE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
DOC_EXTS = frozenset({
    ".docx", ".doc", ".pdf", ".xlsx", ".xls", ".pptx", ".ppt", ".odt", ".ods", ".odp",
    ".rtf", ".epub", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".zip",
})
MAX_SOURCES = 200
MAX_BODY_BYTES = 200_000
TLDR_MAX_LINES = 40
TLDR_SNIPPET_CHARS = 1800
DEFAULT_TTL_DAYS = 30
FETCH_MAX_BYTES = 5 * 1024 * 1024
HIT_THRESHOLD = 0.6
CANDIDATE_THRESHOLD = 0.34
MAX_INDEX_ROWS = 300
STATS_CHAR_CAP = 2_000_000
SECRET_QUERY_KEYS = frozenset({
    "token", "access_token", "secret", "password", "passwd", "pwd", "apikey", "api_key",
    "key", "sig", "signature", "auth", "authorization", "x-amz-signature",
})
STOPWORDS = frozenset({
    "a", "about", "an", "and", "are", "cac", "cho", "cua", "do", "does", "for", "giai", "hay",
    "how", "in", "is", "la", "mot", "nao", "nhu", "nhung", "of", "on", "or", "phan", "please",
    "that", "the", "thich", "this", "tich", "to", "trong", "va", "what", "with", "xem",
})
TLDR_RE = re.compile(
    r"^##\s+(?:TL;?DR|T[óo]m t[ắa]t)[^\n]*\n(.*?)(?=^##\s|\Z)", re.IGNORECASE | re.MULTILINE | re.DOTALL
)


class VersionConflict(core.RouterError):
    """The analysis changed since the caller read it (optimistic concurrency failure)."""


# --------------------------------------------------------------------------- helpers


def _now() -> str:
    return core.now_local()


def _age_days(ts: str) -> float:
    try:
        then = datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return float("inf")
    if then.tzinfo is None:
        then = then.replace(tzinfo=UTC)
    return (datetime.now(UTC) - then).total_seconds() / 86400


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    tmp.write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)


@contextlib.contextmanager
def _locked(path: Path, timeout: float = 10.0) -> Iterator[None]:
    """Cross-process advisory lock via exclusive file creation (stale after 60 s)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(f".{path.name}.lock")
    deadline = time.monotonic() + timeout
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            with contextlib.suppress(OSError):
                if time.time() - lock.stat().st_mtime > 60:
                    lock.unlink()
                    continue
            if time.monotonic() > deadline:
                raise core.RouterError(f"Analysis is being written by another process: {path.name}")
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            lock.unlink()


def _project_paths(project_id: str) -> tuple[dict[str, Any], Path, Path]:
    project = core.get_project(project_id)
    root = Path(project["root"]).expanduser().resolve()
    cfg_name = core.project_config_name(root)
    return project, root, core.safe_path(root, f"{cfg_name}/analysis")


def _legacy_analysis_base(base: Path) -> Path | None:
    """Return legacy ``<cfg>/governance/.doc/modules`` if ``base`` is ``<cfg>/analysis``."""
    if base.name == "analysis":
        legacy = base.parent / "governance" / ".doc" / "modules"
        if legacy.is_dir():
            return legacy
    return None


def _check_module(module: str) -> str:
    module = (module or "").strip()
    if not MODULE_RE.fullmatch(module):
        raise ValueError(f"Invalid module id: {module!r}")
    return module


def _check_subject(subject: str) -> str:
    subject = (subject or "").strip()
    if not SUBJECT_RE.fullmatch(subject):
        raise ValueError(
            "Invalid subject slug. Use 2-80 chars of lowercase letters, digits and hyphens "
            f"(e.g. menu-x-display-flow); got {subject!r}."
        )
    return subject


# --------------------------------------------------------------------------- frontmatter


def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    text = text.replace("\r\n", "\n")
    m = re.match(r"---\n(.*?)\n---\n?(.*)\Z", text, re.DOTALL)
    if not m:
        return {}, text
    meta: dict[str, Any] = {}
    for line in m.group(1).splitlines():
        key, _, val = line.partition(":")
        key, val = key.strip(), val.strip()
        if val.startswith("[") and val.endswith("]"):
            meta[key] = [x.strip() for x in val[1:-1].split(",") if x.strip()]
        else:
            meta[key] = val
    return meta, m.group(2)


def _dump_document(meta: dict[str, Any], body: str) -> str:
    lines = ["---"]
    for key in ("subject", "module", "title", "aliases", "version", "analyzed_at",
                "analyzed_by", "commit"):
        val = meta.get(key, "")
        if key == "aliases":
            lines.append(f"aliases: [{', '.join(val)}]")
        else:
            lines.append(f"{key}: {val}")
    lines += ["---", "", body.strip()]
    return "\n".join(lines)


def _extract_tldr(body: str) -> str | None:
    m = TLDR_RE.search(body)
    return m.group(1).strip() if m else None


def _validate_body(body: str) -> str:
    body = body.replace("\r\n", "\n").strip()
    if len(body.encode("utf-8")) > MAX_BODY_BYTES:
        raise ValueError(f"Body exceeds {MAX_BODY_BYTES} bytes; split the subject.")
    if body.startswith("---\n"):
        raise ValueError("Body must not contain frontmatter; arr writes it.")
    tldr = _extract_tldr(body)
    if not tldr:
        raise ValueError(
            "Body needs a '## TL;DR' section (agents read only this on a cache hit)."
        )
    if len(tldr.splitlines()) > TLDR_MAX_LINES:
        raise ValueError(f"TL;DR section must be at most {TLDR_MAX_LINES} lines.")
    return body


def _clean_aliases(aliases: list[str] | None) -> list[str]:
    out: list[str] = []
    for raw in aliases or []:
        alias = re.sub(r"[,\[\]\n\r]", " ", raw).strip()[:80]
        if alias and alias.lower() not in {a.lower() for a in out}:
            out.append(alias)
    return out[:20]


# --------------------------------------------------------------------------- git


def _git(root: Path, *args: str, stdin: str | None = None) -> str | None:
    if not shutil.which("git"):
        return None
    try:
        proc = subprocess.run(
            ["git", *args], cwd=root, input=stdin, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def _in_git(root: Path) -> bool:
    return (_git(root, "rev-parse", "--is-inside-work-tree") or "").strip() == "true"


def _head(root: Path) -> str:
    return (_git(root, "rev-parse", "HEAD") or "").strip()


def _git_blobs(root: Path, rels: list[str]) -> dict[str, str] | None:
    if not rels:
        return {}
    out = _git(root, "hash-object", "--stdin-paths", stdin="\n".join(rels) + "\n")
    if out is None:
        return None
    hashes = out.split()
    return dict(zip(rels, hashes, strict=True)) if len(hashes) == len(rels) else None


def _tracked(root: Path, rels: list[str]) -> set[str]:
    if not rels:
        return set()
    out = _git(root, "ls-files", "-z", "--", *rels)
    return {p for p in (out or "").split("\0") if p}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# --------------------------------------------------------------------------- sources


def _local_rel(root: Path, spec: str) -> str:
    candidate = Path(spec).expanduser()
    rel = str(candidate.resolve().relative_to(root)) if candidate.is_absolute() else spec
    if "\n" in rel or "\r" in rel:
        raise ValueError("Source paths must not contain line breaks.")
    target = core.safe_path(root, rel)
    if not target.is_file():
        raise ValueError(f"Source file not found inside the project: {spec}")
    if token_optimizer.is_secret_file(target):
        raise ValueError(f"Refusing to record a secret file as a source: {spec}")
    return target.relative_to(root).as_posix()


def _clean_url(spec: str) -> str:
    parsed = urlparse(spec.strip())
    if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"Invalid URL: {spec}")
    if parsed.username or parsed.password:
        raise ValueError("URLs with embedded credentials cannot be recorded.")
    if any(k.lower() in SECRET_QUERY_KEYS for k, _ in parse_qsl(parsed.query)):
        raise ValueError("URL carries a secret-looking query parameter; record a clean URL.")
    return urlunparse(parsed._replace(fragment=""))


def _public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
                or ip.is_multicast or ip.is_unspecified):
            return False
    return True


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _fetch_url(url: str, timeout: float = 10.0) -> dict[str, Any]:
    """GET a public http(s) URL without following redirects. Never raises."""
    host = urlparse(url).hostname or ""
    if not _public_host(host):
        return {"error": "host is not a public address"}
    req = urllib.request.Request(url, headers={"User-Agent": "arr-analysis/1"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=timeout) as resp:
            body = resp.read(FETCH_MAX_BYTES + 1)
            return {
                "status": resp.status,
                "etag": resp.headers.get("ETag"),
                "last_modified": resp.headers.get("Last-Modified"),
                "sha256": hashlib.sha256(body[:FETCH_MAX_BYTES]).hexdigest(),
                "truncated": len(body) > FETCH_MAX_BYTES,
            }
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "redirect": exc.headers.get("Location")}
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return {"error": str(exc)}


def _build_entries(
    root: Path,
    specs: list[str],
    previous: list[dict[str, Any]],
    *,
    drop: list[str],
    ttl_days: int,
    fetch_urls: bool,
) -> list[dict[str, Any]]:
    """Merge `specs` into `previous`, then re-fingerprint every local source."""
    dropped = set()
    for spec in drop:
        spec = spec.strip()
        dropped.add(_clean_url(spec) if re.match(r"^https?://", spec, re.IGNORECASE)
                    else _local_rel_lenient(root, spec))
    requested_urls: dict[str, None] = {}
    local: dict[str, str] = {}
    for entry in previous:
        if entry["kind"] == "url":
            continue
        local[entry["path"]] = entry["kind"]
    for spec in specs:
        spec = spec.strip()
        if not spec:
            continue
        if re.match(r"^https?://", spec, re.IGNORECASE):
            requested_urls[_clean_url(spec)] = None
        else:
            rel = _local_rel(root, spec)
            local[rel] = "doc" if Path(rel).suffix.lower() in DOC_EXTS else "code"
    for rel in dropped:
        local.pop(rel, None)

    use_git = _in_git(root)
    code_paths = sorted(p for p, k in local.items() if k == "code" and (root / p).is_file())
    blobs = _git_blobs(root, code_paths) if use_git else None
    tracked = _tracked(root, code_paths) if use_git else set()
    entries: list[dict[str, Any]] = []
    for rel in sorted(local):
        target = core.safe_path(root, rel)
        if not target.is_file():
            raise ValueError(f"Existing source no longer exists: {rel}. Use --drop-source {rel}.")
        kind = local[rel]
        if kind == "code" and blobs is not None:
            algo, digest = "git-blob", blobs[rel]
        else:
            algo, digest = "sha256", _sha256_file(target)
        entries.append({"kind": kind, "path": rel, "algo": algo, "hash": digest,
                        "size": target.stat().st_size, "tracked": rel in tracked})

    prev_urls = {e["url"]: e for e in previous if e["kind"] == "url"}
    for url in sorted(set(prev_urls) | set(requested_urls)):
        if url in dropped:
            continue
        if url in requested_urls or url not in prev_urls:
            url_entry: dict[str, Any] = {
                "kind": "url", "url": url, "retrieved_at": _now(), "ttl_days": ttl_days,
                "etag": None, "last_modified": None, "algo": "sha256", "hash": None}
            if fetch_urls:
                got = _fetch_url(url)
                if got.get("status") == 200:
                    url_entry.update(etag=got.get("etag"), last_modified=got.get("last_modified"),
                                     hash=got.get("sha256"))
        else:
            url_entry = prev_urls[url]  # not re-read in this save: keep the original baseline
        entries.append(url_entry)
    if len(entries) > MAX_SOURCES:
        raise ValueError(f"At most {MAX_SOURCES} sources per subject.")
    return entries


def _local_rel_lenient(root: Path, spec: str) -> str:
    """Normalise a path for --drop-source even if the file was deleted."""
    candidate = Path(spec)
    rel = str(candidate.resolve().relative_to(root)) if candidate.is_absolute() else spec
    return core.safe_path(root, rel).relative_to(root).as_posix()


def _evaluate(root: Path, data: dict[str, Any], online: bool) -> tuple[list[dict[str, Any]], list[str]]:
    """Per-source status: fresh|changed|missing|expired|assumed_fresh|unverified|unverifiable."""
    sources = data.get("sources", [])
    notes: list[str] = []
    git_paths = [s["path"] for s in sources
                 if s["kind"] == "code" and s["algo"] == "git-blob" and (root / s["path"]).is_file()]
    blobs = _git_blobs(root, git_paths) if git_paths else {}
    if git_paths and blobs is None:
        notes.append("git is unavailable; code sources recorded as git blobs cannot be verified.")
    results: list[dict[str, Any]] = []
    for src in sources:
        res = {k: src[k] for k in ("kind", "path", "url") if k in src}
        if src["kind"] == "url":
            res.update(_evaluate_url(src, online))
        else:
            target = root / src["path"]
            if not target.is_file():
                res["status"] = "missing"
            elif src["algo"] == "git-blob":
                if blobs is None:
                    res["status"] = "unverifiable"
                else:
                    res["status"] = "fresh" if blobs[src["path"]] == src["hash"] else "changed"
            else:
                res["status"] = "fresh" if _sha256_file(target) == src["hash"] else "changed"
        results.append(res)
    return results, notes


def _evaluate_url(src: dict[str, Any], online: bool) -> dict[str, Any]:
    ttl = int(src.get("ttl_days") or DEFAULT_TTL_DAYS)
    expired = _age_days(src.get("retrieved_at", "")) > ttl
    if not online:
        return {"status": "expired" if expired else "assumed_fresh", "verified": False}
    got = _fetch_url(src["url"])
    if got.get("status") != 200:
        why = got.get("error") or f"HTTP {got.get('status')}" + (
            f" -> {got['redirect']}" if got.get("redirect") else "")
        return {"status": "expired" if expired else "unverified", "verified": False,
                "detail": f"could not verify online: {why}"}
    if src.get("etag") and got.get("etag"):
        same = src["etag"] == got["etag"]
    elif src.get("hash") and got.get("sha256"):
        same = src["hash"] == got["sha256"]
    elif src.get("last_modified") and got.get("last_modified"):
        same = src["last_modified"] == got["last_modified"]
    else:
        return {"status": "expired" if expired else "unverified", "verified": False,
                "detail": "no ETag/hash baseline recorded; re-save with --fetch-urls"}
    return {"status": "fresh" if same else "changed", "verified": True}


def _delta(root: Path, commit: str, changed: list[str]) -> list[dict[str, Any]]:
    if not commit or not changed or _git(root, "cat-file", "-e", f"{commit}^{{commit}}") is None:
        return []
    out = _git(root, "diff", "--numstat", commit, "--", *changed) or ""
    stats: dict[str, str] = {}
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 3:
            stats[parts[2]] = "binary" if parts[0] == "-" else f"+{parts[0]}/-{parts[1]}"
    return [{"path": p, "lines": stats.get(p), "diff_cmd": f"git diff {commit[:12]} -- {p}"}
            for p in changed]


# --------------------------------------------------------------------------- storage


def _sidecar(md: Path) -> Path:
    return md.with_suffix(".sources.json")


def _read_subject(md: Path) -> tuple[dict[str, Any], str]:
    return _parse_frontmatter(md.read_text(encoding="utf-8"))


def _read_sources(md: Path) -> dict[str, Any]:
    side = _sidecar(md)
    if not side.is_file():
        return {"schema_version": 1, "commit": "", "sources": []}
    return json.loads(side.read_text(encoding="utf-8"))


def _locate(base: Path, subject: str, module: str | None) -> Path | None:
    bases = [base]
    legacy = _legacy_analysis_base(base)
    if legacy is not None:
        bases.append(legacy)
    for b in bases:
        if module:
            md = b / _check_module(module) / f"{subject}.md"
            if md.is_file():
                return md
        else:
            hits = sorted(b.glob(f"*/{subject}.md")) if b.is_dir() else []
            if len(hits) > 1:
                mods = ", ".join(h.parent.name for h in hits)
                raise ValueError(
                    f"Subject '{subject}' exists in several modules ({mods}); pass --module."
                )
            if hits:
                return hits[0]
    return None


def _all_subjects(base: Path, module: str | None = None) -> list[Path]:
    pattern = f"{_check_module(module)}/*.md" if module else "*/*.md"
    seen: set[tuple[str, str]] = set()
    items: list[Path] = []
    bases = [base]
    legacy = _legacy_analysis_base(base)
    if legacy is not None:
        bases.append(legacy)
    for b in bases:
        if not b.is_dir():
            continue
        for p in sorted(b.glob(pattern)):
            if p.name == INDEX_NAME:
                continue
            key = (p.parent.name, p.name)
            if key not in seen:
                seen.add(key)
                items.append(p)
    return sorted(items)


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def _rebuild_index(root: Path, base: Path) -> str:
    rows = []
    for md in _all_subjects(base)[:MAX_INDEX_ROWS]:
        meta, _ = _read_subject(md)
        aliases = ", ".join(meta.get("aliases", [])).replace("|", "/")
        rows.append(
            f"| `{meta.get('subject', md.stem)}` | {meta.get('module', md.parent.name)} | {aliases} "
            f"| {meta.get('version', '')} | {str(meta.get('analyzed_at', ''))[:10]} "
            f"| {meta.get('analyzed_by', '')} | [{md.parent.name}/{md.name}]"
            f"({md.parent.name}/{md.name}) |"
        )
    text = "\n".join([
        "<!-- generated by `arr analysis index`; do not edit -->",
        "# Analysis Index",
        "",
        ('Lookup first: `arr analysis find --query "<keywords>"`. '
         "Persist with `arr analysis save`; never write report.md in the working directory."),
        "",
        "| Subject | Module | Aliases | v | Analyzed | By | File |",
        "|---|---|---|---|---|---|---|",
        *rows,
    ])
    index = base / INDEX_NAME
    _atomic_write(index, text)
    return _rel(root, index)


# --------------------------------------------------------------------------- public API


def check_analysis(project_id: str, subject: str, module: str | None = None,
                   online: bool = False) -> dict[str, Any]:
    """Compare recorded source fingerprints with the current state."""
    _, root, base = _project_paths(project_id)
    subject = _check_subject(subject)
    md = _locate(base, subject, module)
    if md is None:
        return {"subject": subject, "status": "missing",
                "hint": "No analysis saved. Analyze, then run `arr analysis save`."}
    meta, _ = _read_subject(md)
    data = _read_sources(md)
    results, notes = _evaluate(root, data, online)
    bad = ("changed", "missing", "expired", "unverifiable")
    stale = [r for r in results if r["status"] in bad]
    changed_code = [r["path"] for r in stale if r["kind"] == "code" and r["status"] == "changed"]
    status = "stale" if stale else "fresh"
    out: dict[str, Any] = {
        "subject": subject, "module": meta.get("module", md.parent.name), "status": status,
        "version": int(meta.get("version", 0) or 0), "analyzed_at": meta.get("analyzed_at"),
        "analyzed_by": meta.get("analyzed_by"), "commit": data.get("commit", ""),
        "file": _rel(root, md), "sources": results, "notes": notes,
        "unverified_urls": sum(1 for r in results if r["kind"] == "url" and not r.get("verified")),
    }
    if stale:
        out["stale_sources"] = stale
        out["delta"] = _delta(root, data.get("commit", ""), changed_code)
        out["hint"] = (
            "Re-read ONLY stale_sources (use delta.diff_cmd for code), update the file, then run "
            f"`arr analysis save --subject {subject} --module {out['module']} "
            f"--base-version {out['version']}` to re-baseline."
        )
    else:
        out["hint"] = "Answer from the TL;DR; read detail sections only if needed."
    return out


def _tokens(text: str) -> set[str]:
    return {t for t in core.normalize(text).split() if t not in STOPWORDS}


def _score(query: str, meta: dict[str, Any]) -> float:
    q_tokens = _tokens(query)
    if not q_tokens:
        return 0.0
    nq = core.normalize(query)
    names = [str(meta.get("subject", "")).replace("-", " "), str(meta.get("title", "")),
             *meta.get("aliases", [])]
    haystack = _tokens(" ".join([*names, str(meta.get("module", ""))]))
    score = len(q_tokens & haystack) / len(q_tokens)
    for name in names:
        nn = core.normalize(name)
        if len(nn) >= 3 and (nn == nq or nn in nq or nq in nn):
            score = max(score, 0.9 if nn == nq else 0.75)
    return round(score, 3)


def find_analysis(project_id: str, query: str, module: str | None = None,
                  limit: int = 5) -> dict[str, Any]:
    """Look up existing analyses for a question; advise whether to reuse, update or start new."""
    if not (query or "").strip():
        raise ValueError("--query must not be empty.")
    _, root, base = _project_paths(project_id)
    scored: list[tuple[float, Path, dict[str, Any], str]] = []
    for md in _all_subjects(base, module):
        meta, body = _read_subject(md)
        score = _score(query, meta)
        if score >= CANDIDATE_THRESHOLD:
            scored.append((score, md, meta, body))
    scored.sort(key=lambda t: str(t[2].get("analyzed_at", "")), reverse=True)  # newest first
    scored.sort(key=lambda t: t[0], reverse=True)  # then best score (stable)
    hits: list[dict[str, Any]] = []
    for rank, (score, md, meta, body) in enumerate(scored[: max(1, min(limit, 20))]):
        hit: dict[str, Any] = {
            "subject": meta.get("subject", md.stem), "module": meta.get("module", md.parent.name),
            "title": meta.get("title", ""), "score": score, "file": _rel(root, md),
            "version": int(meta.get("version", 0) or 0), "analyzed_at": meta.get("analyzed_at"),
            "analyzed_by": meta.get("analyzed_by"),
        }
        if rank < 3:
            check = check_analysis(project_id, hit["subject"], hit["module"])
            hit["status"] = check["status"]
            for key in ("stale_sources", "delta"):
                if key in check:
                    hit[key] = check[key]
            if rank < 2:
                tldr = _extract_tldr(body) or ""
                hit["tldr"] = tldr[:TLDR_SNIPPET_CHARS]
        else:
            hit["status"] = "unchecked"
        hits.append(hit)

    top = hits[0] if hits else None
    if top and top["score"] >= HIT_THRESHOLD and top["status"] == "fresh":
        decision = "use_cached"
        step = ("Confirm it is the same subject, then answer from `tldr`; open `file` sections "
                "only if needed. Do not create a new report file.")
        _record_hit(project_id, root, top)
    elif top and top["score"] >= HIT_THRESHOLD and top["status"] == "stale":
        decision = "update_incremental"
        step = ("Re-read only `stale_sources` (see `delta`), edit `file`, then "
                "`arr analysis save --base-version <version>` to re-baseline.")
    else:
        decision = "analyze_new"
        step = ("No confident match. Analyze, then persist ONE file with `arr analysis save` "
                "(not report.md). Add the phrasing used as `--alias`.")
    return {"query": query, "decision": decision, "next_step": step, "hits": hits}


def _record_hit(project_id: str, root: Path, hit: dict[str, Any]) -> None:
    """Record estimated tokens avoided (upper bound: bytes of code sources / 4)."""
    try:
        md = root / hit["file"]
        sources = _read_sources(md).get("sources", [])
        chars = min(sum(s.get("size", 0) for s in sources if s["kind"] == "code"), STATS_CHAR_CAP)
        token_optimizer.record_stat(
            "analysis_cache_hit", project_id, "x" * chars, hit.get("tldr", ""),
            {"subject": hit["subject"], "basis": "code source bytes - TL;DR (upper bound)"},
        )
    except Exception:  # noqa: BLE001 - statistics must never break a lookup
        return


def save_analysis(
    project_id: str,
    module: str,
    subject: str,
    *,
    title: str = "",
    aliases: list[str] | None = None,
    sources: list[str] | None = None,
    drop_sources: list[str] | None = None,
    body: str | None = None,
    agent: str = "",
    base_version: int | None = None,
    ttl_days: int = DEFAULT_TTL_DAYS,
    fetch_urls: bool = False,
) -> dict[str, Any]:
    """Create or update the canonical analysis for a subject and re-baseline its sources."""
    project, root, base = _project_paths(project_id)
    module = _check_module(module)
    modules = [m["id"] for m in core.get_modules(project)]
    if module not in modules:
        return {"status": "needs_clarification", "reason": f"Unknown module '{module}'.",
                "available_modules": modules}
    subject = _check_subject(subject)
    if not 1 <= ttl_days <= 3650:
        raise ValueError("--ttl-days must be between 1 and 3650.")
    md = base / module / f"{subject}.md"
    side = _sidecar(md)
    if _locate(base, subject, None) not in (None, md):
        raise ValueError(f"Subject '{subject}' already exists under another module; reuse it.")

    with _locked(md):
        existing = _read_subject(md) if md.is_file() else None
        current_version = int(existing[0].get("version", 0) or 0) if existing else 0
        if base_version is not None and base_version != current_version:
            prev_by = existing[0].get("analyzed_by", "unknown") if existing else "n/a"
            raise VersionConflict(
                f"'{subject}' is at version {current_version} (last saved by {prev_by}), not "
                f"{base_version}. Re-read it, merge your changes, and save again."
            )
        if existing is None and body is None:
            raise ValueError("A new subject needs a body (--body or --body-file).")
        previous = _read_sources(md).get("sources", []) if existing else []
        entries = _build_entries(root, sources or [], previous, drop=drop_sources or [],
                                 ttl_days=ttl_days, fetch_urls=fetch_urls)
        if not entries:
            raise ValueError("At least one --source is required, otherwise freshness can't be checked.")
        old_body = existing[1].strip() if existing else ""
        new_body = _validate_body(body) if body is not None else old_body
        old_meta = existing[0] if existing else {}
        meta: dict[str, Any] = {
            "subject": subject, "module": module,
            "title": " ".join((title or old_meta.get("title") or subject.replace("-", " ")).split()),
            "aliases": _clean_aliases(list(old_meta.get("aliases", [])) + list(aliases or [])),
        }
        commit = _head(root)
        fingerprint = json.dumps(entries, sort_keys=True, ensure_ascii=False)
        unchanged = bool(existing) and (
            new_body == old_body
            and all(meta[k] == old_meta.get(k) for k in ("title", "aliases"))
            and json.dumps(_read_sources(md).get("sources", []), sort_keys=True,
                           ensure_ascii=False) == fingerprint
        )
        if unchanged:
            return {"status": "unchanged", "subject": subject, "module": module,
                    "version": current_version, "file": _rel(root, md)}
        meta.update(version=current_version + 1, analyzed_at=_now(),
                    analyzed_by=(agent or os.environ.get("ARR_AGENT", "unknown")).strip()[:60],
                    commit=commit[:12])
        # Document first: a crash in between leaves old hashes => reports stale (safe direction).
        _atomic_write(md, _dump_document(meta, new_body))
        _atomic_write(side, json.dumps(
            {"schema_version": 1, "commit": commit, "git": _in_git(root), "sources": entries},
            indent=2, ensure_ascii=False))
        index = _rebuild_index(root, base)

    kinds: dict[str, int] = {}
    for entry in entries:
        kinds[entry["kind"]] = kinds.get(entry["kind"], 0) + 1
    return {
        "status": "updated" if existing else "saved", "subject": subject, "module": module,
        "version": meta["version"], "file": _rel(root, md), "sources_file": _rel(root, side),
        "index": index, "sources": kinds, "commit": commit[:12],
        "note": "Saving re-baselined every local source. Commit the .doc/ folder to share it.",
    }


def list_analyses(project_id: str, module: str | None = None, check: bool = False) -> dict[str, Any]:
    _, root, base = _project_paths(project_id)
    items = []
    for md in _all_subjects(base, module):
        meta, _ = _read_subject(md)
        item: dict[str, Any] = {
            "subject": meta.get("subject", md.stem), "module": meta.get("module", md.parent.name),
            "title": meta.get("title", ""), "aliases": meta.get("aliases", []),
            "version": int(meta.get("version", 0) or 0), "analyzed_at": meta.get("analyzed_at"),
            "analyzed_by": meta.get("analyzed_by"), "file": _rel(root, md),
        }
        if check:
            item["status"] = check_analysis(project_id, item["subject"], item["module"])["status"]
        items.append(item)
    return {"count": len(items), "analyses": items}


def rebuild_index(project_id: str) -> dict[str, Any]:
    _, root, base = _project_paths(project_id)
    count = len(_all_subjects(base))
    return {"index": _rebuild_index(root, base), "subjects": count}
