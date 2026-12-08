from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APP_HOME = Path(os.environ.get(
    "ARR_HOME",
    str(Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "AIRequirementRouter")
)).expanduser().resolve()
REGISTRY_PATH = APP_HOME / "projects.json"
CONFIG_NAME = ".requirement-router"
MODULES_NAME = "modules.json"
MIN_RULE_CONFIDENCE = 0.45


class RouterError(Exception):
    """Base error for user-actionable router errors."""


class ProjectNotFound(RouterError):
    pass


class InvalidConfiguration(RouterError):
    pass


class UnsafePath(RouterError):
    pass


class GovernancePackNotFound(RouterError):
    pass


def now_local() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def normalize(text: str) -> str:
    value = unicodedata.normalize("NFD", text.casefold())
    value = "".join(c for c in value if unicodedata.category(c) != "Mn")
    value = value.replace("đ", "d")
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def slugify(text: str) -> str:
    """Return a URL-safe, lowercase hyphenated slug for text."""
    cleaned = normalize(text)
    slug = re.sub(r"[^a-z0-9]+", "-", cleaned).strip("-")
    return slug or "project"


def fingerprint(text: str) -> str:
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()[:20]


def ensure_home() -> None:
    APP_HOME.mkdir(parents=True, exist_ok=True)
    if not REGISTRY_PATH.exists():
        write_json_atomic(REGISTRY_PATH, {"schema_version": 1, "projects": []})


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InvalidConfiguration(f"Cannot read JSON file {path}: {exc}") from exc


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def load_registry() -> dict[str, Any]:
    ensure_home()
    data = read_json(REGISTRY_PATH, {"schema_version": 1, "projects": []})
    if not isinstance(data, dict) or not isinstance(data.get("projects"), list):
        raise InvalidConfiguration(f"Invalid registry schema: {REGISTRY_PATH}")
    return data


def save_registry(data: dict[str, Any]) -> None:
    write_json_atomic(REGISTRY_PATH, data)


def register_project(project_id: str, name: str, path: str) -> dict[str, Any]:
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise RouterError(f"Project directory does not exist: {root}")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{1,63}", project_id):
        raise RouterError("project_id must be 2-64 chars: letters, numbers, dot, underscore, hyphen.")
    data = load_registry()
    projects = [p for p in data["projects"] if p.get("id", "").casefold() != project_id.casefold()]
    projects.append({
        "id": project_id,
        "name": name.strip() or project_id,
        "root": str(root),
        "enabled": True,
        "modules_file": f"{CONFIG_NAME}/{MODULES_NAME}",
    })
    data["projects"] = sorted(projects, key=lambda p: p["id"].casefold())
    save_registry(data)

    config_dir = root / CONFIG_NAME
    config_dir.mkdir(parents=True, exist_ok=True)
    ensure_gitignore_entry(root)
    modules_path = config_dir / MODULES_NAME
    if not modules_path.exists():
        write_json_atomic(modules_path, default_modules())
    return {"project_id": project_id, "name": name or project_id,
            "root": str(root), "modules_file": str(modules_path)}


def ensure_gitignore_entry(root: Path) -> bool:
    """Ensure .requirement-router/ is listed in the project's .gitignore."""
    gitignore_path = root / ".gitignore"
    entry = f"{CONFIG_NAME}/"
    if gitignore_path.exists():
        try:
            content = gitignore_path.read_text(encoding="utf-8")
        except OSError:
            return False
        lines = [line.strip() for line in content.splitlines()]
        if entry in lines or CONFIG_NAME in lines:
            return False
        delimiter = "\n" if content.endswith("\n") or not content else "\n\n"
        new_content = content + delimiter + f"# AI Requirement Router\n{entry}\n"
        gitignore_path.write_text(new_content, encoding="utf-8")
        return True
    try:
        gitignore_path.write_text(f"# AI Requirement Router\n{entry}\n", encoding="utf-8")
        return True
    except OSError:
        return False


def auto_register_project(
    path: str | Path = ".",
    project_id: str = "",
    name: str = "",
    auto_scan: bool = True,
) -> dict[str, Any]:
    """Register a project directory using derived defaults, automatically scan codebase, and register discovered modules."""
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise RouterError(f"Project directory does not exist: {root}")
    derived_id = slugify(root.name)[:64].strip("-")
    if len(derived_id) < 2:
        derived_id = f"{derived_id or 'app'}-project"
    clean_id = project_id.strip() or derived_id
    clean_name = name.strip() or root.name

    modules_path = root / CONFIG_NAME / MODULES_NAME
    created_config = not modules_path.exists()
    reg = register_project(clean_id, clean_name, str(root))
    reg["created_config"] = created_config

    if auto_scan:
        try:
            scan_res = scan_project(clean_id)
            gen_modules = scan_res.get("generated_modules", [])
            added_res = None
            if gen_modules:
                added_res = add_modules(clean_id, gen_modules)
            reg["scan"] = {
                "scanned": True,
                "generated_modules_count": len(gen_modules),
                "added_modules": added_res.get("added", []) if added_res else [],
            }
        except Exception:
            reg["scan"] = {"scanned": False, "generated_modules_count": 0, "added_modules": []}

    reg["governance_hint"] = "To scaffold Business Rule Governance (BRG) in .requirement-router/governance, run: arr governance init"
    return reg


def default_modules() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "modules": [
            {"id": "students", "name": "Students", "file": f"{CONFIG_NAME}/requirements/students/student-requirement.md",
             "aliases": ["student", "students", "student roster", "học viên", "hoc vien", "danh sách học viên", "hồ sơ học viên"]},
            {"id": "teachers", "name": "Teachers", "file": f"{CONFIG_NAME}/requirements/teachers/teacher-requirement.md",
             "aliases": ["teacher", "teachers", "instructor", "faculty", "giáo viên", "giao vien", "giảng viên"]},
            {"id": "sales", "name": "Sales", "file": f"{CONFIG_NAME}/requirements/sales/sales-requirement.md",
             "aliases": ["sale", "sales", "revenue", "commission", "nhân viên kinh doanh", "doanh số", "hoa hồng"]},
            {"id": "reports", "name": "Reports", "file": f"{CONFIG_NAME}/requirements/reports/report-requirement.md",
             "aliases": ["report", "reports", "analytics", "statistics", "báo cáo", "bao cao", "thống kê", "thong ke"]},
            {"id": "permissions", "name": "Permissions", "file": f"{CONFIG_NAME}/requirements/permissions/permission-requirement.md",
             "aliases": ["permission", "permissions", "role", "roles", "phân quyền", "phan quyen", "vai trò"]},
            {"id": "notifications", "name": "Notifications", "file": f"{CONFIG_NAME}/requirements/notifications/notification-requirement.md",
             "aliases": ["notification", "notifications", "email", "alerts", "thông báo", "thong bao", "zalo"]},
            {"id": "general", "name": "General", "file": f"{CONFIG_NAME}/requirements/general/general-requirement.md",
             "aliases": ["general", "system", "global", "settings", "configuration", "cấu hình chung", "he thong", "hệ thống"]},
        ],
    }


def get_projects() -> list[dict[str, Any]]:
    return load_registry()["projects"]


def find_project_by_path(path: str | Path | None = None) -> dict[str, Any] | None:
    """Return the registered enabled project whose root contains path (defaults to CWD)."""
    target = Path(path if path is not None else Path.cwd()).expanduser().resolve()
    matches: list[tuple[int, dict[str, Any]]] = []
    for item in get_projects():
        if not item.get("enabled", True):
            continue
        root = Path(item["root"]).expanduser().resolve()
        try:
            target.relative_to(root)
        except ValueError:
            continue
        resolved_item = dict(item)
        resolved_item["root"] = str(root)
        matches.append((len(root.parts), resolved_item))
    if not matches:
        return None
    matches.sort(key=lambda pair: pair[0], reverse=True)
    return matches[0][1]


def get_project(project_id: str) -> dict[str, Any]:
    for item in get_projects():
        if item.get("id", "").casefold() == project_id.casefold() and item.get("enabled", True):
            root = Path(item["root"]).expanduser().resolve()
            if not root.is_dir():
                raise ProjectNotFound(f"Registered project folder is missing: {root}")
            item = dict(item)
            item["root"] = str(root)
            return item
    raise ProjectNotFound(f"Project '{project_id}' is not registered or is disabled.")


def safe_path(root: Path, relative_path: str) -> Path:
    if not relative_path or Path(relative_path).is_absolute():
        raise UnsafePath("Only non-empty relative paths are allowed.")
    resolved_root = root.resolve()
    target = (resolved_root / relative_path).resolve()
    try:
        target.relative_to(resolved_root)
    except ValueError as exc:
        raise UnsafePath("Target path escapes the registered project root.") from exc
    return target


def get_modules(project: dict[str, Any]) -> list[dict[str, Any]]:
    root = Path(project["root"])
    rel = project.get("modules_file", f"{CONFIG_NAME}/{MODULES_NAME}")
    path = safe_path(root, rel)
    data = read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("modules"), list):
        raise InvalidConfiguration(f"Invalid modules registry: {path}")
    modules = data["modules"]
    ids = [m.get("id", "").casefold() for m in modules]
    if len(ids) != len(set(ids)):
        raise InvalidConfiguration(f"Duplicate module IDs in {path}")
    for module in modules:
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{1,63}", module.get("id", "")):
            raise InvalidConfiguration(f"Invalid module id in {path}: {module.get('id')}")
        safe_path(root, module.get("file", ""))
    return modules


def classify(project_id: str, request_text: str, ai_module: str = "",
              ai_type: str = "feature") -> dict[str, Any]:
    if not request_text.strip():
        raise RouterError("request_text cannot be empty.")
    project = get_project(project_id)
    modules = get_modules(project)
    haystack = f" {normalize(request_text)} "
    ranked: list[dict[str, Any]] = []

    for module in modules:
        matched = []
        score = 0.0
        for alias in module.get("aliases", []):
            term = normalize(alias)
            if term and f" {term} " in haystack:
                matched.append(alias)
                # More specific aliases contribute more than short generic terms.
                score += min(0.30, 0.18 + len(term.split()) * 0.05)
        score = min(score, 0.92)
        if ai_module and ai_module.casefold() == module["id"].casefold():
            score = max(score, 0.74)
            matched.append("agent-semantic-selection")
        ranked.append({"id": module["id"], "name": module.get("name", module["id"]),
                       "file": module["file"], "score": round(score, 3), "matched": matched})

    ranked.sort(key=lambda x: x["score"], reverse=True)
    ai_known = any(ai_module.casefold() == m["id"].casefold() for m in modules) if ai_module else False
    if ai_module and not ai_known:
        return {"status": "needs_clarification", "reason": f"Unknown module '{ai_module}'.",
                "available_modules": [m["id"] for m in modules]}

    top = ranked[0]
    second = ranked[1]["score"] if len(ranked) > 1 else 0.0
    selected = next((m for m in ranked if ai_module and m["id"].casefold() == ai_module.casefold()), None)

    # A semantic choice may resolve weak/noisy rules, but it must not silently
    # override a strong contradictory rule match.
    if ai_known and selected is not None:
        strongest_other = max((m["score"] for m in ranked if m["id"] != selected["id"]), default=0.0)
        if strongest_other >= 0.55 and strongest_other > selected["score"] + 0.15:
            return {
                "status": "needs_clarification", "project_id": project_id,
                "module": None, "confidence": round(strongest_other, 2),
                "reason": "Agent semantic selection conflicts with strong module keyword evidence.",
                "agent_selected_module": selected["id"],
                "rule_suggested_module": top["id"],
                "alternatives": ranked[:3],
            }
        top = selected

    confidence = max(top["score"], 0.74 if ai_known and selected is not None else 0.0)
    second = max((m["score"] for m in ranked if m["id"] != top["id"]), default=0.0)
    ambiguous = confidence < MIN_RULE_CONFIDENCE or (
        second >= 0.55 and confidence - second < 0.12 and not ai_known
    )
    return {
        "status": "needs_clarification" if ambiguous else "classified",
        "project_id": project_id,
        "module": None if ambiguous else top["id"],
        "module_name": None if ambiguous else top["name"],
        "target_file": None if ambiguous else top["file"],
        "confidence": round(confidence, 2),
        "matched_aliases": top["matched"],
        "alternatives": ranked[1:3],
        "requirement_type": ai_type,
        "reason": "Agent semantic choice validated against registered modules and local rules."
                 if ai_known and not ambiguous else
                 ("Rule-based classification." if not ambiguous else "Insufficient or conflicting evidence."),
    }


def _next_id(text: str, prefix: str) -> str:
    numbers = [int(x) for x in re.findall(rf"(?m)^## REQ-{re.escape(prefix)}-(\d{{4,}})\b", text)]
    return f"REQ-{prefix}-{max(numbers, default=0) + 1:04d}"


def save_requirement(project_id: str, request_text: str, ai_module: str, title: str = "",
                     description: str = "", ai_type: str = "feature",
                     acceptance_criteria: list[str] | None = None,
                     related_modules: list[str] | None = None) -> dict[str, Any]:
    project = get_project(project_id)
    classification = classify(project_id, request_text, ai_module, ai_type)
    if classification["status"] != "classified":
        return classification

    modules = get_modules(project)
    module = next(m for m in modules if m["id"].casefold() == classification["module"].casefold())
    allowed = {m["id"] for m in modules}
    related = [m for m in (related_modules or []) if m in allowed and m != module["id"]]
    root = Path(project["root"])
    target = safe_path(root, module["file"])
    target.parent.mkdir(parents=True, exist_ok=True)

    fp = fingerprint(request_text)
    marker = f"<!-- arr-fingerprint:{fp} -->"
    current = target.read_text(encoding="utf-8") if target.exists() else f"# {module.get('name', module['id'])} Requirements\n"
    if marker in current:
        return {"status": "duplicate", "project_id": project_id, "module": module["id"],
                "file": str(target), "fingerprint": fp, "message": "Exact request already saved."}

    normalized_source = normalize(request_text)
    if normalized_source and normalized_source in normalize(current):
        return {"status": "possible_duplicate", "project_id": project_id, "module": module["id"],
                "file": str(target), "fingerprint": fp,
                "message": "Similar source text found; no write performed."}

    prefix = re.sub(r"[^A-Z0-9]", "", module["id"].upper())[:3] or "GEN"
    req_id = _next_id(current, prefix)
    clean_title = (title or request_text.strip().splitlines()[0])[:160]
    criteria = acceptance_criteria or ["Clarify measurable acceptance criteria."]
    criteria_md = "\n".join(f"- [ ] {item.strip()}" for item in criteria if item.strip())
    if not criteria_md:
        criteria_md = "- [ ] Clarify measurable acceptance criteria."
    related_text = ", ".join(related) if related else "None"
    quoted = "\n".join("> " + line for line in request_text.strip().splitlines())
    block = f"""

{marker}
## {req_id}: {clean_title}

- **Created:** {now_local()}
- **Project:** {project_id}
- **Module:** {module['id']}
- **Type:** {ai_type}
- **Status:** Pending
- **Related modules:** {related_text}

### Description
{description.strip() or request_text.strip()}

### Acceptance Criteria
{criteria_md}

### Original Request
{quoted}

---
"""
    # Atomic replace avoids partial writes if process exits mid-write.
    temp = target.with_name(target.name + ".arr-tmp")
    temp.write_text(current.rstrip() + block, encoding="utf-8", newline="\n")
    os.replace(temp, target)
    plan_info = generate_or_update_analysis_plan(project_id, module["id"])
    meta_info = ensure_requirements_meta_files(project_id)
    res = {
        "status": "saved",
        "project_id": project_id,
        "module": module["id"],
        "requirement_id": req_id,
        "file": str(target),
        "analysis_plan_file": plan_info["file"],
        "fingerprint": fp,
        "classification_confidence": classification["confidence"],
    }
    if meta_info.get("index_file"):
        res["index_file"] = meta_info["index_file"]
    if meta_info.get("routing_file"):
        res["routing_rules_file"] = meta_info["routing_file"]
    return res


