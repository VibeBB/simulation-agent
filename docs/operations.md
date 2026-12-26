# Operations

AgentCanvas with OpenHands SDK 1.66 has a 300-second MCP client deadline.
Run gates or solver jobs expected to take longer through the plugin CLI
from the selected workspace. MCP workers have a 240-second execution budget
so timed-out calls leave time for cleanup before the client deadline.

## AgentCanvas MCP workspace binding

Every MCP tool call requires the absolute path of a workspace registered in
`$HOME/.openhands/workspaces.json` by default. Custom deployments can set
`OH_PERSISTENCE_DIR` in the broker process through operator-controlled
configuration; the bundled MCP configuration does not expand it from
conversation secrets. The registry includes registered projects within the
state's `agent-canvas/workspaces` directory.
The launcher rejects missing, unregistered,
parent and symlink paths. The Docker worker binds only that workspace.
This binding is not authenticated per conversation: the model can name any
registered workspace. Do not register workspaces that this agent must not access.

## 2026-12-26 bundled Node dependency deferrals

The npm-vendored copies are now patched in place to tar 7.5.24 and
http-cache-semantics 4.3.0. The affected pre-patch package was tar 7.5.16
in Emscripten SDK 7.0.3 bundled npm.

tar 7.5.24 is the latest compatible 7.x release. tar 8 is not an in-place
replacement for npm because it removes the callback and Node-stream APIs
that npm and pacote still use, so only the advisory fixed in the 7.x line
(CVE-2026-140242) is cleared by the patch. The v8-only tar advisories in
the bundled Node block remain upstream-owned and expire **2027-01-23**.
Re-scan on an npm/nodejs-wheel/code-server migration to a compatible fixed
bundle or by the expiration date, whichever comes first, and remove the
entries once the findings clear. The http-cache-semantics 4.3.0 patch is a
direct cache-correctness fix and needs no waiver.


## Release process

Set up the `production` environment with at least one required reviewer,
administrator bypass disabled, and exactly one deployment policy: tag
`v*` (no branch policies).

1. Check that `git ls-remote --exit-code --tags origin refs/tags/vX.Y.Z` returns
   status 2 (no matching tag), then merge the version update through a PR.
2. Wait for the main-branch publisher to pass all image gates and attest the
   candidate. Push an unsigned `vX.Y.Z` tag on the verified main commit.
3. After CI and installation smoke pass, approve the `production` deployment.
   Publication rechecks the policy and the exact digest, refuses an existing
   Release (including a draft), and never creates or moves the Git tag.
4. Install from that Git tag as before. The launcher needs a recent GitHub CLI
   (`gh`) and network access to verify the per-version Release metadata and
   resolve the immutable `sim-tools` digest. The development lock is not a
   fallback for tags that require versioned metadata.

Default-branch installs, exact tag checkouts awaiting publication, and
legacy releases can use the checked-in lock
when both assets are absent and the version tag either lacks the verifier
or has no public Release yet. Once a public Release exists for a tag
containing the verifier, both assets are required. An exact tag checkout
also requires the signed source commit to match its local HEAD. A partial upload,
malformed metadata, failed signature, or network error stops execution
rather than falling back. Neither path resolves a mutable `:latest` tag.

Run the plugin launcher's `prewarm` command with Docker, network access, and
a GitHub CLI that provides `gh attestation trusted-root`. It verifies the Release
assets and pulls the immutable digest. Later commands can verify the cached
signed assets with the cached GitHub trust roots and use the local image offline.
Keep `gh` installed. To fetch and verify fresh metadata, remove the version's
archive under `~/.cache/vibebb/verified-releases/VibeBB/simulation-agent/` and run `prewarm` online. A bad cache fails closed.

The release job publishes the immutable version tag and signed GitHub Release.
A separate protected job verifies the public metadata before moving `:latest`.
If verification or promotion fails, use **Re-run failed jobs** on that run
(or rerun **Verify published Release and promote latest** only). Approve its
`production` deployment if prompted. Do not rerun successful publication:
it refuses to modify the existing Release. A retry will not move `:latest`
back to an older tag once GitHub designates a newer Release as latest.

