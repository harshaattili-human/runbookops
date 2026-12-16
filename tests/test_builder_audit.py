"""Synthetic scanner reports exercise builder inventory and advisory policy."""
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
            {"Name": "npm", "Version": "12.2.3",
             "FilePath": "usr/local/lib/node_modules/npm/package.json"},
            {"Name": "tar", "Version": "7.5.24",
             "FilePath": "usr/local/lib/node_modules/npm/node_modules/tar/package.json"},
            {"Name": "react", "FilePath": "web/node_modules/react/package.json"},
            {"Name": "@playwright/test",
             "FilePath": "web/node_modules/@playwright/test/package.json"},
            {"Name": "vite", "FilePath": "web/node_modules/vite/package.json"},
        ]},
    ]}


def test_complete_report_requires_os_and_direct_npm_inventory():
    audit.check_inventory(report(), {"react", "@playwright/test", "vite"})


def finding(name, version, fixed, path, severity="HIGH"):
    return {
        "PkgName": name,
        "InstalledVersion": version,
        "FixedVersion": fixed,
        "PkgPath": path,
        "Severity": severity,
    }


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


def test_global_package_name_cannot_satisfy_frontend_inventory():
    value = report()
    react = next(package for package in value["Results"][1]["Packages"]
                 if package["Name"] == "react")
    react["FilePath"] = "usr/local/lib/node_modules/npm/node_modules/react/package.json"
    with pytest.raises(ValueError, match="react"):
        audit.check_inventory(value, {"react"})


def test_pinned_npm_tool_versions_are_required():
    value = report()
    npm = next(package for package in value["Results"][1]["Packages"]
               if package["Name"] == "npm")
    npm["Version"] = "12.2.2"
    with pytest.raises(ValueError, match="unexpected npm tool versions"):
        audit.check_inventory(value, {"react"})


def test_missing_scoped_direct_dependency_fails():
    with pytest.raises(ValueError, match="@types/node"):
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


def test_pinned_npm_tar_major_upgrade_is_retained_without_blocking():
    value = report()
    value["Results"][1]["Vulnerabilities"] = [finding(
        "tar", "7.5.24", "8.0.0, 8.1.0",
        "usr/local/lib/node_modules/npm/node_modules/tar/package.json")]
    audit.check_inventory(value, {"react", "@playwright/test", "vite"})


@pytest.mark.parametrize("advisory", [
    finding("tar", "7.5.24", "7.5.25",
            "usr/local/lib/node_modules/npm/node_modules/tar/package.json"),
    finding("glob", "13.0.6", "13.0.7",
            "usr/local/lib/node_modules/npm/node_modules/glob/package.json"),
    finding("vite", "8.3.5", "8.3.6", "web/node_modules/vite/package.json"),
    finding("stdlib", "v1.26.4", "1.26.12", "web/node_modules/typescript/bin/tsc"),
])
def test_other_fixable_high_findings_block(advisory):
    value = report()
    value["Results"][1]["Vulnerabilities"] = [advisory]
    with pytest.raises(ValueError, match="blocking fixable high/critical"):
        audit.check_inventory(value, {"react", "@playwright/test", "vite"})