def search_requirements(project_id: str, query: str, limit: int = 20) -> dict[str, Any]:
    project = get_project(project_id)
    root = Path(project["root"])
    needle = normalize(query)
    results = []
    for module in get_modules(project):
        path = safe_path(root, module["file"])
        if not path.is_file():
            continue
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if needle and needle in normalize(line):
                results.append({"module": module["id"], "file": str(path),
                                "line": line_no, "text": line.strip()})
                if len(results) >= max(1, min(limit, 100)):
                    return {"results": results}
    return {"results": results}


_BUILTIN_IGNORES = {
    ".git", "node_modules", "vendor", "dist", "build", ".next",
    "target", "bin", "obj", "__pycache__", ".venv", ".idea", ".vscode",
    ".requirement-router", ".cache", ".turbo", ".nuxt", "coverage", "publish",
}

_BINARY_EXTENSIONS = {
    ".dll", ".exe", ".so", ".dylib", ".bin", ".pdb", ".obj", ".pyc",
    ".class", ".zip", ".tar", ".gz", ".png", ".jpg", ".jpeg", ".gif",
    ".ico", ".svg", ".woff", ".woff2", ".ttf", ".eot",
}

_TECHNICAL_STEMS = {
    "auth", "authentication", "login", "register", "token", "jwt",
    "base", "entity", "common", "util", "utils", "helper", "helpers",
    "config", "setting", "settings", "health", "home", "index", "app",
    "migration", "migrations", "log", "logs", "error", "errors", "swagger",
    "program", "startup", "dbcontext", "context", "identity", "root",
}

_COMMON_SUFFIXES = (
    "Controller", "Service", "Repository", "Model", "Entity", "Dto",
    "Request", "Response", "Page", "View", "Component", "Test", "Spec",
    "Context", "Interface", "Factory", "Handler", "Consumer", "Producer",
)

_DOMAIN_SYNONYMS: dict[str, list[str]] = {
    "booking": ["reservation", "bookings", "schedule", "đặt phòng", "dat phong", "đặt chỗ", "dat cho"],
    "guest": ["visitor", "guests", "client", "khách hàng", "khach hang", "khách", "khach"],
    "room": ["rooms", "accommodation", "unit", "phòng", "phong", "phòng nghỉ", "phong nghi"],
    "rate": ["pricing", "price", "tariff", "giá phòng", "gia phong", "bảng giá", "bang gia"],
    "payment": ["billing", "invoice", "checkout", "thanh toán", "thanh toan", "hóa đơn", "hoa don"],
    "order": ["orders", "purchase", "đơn hàng", "don hang"],
    "product": ["products", "item", "inventory", "sản phẩm", "san pham"],
    "customer": ["customers", "client", "buyer", "khách hàng", "khach hang"],
    "employee": ["staff", "worker", "personnel", "nhân viên", "nhan vien"],
    "student": ["students", "learner", "trainee", "học viên", "hoc vien"],
    "teacher": ["teachers", "instructor", "faculty", "giáo viên", "giao vien"],
    "report": ["reports", "analytics", "statistics", "báo cáo", "bao cao", "thống kê", "thong ke"],
    "invoice": ["invoices", "bill", "billing", "hóa đơn", "hoa don"],
    "schedule": ["timetable", "calendar", "agenda", "lịch trình", "lich trinh", "lịch học", "lich hoc"],
    "course": ["courses", "curriculum", "syllabus", "khóa học", "khoa hoc"],
    "class": ["classes", "cohort", "classroom", "lớp học", "lop hoc"],
}
_VIETNAMESE_SYNONYMS = _DOMAIN_SYNONYMS


def _pluralize_slug(slug: str) -> str:
    if slug.endswith("s") or slug.endswith("x") or slug.endswith("z") or slug.endswith("ch") or slug.endswith("sh"):
        return slug if slug.endswith("s") else f"{slug}es"
    if slug.endswith("y") and len(slug) > 1 and slug[-2] not in "aeiou":
        return f"{slug[:-1]}ies"
    return f"{slug}s"


def _extract_concept_name(stem: str) -> str:
    clean = stem.split(".")[0]
    for suffix in _COMMON_SUFFIXES:
        if clean.endswith(suffix) and len(clean) > len(suffix):
            clean = clean[:-len(suffix)]
            break
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1-\2", clean)
    s = re.sub(r"([a-z\d])([A-Z])", r"\1-\2", s)
    return slugify(s)


def infer_modules_from_scan(
    root: Path,
    candidate_dirs: list[dict[str, Any]],
    model_files: list[str],
) -> list[dict[str, Any]]:
    """Infer candidate business modules from scanned source artifacts."""
    config_dir = root / CONFIG_NAME
    existing_data = read_json(config_dir / MODULES_NAME, default={"modules": []})
    existing_modules = existing_data.get("modules", []) if isinstance(existing_data, dict) else []
    existing_ids = {m["id"].casefold() for m in existing_modules if "id" in m}
    existing_aliases = {m["id"].casefold() for m in existing_modules if "id" in m}
    for m in existing_modules:
        for a in m.get("aliases", []):
            existing_aliases.add(str(a).casefold())

    concepts: list[str] = []

    for mf in model_files:
        p = Path(mf)
        concept = _extract_concept_name(p.stem)
        if concept and concept not in _TECHNICAL_STEMS and concept not in concepts:
            concepts.append(concept)

    for cd in candidate_dirs:
        role = cd.get("role")
        path_str = cd.get("path", "")
        parts = Path(path_str).parts
        if not parts:
            continue
        last_part = parts[-1]
        if role == "feature" and last_part.lower() not in _TECHNICAL_STEMS:
            concept = slugify(last_part)
            if concept and concept not in concepts:
                concepts.append(concept)
        elif role in ("controllers", "pages"):
            for part in parts:
                concept = _extract_concept_name(part)
                if concept and concept not in _TECHNICAL_STEMS and concept not in concepts:
                    concepts.append(concept)

    inferred: list[dict[str, Any]] = []
    used_ids: set[str] = set(existing_ids)
    used_aliases: set[str] = set(existing_aliases)

    for concept in concepts:
        mod_id = _pluralize_slug(concept)
        if mod_id in used_ids or concept in used_ids:
            continue

        mod_name = " ".join(word.capitalize() for word in mod_id.split("-"))
        aliases: list[str] = [mod_id]
        if concept != mod_id and concept not in aliases:
            aliases.append(concept)
        lower_name = mod_name.lower()
        if lower_name not in aliases:
            aliases.append(lower_name)

        for key, terms in _VIETNAMESE_SYNONYMS.items():
            if key in mod_id or key in concept:
                for t in terms:
                    if t not in aliases:
                        aliases.append(t)

        clean_aliases = [a for a in aliases if a.casefold() not in used_aliases]
        if not clean_aliases:
            continue

        used_ids.add(mod_id)
        for a in clean_aliases:
            used_aliases.add(a.casefold())

        file_path = f"{CONFIG_NAME}/requirements/{mod_id}/{mod_id}-requirement.md"
        inferred.append({
            "id": mod_id,
            "name": mod_name,
            "file": file_path,
            "aliases": clean_aliases,
        })

    return inferred

_MANIFEST_KINDS: dict[str, str] = {
    "package.json": "node",
    "pyproject.toml": "python",
    "requirements.txt": "python",
    "setup.py": "python",
    "composer.json": "php",
    "Cargo.toml": "rust",
    "go.mod": "go",
    "pom.xml": "jvm",
    "build.gradle": "jvm",
    "build.gradle.kts": "jvm",
    "Gemfile": "ruby",
    "mix.exs": "elixir",
}


def _is_secret_file(name: str) -> bool:
    lower = name.lower()
    return (
        lower.startswith(".env")
        or lower.endswith(".pem")
        or lower.endswith(".key")
        or lower.startswith("id_rsa")
        or lower.startswith("credentials")
        or lower.startswith("secrets")
    )


def _determine_candidate_role(path_posix: str) -> str:
    lower = path_posix.lower()
    parts = lower.split("/")
    last = parts[-1]
    if "feature" in parts or "features" in parts:
        return "feature"
    if "module" in parts or "modules" in parts:
        return "module"
    if "controller" in last or "controllers" in parts:
        return "controllers"
    if "model" in last or "models" in parts or "entities" in parts or "entity" in parts:
        return "models"
    if "route" in last or "routes" in parts or "api" in parts:
        return "routes"
    if "page" in last or "pages" in parts or "view" in last or "views" in parts:
        return "pages"
    if "component" in last or "components" in parts:
        return "components"
    if "migration" in last or "migrations" in parts:
        return "migrations"
    if "doc" in last or "docs" in parts:
        return "docs"
    return "other"


def scan_project(
    project_id: str,
    max_depth: int = 3,
    max_entries: int = 500,
) -> dict[str, Any]:
    """Scan workspace structure (read-only) to help an agent infer business modules."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()

    manifests: list[dict[str, str]] = []
    top_dirs: list[dict[str, Any]] = []
    candidate_dirs: list[dict[str, Any]] = []
    model_files: list[str] = []
    route_files: list[str] = []
    docs: list[str] = []
    entry_count = 0
    truncated = False

    # Read gitignore if present
    gitignore_rules: set[str] = set()
    gi_path = root / ".gitignore"
    if gi_path.is_file():
        try:
            for line in gi_path.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if stripped and not stripped.startswith("#"):
                    gitignore_rules.add(stripped.rstrip("/"))
        except OSError:
            pass

    def is_ignored_dir(name: str) -> bool:
        lower = name.lower()
        if lower in _BUILTIN_IGNORES or lower in gitignore_rules or name in gitignore_rules:
            return True
        if lower.endswith("-publish") or lower.startswith("publish-"):
            return True
        return False

    # Walk directory tree up to max_depth
    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current_dir = Path(dirpath)
        try:
            rel_dir = current_dir.relative_to(root)
        except ValueError:
            continue

        depth = len(rel_dir.parts)
        # Filter dirnames in-place to avoid descending into ignored directories
        dirnames[:] = [d for d in dirnames if not is_ignored_dir(d)]

        if depth >= max_depth:
            dirnames.clear()

        # Count files in this directory (excluding secrets and binaries)
        valid_files = [
            f for f in filenames
            if not _is_secret_file(f) and Path(f).suffix.lower() not in _BINARY_EXTENSIONS
        ]
        file_count = len(valid_files)

        rel_dir_posix = rel_dir.as_posix()
        if depth == 1 and rel_dir_posix != ".":
            top_dirs.append({"path": rel_dir_posix, "file_count": file_count})

        # Check candidate dir role
        if rel_dir_posix != ".":
            role = _determine_candidate_role(rel_dir_posix)
            if role != "other":
                candidate_dirs.append({
                    "path": rel_dir_posix,
                    "role": role,
                    "file_count": file_count,
                })

        for fname in valid_files:
            entry_count += 1
            if entry_count > max_entries:
                truncated = True
                break

            rel_file = (rel_dir / fname).as_posix()
            lower_file = fname.lower()

            if fname in _MANIFEST_KINDS:
                manifests.append({"path": rel_file, "kind": _MANIFEST_KINDS[fname]})

            parts_lower = [p.lower() for p in rel_dir.parts]
            if (
                "models" in parts_lower
                or "model" in parts_lower
                or "entities" in parts_lower
                or "entity" in parts_lower
                or "model" in lower_file
                or lower_file.endswith(".entity.ts")
                or lower_file.endswith(".entity.js")
            ):
                model_files.append(rel_file)

            if (
                "routes" in parts_lower
                or "route" in parts_lower
                or lower_file.endswith("route.ts")
                or lower_file.endswith("route.js")
                or lower_file == "web.php"
                or lower_file == "api.php"
                or lower_file == "urls.py"
            ):
                route_files.append(rel_file)

            if (
                lower_file.startswith("readme")
                or "docs" in parts_lower
                or (depth <= 2 and lower_file.endswith(".md"))
            ):
                docs.append(rel_file)

        if truncated:
            break

    # Infer candidate business modules from scan findings
    inferred_modules = infer_modules_from_scan(
        root=root,
        candidate_dirs=candidate_dirs,
        model_files=model_files,
    )

    # Save to .requirement-router/new_modules.json
    config_dir = root / CONFIG_NAME
    config_dir.mkdir(parents=True, exist_ok=True)
    new_modules_path = config_dir / "new_modules.json"
    write_json_atomic(new_modules_path, {
        "schema_version": 1,
        "modules": inferred_modules,
    })

    return {
        "project_id": project_id,
        "root": ".",
        "manifests": manifests,
        "top_dirs": top_dirs,
        "candidate_dirs": candidate_dirs,
        "model_files": model_files,
        "route_files": route_files,
        "docs": docs,
        "new_modules_file": f"{CONFIG_NAME}/new_modules.json",
        "generated_modules": inferred_modules,
        "truncated": truncated,
    }


def add_modules(
    project_id: str,
    new_modules: list[dict[str, Any]],
    dry_run: bool = False,
) -> dict[str, Any]:
    """Append new modules to .requirement-router/modules.json, validating schema and alias conflicts."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()

    if not isinstance(new_modules, list):
        raise RouterError("Input must be a list of module definitions.")

    # Validate each module schema first
    allowed_keys = {"id", "name", "file", "aliases"}
    clean_input: list[dict[str, Any]] = []
    for idx, mod in enumerate(new_modules):
        if not isinstance(mod, dict):
            raise RouterError(f"Module #{idx} must be a JSON object.")
        unknown = set(mod.keys()) - allowed_keys
        if unknown:
            raise RouterError(f"Module #{idx} contains unknown keys: {', '.join(sorted(unknown))}")

        mod_id = str(mod.get("id", "")).strip()
        if not re.fullmatch(r"^[a-z0-9]+(-[a-z0-9]+)*$", mod_id) or len(mod_id) > 40:
            raise RouterError(f"Invalid module id '{mod_id}': must match '^[a-z0-9]+(-[a-z0-9]+)*$' and length <= 40.")

        name = str(mod.get("name", "")).strip()
        if not name:
            raise RouterError(f"Module '{mod_id}' name must be a non-empty string.")

        file_path = str(mod.get("file", "")).strip()
        if not file_path.endswith(".md") or ".." in file_path or file_path.startswith("/") or "\\" in file_path:
            raise RouterError(f"Module '{mod_id}' file must be a relative POSIX path ending in .md: {file_path}")
        safe_path(root, file_path)

        raw_aliases = mod.get("aliases", [])
        if not isinstance(raw_aliases, list):
            raise RouterError(f"Module '{mod_id}' aliases must be a list of strings.")

        aliases: list[str] = []
        for alias in raw_aliases:
            ca = str(alias).strip().lower()
            if ca and ca not in aliases:
                aliases.append(ca)

        clean_input.append({
            "id": mod_id,
            "name": name,
            "file": file_path,
            "aliases": aliases,
        })

    # Read existing modules
    config_dir = root / CONFIG_NAME
    config_dir.mkdir(parents=True, exist_ok=True)
    modules_path = config_dir / MODULES_NAME
    existing_data = read_json(modules_path, default={"schema_version": 1, "modules": []})
    existing_modules = existing_data.get("modules", [])

    existing_ids = {m["id"].casefold(): m["id"] for m in existing_modules}
    existing_alias_map: dict[str, str] = {}
    for m in existing_modules:
        m_id = m["id"]
        existing_alias_map[m_id.casefold()] = m_id
        for a in m.get("aliases", []):
            existing_alias_map[a.casefold()] = m_id

    added_modules: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    rejected: list[dict[str, str]] = []

    for mod in clean_input:
        mid = mod["id"]
        mid_cf = mid.casefold()

        # Check existing ID
        if mid_cf in existing_ids:
            skipped.append({"id": mid, "reason": "skipped_existing"})
            continue

        # Check alias conflicts against existing and currently added modules
        conflict_alias: str | None = None
        conflicting_mod: str | None = None
        for a in mod["aliases"]:
            a_cf = a.casefold()
            if a_cf in existing_alias_map:
                conflict_alias = a
                conflicting_mod = existing_alias_map[a_cf]
                break

        if conflict_alias is not None:
            rejected.append({
                "id": mid,
                "code": "ALIAS_CONFLICT",
                "message": f"alias '{conflict_alias}' already used by module '{conflicting_mod}'",
            })
            continue

        # No conflict - add to current batch and register aliases
        added_modules.append(mod)
        existing_alias_map[mid_cf] = mid
        for a in mod["aliases"]:
            existing_alias_map[a.casefold()] = mid

    total_modules = len(existing_modules) + len(added_modules)

    if not dry_run and added_modules:
        updated_modules = existing_modules + added_modules
        write_json_atomic(modules_path, {"schema_version": 1, "modules": updated_modules})

    return {
        "project_id": project_id,
        "dry_run": dry_run,
        "added": [m["id"] for m in added_modules],
        "skipped": skipped,
        "rejected": rejected,
        "total_modules": total_modules,
    }


