# Dependency update checks

## 2026-12-26 update (mcp 2.4.1, harden-runner v2.24.1)

mcp `2.3.0` -> `2.4.1`, harden-runner `v2.24.0` -> `v2.24.1`, and Python lockfiles were regenerated with uv 0.14.0, including checker-visible transitive maintenance updates. Heavyweight external artifacts were downloaded and hash-verified before pinning. The dependency checker reports zero non-deferred outdated rows after the sweep. Full changelog review: [dependency sweep 2026-12-26](research/dependency-sweep-2026-12-26.md).
Repo-specific updates: openEMS `6290cef6` -> `3970d929` and ws `8.23.3` -> `8.23.4`.

## 2026-12-18 update (sdk 1.73.1, uv 0.14.0, codeql-action v4.39.7)

sdk/tools `==1.67.0` -> `==1.73.1`, uv `==0.13.13` -> `==0.14.0`,
pytest-xdist `3.8.0` -> `3.9.0`, ruff `0.17.6` -> `0.17.8`, and
codeql-action v4.39.6 -> v4.39.7. Python lockfiles were regenerated with
uv 0.14.0, including checker-visible transitive maintenance updates. The
dependency checker now parses uv dry-run update lines from stderr as well as
stdout because uv 0.14.0 emits those lines on stderr; this keeps the
transitive-drift surface exhaustive.
Full shared changelog review:
[SDK v1.73.1 feature evaluation](research/sdk-v1.73.1-feature-evaluation.md).

Repo-specific updates: mruby `4.1.0` -> `4.1.1`, ws `8.23.1` -> `8.23.3`, and openEMS `7f6d524f` -> `6290cef6`. The openEMS range is one umbrella submodule update containing two nf2ff commits; solver invocation and result contracts do not change.

## 2026-12-06 mruby compiler update

