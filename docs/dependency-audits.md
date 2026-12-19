# Dependency and image audits

Runtime smoke tests check behavior, not known dependency advisories. The container
job scans the exact locally built runtime image and frontend builder stage after
its HTTP/restart checks. The
separate dependency job audits the frontend lockfile, including development tools.
Neither job deploys an image or sends application data to a service.

## Reproduce

From the repository root, with Docker and Python 3.12:

```sh
docker build --pull --tag runbookops:smoke .
bash scripts/audit_image.sh runbookops:smoke reports/security
docker build --pull --target web --tag runbookops:web-audit .
bash scripts/audit_image.sh runbookops:web-audit reports/builder-security scripts/check_builder_audit.py checker
cd frontend
npm ci
npm audit --audit-level=high --json > npm-audit.json
```

The scanner pulls `aquasec/trivy:0.75.0`, reads a Docker archive mounted read-only,
and downloads its advisory database. The output directory must be new; choose
another path for each local run so stale reports cannot survive a failed scan.
It does not receive the Docker socket. It
runs as the caller's UID/GID, with Linux capabilities dropped and no-new-privileges.
A temporary archive/cache directory is removed on exit. Run from the repository
root because the inventory check reads the project's runtime requirements.

The runtime image scan includes installed OS packages and Python package metadata,
including transitive dependencies. An inventory check rejects a report missing OS
packages or any direct runtime Python dependency named in `pyproject.toml`. This
catches an empty or incorrectly scoped scan; it cannot prove complete scanner
coverage. The final image has compiled JavaScript, not the npm package tree, so
`npm audit` covers that separate lockfile, including build/test dependencies.

CI also builds the exact `web` stage from the Dockerfile and scans its installed
Alpine packages and npm package metadata. A separate inventory checker requires an
OS inventory and every direct runtime and development dependency from the lockfile
root specifically under `/web/node_modules`; a same-named package bundled inside npm
cannot satisfy that check. It also requires the pinned npm 12.2.3 and nested tar
7.5.24 paths. This catches an empty scan, a misplaced tool update, or one that sees
the builder OS but misses the installed frontend tree. The builder is not copied
into the final runtime image; scanning it records build-environment exposure rather
than shipped runtime contents.

## Blocking policy and retained evidence

Trivy writes its unfiltered JSON report first. The runtime image then uses Trivy's
high/critical, fixed-version-only gate with the same downloaded database. The
builder checker applies that gate to OS packages, `/web/node_modules`, native tools
under `/web`, and npm's bundled packages when a compatible fix exists. It retains
as nonblocking evidence only findings against npm's pinned tar 7.5.24 whose listed
fixes all require tar 8. A tar 7 fix, a different npm package, a different installed
version, or an application/OS finding still fails the job. npm 12.2.3 has not
adopted tar 8; this narrow compatibility boundary avoids pretending that forcing an
unsupported major into npm is a safe update.

Low/medium/unknown and unfixed findings remain in the JSON report, as do the
retained npm-tar entries. `blocking-findings.txt` prints every fixable
high/critical entry even when the builder checker has classified those tar-major
entries as retained evidence. A passing gate therefore does not mean zero
vulnerabilities. No scanner CVE ignore list is applied. Severity and fixed-version
classifications come from the scanner and its advisory sources, not an application
reachability analysis.

`npm audit` reports all findings and fails for high/critical findings, whether or
not an automatic fix is offered. Scan, registry, database-download and malformed
report errors fail their jobs; they are not treated as clean scans. CI retains
`image-audit`, `builder-image-audit` and `npm-audit` artifacts for 30 days,
including on failed jobs:

- `trivy.json`: detected packages, installed versions and all reported findings.
- `image-id.json`: the local image content ID; no registry publication is implied.
- `scanner-digests.json` and `scanner-version.json`: resolved scanner image digest,
  scanner version and downloaded database metadata.
- `blocking-findings.txt`: the filtered image gate's output.
- `npm-audit.json`: npm findings and dependency counts.

The builder artifact uses the same scanner filenames under its own directory. Its
image ID identifies the intermediate `web` stage, while the runtime artifact
identifies the final Python image. Read the checker summary with the table: the
table deliberately contains retained npm-tar major-upgrade findings.

These commands reproduce the procedure, not an immutable result. Base image tags,
transitive Python resolutions and advisory databases can change. The scanner has a
version tag; its observed digest is recorded, not enforced across future runs.
Reports should always be interpreted with their commit, image ID, database date
and scanner version. Keep unfavorable findings in the evidence when updating a
package; do not suppress advisories simply to turn CI green.