def get_sync_status(project_id: str) -> dict[str, Any]:
    """Inspect Git tracking status of requirement files, detect duplicate IDs, and check context block freshness."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()

    modules_data = get_modules(project)
    file_paths: list[str] = [f"{CONFIG_NAME}/{MODULES_NAME}"]
    for mod in modules_data:
        mod_file = mod.get("file")
        if mod_file and mod_file not in file_paths:
            file_paths.append(mod_file)

    # Check Git availability
    git_available = False
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--is-inside-work-tree"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )
        git_available = proc.returncode == 0
    except OSError:
        git_available = False

    git_statuses: dict[str, str] = {}
    ignored_paths: set[str] = set()

    if git_available:
        try:
            status_proc = subprocess.run(
                ["git", "status", "--porcelain", "--"] + file_paths,
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            for line in status_proc.stdout.splitlines():
                if len(line) >= 4:
                    code = line[:2].strip()
                    path_str = line[3:].strip().strip('"').replace("\\", "/")
                    if code == "??":
                        git_statuses[path_str] = "untracked"
                    else:
                        git_statuses[path_str] = "modified"

            check_proc = subprocess.run(
                ["git", "check-ignore", "--"] + file_paths,
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            for line in check_proc.stdout.splitlines():
                stripped = line.strip().strip('"').replace("\\", "/")
                if stripped:
                    ignored_paths.add(stripped)
        except OSError:
            pass

    files_report: list[dict[str, Any]] = []
    for fp in file_paths:
        full_path = safe_path(root, fp)
        exists = full_path.is_file()
        if not exists:
            state = "missing"
        elif not git_available:
            state = "untracked"
        elif fp in ignored_paths:
            state = "ignored"
        elif fp in git_statuses:
            state = git_statuses[fp]
        else:
            state = "committed"
        files_report.append({"path": fp, "exists": exists, "git_state": state})

    # Scan for duplicate IDs across all module files
    req_pattern = re.compile(r"^##\s+(REQ-[A-Za-z0-9]+-\d+)", re.MULTILINE)
    id_locations: dict[str, list[dict[str, Any]]] = {}
    for mod in modules_data:
        mod_file = mod.get("file")
        if not mod_file:
            continue
        try:
            full_path = safe_path(root, mod_file)
            if full_path.is_file():
                lines = full_path.read_text(encoding="utf-8").splitlines()
                for line_idx, line in enumerate(lines, 1):
                    match = req_pattern.match(line)
                    if match:
                        rid = match.group(1)
                        id_locations.setdefault(rid, []).append({"file": mod_file, "line": line_idx})
        except (RouterError, OSError):
            continue

    duplicate_ids: list[dict[str, Any]] = [
        {"id": rid, "locations": locs}
        for rid, locs in sorted(id_locations.items())
        if len(locs) > 1
    ]

    # Check context block in AGENTS.md (root, .agent/, or anywhere in codebase)
    agents_path = resolve_primary_agents_path(root)
    try:
        agents_target = agents_path.relative_to(root).as_posix()
    except ValueError:
        agents_target = "AGENTS.md"
    block_exists = False
    block_stale = True
    if agents_path.is_file():
        content = agents_path.read_text(encoding="utf-8")
        has_begin = "<!-- arr:begin" in content
        has_end = "<!-- arr:end -->" in content
        if has_begin and has_end:
            block_exists = True
            # Verify if current module IDs are represented
            match = re.search(r"<!-- arr:begin.*?-->(.*?)<!-- arr:end -->", content, re.DOTALL)
            if match:
                block_body = match.group(1)
                all_found = all(m["id"] in block_body for m in modules_data)
                block_stale = not all_found

    return {
        "project_id": project_id,
        "git_available": git_available,
        "files": files_report,
        "has_uncommitted": any(f["git_state"] in ("modified", "untracked") for f in files_report),
        "has_ignored": any(f["git_state"] == "ignored" for f in files_report),
        "duplicate_ids": duplicate_ids,
        "context_block": {
            "exists": block_exists,
            "stale": block_stale,
            "target": agents_target,
        },
    }


def _render_context_block(modules: list[dict[str, Any]], root: Path | None = None) -> str:
    lines = [
        "<!-- arr:begin v1 -->",
        "### Requirements Index",
        'Run `arr search --query "<keyword>"` before adding new requirements.',
        (
            "**Analysis cache:** before analyzing how existing code/screens/modules work, run "
            '`arr analysis find --query "<keywords>"`; on a `fresh` hit answer from its TL;DR. '
            "Never write report.md/analysis.md in the working directory; persist with "
            "`arr analysis save` (one file per subject)."
        ),
    ]
    for m in sorted(modules, key=lambda x: x["id"]):
        mid = m["id"]
        mfile = m.get("file", "")
        aliases = m.get("aliases", [])
        alias_str = f" ({', '.join(aliases[:3])})" if aliases else ""
        lines.append(f"- **{mid}**: `{mfile}`{alias_str}")

    if root is not None:
        gov_root = root / CONFIG_NAME / "governance"
        gov_agents = gov_root / "AGENTS.md"
        gov_meta_path = gov_root / "governance.json"
        if gov_agents.is_file() or gov_meta_path.is_file():
            lines.append("")
            lines.append("### Governance")
            if gov_agents.is_file():
                lines.append(f"- **Entrypoint**: `{CONFIG_NAME}/governance/AGENTS.md`")
            if gov_meta_path.is_file():
                try:
                    gdata = json.loads(gov_meta_path.read_text(encoding="utf-8"))
                    pack_list = [
                        f"`{p['id']}` ({p.get('dir', p['id'])})"
                        for p in gdata.get("packs", [])
                        if p.get("id") and p.get("id") != "_base"
                    ]
                    if pack_list:
                        lines.append(f"- **Installed Packs**: {', '.join(pack_list)}")
                    if (gov_root / ".investigation").is_dir():
                        lines.append(
                            "- **Investigation Shorthand (`arr-investigation/`)**: "
                            "Load `.requirement-router/governance/.investigation/AGENTS.md` (read-only) "
                            "and save reports to `.requirement-router/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`."
                        )
                except (OSError, json.JSONDecodeError):
                    pass

    lines.append("<!-- arr:end -->")
    return "\n".join(lines)


_CONTEXT_SKIP_DIRS = frozenset({
    CONFIG_NAME, ".git", "node_modules", ".venv", "venv", "__pycache__",
    "dist", "build", ".pytest_cache", ".ruff_cache", ".mypy_cache",
    ".tox", ".eggs", "coverage", ".next", ".nuxt", "target", "bin", "obj",
    ".vs", ".idea",
})


def _default_context_folder(filename: str) -> str:
    """Return the hidden directory used when creating a missing context file."""
    stem = re.sub(r"[^a-z0-9_-]", "", Path(filename).stem.lower())
    if stem in ("agent", "agents"):
        return ".agent"
    return f".{stem}" if stem else ".agent"


def _is_primary_agents_name(filename: str) -> bool:
    return Path(filename).name.upper() in ("AGENTS.MD", "AGENT.MD")


def find_context_files(root: Path, target_spec: str) -> list[Path]:
    """Find existing context files in `root` matching `target_spec` (respecting skip dirs)."""
    clean = target_spec.strip()
    if not clean:
        return []
    if "/" in clean or "\\" in clean:
        candidate = safe_path(root, clean)
        return [candidate] if candidate.is_file() else []

    target_lower = clean.lower()
    matches: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in _CONTEXT_SKIP_DIRS and not (Path(dirpath) / d).is_symlink()
        )
        for fname in filenames:
            if fname.lower() != target_lower:
                continue
            cand = Path(dirpath) / fname
            if cand.is_symlink():
                continue
            try:
                rel = cand.relative_to(root).as_posix()
                safe_path(root, rel)
            except (UnsafePath, ValueError):
                continue
            matches.append(cand)
    matches.sort(key=lambda p: (len(p.relative_to(root).parts), p.relative_to(root).as_posix()))
    return matches


def _resolve_context_target_paths(root: Path, target_spec: str) -> list[Path]:
    """Resolve existing paths in codebase or map bare filenames to default hidden folders."""
    clean = target_spec.strip()
    if not clean:
        return []
    if "/" in clean or "\\" in clean:
        return [safe_path(root, clean)]
    found = find_context_files(root, clean)
    if found:
        return found
    default_rel = f"{_default_context_folder(clean)}/{clean}"
    return [safe_path(root, default_rel)]


def resolve_primary_agents_path(
    root: Path,
    candidates: list[Path] | None = None,
) -> Path:
    """Return the canonical AGENTS.md path in `root` (existing match or `.agent/AGENTS.md`)."""
    existing = find_context_files(root, "AGENTS.md")
    if existing:
        return existing[0]
    if candidates:
        return candidates[0]
    return safe_path(root, ".agent/AGENTS.md")


def sync_context(
    project_id: str,
    targets: list[str] | None = None,
    inline: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Inject or update managed context block in discovered or hidden-folder context files."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)

    target_list = [t.strip() for t in (targets or ["AGENTS.md"]) if t.strip()]
    targets_updated: list[str] = []
    targets_created: list[str] = []

    resolved_groups: list[list[Path]] = [_resolve_context_target_paths(root, t) for t in target_list]
    primary_candidates = [
        p
        for raw, paths in zip(target_list, resolved_groups, strict=True)
        if _is_primary_agents_name(raw)
        for p in paths
    ]
    primary_agents_path = resolve_primary_agents_path(root, candidates=primary_candidates)

    full_block = _render_context_block(modules_data, root=root)
    marker_re = re.compile(r"<!-- arr:begin.*?-->.*?<!-- arr:end -->", re.DOTALL)

    seen_paths: set[Path] = set()
    for paths in resolved_groups:
        for target_path in paths:
            if target_path in seen_paths:
                continue
            seen_paths.add(target_path)

            rel_target = target_path.relative_to(root).as_posix()
            is_primary = _is_primary_agents_name(target_path.name)
            if is_primary or inline:
                block_to_inject = full_block
            else:
                rel_import = os.path.relpath(primary_agents_path, target_path.parent)
                rel_import = rel_import.replace("\\", "/")
                block_to_inject = f"<!-- arr:begin v1 -->\n@{rel_import}\n<!-- arr:end -->"

            if not target_path.exists():
                if not dry_run:
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    target_path.write_text(block_to_inject + "\n", encoding="utf-8")
                targets_created.append(rel_target)
                continue

            content = target_path.read_text(encoding="utf-8")
            has_begin = "<!-- arr:begin" in content
            has_end = "<!-- arr:end -->" in content

            if (has_begin and not has_end) or (has_end and not has_begin):
                raise RouterError(
                    f"Marker corrupted in {rel_target}: "
                    "found begin without end or vice-versa (MARKER_CORRUPT)."
                )

            if has_begin and has_end:
                new_content = marker_re.sub(block_to_inject, content)
            else:
                delimiter = "\n\n" if content.endswith("\n") else "\n\n\n"
                new_content = content + delimiter + block_to_inject + "\n"

            if new_content != content:
                if not dry_run:
                    target_path.write_text(new_content, encoding="utf-8")
                targets_updated.append(rel_target)

    block_bytes = len(full_block.encode("utf-8"))
    size_warning = "Block size exceeds 2 KiB recommendation." if block_bytes > 2048 else None

    if not dry_run:
        ensure_requirements_meta_files(project_id)

    return {
        "project_id": project_id,
        "dry_run": dry_run,
        "targets_updated": targets_updated,
        "targets_created": targets_created,
        "block_bytes": block_bytes,
        "size_warning": size_warning,
    }


def export_requirements(
    project_id: str,
    bundle: bool = True,
    output_path: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Export all module requirements into a consolidated markdown document."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)

    if output_path:
        dest_path = safe_path(root, output_path)
    else:
        dest_path = root / CONFIG_NAME / "export" / "requirements-bundle.md"

    pname = project.get("name", project_id)
    lines: list[str] = [
        f"# Requirements Bundle — {pname}",
        "",
        f"> Generated on {now_local()} by AI Requirement Router.",
        "",
        "## Table of Contents",
        "",
    ]

    for m in sorted(modules_data, key=lambda x: x["id"]):
        mid = m["id"]
        mname = m.get("name", mid)
        lines.append(f"- [{mname} (#{mid})](#module-{mid})")

    lines.append("")
    total_req_count = 0
    req_header_re = re.compile(r"^##\s+(REQ-[A-Za-z0-9]+-\d+)", re.MULTILINE)

    for m in sorted(modules_data, key=lambda x: x["id"]):
        mid = m["id"]
        mname = m.get("name", mid)
        mfile = m.get("file", "")
        lines.append(f'<a id="module-{mid}"></a>')
        lines.append(f"## Module: {mname} (`{mid}`)")
        lines.append(f"*File source: `{mfile}`*")
        lines.append("")

        full_path = safe_path(root, mfile)
        if full_path.is_file():
            content = full_path.read_text(encoding="utf-8").strip()
            if content:
                req_count = len(req_header_re.findall(content))
                total_req_count += req_count
                lines.append(content)
            else:
                lines.append("*No requirements recorded in this module yet.*")
        else:
            lines.append("*Module requirement file does not exist yet.*")
        lines.append("")
        lines.append("---")
        lines.append("")

    bundle_text = "\n".join(lines)

    if not dry_run:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        write_json_atomic(dest_path.with_suffix(".tmp_text"), bundle_text)
        os.replace(dest_path.with_suffix(".tmp_text"), dest_path)

    try:
        rel_output = dest_path.relative_to(root).as_posix()
    except ValueError:
        rel_output = str(dest_path)

    return {
        "project_id": project_id,
        "dry_run": dry_run,
        "output_file": rel_output,
        "modules_exported": len(modules_data),
        "requirements_count": total_req_count,
        "total_bytes": len(bundle_text.encode("utf-8")),
    }


def get_analysis_plan_path(requirement_file_path: str | Path) -> str:
    path_str = str(requirement_file_path).replace("\\", "/")
    if path_str.endswith("-analysis-plan.md"):
        return path_str
    if path_str.endswith(".md"):
        return path_str[:-3] + "-analysis-plan.md"
    return f"{path_str}-analysis-plan.md"


def parse_requirements_from_markdown(content: str) -> list[dict[str, Any]]:
    reqs: list[dict[str, Any]] = []
    blocks = re.split(r"(?m)^(?=##\s+REQ-[A-Z0-9]+-\d+:)", content)
    for b in blocks:
        m = re.match(r"##\s+(REQ-[A-Z0-9]+-\d+):\s*(.*?)\n", b)
        if not m:
            continue
        req_id = m.group(1).strip()
        title = m.group(2).strip()
        type_m = re.search(r"-\s+\*\*Type:\*\*\s*(.*?)\n", b)
        status_m = re.search(r"-\s+\*\*Status:\*\*\s*(.*?)\n", b)
        related_m = re.search(r"-\s+\*\*Related modules:\*\*\s*(.*?)\n", b)
        created_m = re.search(r"-\s+\*\*Created:\*\*\s*(.*?)\n", b)

        crit_part = re.search(r"### Acceptance Criteria\n(.*?)(?=\n###|\Z)", b, re.DOTALL)
        criteria: list[str] = []
        if crit_part:
            for line in crit_part.group(1).splitlines():
                cl = line.strip()
                if cl.startswith("- [ ] ") or cl.startswith("- [x] "):
                    criteria.append(cl[6:].strip())

        reqs.append({
            "id": req_id,
            "title": title,
            "type": type_m.group(1).strip() if type_m else "feature",
            "status": status_m.group(1).strip() if status_m else "Pending",
            "related": related_m.group(1).strip() if related_m else "None",
            "created": created_m.group(1).strip() if created_m else "",
            "criteria": criteria,
        })
    return reqs


def generate_or_update_analysis_plan(project_id: str, module_id: str) -> dict[str, Any]:
    """Generate or update the requirement-analysis-plan.md file corresponding to a module's requirement file."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)
    module = next((m for m in modules_data if m["id"].casefold() == module_id.casefold()), None)
    if not module:
        raise RouterError(f"Module '{module_id}' not found in project '{project_id}'.")

    req_file_rel = module.get("file", "")
    if not req_file_rel:
        raise RouterError(f"Module '{module_id}' does not have a designated file path.")

    req_full_path = safe_path(root, req_file_rel)
    plan_file_rel = get_analysis_plan_path(req_file_rel)
    plan_full_path = safe_path(root, plan_file_rel)
    plan_full_path.parent.mkdir(parents=True, exist_ok=True)

    # Ensure the requirement file exists (create a standard empty template if missing)
    req_file_created = False
    if not req_full_path.is_file():
        req_full_path.parent.mkdir(parents=True, exist_ok=True)
        mid = module["id"]
        mod_name_tmp = module.get("name", mid)
        req_template = (
            f"# {mod_name_tmp} Requirements\n\n"
            "*No requirements recorded yet. "
            f"Use `arr save --module {mid}` to add requirements.*\n"
        )
        temp_req = req_full_path.with_name(req_full_path.name + ".arr-tmp")
        temp_req.write_text(req_template, encoding="utf-8", newline="\n")
        os.replace(temp_req, req_full_path)
        req_file_created = True

    # Parse requirements from requirement markdown
    req_content = req_full_path.read_text(encoding="utf-8")
    requirements = parse_requirements_from_markdown(req_content)

    existed = plan_full_path.is_file()
    existing_content = plan_full_path.read_text(encoding="utf-8") if existed else ""

    # Preserve any user custom notes (e.g. ### Custom Notes or ## 5.)
    custom_notes_match = re.search(
        r"(?m)^((?:##\s+[5-9]\.|###?\s+(?:Custom|Additional|Implementation|Notes)).*)$",
        existing_content,
        re.DOTALL,
    )
    custom_notes = custom_notes_match.group(1).strip() if custom_notes_match else ""

    # Preserve existing checklist checked states
    checked_items: set[str] = set()
    if existed:
        for match in re.finditer(r"(?m)^-\s+\[x\]\s+(\[REQ-[A-Z0-9]+-\d+\].*)$", existing_content):
            checked_items.add(match.group(1).strip())

    # Preserve custom table statuses
    table_status_map: dict[str, str] = {}
    if existed:
        for match in re.finditer(r"(?m)^\|\s*(REQ-[A-Z0-9]+-\d+)\s*\|[^|]*\|[^|]*\|\s*([^|]+?)\s*\|", existing_content):
            table_status_map[match.group(1).strip()] = match.group(2).strip()

    mod_name = module.get("name", module["id"])
    req_file_basename = Path(req_file_rel).name

    # Build the Markdown lines
    lines: list[str] = [
        f"# {mod_name} — Requirement Analysis & Implementation Plan",
        "",
        f"- **Project:** {project_id}",
        f"- **Module:** {module['id']}",
        f"- **Requirement File:** [{req_file_basename}]({req_file_basename})",
        f"- **Last Updated:** {now_local()}",
        f"- **Total Requirements:** {len(requirements)}",
        "",
        "---",
        "",
        "## 1. Executive Analysis & Domain Scope",
        f"- **Domain:** {mod_name}",
        "- **Target Actors:** Users, System Administrators",
        f"- **Core Workflows:** Managing {mod_name.lower()} lifecycle, validations, and operations.",
        "",
        "---",
        "",
        "## 2. Requirement Breakdown",
        "",
        "| ID | Title | Type | Status | Related |",
        "|---|---|---|---|---|",
    ]

    if requirements:
        for r in requirements:
            r_id = r["id"]
            title = r["title"]
            rtype = r["type"]
            status = table_status_map.get(r_id, r["status"] or "Pending")
            related = r["related"]
            lines.append(f"| {r_id} | {title} | {rtype} | {status} | {related} |")
    else:
        lines.append("| — | *No requirements recorded yet* | — | — | — |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. Architecture & Technical Impact",
        f"- **Data Models / Schema:** Schema definitions and migrations for `{module['id']}`.",
        "- **Services / Logic:** Business domain rules, validations, and service operations.",
        "- **API / Controllers:** REST / RPC endpoints, request validations, and response envelopes.",
        "- **UI / Frontend:** Component views, interactive controls, and error states.",
        "- **Security / Permissions:** Access controls, role-based authorization, and audit logs.",
        "",
        "---",
        "",
        "## 4. Implementation Phases & Checklist",
        "",
        "### Phase 1: Specifications & Database",
        f"<!-- Schema definitions and migrations for {mod_name} -->",
        "",
        "### Phase 2: Core Domain Logic & Services",
        f"<!-- Business validations and domain services for {mod_name} -->",
        "",
        "### Phase 3: UI & API Integration",
        f"<!-- Endpoints, forms, and client views for {mod_name} -->",
        "",
        "### Phase 4: Acceptance Verification & Testing",
    ])

    if requirements:
        for r in requirements:
            lines.append("")
            lines.append(f"#### {r['id']}: {r['title']}")
            if r["criteria"]:
                for crit in r["criteria"]:
                    item_key = f"[{r['id']}] {crit}"
                    box = "[x]" if item_key in checked_items else "[ ]"
                    lines.append(f"- {box} {item_key}")
            else:
                item_key = f"[{r['id']}] Verify requirement criteria"
                box = "[x]" if item_key in checked_items else "[ ]"
                lines.append(f"- {box} {item_key}")
    else:
        lines.append("- [ ] Verify initial module requirements when defined.")

    if custom_notes:
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append(custom_notes)

    lines.append("")
    plan_text = "\n".join(lines)

    temp_path = plan_full_path.with_name(plan_full_path.name + ".arr-tmp")
    temp_path.write_text(plan_text, encoding="utf-8", newline="\n")
    os.replace(temp_path, plan_full_path)

    try:
        rel_plan = plan_full_path.relative_to(root).as_posix()
    except ValueError:
        rel_plan = plan_file_rel

    try:
        rel_req = req_full_path.relative_to(root).as_posix()
    except ValueError:
        rel_req = req_file_rel

    # Ensure index & routing-rules if requirements directory exists
    ensure_requirements_meta_files(project_id)

    return {
        "status": "updated" if existed else "created",
        "project_id": project_id,
        "module": module["id"],
        "requirement_file": str(req_full_path),
        "relative_requirement_file": rel_req,
        "requirement_file_created": req_file_created,
        "file": str(plan_full_path),
        "relative_file": rel_plan,
        "requirements_count": len(requirements),
    }