With a recent `gh` and a local checkout of the published tag, you can also
diagnose verification without changing GitHub or GHCR:

```bash
PYTHONPATH=plugins/sim/scripts python3 - <<'PY'
import subprocess
from pathlib import Path

from sim_release_image import IMAGE, resolve

metadata = resolve(Path("plugins/sim/.plugin/plugin.json"))
commit = subprocess.check_output(
    ["git", "rev-parse", "HEAD"], encoding="utf-8"
).strip()
if metadata.commit != commit:
    raise SystemExit("published metadata does not match the checked-out tag")
print(f"{IMAGE}@{metadata.digest}")
PY
```

Compare the printed digest with the candidate recorded by the release job.
If verification still fails or the digest differs, leave that Release
untouched and publish a fix on a new version tag.

## SBOM attestations

`publish-sim-images.yml` generates and attests a package-level SPDX-2.3 SBOM
for the published tools digest and uploads the full Syft SBOM as a 90-day
workflow-run artifact. The returned URL is stored as `sbom_attestation`;
`locked-image-check.yml` verifies it when present and
warns while continuing when it is absent.
The attested SBOM omits file entries and relationships involving files to
stay below the 16 MiB limit.

## Runtime configuration

The CLI workspace is `OPENHANDS_PROJECT_DIR`, falling back to the current
directory. Relative input and output paths must resolve within that workspace.
Paths that traverse symlinks are rejected.
The plugin launcher is Docker-only (ADR-0008): it requires Docker and a
resolvable `SIM_TOOLS_IMAGE` and fails closed otherwise; there is no host or
auto mode.

| Variable | Purpose |
| --- | --- |
| `SIM_NGSPICE` | ngspice executable override |
| `SIM_CCX` | CalculiX executable override |
| `SIM_OPENEMS_PYTHON` | Python interpreter containing openEMS/CSXCAD |
| `SIM_RFSIM_RUNNER` | KiCad-rfsim `runner.py` override |
| `SIM_REQUIRED_TOOLS` | Comma-separated tool names required by strict doctor |
| `SIM_SRC` | Source tree override used by host and Docker launch |

`sim doctor` always reports tool availability. `--strict` exits non-zero when
a required tool is missing. `--warn` is used by the OpenHands session-start
hook so an unavailable optional image does not block a session.

The `Publish sim images` workflow attests the published `sim-tools` image and
stores the attestation URL with its root and plugin digest locks.
`Locked image check` validates the lock and verifies available provenance
before pulling the image; legacy entries without attestation metadata warn
and continue. A verification failure fails the check. See
[ADR-0007](adr/ADR-0007-attest-published-tools-images.md).

## Docker images

