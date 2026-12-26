# Third-Party Notices

`simulation-agent` is licensed under the BSD 3-Clause License (see
`LICENSE`). The `sim-tools` image and the development environment install
or invoke the components below. All are unmodified executables or
subprocesses; none is import-linked into `sim` (ADR-0001: subprocess-only
solvers).

| Component | Version pin | License | Use |
|---|---|---|---|
| Ubuntu 26.04 (Resolute) | `ubuntu:26.04@sha256:da6fc2be…` | various | Base image |
| uv | `ghcr.io/astral-sh/uv:0.14.0` | Apache-2.0 / MIT | Python and package manager |
| CPython | 3.12.x via uv / system | PSF-2.0 | Runtime |
| ngspice | Debian sid `ngspice_47+ds-1_amd64.deb`, sha256 `fe4e9efa5990cb233addd67cea8f7c919791302bd499613c5ecdb08c67a94a32` | BSD-3-Clause | SPICE analysis (`.meas` batch runs) |
| mruby | 4.1.1 release tarball with bundled Prism, sha256-verified at build (`MRUBY_VERSION`/`MRUBY_SHA256`; provides `mrbc`) | MIT | mruby/c bytecode compiler |
| mruby/c | master `2dec4802b09be1fc12f388d3c9267ffd9dc6c404` tarball, sha256-verified at build (`MRUBYC_REF`/`MRUBYC_SHA256`; release4.0.0 predates the emscripten HAL) | BSD-3-Clause | mruby/c WASM VM runtime |
| Emscripten SDK | `emscripten/emsdk:7.0.3@sha256:703408bd4840c3e2be1a774b7887bd2f70371e4be59c797a3de04e5e09144a11` | MIT / UIUC | WASM build of the mruby/c VM |
| CalculiX (`calculix-ccx`) | Debian sid `calculix-ccx_2.23-1_amd64.deb`, sha256 `709b2d994699168f2754bd16117d51cef3241e268a7dfab185b8f78c98bd02aa` | GPL-2.0 | FEM solver subprocess |
| openEMS + CSXCAD | commit `3970d929800e02fe016b37523a43a4e42a2309d5` | GPL-3.0 | Optional FDTD EM field solver |
| KiCad-rfsim | commit `5143601169b81980f046620fad4b1c74815c586a` | GPL-3.0 | Optional RF/microstrip modelling |
| undici | 6.29.2 (in-place swap of the emsdk-bundled npm copy, `UNDICI_VERSION`/`UNDICI_SHA256`) | MIT | Patched-out npm vulnerability payload |
| cross-spawn | 7.1.2 (in-place swap of the emsdk-vendored copy, `CROSS_SPAWN_VERSION`/`CROSS_SPAWN_SHA256`) | MIT | Patched-out emsdk vulnerability payload (CVE-2026-137199) |
| tar | 7.5.24 (in-place swap of npm copies, `TAR_VERSION`/`TAR_SHA256`) | BlueOak-1.0.0 | Patches npm copies in emsdk |
| http-cache-semantics | 4.3.0 (in-place swap of npm copies, `HTTP_CACHE_SEMANTICS_VERSION`/`HTTP_CACHE_SEMANTICS_SHA256`) | BSD-2-Clause | Patches npm copies in emsdk |
| ws | 8.23.4 (in-place swap of the emsdk-vendored copy, `WS_VERSION`/`WS_SHA256`) | MIT | Patches Emscripten's bundled runtime |
| vite | 8.3.8 (in-place swap of the emsdk-vendored copy, `VITE_VERSION`/`VITE_SHA256`) | MIT | Patched-out emsdk vulnerability payload (CVE-2026-140097) |
| rolldown | 1.2.19 with `@rolldown/binding-linux-x64-gnu` 1.2.19 (in-place swap, `ROLLDOWN_VERSION`/`ROLLDOWN_SHA256`/`ROLLDOWN_BINDING_SHA256`) | MIT | Required by the patched vite closure |
| pydantic | `>=2` via `uv.lock` | MIT | Contract models |
| mcp | `>=2` via `uv.lock` | MIT | MCP server |
| jsonschema | `>=4` via `uv.lock` | MIT | MCP tool-input validation |
| openhands-sdk / openhands-tools | `1.73.1` (sdk-check group) | MIT | Plugin-load verification |
| coverage | `7.18.0` (dev group) | Apache-2.0 | Test coverage measurement |
| pytest-cov | `7.1.0` (dev group) | MIT | Pytest coverage integration |

Ubuntu package versions above are those measured in the 2026-10-04 image
rebuild (recorded in `docker/image-digests.json`); packages resolve from
the repositories for the digest-pinned Ubuntu 26.04 base. The solvers
come from the Debian unstable pool via snapshot.debian.org — their
`Depends` resolve from resolute and sid is never added to
`sources.list` — because the sid uploads track upstream releases ahead
of the Ubuntu cycle (resolute carries ngspice 45.2 / calculix-ccx 2.21).
Resolute is still used as the base because Debian Trixie has no
`calculix-ccx` installation candidate.

Sources: openEMS <https://github.com/thliebig/openEMS-Project>; KiCad-rfsim
<https://github.com/NBalciunas/kicad-rfsim>; ngspice
<https://ngspice.sourceforge.io>; CalculiX <https://www.calculix.de>. GPL
sources for Ubuntu packages are available from the Ubuntu archive
(`apt-get source <package>`); solver sources from the Debian archive
(`apt-get source ngspice` / `apt-get source calculix-ccx`, or the
snapshot package pages) and provenance is recorded in
`/usr/share/doc/solvers/SOURCE`; the openEMS build records its pinned
commit in the Dockerfile (`OPENEMS_COMMIT`).

## Workflow security lint tools

- zizmor 1.33.1: MIT; downloaded as the pinned PyPI wheel by workflow lint and
  run unmodified against `.github/workflows`.
- actionlint 1.7.12: MIT; downloaded as the pinned release tarball by workflow
  lint and run unmodified against `.github/workflows`.
