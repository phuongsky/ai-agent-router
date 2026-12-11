"""Shared fixtures.

Most legacy tests were written when every new project was seeded with the education/sales demo
modules (students, teachers, sales, ...). The product now seeds only ``general``, so tests get the
old preset back unless they opt out with ``@pytest.mark.real_defaults``.
"""

from __future__ import annotations

from typing import Any

import pytest

from ctxscribe import core, registry

CONFIG_NAME = registry.CONFIG_NAME


def legacy_default_modules() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "modules": [
            {
                "id": "students",
                "name": "Students",
                "file": f"{CONFIG_NAME}/requirements/students/student-requirement.md",
                "aliases": [
                    "student", "students", "student roster", "học viên", "hoc vien",
                    "danh sách học viên", "hồ sơ học viên",
                ],
            },
            {
                "id": "teachers",
                "name": "Teachers",
                "file": f"{CONFIG_NAME}/requirements/teachers/teacher-requirement.md",
                "aliases": [
                    "teacher", "teachers", "instructor", "faculty",
                    "giáo viên", "giao vien", "giảng viên",
                ],
            },
            {
                "id": "sales",
                "name": "Sales",
                "file": f"{CONFIG_NAME}/requirements/sales/sales-requirement.md",
                "aliases": [
                    "sale", "sales", "revenue", "commission",
                    "nhân viên kinh doanh", "doanh số", "hoa hồng",
                ],
            },
            {
                "id": "reports",
                "name": "Reports",
                "file": f"{CONFIG_NAME}/requirements/reports/report-requirement.md",
                "aliases": [
                    "report", "reports", "analytics", "statistics",
                    "báo cáo", "bao cao", "thống kê", "thong ke",
                ],
            },
            {
                "id": "permissions",
                "name": "Permissions",
                "file": f"{CONFIG_NAME}/requirements/permissions/permission-requirement.md",
                "aliases": [
                    "permission", "permissions", "role", "roles",
                    "phân quyền", "phan quyen", "vai trò",
                ],
            },
            {
                "id": "notifications",
                "name": "Notifications",
                "file": f"{CONFIG_NAME}/requirements/notifications/notification-requirement.md",
                "aliases": [
                    "notification", "notifications", "email", "alerts",
                    "thông báo", "thong bao", "zalo",
                ],
            },
            {
                "id": "general",
                "name": "General",
                "file": f"{CONFIG_NAME}/requirements/general/general-requirement.md",
                "aliases": [
                    "general", "system", "global", "settings", "configuration",
                    "cấu hình chung", "he thong", "hệ thống",
                ],
            },
        ],
    }


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "real_defaults: use the real (general-only) default modules")


@pytest.fixture(autouse=True)
def _legacy_demo_modules(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.node.get_closest_marker("real_defaults"):
        return
    monkeypatch.setattr(registry, "default_modules", legacy_default_modules)
    monkeypatch.setattr(core, "default_modules", legacy_default_modules, raising=False)
