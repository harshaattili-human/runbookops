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
    packages = {
        package["Name"].lower()
        for result in results if result.get("Type") == "node-pkg"
        for package in result.get("Packages", [])
    }
    if not packages:
        raise ValueError("Builder scan has no npm package inventory")
    missing = set(required) - packages
    if missing:
        raise ValueError(f"Builder scan missed direct frontend dependencies: {sorted(missing)}")
    findings = [finding for result in results for finding in result.get("Vulnerabilities", [])]
    blocking = [finding for finding in findings
        if finding.get("Severity") in {"HIGH", "CRITICAL"} and finding.get("FixedVersion")]
    print(f"Inventoried {len(packages)} npm package names; {len(findings)} finding entries, "
          f"{len(blocking)} fixable high/critical entries (not unique advisories).")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    lock = json.loads((root / "frontend/package-lock.json").read_text())
    check_inventory(json.loads(Path(sys.argv[1]).read_text()), required_dependencies(lock))