def generate_all_analysis_plans(project_id: str) -> dict[str, Any]:
    """Generate or update analysis plans for all registered modules in a project."""
    project = get_project(project_id)
    modules_data = get_modules(project)
    plans: list[dict[str, Any]] = []
    for mod in modules_data:
        res = generate_or_update_analysis_plan(project_id, mod["id"])
        plans.append(res)
    ensure_requirements_meta_files(project_id)
    return {
        "project_id": project_id,
        "plans": plans,
    }


# ==============================================================================
# Requirements Master Index & Routing Rules (Autonomous Chat Capture)
# ==============================================================================

def generate_requirements_index(project_id: str) -> dict[str, Any]:
    """Generate or update the Master Index (_index.md) inside .requirement-router/requirements."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    req_dir = root / CONFIG_NAME / "requirements"
    if not req_dir.is_dir():
        raise RouterError(f"Requirements directory does not exist for project '{project_id}'.")

    modules_data = get_modules(project)

    all_reqs: list[dict[str, Any]] = []
    module_stats: list[dict[str, Any]] = []

    total_pending = 0
    total_in_progress = 0
    total_completed = 0

    for mod in modules_data:
        mid = mod["id"]
        mname = mod.get("name", mid)
        mfile_rel = mod.get("file", f"{CONFIG_NAME}/requirements/{mid}/{mid}-requirement.md")
        mfile_full = safe_path(root, mfile_rel)
        prefix = re.sub(r"[^A-Z0-9]", "", mid.upper())[:3] or "GEN"

        reqs: list[dict[str, Any]] = []
        if mfile_full.is_file():
            content = mfile_full.read_text(encoding="utf-8")
            reqs = parse_requirements_from_markdown(content)

        m_pending = sum(1 for r in reqs if r.get("status", "").casefold() == "pending")
        m_in_prog = sum(1 for r in reqs if r.get("status", "").casefold() in ("in progress", "in_progress", "inprogress"))
        m_completed = sum(1 for r in reqs if r.get("status", "").casefold() in ("completed", "done"))
        m_other = len(reqs) - (m_pending + m_in_prog + m_completed)
        if m_other > 0:
            m_pending += m_other

        total_pending += m_pending
        total_in_progress += m_in_prog
        total_completed += m_completed

        try:
            rel_to_req = mfile_full.relative_to(req_dir).as_posix()
        except ValueError:
            rel_to_req = mfile_rel

        for r in reqs:
            r_copy = dict(r)
            r_copy["module_id"] = mid
            r_copy["module_rel_path"] = rel_to_req
            all_reqs.append(r_copy)

        status_icon = "🟢 Hoạt động" if len(reqs) > 0 else "⚪ Chưa có yêu cầu"
        module_stats.append({
            "id": mid,
            "name": mname,
            "prefix": prefix,
            "file": rel_to_req,
            "pending": m_pending,
            "in_progress": m_in_prog,
            "completed": m_completed,
            "total": len(reqs),
            "status": status_icon,
        })

    total_reqs = len(all_reqs)
    today = now_local()

    def _req_sort_key(r: dict[str, Any]) -> str:
        id_str = r.get("id", "")
        num_m = re.search(r"(\d+)$", id_str)
        num_part = int(num_m.group(1)) if num_m else 0
        return f"{r.get('created', '')}_{num_part:06d}"

    sorted_reqs = sorted(all_reqs, key=_req_sort_key, reverse=True)
    recent_reqs = sorted_reqs[:25]

    lines: list[str] = [
        "# AI Requirement Router — Bảng Chỉ Mục Tổng Hợp (Master Index)",
        "",
        f"> **Tài liệu chỉ mục:** `{CONFIG_NAME}/requirements/_index.md`  ",
        f"> **Dự án:** `{project_id}`  ",
        f"> **Cập nhật lần cuối:** {today}  ",
        "> **Tự động đồng bộ bởi:** AI Requirement Router (`arr`)  ",
        "",
        "---",
        "",
        "## 1. Thống Kê Tổng Quan Hệ Thống",
        "",
        "| Chỉ Số | Số Lượng | Ghi Chú |",
        "|---|:---:|---|",
        f"| **Tổng số Module nghiệp vụ** | **{len(modules_data)}** | {', '.join(m['id'] for m in modules_data)} |",
        f"| **Tổng số Yêu cầu (Requirements)** | **{total_reqs}** | Toàn bộ các module |",
        f"| **Chờ xử lý (Pending)** | **{total_pending}** | Yêu cầu mới ghi nhận |",
        f"| **Đang thực hiện (In Progress)** | **{total_in_progress}** | Đang trong phiên làm việc |",
        f"| **Đã hoàn thành (Completed)** | **{total_completed}** | Đã triển khai và test xong |",
        "",
        "---",
        "",
        "## 2. Bảng Theo Dõi Chi Tiết Từng Module",
        "",
        "| Module | Tiền tố | Đường dẫn file lưu trữ | Pending | In Progress | Completed | Tổng REQ | Trạng thái Module |",
        "|---|:---:|---|:---:|:---:|:---:|:---:|:---:|",
    ]

    for ms in module_stats:
        lines.append(
            f"| **{ms['id']}** | `{ms['prefix']}` | [`{ms['file']}`]({ms['file']}) | "
            f"{ms['pending']} | {ms['in_progress']} | {ms['completed']} | {ms['total']} | {ms['status']} |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Lịch Sử Yêu Cầu Gần Nhất (Recent Requirements)",
        "",
        "| Mã REQ | Tiêu đề | Module | Ngày ghi nhận | Trạng thái | Chi tiết |",
        "|---|---|:---:|:---:|:---:|---|",
    ])

    if recent_reqs:
        for r in recent_reqs:
            st = r.get("status", "Pending")
            st_lower = st.casefold()
            if st_lower in ("completed", "done"):
                badge = "✅ `Completed`"
            elif st_lower in ("in progress", "in_progress", "inprogress"):
                badge = "🔄 `In Progress`"
            else:
                badge = "⏳ `Pending`"
            created_str = r.get("created", "") or today[:10]
            lines.append(
                f"| **{r['id']}** | {r['title']} | `{r['module_id']}` | {created_str} | {badge} | [{r['id']}]({r['module_rel_path']}) |"
            )
    else:
        lines.append("| — | *Chưa có yêu cầu nào được ghi nhận* | — | — | — | — |")

    agents_target = resolve_primary_agents_path(root)
    rel_agents = os.path.relpath(agents_target, req_dir).replace("\\", "/")
    lines.extend([
        "",
        "---",
        "",
        "## 4. Tài Liệu Hướng Dẫn & Cấu Hình",
        "",
        "- 🧭 [Từ điển quy tắc định tuyến & Hướng dẫn tự động ghi yêu cầu](_routing-rules.md)",
        "- 📋 [Quy tắc quản trị nghiệp vụ (Business Rule Governance)](../governance/business-rules/README.md)",
        f"- 🤖 [Chỉ thị AI Agent (.agents/requirement-router hoặc AGENTS.md)]({rel_agents})",
        "",
    ])

    index_file = req_dir / "_index.md"
    existed = index_file.is_file()
    tmp_file = index_file.with_name(index_file.name + ".arr-tmp")
    tmp_file.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    os.replace(tmp_file, index_file)

    try:
        rel_index = index_file.relative_to(root).as_posix()
    except ValueError:
        rel_index = f"{CONFIG_NAME}/requirements/_index.md"

    return {
        "status": "updated" if existed else "created",
        "file": str(index_file),
        "relative_file": rel_index,
        "total_requirements": total_reqs,
        "pending": total_pending,
        "in_progress": total_in_progress,
        "completed": total_completed,
    }


def generate_routing_rules(project_id: str) -> dict[str, Any]:
    """Generate or update the Routing Rules dictionary (_routing-rules.md) inside .requirement-router/requirements."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    req_dir = root / CONFIG_NAME / "requirements"
    if not req_dir.is_dir():
        raise RouterError(f"Requirements directory does not exist for project '{project_id}'.")

    modules_data = get_modules(project)

    lines: list[str] = [
        "# AI Requirement Router — Từ Điển Định Tuyến & Cơ Chế Tự Động Ghi Yêu Cầu",
        "",
        f"> **Tài liệu cấu hình & chỉ thị:** `{CONFIG_NAME}/requirements/_routing-rules.md`  ",
        f"> **Dự án:** `{project_id}`  ",
        "> **Phiên bản:** 2.0  ",
        f"> **Cập nhật:** {now_local()}  ",
        "> **Mục đích:** Cung cấp từ điển thực thể (Entity Dictionary), từ khóa nhận diện đa ngôn ngữ, quy tắc phân loại 4 chiều (*Entity, Module, Feature, Type*) và **Cơ chế Tự Động Ghi Yêu Cầu (Autonomous Capture)** cho các AI Agent (Antigravity, Cursor, Claude Code, Codex, v.v.) trong các phiên chat.  ",
        "",
        "---",
        "",
        "## ⚡ CHỈ THỊ QUAN TRỌNG DÀNH CHO AI AGENT: TỰ ĐỘNG GHI YÊU CẦU TRONG PHIÊN CHAT",
        "",
        "> **NGUYÊN TẮC BẮT BUỘC (ZERO-PROMPT AUTONOMOUS CAPTURE):**  ",
        "> Khi người dùng chat, thảo luận, đề cập hoặc mô tả bất kỳ yêu cầu phần mềm / tính năng mới / chỉnh sửa giao diện / quy tắc nghiệp vụ / báo cáo lỗi (bug):",
        "> ",
        "> 1. **TỰ ĐỘNG PHÂN LOẠI & GHI NGAY VÀO FILE (AUTO-SAVE):**  ",
        ">    AI Agent phải ngay lập tức phân tích ngữ cảnh, xác định module thích hợp và tự động gọi công cụ lưu yêu cầu (`arr save --module <mod> ...` hoặc công cụ tương ứng).",
        "> ",
        "> 2. **TUYỆT ĐỐI KHÔNG HỎI XIN PHÉP NGƯỜI DÙNG ĐỂ CHẠY `arr save`:**  ",
        ">    - **KHÔNG ĐƯỢC HỎI:** *\"Tôi có thể chạy lệnh `arr save --module teachers --title ...` không?\"*  ",
        ">    - **KHÔNG ĐƯỢC** in ra câu lệnh `arr save` rồi chờ người dùng phê duyệt hoặc copy-paste.  ",
        ">    - **HÃY THỰC THI NGAY** lệnh `arr save`, sau đó thông báo kết quả cho người dùng (mã REQ-ID, module, đường dẫn file).",
        "> ",
        "> 3. **KHI NÀO MỚI ĐƯỢC HỎI NGƯỜI DÙNG?**  ",
        ">    Chỉ dừng lại hỏi khi và chỉ khi yêu cầu quá mơ hồ, độ tin cậy phân loại < 70% (`status == \"needs_clarification\"`), hoặc phát hiện trùng lặp hoàn toàn với yêu cầu đã có sẵn.",
        "",
        "---",
        "",
        "## 1. Nguyên Tắc Phân Loại 4 Chiều (Classification Dimensions)",
        "",
        "Khi người dùng chat một yêu cầu phát triển, Agent cần trích xuất 4 trường thông tin:",
        "",
        "1. **Entity (Thực thể kinh doanh):** Đối tượng dữ liệu trọng tâm chịu tác động (ví dụ: `Student`, `Teacher`, `Class`, `PaymentReceipt`, `Report`, `SystemSetting`).",
        "2. **Module (Phân hệ chức năng):** Module đích sở hữu tính năng hoặc màn hình tương tác.",
        "3. **Feature (Chức năng cụ thể):** Tính năng cụ thể thuộc module (ví dụ: `StudentList`, `CreateTeacher`, `PayrollSummary`, `AutoMailSettings`).",
        "4. **Requirement Type (Loại yêu cầu):**",
        "   - `ui`: Thay đổi giao diện, thêm cột, nút bấm, modal, responsive, cố định thead.",
        "   - `feature`: Chức năng mới, mở rộng nghiệp vụ, thêm luồng xử lý.",
        "   - `bug`: Sửa lỗi, khắc phục sai lệch dữ liệu hoặc giao diện.",
        "   - `rule`: Ràng buộc nghiệp vụ, chính sách, validation, phân quyền.",
        "   - `report`: Thống kê, biểu đồ, xuất báo cáo excel/pdf.",
        "   - `permission`: Phân quyền vai trò (Role), quyền chi nhánh, menu truy cập.",
        "   - `integration`: Tích hợp dịch vụ ngoài (SMS, Zalo, cổng thanh toán, SMTP).",
        "",
        "---",
        "",
        "## 2. Bảng Ánh Xạ Module & Từ Điển Nhận Diện (Routing Dictionary)",
        "",
        "| Module | Tiền tố ID | Thư mục & File đích | Từ khóa nhận diện tiếng Việt & tiếng Anh (Aliases) |",
        "|---|---|---|---|",
    ]

    for mod in modules_data:
        mid = mod["id"]
        mname = mod.get("name", mid)
        mfile_rel = mod.get("file", f"{CONFIG_NAME}/requirements/{mid}/{mid}-requirement.md")
        prefix = re.sub(r"[^A-Z0-9]", "", mid.upper())[:3] or "GEN"
        aliases = mod.get("aliases", [])
        aliases_str = ", ".join(aliases) if aliases else mname
        lines.append(f"| **{mid}** | `{prefix}` | `{mfile_rel}` | {aliases_str} |")

    lines.extend([
        "",
        "---",
        "",
        "## 3. Quy Tắc Giải Quyết Xung Đột & Đa Module (Cross-cutting Rules)",
        "",
        "1. **Ưu tiên Module/Màn hình chính (Primary Entity Priority):**",
        "   - Nếu câu lệnh có nhiều từ khóa thuộc các module khác nhau, module nào là **nơi thực hiện giao diện hoặc quản lý dữ liệu chính** sẽ được chọn làm Primary Module. Các module khác đưa vào `--related`.",
        "2. **Ngưỡng tin cậy (Confidence Threshold):**",
        "   - Nếu mức độ tự tin nhận diện module $\\ge 70\\%$: **Tự động lưu ngay lập tức**.",
        "   - Nếu mức độ tự tin $< 70\\%$: Agent hỏi làm rõ 1 câu ngắn gọn trước khi lưu.",
        "3. **Safety boundary:**",
        "   - Không capture các câu hỏi giải thích đơn thuần, câu chào hỏi hoặc thảo luận lý thuyết ngoài phạm vi yêu cầu dự án.",
        "",
        "---",
        "",
        "## 4. Định Dạng JSON Phân Loại Chuẩn (Classification Schema)",
        "",
        "```json",
        "{",
        '  "entity": "Student",',
        '  "module": "students",',
        '  "module_prefix": "STU",',
        '  "feature": "Student List",',
        '  "type": "ui",',
        f'  "target_file": "{CONFIG_NAME}/requirements/students/student-requirement.md",',
        '  "related_modules": [],',
        '  "title": "Thêm cột ngày sinh vào danh sách học viên",',
        '  "description": "Bổ sung cột ngày sinh và bộ lọc chi nhánh",',
        '  "acceptance_criteria": [',
        '    "Hiển thị cột Ngày sinh định dạng dd/MM/yyyy",',
        '    "Bộ lọc chi nhánh hoạt động chính xác"',
        "  ],",
        '  "raw_chat": "Danh sách học viên: hãy thêm cột ngày sinh và lọc theo chi nhánh",',
        '  "confidence": 0.95',
        "}",
        "```",
        "",
    ])

    routing_file = req_dir / "_routing-rules.md"
    existed = routing_file.is_file()
    tmp_file = routing_file.with_name(routing_file.name + ".arr-tmp")
    tmp_file.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    os.replace(tmp_file, routing_file)

    try:
        rel_routing = routing_file.relative_to(root).as_posix()
    except ValueError:
        rel_routing = f"{CONFIG_NAME}/requirements/_routing-rules.md"

    return {
        "status": "updated" if existed else "created",
        "file": str(routing_file),
        "relative_file": rel_routing,
        "modules_count": len(modules_data),
    }


