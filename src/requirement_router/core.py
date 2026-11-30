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
    return {"status": "saved", "project_id": project_id, "module": module["id"],
            "requirement_id": req_id, "file": str(target),
            "analysis_plan_file": plan_info["file"],
            "fingerprint": fp,
            "classification_confidence": classification["confidence"]}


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

    # Check context block in AGENTS.md
    agents_path = root / "AGENTS.md"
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
            "target": "AGENTS.md",
        },
    }


def _render_context_block(modules: list[dict[str, Any]]) -> str:
    lines = [
        "<!-- arr:begin v1 -->",
        "### Requirements Index",
        'Run `arr search --query "<keyword>"` before adding new requirements.',
    ]
    for m in sorted(modules, key=lambda x: x["id"]):
        mid = m["id"]
        mfile = m.get("file", "")
        aliases = m.get("aliases", [])
        alias_str = f" ({', '.join(aliases[:3])})" if aliases else ""
        lines.append(f"- **{mid}**: `{mfile}`{alias_str}")
    lines.append("<!-- arr:end -->")
    return "\n".join(lines)


def sync_context(
    project_id: str,
    targets: list[str] | None = None,
    inline: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Inject or update managed context block in AGENTS.md, CLAUDE.md, and GEMINI.md."""
    project = get_project(project_id)
    root = Path(project["root"]).resolve()
    modules_data = get_modules(project)

    target_list = targets or ["AGENTS.md"]
    targets_updated: list[str] = []
    targets_created: list[str] = []

    full_block = _render_context_block(modules_data)
    import_block = "<!-- arr:begin v1 -->\n@AGENTS.md\n<!-- arr:end -->"

    marker_re = re.compile(r"<!-- arr:begin.*?-->.*?<!-- arr:end -->", re.DOTALL)

    for target_name in target_list:
        clean_target = target_name.strip()
        if not clean_target:
            continue
        target_path = safe_path(root, clean_target)
        is_primary = clean_target.upper() == "AGENTS.MD"
        block_to_inject = full_block if (is_primary or inline) else import_block

        if not target_path.exists():
            if not dry_run:
                target_path.parent.mkdir(parents=True, exist_ok=True)
                target_path.write_text(block_to_inject + "\n", encoding="utf-8")
            targets_created.append(clean_target)
            continue

        content = target_path.read_text(encoding="utf-8")
        has_begin = "<!-- arr:begin" in content
        has_end = "<!-- arr:end -->" in content

        if (has_begin and not has_end) or (has_end and not has_begin):
            raise RouterError(
                f"Marker corrupted in {clean_target}: found begin without end or vice-versa (MARKER_CORRUPT)."
            )

        if has_begin and has_end:
            new_content = marker_re.sub(block_to_inject, content)
        else:
            delimiter = "\n\n" if content.endswith("\n") else "\n\n\n"
            new_content = content + delimiter + block_to_inject + "\n"

        if new_content != content:
            if not dry_run:
                target_path.write_text(new_content, encoding="utf-8")
            targets_updated.append(clean_target)

    block_bytes = len(full_block.encode("utf-8"))
    size_warning = "Block size exceeds 2 KiB recommendation." if block_bytes > 2048 else None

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

    # Parse requirements from requirement markdown
    req_content = req_full_path.read_text(encoding="utf-8") if req_full_path.is_file() else ""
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

    return {
        "status": "updated" if existed else "created",
        "project_id": project_id,
        "module": module["id"],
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
    return {
        "project_id": project_id,
        "plans": plans,
    }