This is known-advisory matching. It does not establish exploitability, source-code
security, malicious-package detection, secret scanning, image signing, license
compliance, runtime isolation or production readiness. Python's source-built
interpreter and bundled native libraries may not have complete advisory coverage.
Likewise, Node's executable and native libraries inherited outside package-manager
metadata may not map completely to advisories. The separate lockfile audit remains
useful because its dependency graph and policy differ from an installed-image scan.
Authentication, rate limits and a separate deployment review remain necessary
before exposing the application publicly.

References: Trivy's [image CLI](https://trivy.dev/docs/v0.75/guide/references/configuration/cli/trivy_image/),
[Python metadata detection](https://trivy.dev/docs/latest/coverage/language/python/)
and [filtering policy](https://trivy.dev/docs/latest/configuration/filtering/).

Optional interview exercise: why can an image pass a fixed high/critical gate and
still contain known vulnerabilities? Which report fields would you preserve when
comparing a later rebuild?

## Implementation failure retained

The first [run 38265277265](https://github.com/harshaattili-human/runbookops/actions/runs/38265277265)
passed the runtime smoke and npm audit, but the image audit stopped before scanning:
`--disable-telemetry` was incorrectly passed as a global flag rather than an image
command option. Commit `149fd0b` fixes the command placement and requires a new
output directory. That failed run is not evidence of zero image vulnerabilities.

## First completed scan — October 12, 2026

[Run 38265529926](https://github.com/harshaattili-human/runbookops/actions/runs/38265529926)
at `149fd0b` scanned Debian 13.7: 87 OS package records and 25 distinct Python
package names (including this application and pip; duplicate application metadata
can occur). Trivy reported 172 package/advisory entries across 79 distinct IDs:
166 OS entries and six Python entries. The 44 high-severity OS entries represented
eight advisory IDs, all without a fixed version in that database. None were
critical. These counts are scanner findings, not 172 independently exploitable
application defects.

All six Python entries concerned inherited pip 25.0.1: five medium and one low.
The reported IDs were CVE-2025-8869, CVE-2026-13346, CVE-2026-3219,
CVE-2026-6357, CVE-2026-8643 and CVE-2026-1703. They concern installation/archive
handling. The Dockerfile now upgrades to pip 26.2.1 before installing the project,
instead of leaving this build tool outdated merely because it falls below the
blocking threshold. See the [upstream changelog](https://pip.pypa.io/en/stable/news/).

The original [image report](https://github.com/harshaattili-human/runbookops/actions/runs/38265529926/artifacts/11754905750)
and [npm report](https://github.com/harshaattili-human/runbookops/actions/runs/38265529926/artifacts/11754482240)
remain available until their artifact retention expires. npm reported zero known
advisories across its reported total of 148 dependencies; category counts overlap.
No application dependency was changed based on a zero result.

## Installer update exposed bundled dependencies

[Run 38265914656](https://github.com/harshaattili-human/runbookops/actions/runs/38265914656)
at `4c21382` removed the six findings against pip itself, but the report detected
pip's bundled Python dependencies through its SBOM. Six entries affected msgpack,
setuptools and urllib3; four were high and fixable, so the unchanged gate failed.
The application HTTP/restart checks still passed. An update passing behavioral
tests is not sufficient evidence that its dependency findings improved.

The final Dockerfile uses the updated installer to build the application, then
uninstalls pip in the same layer. Runtime startup uses Python/Uvicorn and does not
need an installer. This removes pip and its bundled libraries from the final
filesystem; it does not establish that the build environment is vulnerability-free.
To add dependencies, rebuild the image rather than installing into a running one.

## Runtime rescan and verification

[Run 38266383691](https://github.com/harshaattili-human/runbookops/actions/runs/38266383691)
at `61dbcfa` passed all four jobs: 45 Python cases (four audit-inventory checks),
seven component tests, nine Chromium executions (three workflows at three widths),
validation evaluations, production build, packaged HTTP/restart checks and both
audits. Docker execution was hosted; local Python tests, frontend tests/build,
evaluations and shell syntax checks passed. No new holdout was scored.

The final scan contained 24 distinct Python package names, with no reported Python
advisories and no retained pip inventory entry. Debian still had 166 entries across
73 distinct advisory IDs: 44 high, 58 medium, 61 low and three unknown. The 44 high
entries still represent eight IDs without a fixed version. Removing the installer
resolved the Python findings in this scan; it did not resolve those OS findings.
Do not describe this image as vulnerability-free or production-ready.

Trivy 0.75.0 used advisory database version 2, updated
`2026-10-12T13:18:23.1639207Z`. The image ID was
`sha256:5bd31f1912eb612c3ddfe79635005b3f0cd746cfd31cc33403fb77e41fe73fe4`.
The [final artifact](https://github.com/harshaattili-human/runbookops/actions/runs/38266383691/artifacts/11754154482)
ZIP SHA-256 was `9905fdac983e90b00ef89ebd66299298a299316164881d5afd3e306c5b84e16e`.
A [committed projection](../reports/dependency-audit-2026-10-12.json) retains the
final inventory and every final advisory/package pair, scanner metadata and the
Python findings from the earlier attempts after CI artifact expiry. It is a dated
observation, not a lockfile or a substitute for rescanning a later image.

Next: recheck the unresolved OS advisories against later base-image fixes, examine
build-stage/native-library coverage and assess exposure before any deployment.
The gate policy was not relaxed in response to these findings.

## Vite advisory response — October 21, 2026

The dependency job in [run 39610023279](https://github.com/harshaattili-human/runbookops/actions/runs/39610023279)
failed after npm's database began reporting a high-severity Windows command-injection
path for Vite 8.3.2. The audit artifact retained the complete finding. Vite is a direct
development dependency rather than a package in the Python runtime image, but the
unchanged high/critical lockfile gate correctly blocked the candidate.

The lockfile now pins Vite 8.3.5. Its resolved Rolldown, PostCSS, Nano ID and platform
bindings changed with that release; these transitive changes were retained rather
than manually spliced out. A local clean install reported 148 total dependencies and
zero npm advisory entries, and passed seven component tests plus the production build.
This dated advisory result does not establish that the toolchain is vulnerability-free.

## Undici advisory response — October 24, 2026

The dependency job in [run 40099286088](https://github.com/harshaattili-human/runbookops/actions/runs/40099286088)
failed after npm reported three new advisories against Undici 8.11.2, including the
high-severity [excessive content-encoding denial of service](https://github.com/advisories/GHSA-xjj6-f33q-929c).
Undici is a transitive development dependency of jsdom and is absent from the Python
runtime image. The unchanged high/critical lockfile gate still blocked the pull
request.

The lockfile now resolves the existing jsdom range to Undici 8.12.3, beyond the
affected `<8.12.2` ranges for that advisory and the two moderate findings reported
in the same artifact. No direct dependency or application code changed. A clean
local install reported 148 total dependencies and zero npm advisory entries, then
passed seven component tests and the production build. The dependency job in
[run 40099717252](https://github.com/harshaattili-human/runbookops/actions/runs/40099717252)
also reported zero entries and all five project jobs passed. This remains a dated
known-advisory scan, not a vulnerability-free claim.

## HTTP client migration — October 25, 2026

[Run 40197939275](https://github.com/harshaattili-human/runbookops/actions/runs/40197939275)
verified the runtime migration from HTTPX 0.28.1 to HTTPX2 2.16.0. The container
receipt reported HTTPX2 at the pinned version, and the existing inventory gate found
all direct runtime dependencies among 24 Python package names. The scan retained 164
finding entries and found zero fixable high/critical entries under the unchanged
policy. The npm audit reported zero entries. These observations are tied to that run's
image and advisory databases; they are not a vulnerability-free or reachability claim.

## zlib security update — November 7, 2026

The image audit in [run 42380463788](https://github.com/harshaattili-human/runbookops/actions/runs/42380463788)
blocked two fixable high-severity entries against `zlib1g` version
`1:1.3.dfsg+really1.3.1-1+b1`: CVE-2026-76844 and CVE-2026-85091. It inventoried
24 Python package names and retained 186 total finding entries. All preceding
container HTTP, mounted-corpus, admission, rate-budget and characterization steps
passed; the job as a whole failed. The same run's Spring job separately failed
before compilation because Maven Central returned HTTP 403 for the unchanged
Boot parent. Neither failure is hidden by weakening checks.

Debian's [CVE-2026-85091 record](https://security-tracker.debian.org/tracker/CVE-2026-85091)
lists the trixie security fix as `1:1.3.dfsg+really1.3.1-1+deb13u1`.
The runtime Docker stage now updates only the installed `zlib1g` package from its
configured distribution repositories, prints the resulting version and rejects
versions below that fix. Package lists are removed in the same layer. The base tag
and archive resolution remain mutable; this is not a reproducible-image pin or a
claim that every base package is patched. The scanner and all blocking policies
remain unchanged. The rebuilt image must pass the same HTTP and runtime checks
and the full installed-package scan; results are recorded in PR 41.

## Unpatched picomatch advisory — November 18, 2026

The dependency job in [run 44326845988](https://github.com/harshaattili-human/runbookops/actions/runs/44326845988)
failed the unchanged high/critical npm gate. The [full audit](../reports/npm-audit-2026-11-18.json)
retains five high-severity package entries through picomatch, fdir, tinyglobby,
Vite and Vitest; these are not five distinct advisories. Its underlying advisory is
[GHSA-fc5q-39xc-vjpf](https://github.com/advisories/GHSA-fc5q-39xc-vjpf), a repeated-extglob
regular-expression denial of service, updated November 17. The advisory lists
picomatch through 4.0.7 as affected and no patched version on November 18.
`npm view picomatch version` returned 4.0.7; a package-lock-only update resolved no
new version and changed no tracked files. No security exception, audit suppression,
forced downgrade or dependency override was added.

The audit's suggested Vite 6.2.7/Vitest 3.1.4 downgrades are not accepted as a safe
remediation: a resolver suggestion alone does not establish compatibility or clear
other advisories. The experiment remains on its review branch until the gate can
pass with a reviewed dependency fix. This is build/test dependency evidence, not a
claim that the packaged Python API is remotely exploitable through picomatch.
The artifact archive SHA-256 was
`648920fb28af07bc3a3f1844666e2853bc5e99733e1f3e69338ed56b54969c4f`;
its JSON is preserved unchanged beyond artifact expiry.


## libzstd security update — November 25, 2026

[Run 45637389611](https://github.com/harshaattili-human/runbookops/actions/runs/45637389611)
passed application, browser, Spring and npm checks, but the container job failed
its unchanged image audit after all runtime/characterization steps passed. Trivy
inventoried 24 Python package names and 225 finding entries, including one fixable
HIGH entry: CVE-2026-124851 against Debian 13.8 `libzstd1` `1.5.7+dfsg-1`.
The [failed audit artifact](https://github.com/harshaattili-human/runbookops/actions/runs/45637389611/artifacts/15034831301)
retains the unfiltered inventory, scanner/database metadata and exact image ID for
30 days. This is an installed-package advisory match, not an exploitability finding.

Debian's [DSA-6657-1](https://lists.debian.org/debian-security-announce/2026/msg00579.html)
identifies `1.5.7+dfsg-1+deb13u1` as the trixie security fix. The existing targeted
runtime-package upgrade now includes `libzstd1` alongside `zlib1g`, prints both
installed versions and fails the build if either is below its documented minimum.
It uses configured distribution repositories and removes package lists in the same
layer. It does not upgrade every OS package or pin a reproducible image. No scanner,
ignore list or blocking policy changed. Rebuilt-image verification is recorded in
PR 48; the earlier failed run is preserved above.

## OpenSSL runtime packages — December 5, 2026

The [December 4 main build](https://github.com/harshaattili-human/runbookops/actions/runs/47353640929)
passed its application checks but failed the image gate. Trivy counted six fixable
HIGH entries: two advisories across three Debian packages at `3.5.9-1~deb13u1`.
The runtime build upgrades the installed library, CLI and legacy provider together
and checks that each is at least `3.5.10-1~deb13u1`. Later distro revisions are
allowed. See Debian's [first advisory](https://security-tracker.debian.org/tracker/CVE-2026-107494)
and [second advisory](https://security-tracker.debian.org/tracker/CVE-2026-124709).
The existing scanner still evaluates the resulting image without exceptions.
Package matches do not establish that the application exercised the affected code.

## Shadow runtime packages — December 16, 2026

The first run for this builder-audit change stopped at the unchanged runtime image
gate before the builder scan, after all application and characterization checks
passed. Trivy reported two fixable HIGH entries for CVE-2026-150246: the
`login.defs` and `passwd` binary-package records
both came from Debian's Shadow source package at `1:4.17.4-2`. They are two scanner
entries for one advisory, not two independent vulnerabilities. The failed run and
unfiltered image artifact remain part of the evidence.

Debian [DSA-6714-1](https://security-tracker.debian.org/tracker/DSA-6714-1)
lists `1:4.17.5-0+deb13u1` as the Trixie security fix. The runtime build now
upgrades the installed `login.defs` and `passwd` packages together, prints their
resolved versions and fails if either is older than that revision. The scanner
policy and ignore list remain unchanged. This targeted package update does not prove that every OS package
is patched, that the advisory was reachable through RunbookOps, or that later image
and database snapshots will produce the same result.

## Frontend builder boundary — December 16, 2026

The first complete builder scan in
[run 49841060137](https://github.com/harshaattili-human/runbookops/actions/runs/49841060137)
failed after the application, browser, Spring-client and lockfile jobs passed. The
unfiltered artifact contains 60 finding entries: npm's global package tree produced
22 HIGH and six MEDIUM entries, while TypeScript 7.0.2's native Go compiler produced
20 HIGH, 11 MEDIUM and one LOW entry. These are package/advisory matches, not 60
independent or reachable application defects. The scan proved that a zero-result
lockfile audit does not cover the package manager bundled in a base image or native
binaries installed from the lockfile.

TypeScript is pinned to the stable classic 6.0.3 compiler, removing that Go binary
from the installed tree; component tests and the production build pass with it.
The builder also pins npm 12.2.3 and replaces its tar 7.5.22 bundle with the
compatible 7.5.24 patch. The scan still retains tar findings whose available fixes
require tar 8 because npm 12.2.3 has not integrated that major version. They are not
described as resolved or vulnerability-free. Any compatible tar 7 fix will become
blocking automatically, and all application, native-tool, other npm-package and OS
fixable HIGH/CRITICAL entries remain blocking.

[Run 49845766262](https://github.com/harshaattili-human/runbookops/actions/runs/49845766262)
passed the application, browser, container, lockfile and Spring-client jobs. Its
builder artifact inventoried 104 frontend npm package names and retained 27 finding
entries: 21 HIGH entries against npm's tar 7.5.24 bundle, each listing only a tar 8
fix, plus six MEDIUM entries across tar, glob and minimatch. The policy reported zero
blocking fixable HIGH/CRITICAL entries. The separate runtime-image scan inventoried
24 Python package names, retained 198 finding entries and reported zero fixable
HIGH/CRITICAL entries under its unchanged policy. The application checks included
386 Python tests plus 50 subtests, 12 component tests and the existing live and
recorded browser workflows. The first Spring-client attempt in this run stopped
before compilation when Maven Central returned HTTP 429 for the unchanged parent;
the exact job rerun passed without a source change. The builder and runtime audit
artifacts retain the unfiltered results, scanner metadata and image identities for
30 days. These are dated advisory matches for the tested images, not a claim that
the images are vulnerability-free or that every reported package path is reachable.

## Vite development-server advisory — December 17, 2026

The first API-taxonomy experiment run failed only its unchanged lockfile gate after
npm published GHSA-p4f5-76q4-ffq7. The audit classified Vite 8.3.5 as CRITICAL in
the affected `>=8.3.0 <8.3.7` range and identified a network-exposed development-
server remote-code-execution path. The
[failed audit artifact](https://github.com/harshaattili-human/runbookops/actions/runs/50077371261/artifacts/17127262634)
retains npm's complete JSON result for 30 days.

Vite is now pinned to 8.4.4, the non-major fix npm selected for the direct dependency.
The lockfile also records Vite's current Rolldown, PostCSS and platform-specific
optional packages. Local `npm audit --audit-level=high` reported zero entries after
the update. The gate remains unchanged and hosted build/browser checks must still
pass; this dated advisory lookup is not a vulnerability-free or reachability claim.

## Frontend builder BusyBox update — December 19, 2026

The [builder scan](https://github.com/harshaattili-human/runbookops/actions/runs/50464915216/job/155712659447)
at `4357876` stopped the container job before its runtime scan. The Alpine 3.25.1
image `sha256:4b788a379b3c1edde1c8dc1e756d1d673cf62f38bec0f8c8471d5a4f2e30dd4c`
contained `busybox`, `busybox-binsh` and `ssl_client` at `1.38.0-r9`.
Trivy 0.75.0 (database updated 2026-12-19 07:05 UTC) reported CVE-2026-124747
on each package with a fix at r12, and CVE-2026-38755 with a fix at r13.
The web stage now requires at least `1.38.0-r13` for all three before npm runs.
The [original scan](https://github.com/harshaattili-human/runbookops/actions/runs/50464915216/artifacts/17300666982)
is subject to artifact expiry. The runtime stage and audit policy are unchanged.
