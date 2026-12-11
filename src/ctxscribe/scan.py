"""Read-only codebase scanner and business-module inference."""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from .registry import (
    CONFIG_NAME,
    MODULES_NAME,
    get_project,
    project_config_name,
    read_json,
    slugify,
    write_json_atomic,
)
from .secret_filter import is_secret_name

_BUILTIN_IGNORES = {
    ".git", "node_modules", "vendor", "dist", "build", ".next",
    "target", "bin", "obj", "__pycache__", ".venv", ".idea", ".vscode",
    ".ctxscribe", ".requirement-router", ".cache", ".turbo", ".nuxt", "coverage", "publish",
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
    # Framework/layer folders that are never business domains (singular and plural forms).
    "http", "https", "controller", "controllers", "middleware", "middlewares",
    "request", "requests", "resource", "resources", "provider", "providers",
    "route", "routes", "view", "views", "model", "models", "service", "services",
    "repository", "repositories", "api", "web", "src", "lib", "handler", "handlers",
    "filter", "filters", "console", "exception", "exceptions", "policy", "policies",
    "listener", "listeners", "observer", "observers", "seeder", "seeders",
    "factory", "factories", "test", "tests", "public", "dto", "dtos",
    "component", "components", "page", "pages", "hook", "hooks", "store", "stores",
}

_COMMON_SUFFIXES = (
    "Controller", "Service", "Repository", "Model", "Entity", "Dto",
    "Request", "Response", "Page", "View", "Component", "Test", "Spec",
    "Context", "Interface", "Factory", "Handler", "Consumer", "Producer",
)

_DOMAIN_SYNONYMS: dict[str, list[str]] = {
    "booking": [
        "reservation", "bookings", "schedule", "đặt phòng", "dat phong", "đặt chỗ", "dat cho",
    ],
    "guest": ["visitor", "guests", "client", "khách hàng", "khach hang", "khách", "khach"],
    "room": ["rooms", "accommodation", "unit", "phòng", "phong", "phòng nghỉ", "phong nghi"],
    "rate": ["pricing", "price", "tariff", "giá phòng", "gia phong", "bảng giá", "bang gia"],
    "payment": [
        "billing", "invoice", "checkout", "thanh toán", "thanh toan", "hóa đơn", "hoa don",
    ],
    "order": ["orders", "purchase", "đơn hàng", "don hang"],
    "product": ["products", "item", "inventory", "sản phẩm", "san pham"],
    "customer": ["customers", "client", "buyer", "khách hàng", "khach hang"],
    "employee": ["staff", "worker", "personnel", "nhân viên", "nhan vien"],
    "student": ["students", "learner", "trainee", "học viên", "hoc vien"],
    "teacher": ["teachers", "instructor", "faculty", "giáo viên", "giao vien"],
    "report": [
        "reports", "analytics", "statistics", "báo cáo", "bao cao", "thống kê", "thong ke",
    ],
    "invoice": ["invoices", "bill", "billing", "hóa đơn", "hoa don"],
    "schedule": [
        "timetable", "calendar", "agenda", "lịch trình", "lich trinh", "lịch học", "lich hoc",
    ],
    "course": ["courses", "curriculum", "syllabus", "khóa học", "khoa hoc"],
    "class": ["classes", "cohort", "classroom", "lớp học", "lop hoc"],
}
_VIETNAMESE_SYNONYMS = _DOMAIN_SYNONYMS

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


def _pluralize_slug(slug: str) -> str:
    if (
        slug.endswith("s")
        or slug.endswith("x")
        or slug.endswith("z")
        or slug.endswith("ch")
        or slug.endswith("sh")
    ):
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
    cfg_name = project_config_name(root)
    config_dir = root / cfg_name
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

        file_path = f"{cfg_name}/requirements/{mod_id}/{mod_id}-requirement.md"
        inferred.append({
            "id": mod_id,
            "name": mod_name,
            "file": file_path,
            "aliases": clean_aliases,
        })

    return inferred


def _is_secret_file(name: str) -> bool:
    return is_secret_name(name)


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
        return lower.endswith("-publish") or lower.startswith("publish-")

    for dirpath, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        current_dir = Path(dirpath)
        try:
            rel_dir = current_dir.relative_to(root)
        except ValueError:
            continue

        depth = len(rel_dir.parts)
        dirnames[:] = [d for d in dirnames if not is_ignored_dir(d)]

        if depth >= max_depth:
            dirnames.clear()

        valid_files = [
            f for f in filenames
            if not _is_secret_file(f) and Path(f).suffix.lower() not in _BINARY_EXTENSIONS
        ]
        file_count = len(valid_files)

        rel_dir_posix = rel_dir.as_posix()
        if depth == 1 and rel_dir_posix != ".":
            top_dirs.append({"path": rel_dir_posix, "file_count": file_count})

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

    inferred_modules = infer_modules_from_scan(
        root=root,
        candidate_dirs=candidate_dirs,
        model_files=model_files,
    )

    cfg_name = project_config_name(root)
    config_dir = root / cfg_name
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
        "new_modules_file": f"{cfg_name}/new_modules.json",
        "generated_modules": inferred_modules,
        "truncated": truncated,
    }
