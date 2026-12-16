"""Synthetic scanner reports exercise builder-inventory failures, not advisories."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "builder_audit", Path(__file__).parents[1] / "scripts/check_builder_audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def report():
    return {"SchemaVersion": 2, "Results": [
        {"Class": "os-pkgs", "Packages": [{"Name": "musl"}]},
        {"Class": "lang-pkgs", "Type": "node-pkg", "Packages": [
            {"Name": "react"}, {"Name": "@playwright/test"}, {"Name": "vite"},
        ]},
    ]}


def test_complete_report_requires_os_and_direct_npm_inventory():
    audit.check_inventory(report(), {"react", "@playwright/test", "vite"})


@pytest.mark.parametrize("value", [
    {},
    {"SchemaVersion": 2, "Results": []},
    {"SchemaVersion": 2, "Results": [
        {"Class": "os-pkgs", "Packages": [{"Name": "musl"}]},
    ]},
    {"SchemaVersion": 2, "Results": [
        {"Class": "lang-pkgs", "Type": "node-pkg", "Packages": [{"Name": "react"}]},
    ]},
])
def test_missing_builder_scan_coverage_fails(value):
    with pytest.raises(ValueError):
        audit.check_inventory(value, {"react"})


def test_missing_scoped_direct_dependency_fails():
    with pytest.raises(ValueError, match="@playwright/test"):
        audit.check_inventory(report(), {"react", "@playwright/test", "@types/node"})


def test_direct_dependencies_come_from_both_root_sections():
    lock = {"packages": {"": {
        "dependencies": {"react": "1"},
        "devDependencies": {"@playwright/test": "1"},
    }}}
    assert audit.required_dependencies(lock) == {"react", "@playwright/test"}


@pytest.mark.parametrize("lock", [{}, {"packages": {"": {}}}])
def test_malformed_or_empty_root_lock_metadata_fails(lock):
    with pytest.raises(ValueError):
        audit.required_dependencies(lock)