- [mruby 4.1.0](https://github.com/mruby/mruby/blob/4.1.0/NEWS.md):
  use the SHA-256-pinned release archive, which includes Prism. Adopt
  compiler, code-generation and build fixes through the existing
  `mrbc` invocation. The bytecode format is still RITE 0400; keep the
  pinned mruby/c VM and device API unchanged. New host mruby gems,
  language APIs and runtime options are not part of the mruby/c target.

## 2026-12-06 tooling update

- [Ubuntu 26.04](https://hub.docker.com/_/ubuntu): refresh the Resolute
  LTS image from the October 24 base to the November 23 base. Keep the
  supported LTS release and its package baseline; the official 27.04 tag
  is the `devel` image, not a stable release.

- [Emscripten SDK 7.0.2–7.0.3](https://github.com/emscripten-core/emsdk/compare/7.0.1...7.0.3):
  adopt the SDK path fixes and rebuild with the pinned compiler. The removed
  SCons integration, WebGL changes, and new host support do not affect the
  current WASM build commands. The vendored npm and Emscripten dependencies
  still need the same-major updates below.

- [openEMS Project](https://github.com/thliebig/openEMS-Project/compare/f1d021d...13a54ec):
  advance the checkout pin. The only change installs Matplotlib for upstream
  tutorials in their own Python environment. The CMake and solver build here
  do not use that helper or require Matplotlib.

- [uv 0.13.11](https://github.com/astral-sh/uv/releases/tag/0.13.11),
  [0.13.12](https://github.com/astral-sh/uv/releases/tag/0.13.12), and
  [0.13.13](https://github.com/astral-sh/uv/releases/tag/0.13.13): adopt
  credential selection/redaction, archive extraction, and resolver fixes
  through the existing required version. Keep preview indexes and lockfile
  features disabled; no package-index migration or Pyodide build is needed.
  The managed Python refresh does not change the selected Python minor.
- [Harden-Runner v2.24.0](https://github.com/step-security/harden-runner/releases/tag/v2.24.0):
  adopt the network attribution, DNS, and cache-mode fixes without changing
  network policy or enabling the enterprise Secure Registry.
- [setup-uv v10.4.1](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.1)
  and [v10.4.2](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.2):
  adopt the checksum refresh and version-manifest mirror fix. Keep the current
  mirror policy and resolve the version from the project pin where configured.

- [Trivy 0.77.0](https://github.com/aquasecurity/trivy/compare/v0.76.2...v0.77.0):
  adopt containerd image export, Node lockfile parsing, and secret detection
  fixes through the binary update. Keep existing scanners, severities, and
  exception handling; the new crypto scanner is not enabled.
- [OpenHands SDK and tools 1.67.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.67.0):
  adopt the pause and condensation fixes for SDK conversations, URL-safe
  Fernet derivation, and fail-closed settings reads in server builds. Existing
  encrypted tokens retain the same key bytes. Keep the configured models and
  gateway metadata behavior; this update does not deploy the remote server.

- [undici 6.29.2](https://github.com/nodejs/undici/compare/v6.29.1...v6.29.2):
  adopt proxy credential, redirect, and connection handling fixes in bundled
  npm without changing its vendored major.
- [cross-spawn 7.1.2](https://github.com/moxystudio/node-cross-spawn/compare/v7.1.0...v7.1.2):
  adopt the 7.1.1 Windows quoting and 7.1.2 batch resolution fixes. Do not
  replace the bundled CommonJS API with the upstream 8.x ESM API.
- [ws 8.23.1](https://github.com/websockets/ws/compare/8.22.0...8.23.1):
  adopt the cap on automatically queued pongs, stricter handshake parsing,
  and redirect error fixes in the Emscripten runtime with the existing ws API.

## 2026-11-30 update (sdk 1.65.0)

sdk/tools `==1.64.1` -> `==1.65.0`. Python lockfiles were regenerated
with current compatible transitive versions. No GitHub Actions, uv, zizmor,
or workflow pins moved in this round. Full changelog review:
[SDK v1.65.0 feature evaluation](research/sdk-v1.65.0-feature-evaluation.md).

## 2026-11-29 update (sdk 1.64.1, uv 0.13.10, zizmor 1.33.1, codeql v4.39.5)

sdk/tools `==1.63.1` -> `==1.64.1`, uv `==0.13.9` -> `==0.13.10`,
zizmor `1.32.0` -> `1.33.1`, codeql-action v4.39.4 -> v4.39.5,
anchore/sbom-action v0.24.3 -> v0.24.4 where used. Python lockfiles were
regenerated with current transitive versions. Repo-specific updates: packaging 26.3 -> 26.4.
Full changelog review:
[SDK v1.64.1 feature evaluation](research/sdk-v1.64.1-feature-evaluation.md).


Run `uv run python scripts/check_dependency_updates.py --markdown report.md`
to review direct and locked PyPI dependencies, the uv pin, GitHub Actions
and `uvx` pins, Docker ARGs and base tags, workflow `git clone --branch`
pins, and Python minor versions.

`BASE_IMAGE` is compared with the latest supported Ubuntu LTS tag. Its sha256
digest is also reported for manual review against the current Docker Hub tag.
The `OPENEMS_COMMIT` and `KICAD_RFSIM_COMMIT` Docker ARGs are compared with
their upstream default branch heads. The solver `NGSPICE_VERSION` and
`CALCULIX_CCX_VERSION` Docker ARGs are `docker-deb` targets compared with
the versions published in Debian unstable (sid) via `sources.debian.org` —
the Dockerfile fetches the sid `.debs` from a permanent snapshot.debian.org
archive URL and verifies them against the matching `*_DEB_SHA256` pins
(sid is never added to `sources.list`; their `Depends` resolve from
resolute). When the weekly report flags a newer sid upload, refresh the
version, the snapshot URL, and the sha256 together. Workflow `git clone --branch` pins
(currently the CISOfy/lynis checkout in `container-audit.yml`) are compared
with the upstream repo's highest semver tag. The `sim-tools-em` source build
is optional and remains separate from the published `sim-tools` image.

The scheduled workflow writes reports to the runner's temporary directory,
adds the run URL to the Markdown summary, and leaves the report issue open
while any dependency lookup is unknown.

Deferrals belong in `scripts/dependency_update_deferrals.json`. Each entry is
scoped to a surface, dependency, exact latest value, reason, and review date.
Remove or renew a deferral after review; expired deferrals do not suppress
update candidates.

## Update history


### 2026-11-14 — sdk 1.62.0, mcp 2.x, openEMS master pin

Full changelog review: [SDK v1.62.0 feature evaluation](research/sdk-v1.62.0-feature-evaluation.md).

| Component | From -> To | Decision |
| --- | --- | --- |
| `openhands-sdk` / `openhands-tools` (sdk-check group) | 1.59.0 -> 1.62.0 | Adopted. Upstream range v1.59.0..v1.62.0 reviewed release by release; `mcp>=2` is forced via `fastmcp-slim[client]`. |
| `mcp` | >=1.29,<2 -> >=2 | Adopted. `mcp_server.py` migrated to the mcp 2.x lowlevel API; jsonschema shim restores dropped request-layer validation. The old mcp<2 deferral is consumed. |
| `jsonschema` | new | Adopted. Restores MCP tool input validation under mcp 2.x; PyPI direct deps are auto-covered by the checker. |
| `OPENEMS_COMMIT` | 92b8252 -> e4cd015 | Adopted. Master restores `Write2XML()`'s `TimeStepFactor`; `LEtype` behavior for KiCad-rfsim unchanged. |
| uv | 0.13.6 -> 0.13.8 | Adopted. `ARG UV_VERSION`, OCI label, `required-version` and setup-uv refs updated. |
| ruff | 0.17.3 -> 0.17.5 | Adopted. |
| zizmor wheel | 1.31.1 -> 1.32.0 | Adopted. sha256-verified wheel pin updated. |
| trivy | 0.76.1 -> 0.76.2 | Adopted. Warm pin + `version:` inputs updated. |
| Actions pins | various | harden-runner v2.22.4, docker/login-action v4.8.0, codeql-action v4.39.3 — shared EXPECTED refreshed. |
| `npm-bundled-undici` swap | deferred | Checker flags the swap removable (latest npm vendors the fix), but it patches the emsdk stage's bundled npm; stays until the emsdk stage rebases. |
| Python 3.15 | deferred | fastuuid 0.14.0 still lacks cp315 wheels; deferral carried forward. |

### 2026-11-22 — emsdk 7.0.1

Emscripten SDK `6.0.13` -> `7.0.1` (`FROM` tag + digest re-pinned).
Upstream changelog 6.0.13..7.0.1 reviewed: JS tools rebundled with
rolldown, embind link-time invokers, `struct_info.json` cDefines exposed
as const JS symbols, zlib port 1.3.2 -> 1.4, Safari pthreads
`emscripten_get_now` fix, JSPI minimum-browser defaults — no removal
that touches the mruby/c WASM leg or the bundled-node runner.

Vendored-toolchain re-scan (Trivy 0.76.2, CRITICAL/HIGH,
`emscripten/emsdk:7.0.1` scanned directly): the vendored tsgo binary is
still built with Go 1.26.4 (all stdlib/x/text waivers carry over), the
google-closure-compiler jar still shades guava 33.4.6-jre
(CVE-2026-102554 waiver carries over), and the bundled npm 11.17.0 tree
still ships brace-expansion 5.0.6, tar 7.5.16 (CRITICAL), ip-address,
picomatch and undici 6.26.0 — so every existing `.trivyignore` waiver
stays, and the undici 6.29.1 in-place swap remains required. Vendored
`vite` is 8.3.5 in the new stage — already the CVE-2026-112942 fix
version — so the `npm --prefix ... vite@8.3.5` forced-install RUN was
dropped (same outcome as dashboard-agent's emsdk 7.0.0 re-scan).

### 2026-10-29 — sdk 1.59.0, uv 0.13.6, openEMS/kicad-rfsim pins

Full changelog review: [SDK v1.59.0 feature evaluation](research/sdk-v1.59.0-feature-evaluation.md).

| Component | From -> To | Decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | `==1.55.1` -> `==1.59.0` | Adopted; see research doc. |
| uv | `==0.13.13` -> `==0.13.6` | Adopted. |
| pytest / ruff | `9.1.1` -> `9.2.0`, `0.17.0` -> `0.17.3` (lock) | Adopted. |
| trivy | `v0.76.2` -> `v0.76.1` | Adopted. |
| codeql-action / harden-runner / setup-uv / login-action | v4.39.0->v4.39.1, v2.22.1->v2.22.3, v10.3.0->v10.3.3, v4.6.0->v4.7.0 | Adopted. |
| `OPENEMS_COMMIT` | `8370af8` -> `38da98d` | Adopted; build unchanged. |
| `KICAD_RFSIM_COMMIT` | `efa0ea9` -> `5143601` | Adopted; build unchanged. |
| emsdk base image | `6.0.12` -> `6.0.13` (digest re-pinned) | Adopted. |
| `ubuntu:26.04` base | digest re-pinned | Adopted. |
### 2026-10-18 — sdk 1.55.1, uv 0.13.1, openEMS pin

Full changelog review: [SDK v1.55.1 feature evaluation](research/sdk-v1.55.1-feature-evaluation.md).

| Component | From -> To | Decision |
| --- | --- | --- |
| openhands-sdk / openhands-tools | `==1.54.0` -> `==1.55.1` | Adopted; see research doc. |
| uv | `==0.13.13` -> `==0.13.1` | Adopted. |
| zizmor | `1.30.1` -> `1.31.1` | Adopted. |
| trivy | `v0.75.0` -> `v0.76.0` | Adopted. |
| codeql-action | v4.38.3 -> v4.39.0 | Adopted. |
| `OPENEMS_COMMIT` | `974294b` -> `8370af8` | Adopted; build unchanged. |

### 2026-10-07 — solver sid .deb pins (ngspice 47, CalculiX 2.23)

Full changelog review: [Solver sid-.deb adoption (ngspice 47, CalculiX 2.23)](research/solver-sid-deb-adoption.md).

| Component | From -> To | Decision |
| --- | --- | --- |
| ngspice | resolute apt `45.2+ds-1` -> sid `.deb` `47+ds-1` | Adopted. PSS update, small-signal noise for code models, `.sndprint`/`.sndparam`, VDMOS soft-recovery diode, adc/dac_bridge multi-bit, dc-sweep capacitance, `newcompat.ki`, TSTEP/TSTOP, `pyplot` reviewed; see research doc for adoption/non-adoption notes. |
| calculix-ccx | resolute apt `2.21-1build1` -> sid `.deb` `2.23-1` | Adopted. `*DAMAGE INITIATION`, submodel heat transfer, C3D8I correction, `*REFINE MESH,SMOOTHING ONLY`, composite-shell `*HEAT TRANSFER`, contact in `*CYCLIC SYMMETRY MODEL`, `*EQUATION` node-set first term reviewed; see research doc. |

### 2026-10-07 — sdk 1.54.0

Full changelog review: [SDK v1.54.0 feature evaluation](research/sdk-v1.54.0-feature-evaluation.md).

| Component | From -> To | Decision |
| --- | --- | --- |
| `openhands-sdk` / `openhands-tools` (sdk-check group) | 1.52.0 -> 1.54.0 | Adopted. All 6 upstream PRs reviewed; skills-scan fix adopted implicitly, canvas-extension icon available but not adopted (no canvas extensions), release-CI/docs/test changes not applicable. |
| mcp | deferred at <2 | openhands-sdk 1.54.0 still requires `fastmcp<4` -> `mcp<2`; deferral reason refreshed to cite 1.54.0. |

### 2026-10-05 — sdk 1.52.0

Full changelog review: [SDK v1.52.0 feature evaluation](research/sdk-v1.52.0-feature-evaluation.md).

| Component | From -> To | Decision |
| --- | --- | --- |
| `openhands-sdk` / `openhands-tools` (sdk-check group) | 1.51.0 -> 1.52.0 | Adopted. All 19 upstream commits reviewed; fixes adopted implicitly, agent-server/TS-client changes not applicable. |
| mcp | deferred at <2 | openhands-sdk 1.52.0 still requires `fastmcp<4` -> `mcp<2`; deferral reason refreshed to cite 1.52.0. |

### 2026-10-04 — GitHub Actions latest state, Python 3.14, 3.15 canary

| Component | From -> To | Decision |
| --- | --- | --- |
| uv | 0.12.22 -> 0.13.0 | Adopted. `required-version`, `ARG UV_VERSION`, `UV_DIGEST`, `sim.uv.version` OCI label, tests, README updated. |
| Python pins | 3.12 -> 3.14 | Adopted. Image `uv python install`/`python3.x` paths, `.python-version`, scalar workflow pins, and a new ci.yml matrix leg. |
| Python 3.15 | - -> canary leg | Adopted as experimental matrix leg (step-level `continue-on-error` + `::warning::` report). Deferred as default (now recorded for every `python-version` surface via a `*` deferral): `openhands-sdk` -> `litellm` -> `fastuuid==0.14.0` ships only an sdist whose bundled PyO3 fails to build on 3.15 (`uv sync` fails at maturin, verified 2026-10-12); `pydantic-core>=2.50` ships cp315 wheels, so fastuuid is the sole blocker. The leg detects when a 3.15-capable fastuuid lands. |

### 2026-10-03 — sdk 1.51.0, uv 0.12.22, openEMS pin

Full changelog review: [SDK v1.51.0 feature evaluation](research/sdk-v1.51.0-feature-evaluation.md).

| Component | From -> To | Decision |
| --- | --- | --- |
| `openhands-sdk` / `openhands-tools` (sdk-check group) | 1.50.1 -> 1.51.0 | Adopted. All 18 upstream commits reviewed; fixes adopted implicitly, agent-profiles `tools:` contract already matches plugin frontmatter. |
| uv | 0.12.21 -> 0.12.22 | Adopted. `required-version`, `ARG UV_VERSION`, `UV_DIGEST` (multi-arch index digest), `sim.uv.version` OCI label, tests, README, AGENTS updated. |
| `OPENEMS_COMMIT` | 89c21b8 -> 81f32e0 | Adopted. One super-repo commit bumping CSXCAD (numpy-scalar material values) and openEMS (DebyeMaterial fix, memory free, example). Build unchanged. |
| `OPENEMS_COMMIT` | 81f32e0 -> 974294b | Adopted. Two super-repo commits: submodule refresh + `release: v0.37.0` tag. Build unchanged. |
| anchore/sbom-action | already v0.24.3 | No change; pinned at the v0.24.3 commit SHA already. |
| `KICAD_RFSIM_COMMIT` | already at HEAD | No change; pin equals upstream `main`. |
| ruff | already 0.16.10 | Already resolved at 0.16.10 in `uv.lock`; no new diagnostics. |
| `uv.lock` transitive drift | ~25 entries | All within existing specifiers (cyclopts 5.1.1, openapi-pydantic 0.6.0, pyjwt 2.15.1, litellm 1.103.2, etc.). |
| mcp | deferred at <2 | openhands-sdk 1.51.0 still requires `fastmcp<4` -> `mcp<2`; deferral refreshed to `latest: 2.3.0`. |
| Python 3.14 | deferred | Unchanged; SDK support unconfirmed. |

Publish-owned locks (`docker/image-digests.json`,
`plugins/sim/tools-image.json`) intentionally keep recorded image contents
until the next image publish — they are not hand-edited.