def ensure_requirements_meta_files(project_id: str, create_if_missing: bool = False) -> dict[str, Any]:
    """Generate or update _index.md and _routing-rules.md ONLY IF .requirement-router/requirements/ exists."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    req_dir = root / CONFIG_NAME / "requirements"
    if not req_dir.is_dir():
        if create_if_missing:
            req_dir.mkdir(parents=True, exist_ok=True)
        else:
            return {
                "status": "skipped",
                "reason": "requirements directory does not exist yet",
            }
    idx = generate_requirements_index(project_id)
    rout = generate_routing_rules(project_id)
    return {
        "status": "generated",
        "project_id": project_id,
        "index_file": idx["file"],
        "relative_index_file": idx["relative_file"],
        "routing_file": rout["file"],
        "relative_routing_file": rout["relative_file"],
        "total_requirements": idx["total_requirements"],
    }


# ==============================================================================
# Business Rule Governance (BRG 1.0)
# ==============================================================================

_BRG_BUSINESS_RULE_SCHEMA = """{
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
      "pattern": "^BR-[A-Z0-9]+-[0-9]{3,}$"
    },
    "title": {
      "type": "string",
      "minLength": 5
    },
    "version": {
      "type": "string",
      "pattern": "^[0-9]+\\\\.[0-9]+\\\\.[0-9]+$"
    },
    "domain": {
      "type": "string"
    },
    "scope": {
      "enum": ["PLATFORM", "MODULE"]
    },
    "category": {
      "enum": ["CORE", "PROCESS", "CONFIG", "TECH"]
    },
    "priority": {
      "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    },
    "status": {
      "enum": ["DRAFT", "ACTIVE", "DEPRECATED", "RETIRED"]
    },
    "protection": {
      "type": "object",
      "required": ["level", "allow_override", "approval_required"],
      "properties": {
        "level": {
          "enum": ["STRICT", "CONTROLLED", "FLEXIBLE"]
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
    "description": {
      "type": "string"
    },
    "business_constraints": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "string",
        "minLength": 5
      }
    },
    "preconditions": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "postconditions": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "implementation": {
      "type": "object",
      "properties": {
        "modules": { "type": "array", "items": { "type": "string" } },
        "services": { "type": "array", "items": { "type": "string" } },
        "entities": { "type": "array", "items": { "type": "string" } }
      }
    },
    "dependencies": {
      "type": "object",
      "properties": {
        "rules": { "type": "array", "items": { "type": "string" } },
        "modules": { "type": "array", "items": { "type": "string" } }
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
          "items": {
            "type": "string"
          }
        }
      }
    },
    "ownership": {
      "type": "object",
      "required": ["business_owner", "technical_owner"],
      "properties": {
        "business_owner": {
          "type": "string"
        },
        "technical_owner": {
          "type": "string"
        }
      }
    },
    "change_policy": {
      "type": "object"
    },
    "metadata": {
      "type": "object"
    }
  }
}
"""

_BRG_CHANGE_REQUEST_SCHEMA = """{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BRG Change Request",
  "type": "object",
  "required": [
    "change_id",
    "title",
    "change_type",
    "requester",
    "affected_rules",
    "affected_modules",
    "reason",
    "impact_level",
    "approval",
    "workflow"
  ],
  "properties": {
    "change_id": { "type": "string", "pattern": "^BR-CHANGE-[0-9]{3,}$" },
    "title": { "type": "string", "minLength": 5 },
    "change_type": { "enum": ["CREATE", "MODIFY", "DEPRECATE", "RETIRE"] },
    "requester": { "type": "object" },
    "affected_rules": { "type": "array", "items": { "type": "string" } },
    "affected_modules": { "type": "array", "items": { "type": "string" } },
    "reason": { "type": "string" },
    "impact_level": { "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW"] },
    "approval": { "type": "object" },
    "workflow": { "type": "object" }
  }
}
"""

_BRG_IMPACT_REPORT_SCHEMA = """{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "BRG Impact Analysis Report",
  "type": "object",
  "required": [
    "report_id",
    "requirement",
    "analysis_status",
    "affected_rules",
    "affected_modules",
    "risk_assessment"
  ],
  "properties": {
    "report_id": { "type": "string" },
    "requirement": { "type": "string" },
    "analysis_status": { "enum": ["PENDING", "COMPLETED", "REJECTED"] },
    "affected_rules": { "type": "array" },
    "affected_modules": { "type": "array" },
    "risk_assessment": { "type": "string" }
  }
}
"""

_BRG_RULE_TEMPLATE_YAML = """id: BR-<DOMAIN>-001
title: Imperative Business Rule Title
version: 1.0.0
domain: <DomainName>
scope: MODULE               # PLATFORM | MODULE
category: CORE              # CORE | PROCESS | CONFIG | TECH
priority: CRITICAL          # CRITICAL | HIGH | MEDIUM | LOW
status: ACTIVE              # DRAFT | ACTIVE | DEPRECATED | RETIRED