`sim-tools` is based on Ubuntu 26.04.1 LTS (Resolute), pinned by the
`BASE_IMAGE` reference
`docker.io/library/ubuntu:26.04@sha256:da6fc2be547864451aa253836dd926da33623312df4a9a243e35dc877c378a78`.
Both Docker stages use this same base. Resolute provides system Python
`3.14.3-0ubuntu2`; the simulation application itself remains in its
uv-managed Python `3.14` environment. The solvers are not taken from
resolute (`calculix-ccx` `2.21-1build1`, ngspice `45.2+ds-1`): the image
installs the checksum-pinned Debian unstable `.debs`
`ngspice_47+ds-1_amd64.deb` and `calculix-ccx_2.23-1_amd64.deb` from a
permanent snapshot.debian.org archive URL so the image tracks upstream
releases ahead of the Ubuntu cycle. Sid is never added to
`sources.list` and the `.deb` `Depends` resolve from resolute
packages; `NGSPICE_VERSION`/`CALCULIX_CCX_VERSION` are `docker-deb`
targets in `scripts/check_dependency_updates.py`. Debian Trixie has no
`calculix-ccx` installation candidate; it only publishes
`calculix-ccx-test` `2.22-1`, which recommends the unavailable solver. This
is why the solver image uses Ubuntu. CI runners also use Ubuntu 26.04
(their apt `ngspice`/`calculix-ccx` stay on resolute versions, which
deliberately exercises the solver adapters against a different version
than the image pins). Every apt update+install in the image build runs
through `docker/apt-sources-fallback`: when the resolute suite indexes do
not land in `/var/lib/apt/lists` or the `.deb` downloads fail
(archive.ubuntu.com's port-80 front end has repeated partial outages),
the deb822 sources are rewritten to Canonical's EC2 mirror
`us-west-2.ec2.archive.ubuntu.com` and the operation retries once.

The openEMS build dependencies include CMake `4.2.3`, Boost `1.90`, VTK
`9.5.2`, HDF5 `1.14.6`, OpenMPI `5.0.10`, CGAL `6.1.1`, SWIG `4.4`,
Cython3 `3.1.6`, NumPy `2.3.5`, and h5py `3.15.1`. The Dockerfile installs
the corresponding `cmake`, `libboost-all-dev`, `libvtk9-dev`,
`libhdf5-dev`, `libopenmpi-dev`, `libcgal-dev`, `swig`, `cython3`,
`python3-numpy`, and `python3-h5py` packages, plus the TinyXML, FFTW,
readline, and XML development packages used by the source build.

The final-stage runtime package list was derived from `ldd` on
`/usr/local/bin/openEMS`, the installed openEMS/CSXCAD libraries, and their
Python extension modules. The native dependencies include Boost
program-options/thread `1.90.0-6ubuntu1`, HDF5 `1.14.6+repack-2`, TinyXML
`2.6.2-7build1`, and VTK `9.5.2+dfsg4-3ubuntu1`, packaged as
`libboost-program-options1.90.0`, `libboost-thread1.90.0`, `libhdf5-310`,
`libtinyxml2.6.2v5`, and `libvtk9.5`. The checked libraries and extensions
had no unresolved `ldd` entries. No `libxml2` dependency appeared, so no
libxml2 runtime package is installed. APT package revisions are resolved
from Ubuntu repositories during image builds; the base digest is pinned but
APT resolution is not a byte-for-byte lock.

`sim-tools-em` adds openEMS/CSXCAD and KiCad-rfsim. The current build pin is
openEMS-Project commit `e4cd01508b0ba40a4fbc2b4278e3ef3c43184095`
(master, 2026-11-13 — "update submodule: openEMS — Python's Write2XML()
writes the TimeStepFactor again"), moved off the v0.37.0-rc1 commit
`92b82520054a62201ac69bd905fdf2533810367f` after reviewing the
intermediate commits for regressions. The `LEtype` behavior the KiCad-rfsim
runner requires is still present on master. The KiCad-rfsim source is pinned
to `5143601169b81980f046620fad4b1c74815c586a`
(tree `dd62de9554eaf3e6fabde9833487b41e0d195164`). Do not update these
references without reviewing the runner's feature requirements and recording
the decision here.

The CMake install does not create the Python bindings, so the image also
builds them from the tag's `CSXCAD/python` and `openEMS/python` directories.
They are built with system Python `/usr/bin/python3` `3.14.3`,
Cython3 `3.1.6+dfsg-1ubuntu2`, NumPy `1:2.3.5+ds-3ubuntu1`, and h5py
`3.15.1-4build1`. The tested bindings report CSXCAD `0.7.0` and openEMS
`0.37.0`; the application itself uses its locked uv environment.

Build and smoke-test locally:

```bash
docker buildx build --load --target sim-tools -f docker/sim-tools.Dockerfile -t sim-tools:local .
uv run python scripts/smoke_image.py --image sim-tools:local
docker buildx build --load --target sim-tools-em -f docker/sim-tools.Dockerfile -t sim-tools-em:local .
```

The base-image smoke check leaves its named containers stopped for inspection
and reuse.

The optional openEMS build is intentionally attempted only after the base
image passes. If it exceeds 60 minutes or fails for a non-trivial reason, stop
and report the exact error rather than applying an unreviewed workaround.

## User images and vision

The `intake-attachments` hook scans conversation events at session start,
before each user prompt, and when the session stops. User-attached images are
materialized under `intake/attachments/`; `manifest.jsonl` records their
source event, image digest, and materialization status. If the event store is
not available to the runtime, users can place images in that directory
directly and provide their paths.

`ensure-llm-profiles` provisions missing `vibebb-author` and `vibebb-review`
profiles from the active profile without overwriting existing profiles. Its
vision status is advisory: disabled or unsupported models are distinguished
from profiles the optional SDK probe cannot verify.

Post-tool hooks append image views and successful `inspect_image_with_vision`
responses to `observations/sim/image-observations.jsonl` and
`observations/sim/vision-tool-events.jsonl`. The logs and attachment manifest
are generated evidence and cannot be edited directly. Image observations are
L2 advisory data only; they never supply measured values or change a
deterministic verdict. See [ADR-0004](adr/0004-vision-and-profile-hooks.md).

## Outputs and evidence

Reports are generated in `out/<name>/`; never edit them directly. `manifest.json`
hashes generated files, and `provenance.json` records the brief hash, import
hashes, tool versions, and a UTC timestamp. Keep authored inputs and generated
outputs distinct.

## Launcher-side verification

`SIM_VERIFY_ATTESTATION` accepts `auto` (the default), `require`, or `off`.
Before pulling a lock-provided image, and on every `prewarm`, the launcher
uses `gh attestation verify` with the lock entry and publisher workflow.
`auto` prints one note and skips for an image override, missing attestation,
missing `gh`, or failed `gh auth status`; once verification starts, failure
or timeout prevents the pull. `require` makes skip conditions errors, while
`off` never verifies. Ordinary invocations do not re-verify a locally
present image, and `--warn` doctor paths never verify.

## Container hardening

Three layers were adopted after a comparative evaluation of Lynis,
`docker build --check`, Trivy, Grype, Dockle, and hadolint:

- **Dockerfile lint** (`dockerfile-lint` job in `ci.yml`): hadolint
  v2.15.1 via `hadolint-action` v3.5.0 plus `docker build --check`
  (BuildKit built-in). `.hadolint.yaml` allows only docker.io and
  ghcr.io registries and waives DL3008 (exact deb pins rot when archives
  drop them; downloaded tools are already version+sha256/commit pinned)
  and DL3066 (the `sim` account is intentionally named, system uid
  10001).
- **Image scan on publish** (`publish-sim-images.yml`): Trivy v0.75.0
  via `trivy-action` v0.36.0 scans the pushed `sim-tools` digest for
  CRITICAL/HIGH fixable vulnerabilities, secrets, and misconfiguration,
  gated (`exit-code 1`), with SARIF uploaded to code scanning
  (`category: trivy-sim-tools`) and a full JSON report as an artifact.
  The action is SHA-pinned and `version:` is explicit — the March 2026
  Trivy supply-chain compromise made both non-negotiable.
- **Weekly audit** (`container-audit.yml`, Mondays 03:37 UTC): pulls the
  pinned digests from `docker/image-digests.json`, re-scans every
  published image with a fresh vulnerability DB (new CVEs against frozen
  images), runs the Docker CIS compliance report and an informational
  in-image Lynis 3.1.7 audit on the primary `sim-tools` image,
  aggregates `container-hardening.json` (artifact), and edits/creates a
  "Container hardening report" issue. The issue closes automatically
  when fixable HIGH/CRITICAL findings reach zero. The Lynis Hardening
  Index is recorded as a trend metric only — its denominator shifts
  with container-skipped tests, so it never gates.

Not adopted, with reasons: `lynis audit dockerfile` (~6 greps, frozen
since 2018, subset of hadolint, hardening index always 1);
Dockle (v0.4.15 stale; its CIS-derived checks are covered by Trivy's
`--compliance docker-cis` report); Grype (equivalent for the SBOM path,
kept as fallback); checkov (redundant third linter); `cisofy/lynis`
Docker image (does not exist — Lynis runs from a pinned git clone);
non-root USER enforcement and HEALTHCHECK enforcement (CI tools images —
deferred policy decisions).

First gate outcome: the publish Trivy scan flagged four fixable HIGHs in
the uv-managed CPython's bundled `pip` payload (`pip/_vendor` urllib3
2.7.0, msgpack 1.1.2, setuptools 70.3.0) plus the `ensurepip` bundle.
Nothing in the image invokes pip — dependencies install via `uv` at
build time and the entrypoint venv is pip-less — so `sim-tools`
strips `bin/pip*`, `site-packages/pip*`, and `ensurepip` from the
managed interpreter in the same layer that installs it (deterministic;
no new pins). `uv pip` still works against the interpreter if ever
needed. This was preferred over `.trivyignore` waivers because a real
fix exists.

Changelog evaluation for the adopted pins is in the introducing PR.
Suppressions: `.hadolint.yaml` waivers above; `.trivyignore` holds
time-boxed finding IDs — entries must carry an `exp:` date and a
rationale line here when added.

2026-10-12 publish-gate findings are vendored upstream payloads that no
in-repo change can clear, waived to 2027-01-12 and re-verified on the
next `ubuntu:26.04` base-digest / emsdk-stage bump:

- `/usr/bin/pebble` — Ubuntu archive pebble 2.6.0+ds1-1build1 built with
  Go 1.26.7 (CVE-2026-78667/78669/97031); the resolute archive still
  ships that build, unfixable until Ubuntu rebuilds against Go >=1.26.9.
- emsdk vendored payloads — `@typescript/typescript-linux-x64` (tsgo)
  built with Go 1.26.4 (11 stdlib/x-text HIGHs incl. CVE-2026-56851,
  `golang.org/x/text` v0.38.0 → v0.41.0, surfaced by the refreshed Trivy
  DB on 2026-10-18) and node/npm's upstream
  bundled deps (brace-expansion, browserslist, fast-uri, flatted,
  ip-address, js-yaml, nanoid, picomatch, postcss, source-map-js, tar,
  undici). The emscripten stage was bumped to 6.0.12 in this change, but
  6.0.12 vendors the same payload versions (verified by scanning
  `emscripten/emsdk:6.0.12` directly) — the fix lands only when
  emscripten revendors.

2026-10-29: the refreshed Trivy DB surfaced undici CVE-2026-109383,
CVE-2026-109869 and CVE-2026-87018 inside the emsdk stage's bundled npm
and vite CVE-2026-112942 inside its vendored emscripten node_modules.
undici is patched in place to 6.29.1 (sha256-verified registry tarball;
npm 12.2.1 still vendors 6.29.0) and vite upgraded to 8.3.5 via
`npm --prefix`, following the dashboard-agent patch pattern. The
jar-shaded guava inside `google-closure-compiler-java/compiler.jar`
(CVE-2026-102554) and one new vendored-tsgo stdlib ID
(CVE-2026-111943) cannot be fixed in-repo — both join the waiver set
with `exp:2027-01-28` dates and re-verify on the next emsdk stage bump.

The weekly audit runs Lynis with the committed
`docker/lynis-container.prf` profile, which skips tests that are
inapplicable inside a container (kernel/systemd/mounts/storage/
network/PAM/accounting are governed by the runtime flags below, not the
image filesystem), so the Hardening Index and suggestion list reflect
image-controlled state. Remaining suggestions are fixed in the
Dockerfile (`UMASK 027` in login.defs, inherited by `sim-tools-em`) or
silenced only with a documented reason.

`sim_launcher.py` applies the runtime-hardening flags the container
profile defers to: `--network none`, `--user uid:gid`,
`--cap-drop ALL`, `--security-opt no-new-privileges`. A `--read-only`
root filesystem stays an optional hardening for callers that supply
tmpfs for tools that need scratch space.

### CIS baseline

The Trivy CIS compliance scan reports `DS-0002` (image runs as root) and
`DS-0026` (no `HEALTHCHECK`) on every tools image. Both are waived with
`exp:` entries in `.trivyignore`: these are CI build/tool containers, not
deployed services — workflows that need a non-root UID already run the
image with `docker run --user`, and batch tooling has no health endpoint
to probe. The waivers renew or get re-fixed by Dockerfile changes when
they lapse.

## CI runner network auditing

Every job in every workflow uses `step-security/harden-runner` in audit-only mode. It observes network egress without blocking requests; per-run insights are available in the GitHub Actions job summary.

## SDK 1.54.0 feature evaluation

See [simulation-agent SDK v1.54.0 feature evaluation](research/sdk-v1.54.0-feature-evaluation.md).

SPDX generation prefers the GHCR registry source, writes temporary data under
the runner's temporary directory, and disables file metadata. The publisher
removes file entries and relationships involving files to produce the
package-level SPDX-2.3 SBOM. A guard reports disk space and the attested SBOM
size after transformation and fails above 16 MiB; the full Syft SBOM is
uploaded as a 90-day workflow-run artifact.

## Local verification

`scripts/verify_all.py --list` dumps each stage's commands as JSON; `--group`
(`lint`, `unit`, `docker`), `--match <substr>`, and `--shard K/N` select a
subset of a stage for a faster local check — CI uses the same flags for its
matrix legs, so a local partial run reproduces a failing check exactly. Run
the full `fast` stage before submitting.

The standard stage's `docker build` and local `sim-tools` builds reuse the
CI-warmed registry buildcache; it is a public `buildcache` tag, so no GHCR
login is needed:

```bash
docker buildx build --load --target sim-tools \
  -f docker/sim-tools.Dockerfile -t sim-tools:local \
  --cache-from type=registry,ref=ghcr.io/vibebb/sim-tools:buildcache \
  .
```

## Main-only verification boundary

Some steps can never execute on a pull request — pull_request CI sees only
the pre-merge path. Two post-merge failures (the imagetools positional-arg
bug and the pin-PR required-checks failure) shipped through green PR CI for
exactly this reason.

- `publish-sim-images.yml`: dispatch with `dry_run=true` to exercise
  image gates locally; verify main-only push and attestation in the next
  successful publisher run before creating a tag.
- `locked-image-check.yml` and `container-audit.yml`: after merging
  changes to these checks, dispatch the affected workflow and inspect its log.
- `release.yml`: not dispatchable. Run the release-policy tests before
  merging and verify the next authorized tag run; do not create a test tag.

## Python canary promotion policy

The `3.15` canary leg in `ci.yml` is advisory: step-level
`continue-on-error` converts its failure into a `::warning::` signal so a
forward-incompatible interpreter never blocks the gate chain. Promote it
to a required matrix leg only when all of these hold:

1. The interpreter is a stable release — release candidates and earlier
   pre-releases stay advisory.
2. Every required dependency publishes wheels carrying the new ABI tag.
   The blockers seen so far are `cadquery-ocp-novtk` (no `cp315` wheels)
   and PyO3-based transitive pins such as `fastuuid` via the OpenHands
   SDK. The leg detects the landing itself: it goes green once wheels
   exist.
3. Three consecutive green runs on main — weekly or push-triggered runs
   with no canary `::warning::` in their logs.

Promotion moves `3.15` into the required version list and drops the
`continue-on-error`/`::warning::` reporting step; record the adoption in
`docs/dependency-updates.md` where that file exists, otherwise in this
section. A regression after promotion is handled like any main CI
failure — the leg does not silently revert to advisory.

## Settings-level posture (recorded decisions)

Configure the following in repository Settings rather than in workflows:

## Dependency update sweep procedure

When sweeping dependencies to latest releases:

1. Refresh `EXPECTED` hashes from the repo's actual canonical files
   (`sha256sum`); never copy a value from another repo.
2. Regenerate every lockfile (`uv.lock` plus language-specific locks).
3. Grep the whole repo for the previous version literals to catch a
   second hardcoded copy outside the checker's covered files.
4. Verify heavyweight pins end-to-end (download the artifact and run it);
   "latest" is not always adoptable.
5. Newly fixable Debian CVEs can land between PR CI and the publish
   gate; done means post-merge publish and CI runs are green.

- 2026-10-29: Added a `pull_request` dry-run rehearsal
  to `publish-sim-images.yml` and `scripts/trivy_gate_triage.py`.
  Extended the dependency checker with a "bundled" surface tracking the
  undici version vendored inside the latest npm tarball (flags when the
  UNDICI_VERSION swap becomes removable) and newer undici releases.
- 2026-10-29: Added `scripts/lint_workflows_local.sh`, which runs
  the same pinned actionlint + zizmor checks as workflow-lint.yml locally
  before pushing workflow edits.

### 2026-11-14 dependency sweep

This sweep adopted openhands-sdk/openhands-tools 1.62.0 — the SDK's
fastmcp 4 migration pins `mcp>=2`, so `src/sim/mcp_server.py` moved to
the mcp 2.x lowlevel API (`on_list_tools`/`on_call_tool` constructor
arguments, snake_case fields) and gained a `jsonschema`
`Draft202012Validator` shim to restore the request-layer input validation
mcp 2.x dropped (details and the feature-by-feature review are in
`docs/research/sdk-v1.62.0-feature-evaluation.md`). Tooling pins moved:
uv 0.13.8, ruff 0.17.5, zizmor 1.32.0, trivy 0.76.2 and the shared
workflow pins (harden-runner v2.22.4, docker/login-action v4.8.0,
codeql-action v4.39.3). `OPENEMS_COMMIT` moved off v0.37.0-rc1
(`92b8252`) to master `e4cd01508b0ba40a4fbc2b4278e3ef3c43184095`, which
restores `Write2XML()`'s `TimeStepFactor` output used by the EM leg;
the intermediate commits were reviewed and the `LEtype` behavior the
KiCad-rfsim runner requires is unchanged. The `UNDICI_VERSION` swap
stays: the checker's bundled-undici surface tracks the latest npm
(12.2.2, which vendors the fix), while the swap patches the pinned emsdk
stage's bundled npm that still vendors undici < 6.29.1 — recorded as a
deferral until the emsdk stage rebases. Plugin root candidate order was
corrected so `SIM_PLUGIN_ROOT` wins over the generic `PLUGIN_ROOT`, and
the `server` assignment in `mcp_server.py` was moved ahead of the
`__main__` guard so `python -m sim.mcp_server` resolves it.

- 2026-11-29: Dependency sweep. sdk/tools `==1.63.1` -> `==1.64.1`, uv `==0.13.9`
  -> `==0.13.10`, zizmor `1.32.0` -> `1.33.1`, codeql-action v4.39.5,
  anchore/sbom-action v0.24.4 where used. Repo-specific updates: packaging 26.3 -> 26.4.
  Full changelog review:
  [SDK v1.64.1 feature evaluation](research/sdk-v1.64.1-feature-evaluation.md).

- 2026-11-30: Dependency sweep. sdk/tools `==1.64.1` -> `==1.65.0`;
  Python lockfiles regenerated with current compatible transitive versions.
  Full changelog review:
  [SDK v1.65.0 feature evaluation](research/sdk-v1.65.0-feature-evaluation.md).

- 2026-12-10: Dependency sweep. sdk/tools `==1.66.0` -> `==1.67.0`,
  codeql-action v4.39.5 -> v4.39.6; Python lockfiles regenerated without a
  broad transitive upgrade. Repo-specific update: openEMS-Project 13a54ec0 -> 7f6d524f; Ubuntu 27.04 deferred.
  Full changelog review:
  [SDK v1.67.0 feature evaluation](research/sdk-v1.67.0-feature-evaluation.md).

- 2026-12-26: Dependency sweep. mcp `2.3.0` -> `2.4.1`, harden-runner `v2.24.0` -> `v2.24.1`, and Python lockfiles were regenerated with uv 0.14.0, including checker-visible transitive maintenance updates. Heavyweight external artifacts were downloaded and hash-verified before pinning. The dependency checker reports zero non-deferred outdated rows after the sweep. Full changelog review: [dependency sweep 2026-12-26](research/dependency-sweep-2026-12-26.md).
  Repo-specific updates: openEMS `6290cef6` -> `3970d929`, ws `8.23.3` -> `8.23.4`, npm-vendored tar `7.5.24`, and http-cache-semantics `4.3.0`.

- 2026-12-18: Dependency sweep. sdk/tools `==1.67.0` -> `==1.73.1`,
  uv `==0.13.13` -> `==0.14.0`, pytest-xdist `3.8.0` -> `3.9.0`,
  ruff `0.17.6` -> `0.17.8`, and codeql-action v4.39.6 -> v4.39.7.
  Python lockfiles were regenerated with uv 0.14.0, including checker-visible
  transitive maintenance updates.
  The dependency checkers now parse uv dry-run update lines from stderr as well
  as stdout because uv 0.14.0 emits those lines on stderr; this keeps the
  transitive-drift surface exhaustive.
  Full shared changelog review:
  [SDK v1.73.1 feature evaluation](research/sdk-v1.73.1-feature-evaluation.md).
  Repo-specific updates: mruby `4.1.0` -> `4.1.1`, ws `8.23.1` ->
  `8.23.3`, and openEMS `7f6d524f` -> `6290cef6`. mruby and ws carry the
  same security fixes described in the family sweep and require no invocation
  changes. The openEMS umbrella compare is one submodule-update commit; the
  nested openEMS compare contains two commits: separable phase/vectorized
  far-field sums in nf2ff and linking the thread library instead of all of
  Boost. Both are adopted through the rebuild; no solver CLI, model schema,
  or analysis contract changes.

2026-12-18 publish-gate follow-up: the refreshed Trivy DB reports
CVE-2026-140097 in the emsdk-vendored vite 8.3.5. The image now patches
the vendored package closure to vite 8.3.8 plus rolldown and its Linux x64
binding 1.2.19 from sha256-verified npm tarballs; vite 8.3.6 through 8.3.8
and rolldown 1.2.17 through 1.2.19 changelogs were reviewed and contain no
API adoption needed by the Emscripten tooling. The checker tracks the
compatible vite 8.3.x and rolldown 1.2.x patch lines for these
upstream-internal emsdk packages. The feature-bearing vite 8.4.x and
rolldown 1.5.x lines are not adopted here; they belong to a future emsdk
rebase or a full vendored-closure review rather than a hidden deferral.
CVE-2026-97044/97047/97048/97049/97053
remain in the vendored tsgo Go runtime. The same Go stdlib advisory
set, plus CVE-2026-97050, appears in Ubuntu's `/usr/bin/pebble` binary. The
pinned emsdk stage is current and the Ubuntu archive has not rebuilt pebble
with a fixed Go toolchain, so the IDs are waived to 2027-03-18 and re-verified
on the next emsdk or ubuntu:26.04 base-stage bump.

2026-12-18 publish-cache hardening: the tools-image publish build now passes a
per-run `SECURITY_UPDATE_CACHE_BUSTER` build argument and the Dockerfile uses it
in the final apt security-refresh layer. This preserves cache reuse for heavy
toolchain/dependency layers while preventing a stale cached apt layer from
hiding security fixes that were published after the pinned base digest. Local
builds keep the deterministic `local` default.

2026-12-18 dependency-checker hardening: bundled npm package latest-version
selection now ignores prerelease versions instead of failing the whole lookup,
so a beta in a later major cannot hide stable patch drift in the pinned major.
