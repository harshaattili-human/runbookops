"""Reject a partial frontend-builder scan before applying its advisory gate."""
import json
from pathlib import Path
import sys


def required_dependencies(lock):
    root = lock.get("packages", {}).get("")
    if not isinstance(root, dict):
        raise ValueError("Frontend lockfile has no root package metadata")
    required = set(root.get("dependencies", {})) | set(root.get("devDependencies", {}))
    if not required:
        raise ValueError("Frontend lockfile has no direct dependencies")
    return {name.lower() for name in required}


def check_inventory(report, required):
    if report.get("SchemaVersion") != 2:
        raise ValueError("Expected Trivy JSON schema 2")
    results = report.get("Results", [])
    if not any(r.get("Class") == "os-pkgs" and r.get("Packages") for r in results):
        raise ValueError("Builder scan has no OS package inventory")
    node_packages = [
        package
        for result in results if result.get("Type") == "node-pkg"
        for package in result.get("Packages", [])
    ]
    if not node_packages:
        raise ValueError("Builder scan has no npm package inventory")
    web_packages = {
        package["Name"].lower()
        for package in node_packages
        if package.get("FilePath", "").startswith("web/node_modules/")
    }
    missing = set(required) - web_packages
    if missing:
        raise ValueError(f"Builder scan missed direct frontend dependencies: {sorted(missing)}")
    versions_by_path = {
        package.get("FilePath"): package.get("Version") for package in node_packages
    }
    expected_tools = {
        "usr/local/lib/node_modules/npm/package.json": "12.2.3",
        "usr/local/lib/node_modules/npm/node_modules/tar/package.json": "7.5.24",
    }
    mismatched_tools = {
        path: {"expected": version, "observed": versions_by_path.get(path)}
        for path, version in expected_tools.items()
        if versions_by_path.get(path) != version
    }
    if mismatched_tools:
        raise ValueError(f"Builder scan has unexpected npm tool versions: {mismatched_tools}")
    findings = [finding for result in results for finding in result.get("Vulnerabilities", [])]
    fixable = [finding for finding in findings
        if finding.get("Severity") in {"HIGH", "CRITICAL"} and finding.get("FixedVersion")]
    deferred_npm_tar = []
    blocking = []
    for finding in fixable:
        path = finding.get("PkgPath", "")
        fixed_versions = [part.strip() for part in finding.get("FixedVersion", "").split(",")]
        is_pinned_npm_tar = (
            path == "usr/local/lib/node_modules/npm/node_modules/tar/package.json"
            and finding.get("PkgName") == "tar"
            and finding.get("InstalledVersion") == "7.5.24"
        )
        if is_pinned_npm_tar and fixed_versions and all(
                version.startswith("8.") for version in fixed_versions):
            deferred_npm_tar.append(finding)
        else:
            blocking.append(finding)
    print(f"Inventoried {len(web_packages)} frontend npm package names; "
          f"{len(findings)} finding entries, "
          f"{len(blocking)} blocking fixable high/critical entries and "
          f"{len(deferred_npm_tar)} retained npm-tar major-upgrade entries "
          "(not unique advisories).")
    if blocking:
        packages = sorted({
            f"{finding.get('PkgName')}@{finding.get('InstalledVersion')}"
            for finding in blocking
        })
        raise ValueError(f"Builder scan has blocking fixable high/critical findings: {packages}")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    lock = json.loads((root / "frontend/package-lock.json").read_text())
    check_inventory(json.loads(Path(sys.argv[1]).read_text()), required_dependencies(lock))