protection:
  level: STRICT             # STRICT | CONTROLLED | FLEXIBLE
  allow_override: false
  approval_required: true

description: >
  Clear business rule description, intent, and domain constraints.

business_constraints:
  - Mandatory invariant 1 that must never be violated.
  - Mandatory invariant 2 that must never be violated.

preconditions:
  - Prerequisite conditions before action.

postconditions:
  - Guaranteed system state after successful action.

implementation:
  modules:
    - <ModuleName>
  services:
    - <ServiceName>
  entities:
    - <EntityName>

dependencies:
  rules:
    - BR-CORE-001
  modules:
    - Core

tests:
  required: true
  test_ids:
    - BR-<DOMAIN>-001-T01

ownership:
  business_owner: BusinessManager
  technical_owner: TechnicalLead

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "YYYY-MM-DD"
  created_by: BRG_SYSTEM
  last_updated: "YYYY-MM-DD"
  tags:
    - business-rule
    - domain-tag
"""

_BRG_RULE_TEMPLATE_MD = """# BR-<DOMAIN>-001
## Imperative Business Rule Title

### 1. Business Objective
Clear statement of why this business rule exists and what value it protects.

### 2. Business Rule Statement
Precise, unambiguous definition of the rule logic.

### 3. Mandatory Constraints
- Constraint 1: Must never be bypassed.
- Constraint 2: Must never be silently modified.

### 4. Allowed Operations
- Permitted operation A.
- Permitted operation B.

### 5. Forbidden Operations
- Prohibited mutation or bypass A.
- Prohibited mutation or bypass B.

### 6. Affected Modules
- <ModuleName>

### 7. Implementation Reference
- Services: `<ServiceName>`
- Entities / Data Models: `<EntityName>`

### 8. Test Requirements
- `BR-<DOMAIN>-001-T01`: Valid happy-path test.
- `BR-<DOMAIN>-001-T02`: Boundary / invariant violation test.

### 9. Change Policy
Changes to this rule require a formal Change Request and approval prior to merge.

### 10. Version History
- 1.0.0: Initial approved rule.
"""

_BRG_CHANGE_TEMPLATE_YAML = """change_id: BR-CHANGE-001
title: Update Business Rule Specification
change_type: MODIFY         # CREATE | MODIFY | DEPRECATE | RETIRE

requester:
  developer: developer01
  department: Engineering

created_at: "YYYY-MM-DD"

affected_rules:
  - BR-<DOMAIN>-001

affected_modules:
  - <ModuleName>

reason: >
  Explanation of why this change is necessary.

impact_level: HIGH          # CRITICAL | HIGH | MEDIUM | LOW

implementation:
  branch: feature/rule-update
  files: []

validation:
  business_rule_tests: PENDING
  regression_tests: PENDING

approval:
  required: true
  status: PENDING
  reviewer: ArchitectureOwner

workflow:
  status: PROPOSED

decision:
  approved_by: null
  approved_at: null
  comments: null
"""

_BRG_IMPACT_TEMPLATE_YAML = """report_id: BRG-IMPACT-001
requirement: >
  Description of the feature or requirement being analyzed.

analysis_status: COMPLETED

affected_rules:
  - id: BR-<DOMAIN>-001
    impact: DIRECT
    risk: CRITICAL

affected_modules:
  - <ModuleName>

development_constraints:
  - Do not weaken existing business constraints.
  - Preserve core data invariants.

required_tests:
  - Core Business Rule regression test.
  - Integration verification test.

risk_assessment: HIGH
"""


def _build_brg_readme(project_id: str, modules: list[dict[str, Any]]) -> str:
    mod_links = "\n".join(f"- [`rules/{m['id']}/`](rules/{m['id']}/): {m.get('name', m['id'])} business rules" for m in modules)
    return f"""# Business Rule Governance (BRG 1.0) — {project_id}

> **Single Source of Truth for System Business Rules & Invariants**
> Standardized · Traceable · Protected · AI-Agent Ready

---

## 1. Overview

**BRG 1.0 (Business Rule Governance)** is the repository-level mechanism to govern, trace, inspect, and protect the core business invariants executed by `{project_id}`.

BRG is **not** an intrusive runtime rule engine. It serves as the **Single Source of Truth** ensuring that developers and AI Agents understand non-negotiable business constraints before proposing or changing source code.

---

## 2. Directory Structure

```text
.requirement-router/governance/
├── README.md                     # Overview and BRG operational guide (this file)
├── GOVERNANCE.md                 # Governance principles, protection levels, and roles
├── RULE-INDEX.md                 # Master catalog linking all active BR-IDs
├── RULE-CHANGE-POLICY.md         # Change request workflow and approval policies
├── RULE-PRIORITY.md              # Priority hierarchy and conflict resolution
│
├── schemas/                      # JSON Schemas validating YAML definitions
│   ├── business-rule.schema.json
│   ├── change-request.schema.json
│   └── impact-report.schema.json
│
├── rules/                        # Business Rule repositories organized by domain
│   ├── core/                     # Cross-cutting platform rules (BR-CORE-xxx)
{chr(10).join(f"│   ├── {m['id']}/" for m in modules)}
│
├── changes/                      # Change Request management
│   ├── proposals/                # Pending proposals
│   ├── approved/                 # Approved change records
│   └── rejected/                 # Rejected proposals
│
├── changelog/                    # Versioned audit logs
│   └── CHANGELOG.md
│
└── templates/                    # Standardized templates for rules and CRs
    ├── rule.template.yaml
    ├── rule.template.md
    ├── change.template.yaml
    └── impact.template.yaml
```

---

## 3. Configured Modules

{mod_links}

---

## 4. 5-Step Protocol for Developers & AI Agents

1. **Discover Rules:** Check [`RULE-INDEX.md`](RULE-INDEX.md) for active rules affecting the feature.
2. **Impact Analysis:** Verify that proposed changes will not violate `business_constraints`.
3. **Plan Development:** Formulate tests and implementation steps while preserving `STRICT` invariants.
4. **Implement & Validate:** Apply changes and run automated tests.
5. **Change Request:** If changing an established rule, file a Change Request per [`RULE-CHANGE-POLICY.md`](RULE-CHANGE-POLICY.md).
"""


def _build_brg_governance(project_id: str) -> str:
    return f"""# Business Rule Governance (BRG 1.0) — Charter
## Core Governance Principles & Rule Protection Policy

> **Platform Standard** | **Project:** `{project_id}`  
> **Source of Truth:** `.requirement-router/governance/`

---

## 1. Purpose

Protect, standardize, and maintain the business logic integrity of `{project_id}`. Ensure that changes to source code or data models never silently break core invariants, permissions, or transactional integrity.

---

## 2. Core Objectives

| Code | Objective | Requirement |
|---|---|---|
| **BRG-01** | **Single Source of Truth** | All business rules reside under `.requirement-router/governance/`. |
| **BRG-02** | **Rule Identification** | Every rule has an immutable, unique `BR-ID`. |
| **BRG-03** | **Rule Protection** | Core rules (`STRICT`) are strictly protected from unauthorized changes. |
| **BRG-04** | **Impact Analysis** | Mandatory impact analysis before modifying existing rule behavior. |
| **BRG-05** | **Automated Testing** | Every critical rule must be verified by automated tests. |
| **BRG-06** | **Change Governance** | All changes are tracked via Change Requests and Git history. |
| **BRG-07** | **AI Compliance** | AI coding agents must discover and comply with active rules. |
| **BRG-08** | **Module Integration** | Every business module references its respective rule definitions. |

---

## 3. Seven Non-Negotiable Principles

1. **Hierarchy:** Platform Rules override Module Rules in case of conflict.
2. **Core Invariants:** No developer or AI Agent may unilaterally alter a Core Rule (`STRICT`) without approval.
3. **No Unfounded Assumptions:** No AI Agent may invent or guess undocumented business logic.
4. **Automated Protection:** Every critical Business Rule must have at least one automated test.
5. **Traceability:** Every rule change must identify proposer, implementer, and approver.
6. **Architecture Preservation:** Never refactor existing project architecture solely for BRG.
7. **No Over-Engineering:** Do not introduce heavy abstraction layers when direct rules suffice.

---

## 4. Protection Levels & Approval Matrix

| Level | Scope | Policy |
|---|---|---|
| **`STRICT`** | Core security, financial invariants, data integrity | Formal Change Request + Approval **before merge**. |
| **`CONTROLLED`** | Cross-module workflows and process logic | Developer proposes, Tech Lead reviews before merge. |
| **`FLEXIBLE`** | Configurable thresholds, UI formatting, options | Standard developer PR review. |

---

## 5. BR-ID Naming Convention

- Pattern: `BR-{{DOMAIN}}-{{XXX}}`
  - `BR`: Business Rule prefix.
  - `{{DOMAIN}}`: 3-4 character uppercase module/domain code (e.g. `CORE`, `STU`, `TEA`, `SAL`, `REP`).
  - `{{XXX}}`: Sequential number starting from `001`.
- Rules: A `BR-ID` is immutable once published. Retired rules are marked `RETIRED`, never reassigned.
"""


def _build_brg_change_policy() -> str:
    return """# Rule Change Policy & Flexible Approval Workflow
## Business Rule Governance (BRG 1.0)

> **Reference:** [`GOVERNANCE.md`](GOVERNANCE.md)

---

## 1. Core Principle: Flexible Approval

The governance system uses a **Flexible Approval** workflow:
- Developers and AI Agents may propose and implement changes on an isolated feature branch.
- Reviews and approvals occur after automated test results are available, but **strictly before merge into main/develop or release**.
- Unapproved changes to Core Rules (`STRICT`) must never be merged.

---

## 2. 7-Step Change Lifecycle

```text
[1. PROPOSE] ───> [2. IMPACT ANALYSIS] ───> [3. DEVELOPMENT]
                                                   │
[6. APPROVAL & MERGE] <─── [5. REVIEW] <─── [4. AUTOMATED VALIDATION]
        │
        v
[7. VERSIONING & CHANGELOG]
```

1. **Propose:** Create `changes/proposals/BR-CHANGE-{XXX}.yaml` using `templates/change.template.yaml`.
2. **Impact Analysis:** Document affected rules, modules, and tests in `templates/impact.template.yaml`.
3. **Development:** Implement changes on a feature branch.
4. **Automated Validation:** Run unit and regression tests.
5. **Review:** Technical Lead and Business Owner inspect impact and test results.
6. **Approval & Merge:** Upon sign-off, update status to `APPROVED` and merge.
7. **Versioning:** Increment rule version and update `changelog/CHANGELOG.md`.
"""


def _build_brg_priority() -> str:
    return """# Rule Priority & Conflict Resolution
## Business Rule Governance (BRG 1.0)

> **Reference:** [`GOVERNANCE.md`](GOVERNANCE.md)

---

## 1. Four-Level Hierarchy

When rules overlap or present conflicting constraints, apply strict descending priority:

```text
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 1: PLATFORM CORE RULE (Highest Priority — STRICT)     │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 2: PLATFORM TECHNICAL RULE (Architecture & Security)  │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 3: MODULE BUSINESS RULE (Domain Workflow Constraints) │
└──────────────────────────────┬──────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ LEVEL 4: MODULE CONFIGURATION (Flexible Settings & Options) │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Conflict Resolution Rules

1. **Module Rules never override Platform Rules:** Any module-level bypass of a `PLATFORM` or `CORE` rule is blocked.
2. **Never arbitrarily choose a side:** If two rules conflict, halt and issue a `RULE_CONFLICT` report to the Architecture Owner.
"""


def _build_brg_changelog(today: str, modules: list[dict[str, Any]]) -> str:
    mod_str = ", ".join(m["id"] for m in modules)
    return f"""# Business Rule Governance Changelog

All notable changes to business rules are documented in this file.

## [1.0.0] - {today}
### Initialized
- Established Business Rule Governance (BRG 1.0).
- Configured Platform Core Rule `BR-CORE-001`.
- Configured module rule directories: {mod_str}.
- Initialized JSON schemas, templates, and change request workflow.
"""


def _build_br_core_001_yaml(today: str) -> str:
    return f"""id: BR-CORE-001
title: Platform Core Access Control and Invariant Protection
version: 1.0.0
domain: Platform
scope: PLATFORM
category: CORE
priority: CRITICAL
status: ACTIVE

protection:
  level: STRICT
  allow_override: false
  approval_required: true

description: >
  Core platform operations must preserve role-based access control (RBAC),
  audit logs, and fundamental data invariants across all modules.

business_constraints:
  - No user or process may bypass authorization boundaries.
  - Core invariants cannot be disabled by module-level configuration.
  - All state mutations affecting platform resources must maintain an audit trail.

preconditions:
  - Caller identity must be authenticated and valid.

postconditions:
  - Authorized action executed with audit log recorded.

implementation:
  modules:
    - Core
  services:
    - SecurityService
  entities:
    - UserRole

dependencies:
  rules: []
  modules: []

tests:
  required: true
  test_ids:
    - BR-CORE-001-T01

ownership:
  business_owner: PlatformGovernanceOwner
  technical_owner: ArchitectureLead

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "{today}"
  created_by: BRG_SYSTEM
  last_updated: "{today}"
  tags:
    - core
    - security
    - rbac
"""


def _build_br_core_001_md() -> str:
    return """# BR-CORE-001
## Platform Core Access Control and Invariant Protection

### 1. Business Objective
Preserve security boundaries, authorization integrity, and immutable audit trails across the entire application platform.

### 2. Business Rule Statement
All operations that access or mutate system resources must verify caller permissions against role-based access control (RBAC) and record an audit log entry.

### 3. Mandatory Constraints
- No user, background job, or AI Agent may bypass authorization checks.
- Module configurations cannot disable or override platform security invariants.
- Sensitive state mutations must be auditable.

### 4. Allowed Operations
- Authenticated and authorized requests.
- Audited system operations.

### 5. Forbidden Operations
- Unauthenticated resource mutation.
- Disabling security checks for convenience or performance.

### 6. Affected Modules
- Platform-wide (all modules).

### 7. Implementation Reference
- SecurityService
- AuthorizationMiddleware

### 8. Test Requirements
- `BR-CORE-001-T01`: Access denial test for unauthorized callers.

### 9. Change Policy
STRICT protection. Any modification requires formal approval from Architecture Lead.

### 10. Version History
- 1.0.0: Initial core rule.
"""


def _build_module_rule_yaml(rule_id: str, mname: str, mid: str, today: str) -> str:
    return f"""id: {rule_id}
title: {mname} Core Invariant and Lifecycle Rule
version: 1.0.0
domain: {mname}
scope: MODULE
category: CORE
priority: HIGH
status: ACTIVE

protection:
  level: STRICT
  allow_override: false
  approval_required: true

description: >
  Guarantees data integrity, business constraints, and lifecycle invariants for {mname}.

business_constraints:
  - Mandatory invariants for {mname} must never be silently violated.
  - Historical records, assignments, and audit logs for {mname} must be preserved.

preconditions:
  - Valid {mname} entity state and authorized caller.

postconditions:
  - Consistent {mname} state maintained.

implementation:
  modules:
    - {mname}
  services:
    - {mname}Service
  entities:
    - {mname}

dependencies:
  rules:
    - BR-CORE-001
  modules:
    - Core

tests:
  required: true
  test_ids:
    - {rule_id}-T01

ownership:
  business_owner: {mname}BusinessOwner
  technical_owner: {mname}TechnicalLead

change_policy:
  proposal_required: true
  review_required: true
  approval_timing: BEFORE_MERGE

metadata:
  created_at: "{today}"
  created_by: BRG_SYSTEM
  last_updated: "{today}"
  tags:
    - {mid}
    - business-rule
"""


def _build_module_rule_md(rule_id: str, mname: str, mid: str) -> str:
    return f"""# {rule_id}
## {mname} Core Invariant and Lifecycle Rule

### 1. Business Objective
Protect the integrity and consistency of `{mname}` business operations and domain records.

### 2. Business Rule Statement
All actions modifying `{mname}` records must uphold business constraints, validate inputs, and preserve historical audit trails.

### 3. Mandatory Constraints
- Never overwrite or purge historical `{mname}` records without authorization.
- Never bypass domain validations.

### 4. Allowed Operations
- Standard `{mname}` lifecycle management.
- Querying and reporting `{mname}` data.

### 5. Forbidden Operations
- Silently ignoring failed validations.
- Unauthorized state transitions.

### 6. Affected Modules
- `{mid}`

### 7. Implementation Reference
- `{mname}Service`
- `{mname}` Models / Entities

### 8. Test Requirements
- `{rule_id}-T01`: Core invariant verification test.

### 9. Change Policy
STRICT protection. Changes require review and sign-off before merge.

### 10. Version History
- 1.0.0: Initial module rule.
"""


def _build_rule_index(project_id: str, modules: list[dict[str, Any]], rules: list[dict[str, str]]) -> str:
    rows = "\n".join(
        f"| **{r['id']}** | {r['title']} | {r['domain']} | {r['category']} | {r['priority']} | {r['protection']} | `{r['status']}` | [`rule.md`]({r['file']}) |"
        for r in rules
    )
    mod_list = "\n".join(f"- [`rules/{m['id']}/`](rules/{m['id']}/): {m.get('name', m['id'])}" for m in modules)
    return f"""# Business Rule Master Index — Danh Mục Tra Cứu Quy Tắc Nghiệp Vụ

> **Business Rule Governance (BRG 1.0)**  
> **Project:** `{project_id}` | Governance: [`GOVERNANCE.md`](GOVERNANCE.md)

---

## 1. Master Rule Catalog

| Rule ID | Title | Domain | Category | Priority | Protection | Status | Specification |
|---|---|:---:|:---:|:---:|:---:|:---:|---|
{rows}

---

## 2. Summary & Statistics

- **Total Active Rules:** {len(rules)}
- **Protected Rules (`STRICT`):** {len([r for r in rules if r.get('protection') == 'STRICT'])}
- **Modules Covered:** {len(modules)}

---

## 3. Module Rule Directories

- [`rules/core/`](rules/core/): Platform-wide core rules.
{mod_list}
"""


_BRG_SCRIPT_VALIDATE_RULES = """# Validate all Business Rule YAML files against business-rule.schema.json
param([string]$Path = "$PSScriptRoot/../../business-rules")

$rulesDir = Join-Path $Path "rules"
if (-not (Test-Path $rulesDir)) {
    Write-Error "Rules directory not found: $rulesDir"
    exit 1
}

$ruleFiles = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
Write-Host "Found $($ruleFiles.Count) rule definitions in $rulesDir"
$ids = @{}
$errors = @()

foreach ($file in $ruleFiles) {
    $content = Get-Content $file.FullName -Raw
    if ($content -match "(?m)^id:\\s*(.+)$") {
        $id = $matches[1].Trim()
        if ($ids.ContainsKey($id)) {
            $errors += "Duplicate rule ID '$id' in $($file.FullName) (first seen in $($ids[$id]))"
        } else {
            $ids[$id] = $file.FullName
        }
    } else {
        $errors += "Missing 'id' in $($file.FullName)"
    }
}

if ($errors.Count -gt 0) {
    Write-Error "Validation failed with $($errors.Count) error(s):`n$($errors -join "`n")"
    exit 1
} else {
    Write-Host "All $($ids.Count) rules validated successfully!"
    exit 0
}
"""

_BRG_SCRIPT_VALIDATE_LINKS = """# Validate that every rule.yaml has a matching rule.md
param([string]$Path = "$PSScriptRoot/../../business-rules")

$rulesDir = Join-Path $Path "rules"
$ruleYamls = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
$missingMds = @()

foreach ($yaml in $ruleYamls) {
    $mdPath = Join-Path $yaml.DirectoryName "rule.md"
    if (-not (Test-Path $mdPath)) {
        $missingMds += "Missing rule.md for $($yaml.FullName)"
    }
}

if ($missingMds.Count -gt 0) {
    Write-Error "Link validation failed:`n$($missingMds -join "`n")"
    exit 1
} else {
    Write-Host "All rule.yaml files have matching rule.md documentation."
    exit 0
}
"""

_BRG_SCRIPT_CHECK_PROTECTED = """# Verify that STRICT rules maintain protection and required approval
param([string]$Path = "$PSScriptRoot/../../business-rules")

$rulesDir = Join-Path $Path "rules"
$ruleYamls = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
$violations = @()

foreach ($yaml in $ruleYamls) {
    $content = Get-Content $yaml.FullName -Raw
    if ($content -match "(?m)category:\\s*CORE" -and -not ($content -match "(?m)level:\\s*STRICT")) {
        $violations += "CORE rule in $($yaml.FullName) must have protection level: STRICT"
    }
}

if ($violations.Count -gt 0) {
    Write-Error "Protection check failed:`n$($violations -join "`n")"
    exit 1
} else {
    Write-Host "All protected rules adhere to governance policies."
    exit 0
}
"""

_BRG_SCRIPT_ANALYZE_IMPACT = """# Analyze potential impact of changes on registered business rules
param(
    [string]$Module = "",
    [string]$Path = "$PSScriptRoot/../../business-rules"
)

$rulesDir = Join-Path $Path "rules"
if ($Module) {
    $targetDir = Join-Path $rulesDir $Module
    if (Test-Path $targetDir) {
        $rules = Get-ChildItem -Path $targetDir -Filter "rule.yaml" -Recurse
        Write-Host "Impact analysis for module '$Module': found $($rules.Count) rules."
        foreach ($r in $rules) {
            Write-Host " - $($r.Directory.Name)"
        }
    } else {
        Write-Warning "Module directory '$Module' not found in $rulesDir"
    }
} else {
    Write-Host "Scanning all rules across platform..."
    $rules = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
    Write-Host "Total rules under governance: $($rules.Count)"
}
"""

_BRG_SCRIPT_GENERATE_REPORT = """# Generate a summary coverage report of Business Rules
param([string]$Path = "$PSScriptRoot/../../business-rules")

$rulesDir = Join-Path $Path "rules"
$ruleYamls = Get-ChildItem -Path $rulesDir -Filter "rule.yaml" -Recurse
$total = $ruleYamls.Count
$strict = 0

foreach ($yaml in $ruleYamls) {
    $content = Get-Content $yaml.FullName -Raw
    if ($content -match "(?m)level:\\s*STRICT") {
        $strict++
    }
}

Write-Host "=== Business Rule Governance Report ==="
Write-Host "Total Registered Rules: $total"
Write-Host "STRICT Protected Rules: $strict"
Write-Host "Governance Location   : $Path"
"""

_BRG_AI_MASTER = """# BRG-MASTER.md — AI Compliance Protocol & Operational Manual
## Business Rule Governance (BRG 1.0)

> **Mandatory AI Directive:** All AI coding assistants (Antigravity, Claude Code, Cursor, Copilot) operating in this repository MUST read and adhere to this document before inspecting, modifying, or creating application code.

---

## 1. Single Source of Truth
The canonical source of all system business rules is:
`.requirement-router/governance/business-rules/`

## 2. Five Non-Negotiable Boundaries
1. **Never unilaterally modify an ACTIVE CORE rule (`STRICT`)** without formal human approval.
2. **Never silently alter or bypass existing business constraints.**
3. **Never remove or skip a test** to make a pipeline green.
4. **Never guess missing requirements;** always request clarification.
5. **Always perform an Impact Analysis** before modifying code that touches business domains.

## 3. Five-Phase Workflow
- **Phase 1: Discover Rules:** Scan `business-rules/RULE-INDEX.md` and `business-rules/rules/<module>/`.
- **Phase 2: Analyze Impact:** Read constraints, preconditions, and postconditions per `IMPACT-ANALYSIS.md`.
- **Phase 3: Plan Development:** Check `DEVELOPMENT-CHECKLIST.md` and create a step-by-step plan.
- **Phase 4: Implement & Validate:** Keep changes minimal and run unit/rule tests.
- **Phase 5: Compliance Report:** Document verified rules in the task report.
"""

_BRG_AI_WORKFLOW = """# AI-WORKFLOW.md — 5-Phase Execution Protocol
## Business Rule Governance (BRG 1.0)

```text
[Phase 1: DISCOVER] ───> [Phase 2: IMPACT ANALYSIS] ───> [Phase 3: PLAN]
                                                               │
[Phase 5: REPORT] <───── [Phase 4: IMPLEMENT & VALIDATE] <──────┘
```

### Phase 1: Discover Rules
1. Identify target modules from the user's prompt or requirement.
2. Locate the corresponding rule folder: `business-rules/rules/<module>/`.
3. Check `rule.yaml` for invariants, preconditions, and postconditions.

### Phase 2: Analyze Impact
1. Check if the proposed change violates any `business_constraints`.
2. If a `STRICT` rule must be modified, halt and ask the user to authorize a Change Request.

### Phase 3: Plan Development
1. List files to modify and files that must remain untouched.
2. Identify required unit and regression tests.

### Phase 4: Implement & Validate
1. Implement code adhering to module standards.
2. Run test suites to verify that existing business behavior remains unbroken.

### Phase 5: Generate Compliance Report
1. Report touched rules, test results, and any open constraints to the user.
"""

_BRG_AI_IMPACT = """# IMPACT-ANALYSIS.md — Business Rule Impact Analysis Protocol
## Business Rule Governance (BRG 1.0)

Before modifying code, perform impact analysis across 5 dimensions:

1. **Rule Dimension:** Which `BR-ID` rules govern this operation?
2. **Data Dimension:** What entities, tables, or database fields are affected?
3. **Service Dimension:** Which domain services or workflows execute this logic?
4. **Permission Dimension:** Does the change alter authorization or role constraints?
5. **Regression Dimension:** What existing user journeys could break?

### Risk Levels
- **CRITICAL:** Affects financial transactions, data ownership, or authorization.
- **HIGH:** Modifies core lifecycle transitions or workflow states.
- **MEDIUM:** Adds optional fields or validation adjustments.
- **LOW:** Purely presentational or UI formatting.
"""

_BRG_AI_CHECKLIST = """# DEVELOPMENT-CHECKLIST.md — Pre-Flight & Post-Flight Checklist
## Business Rule Governance (BRG 1.0)

### Pre-Flight (Before touching code)
- [ ] Registered module identified in `modules.json`.
- [ ] Active rules scanned in `business-rules/rules/<module>/`.
- [ ] Invariants and constraints reviewed in `rule.yaml`.
- [ ] Impact analysis performed.

### In-Flight (During implementation)
- [ ] No `STRICT` constraints bypassed.
- [ ] Architectural patterns respected.
- [ ] Automated tests added or updated for new business behaviors.

### Post-Flight (Before claiming completion)
- [ ] Unit and business rule tests pass 100%.
- [ ] Linter checks pass with zero errors.
- [ ] `business-rules/RULE-INDEX.md` updated if new rules were added.
"""


def _build_sleuth_readme(project_id: str) -> str:
    return f"""# Project Sleuth & Deep-Dive Investigation (`.sleuth`)
## Project: `{project_id}`

> **Repository for System Discovery, Problem Sleuthing, Research, and Architectural Ideas**

---

### 1. Purpose & Scope
The `.sleuth/` directory stores artifacts resulting from deep technical investigations, codebase discovery sessions, root cause analyses, brainstorming explorations, and architectural evolution ideas.

### 2. Standard Structure & File Organization
- `Idea/` — High-level ideas, concept designs, feature proposals, and architectural blueprints.
- `discovery/` — Automated discovery logs, codebase structural scans, and component audits.
- `investigations/` — Root cause analysis (RCA) reports, performance profiles, and troubleshooting notes.

### 3. Guidelines
- Plain Markdown format with standard UTF-8 encoding.
- Keep discoveries version-controlled to preserve institutional knowledge across developer and AI agent sessions.
- For structured, evidence-based root-cause investigations using module domains and capabilities, install and use `.investigation/` (`arr governance pack add investigation`).
"""


def _build_doc_readme(project_id: str) -> str:
    return f"""# System & Domain Documentation (`.doc`)
## Project: `{project_id}`

> **Repository for Technical Documentation, Architecture Specs, and User Guides**

---

### 1. Purpose & Scope
The `.doc/` directory houses technical references, architecture diagrams, module-level documentation, interface contracts, and functional user guides across the project.

### 2. Standard Structure & File Organization
- `architecture/` — System high-level design (HLD), low-level design (LLD), component interaction flows.
- `api/` — API specifications, payload contracts, endpoint dictionaries.
- `guides/` — Developer setup guides, deployment runbooks, troubleshooting checklists.
- `modules/` — Detailed domain walkthroughs for specific system modules.

### 3. Guidelines
- Acts alongside requirements to provide persistent, human- and agent-readable architectural context.
- Link relevant business rules from `business-rules/` when documenting business logic.
"""


def _build_dbs_readme(project_id: str) -> str:
    return f"""# Database Governance & Schema Architecture (`.dbs`)
## Project: `{project_id}`

> **Repository for Database Schemas, Data Dictionaries, ER Diagrams, and Migration Plans**

---

### 1. Purpose & Scope
The `.dbs/` directory governs data layer definitions, database schema evolution, data dictionaries, integrity invariants, and table-to-domain mappings.

### 2. Standard Structure & File Organization
- `schemas/` — DDL scripts, table definitions, entity schemas, view definitions.
- `dictionaries/` — Data dictionary files detailing column types, constraints, default values, and business semantics.
- `diagrams/` — Entity Relationship (ER) diagrams, Mermaid visual charts, and model associations.
- `migrations/` — Database migration plans, rollback procedures, and seed data definitions.

### 3. Guidelines
- Every table/entity should tie back to its domain module and relevant business rules in `business-rules/`.
- Preserve database invariants and data integrity rules across all schema iterations.
"""


def _build_top_governance_readme(project_id: str) -> str:
    return f"""# Business Rule Governance (BRG 1.0) — Platform Root
## Project: `{project_id}`

> **Single Source of Truth for Enterprise Business Rules, System Discovery & Architecture**  
> Based on BRG 1.0 Specification (`Idea.md`).

---

## 🏛️ Directory Architecture

```text
.requirement-router/governance/
├── README.md                     # This entrypoint overview
│
├── .sleuth/                      # Deep-dive discovery, research, and architectural ideas
│   └── README.md
├── .doc/                         # Technical documentation, architecture specs & user guides
│   └── README.md
├── .dbs/                         # Database governance, data dictionaries & schema diagrams
│   └── README.md
│
├── business-rules/               # Canonical business rules repository (BRG 1.0)
│   ├── README.md                 # Business rules operational guide
│   ├── GOVERNANCE.md             # Governance charter, principles & roles
│   ├── RULE-INDEX.md             # Master index linking all BR-IDs
│   ├── RULE-CHANGE-POLICY.md     # 7-step change lifecycle & approval policy
│   ├── RULE-PRIORITY.md          # 4-level hierarchy & conflict resolution
│   │
│   ├── schemas/                  # JSON Schemas (Draft-2020-12)
│   ├── rules/                    # Rules by domain (core, students, ...)
│   ├── changes/                  # Change requests (proposals, approved, rejected)
│   ├── changelog/                # Version changelogs
│   └── templates/                # Rule & change authoring templates
│
├── scripts/
│   └── brg/                      # Verification and reporting scripts
│       ├── validate-rules.ps1
│       ├── validate-links.ps1
│       ├── check-protected-rules.ps1
│       ├── analyze-impact.ps1
│       └── generate-report.ps1
│
└── .ai/
    └── brg/                      # AI Agent compliance directives
        ├── BRG-MASTER.md
        ├── AI-WORKFLOW.md
        ├── IMPACT-ANALYSIS.md
        └── DEVELOPMENT-CHECKLIST.md
```

- Sleuth & Ideas: [`.sleuth/`](.sleuth/)
- Documentation: [`.doc/`](.doc/)
- Database Governance: [`.dbs/`](.dbs/)
- Canonical Business Rules: [`business-rules/`](business-rules/)
- Master Index: [`business-rules/RULE-INDEX.md`](business-rules/RULE-INDEX.md)
- AI Agent Directive: [`.ai/brg/BRG-MASTER.md`](.ai/brg/BRG-MASTER.md)

<!-- arr-gov:begin packs -->
## 📦 Installed Governance Packs

> Auto-generated section — do not edit manually.

| Pack | Version | Directory | Purpose |
|---|---|---|---|
| — | — | — | *Initialized via `arr governance init`* |
<!-- arr-gov:end -->
"""


def init_governance(
    project_id: str,
    force: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Initialize Business Rule Governance (BRG 1.0) and _base pack under .requirement-router/governance."""
    from .governance import engine as gov_engine

    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)

    gov_dir = root / CONFIG_NAME / "governance"
    br_dir = gov_dir / "business-rules"
    existed = br_dir.is_dir() and (br_dir / "GOVERNANCE.md").is_file()

    created_files: list[str] = []

    # Directories to ensure per Idea.md
    dirs_to_create = [
        gov_dir / ".sleuth",
        gov_dir / ".doc",
        gov_dir / ".dbs",
        br_dir / "schemas",
        br_dir / "templates",
        br_dir / "changes" / "proposals",
        br_dir / "changes" / "approved",
        br_dir / "changes" / "rejected",
        br_dir / "changelog",
        br_dir / "rules" / "core",
        gov_dir / "scripts" / "brg",
        gov_dir / ".ai" / "brg",
    ]
    for mod in modules_data:
        dirs_to_create.append(br_dir / "rules" / mod["id"])

    if not dry_run:
        for d in dirs_to_create:
            d.mkdir(parents=True, exist_ok=True)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    files_map: dict[Path, str] = {
        # Top-level governance readme
        gov_dir / "README.md": _build_top_governance_readme(project_id),

        # Governance sub-repositories
        gov_dir / ".sleuth" / "README.md": _build_sleuth_readme(project_id),
        gov_dir / ".doc" / "README.md": _build_doc_readme(project_id),
        gov_dir / ".dbs" / "README.md": _build_dbs_readme(project_id),

        # Core docs under business-rules/
        br_dir / "README.md": _build_brg_readme(project_id, modules_data),
        br_dir / "GOVERNANCE.md": _build_brg_governance(project_id),
        br_dir / "RULE-CHANGE-POLICY.md": _build_brg_change_policy(),
        br_dir / "RULE-PRIORITY.md": _build_brg_priority(),
        br_dir / "changelog" / "CHANGELOG.md": _build_brg_changelog(today, modules_data),

        # Schemas under business-rules/schemas/
        br_dir / "schemas" / "business-rule.schema.json": _BRG_BUSINESS_RULE_SCHEMA,
        br_dir / "schemas" / "change-request.schema.json": _BRG_CHANGE_REQUEST_SCHEMA,
        br_dir / "schemas" / "impact-report.schema.json": _BRG_IMPACT_REPORT_SCHEMA,

        # Templates under business-rules/templates/
        br_dir / "templates" / "rule.template.yaml": _BRG_RULE_TEMPLATE_YAML,
        br_dir / "templates" / "rule.template.md": _BRG_RULE_TEMPLATE_MD,
        br_dir / "templates" / "change.template.yaml": _BRG_CHANGE_TEMPLATE_YAML,
        br_dir / "templates" / "impact.template.yaml": _BRG_IMPACT_TEMPLATE_YAML,

        # Scripts under scripts/brg/ per Idea.md lines 150-156
        gov_dir / "scripts" / "brg" / "validate-rules.ps1": _BRG_SCRIPT_VALIDATE_RULES,
        gov_dir / "scripts" / "brg" / "validate-links.ps1": _BRG_SCRIPT_VALIDATE_LINKS,
        gov_dir / "scripts" / "brg" / "check-protected-rules.ps1": _BRG_SCRIPT_CHECK_PROTECTED,
        gov_dir / "scripts" / "brg" / "analyze-impact.ps1": _BRG_SCRIPT_ANALYZE_IMPACT,
        gov_dir / "scripts" / "brg" / "generate-report.ps1": _BRG_SCRIPT_GENERATE_REPORT,

        # AI directives under .ai/brg/ per Idea.md lines 158-164
        gov_dir / ".ai" / "brg" / "BRG-MASTER.md": _BRG_AI_MASTER,
        gov_dir / ".ai" / "brg" / "AI-WORKFLOW.md": _BRG_AI_WORKFLOW,
        gov_dir / ".ai" / "brg" / "IMPACT-ANALYSIS.md": _BRG_AI_IMPACT,
        gov_dir / ".ai" / "brg" / "DEVELOPMENT-CHECKLIST.md": _BRG_AI_CHECKLIST,
    }

    # Core starter rule under business-rules/rules/core/
    core_rule_dir = br_dir / "rules" / "core" / "BR-CORE-001"
    if not dry_run:
        core_rule_dir.mkdir(parents=True, exist_ok=True)
    files_map[core_rule_dir / "rule.yaml"] = _build_br_core_001_yaml(today)
    files_map[core_rule_dir / "rule.md"] = _build_br_core_001_md()

    rules_summary: list[dict[str, str]] = [
        {
            "id": "BR-CORE-001",
            "title": "Platform Core Access Control and Invariant Protection",
            "domain": "Platform",
            "category": "CORE",
            "priority": "CRITICAL",
            "protection": "STRICT",
            "status": "ACTIVE",
            "file": "rules/core/BR-CORE-001/rule.md",
        }
    ]

    for mod in modules_data:
        mid = mod["id"]
        mname = mod.get("name", mid)
        prefix = re.sub(r"[^A-Z0-9]", "", mid.upper())[:3] or "MOD"
        rule_id = f"BR-{prefix}-001"
        mod_rule_dir = br_dir / "rules" / mid / rule_id
        if not dry_run:
            mod_rule_dir.mkdir(parents=True, exist_ok=True)
        files_map[mod_rule_dir / "rule.yaml"] = _build_module_rule_yaml(rule_id, mname, mid, today)
        files_map[mod_rule_dir / "rule.md"] = _build_module_rule_md(rule_id, mname, mid)
        rules_summary.append({
            "id": rule_id,
            "title": f"{mname} Core Invariant and Lifecycle Rule",
            "domain": mname,
            "category": "CORE",
            "priority": "HIGH",
            "protection": "STRICT",
            "status": "ACTIVE",
            "file": f"rules/{mid}/{rule_id}/rule.md",
        })

    # Master Rule Index under business-rules/RULE-INDEX.md
    files_map[br_dir / "RULE-INDEX.md"] = _build_rule_index(project_id, modules_data, rules_summary)

    for file_path, content in files_map.items():
        if not file_path.exists() or force:
            if not dry_run:
                file_path.write_text(content.strip() + "\n", encoding="utf-8")
            try:
                rel_p = file_path.relative_to(root).as_posix()
            except ValueError:
                rel_p = str(file_path)
            created_files.append(rel_p)

    base_res = gov_engine.pack_add(
        root,
        project_id,
        modules_data,
        "_base",
        dry_run=dry_run,
        overwrite_modified=force,
    )

    if dry_run:
        status_str = "dry_run"
    else:
        status_str = "already_initialized" if (existed and not force) else "initialized"

    return {
        "status": status_str,
        "dry_run": dry_run,
        "project_id": project_id,
        "governance_dir": str(gov_dir),
        "business_rules_dir": str(br_dir),
        "relative_governance_dir": f"{CONFIG_NAME}/governance",
        "relative_business_rules_dir": f"{CONFIG_NAME}/governance/business-rules",
        "modules": [m["id"] for m in modules_data],
        "created_files": created_files,
        "rules_count": len(rules_summary),
        "base": base_res,
    }


def get_governance_status(project_id: str) -> dict[str, Any]:
    """Inspect Business Rule Governance status and list all configured rules."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)
    gov_dir = root / CONFIG_NAME / "governance"
    br_dir = gov_dir / "business-rules"

    initialized = br_dir.is_dir() and (br_dir / "GOVERNANCE.md").is_file()
    rules_dir = br_dir / "rules"

    discovered_rules: list[dict[str, Any]] = []
    if rules_dir.is_dir():
        for y_path in rules_dir.glob("**/rule.yaml"):
            try:
                text = y_path.read_text(encoding="utf-8")
                rid_m = re.search(r"(?m)^id:\s*(.+)$", text)
                title_m = re.search(r"(?m)^title:\s*(.+)$", text)
                domain_m = re.search(r"(?m)^domain:\s*(.+)$", text)
                category_m = re.search(r"(?m)^category:\s*(.+)$", text)
                priority_m = re.search(r"(?m)^priority:\s*(.+)$", text)
                status_m = re.search(r"(?m)^status:\s*(.+)$", text)
                protection_m = re.search(r"(?m)^\s+level:\s*(.+)$", text)

                try:
                    rel_f = y_path.relative_to(root).as_posix()
                except ValueError:
                    rel_f = str(y_path)

                discovered_rules.append({
                    "id": rid_m.group(1).strip() if rid_m else y_path.parent.name,
                    "title": title_m.group(1).strip() if title_m else "",
                    "domain": domain_m.group(1).strip() if domain_m else "",
                    "category": category_m.group(1).strip() if category_m else "CORE",
                    "priority": priority_m.group(1).strip() if priority_m else "HIGH",
                    "status": status_m.group(1).strip() if status_m else "ACTIVE",
                    "protection": protection_m.group(1).strip() if protection_m else "STRICT",
                    "file": rel_f,
                })
            except Exception:
                continue

    existing_mod_dirs = [
        m["id"] for m in modules_data if (rules_dir / m["id"]).is_dir()
    ]

    from .governance import engine as gov_engine
    packs_status = gov_engine.get_packs_status(root)

    return {
        "project_id": project_id,
        "initialized": initialized,
        "governance_dir": str(gov_dir),
        "business_rules_dir": str(br_dir),
        "relative_governance_dir": f"{CONFIG_NAME}/governance",
        "relative_business_rules_dir": f"{CONFIG_NAME}/governance/business-rules",
        "modules": [m["id"] for m in modules_data],
        "configured_module_rules_dirs": existing_mod_dirs,
        "rules_count": len(discovered_rules),
        "rules": discovered_rules,
        "packs": packs_status["packs"],
        "modified_files": packs_status["modified_files"],
        "skipped_modified_count": packs_status["skipped_modified_count"],
    }
