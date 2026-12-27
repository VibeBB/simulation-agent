ARG BASE_IMAGE=docker.io/library/ubuntu:26.04@sha256:a8417def3fc37c2d8cf513fe69ef871d415a45a27847779fae461c5047710edd
ARG UV_VERSION=0.14.0
ARG UV_DIGEST=sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f
# ngspice and calculix-ccx track Debian unstable (sid) instead of the
# resolute apt pins so the image ships the newest solver releases; the
# .debs are fetched from the permanent snapshot.debian.org archive and
# verified before install. Their Depends resolve from resolute.
ARG NGSPICE_VERSION=47+ds-1
ARG NGSPICE_DEB_URL=https://snapshot.debian.org/archive/debian/20261007T000000Z/pool/main/n/ngspice/ngspice_47+ds-1_amd64.deb
ARG NGSPICE_DEB_SHA256=fe4e9efa5990cb233addd67cea8f7c919791302bd499613c5ecdb08c67a94a32
ARG CALCULIX_CCX_VERSION=2.23-1
ARG CALCULIX_CCX_DEB_URL=https://snapshot.debian.org/archive/debian/20261007T000000Z/pool/main/c/calculix-ccx/calculix-ccx_2.23-1_amd64.deb
ARG CALCULIX_CCX_DEB_SHA256=709b2d994699168f2754bd16117d51cef3241e268a7dfab185b8f78c98bd02aa

FROM ghcr.io/astral-sh/uv:${UV_VERSION}@${UV_DIGEST} AS uv

# Emscripten SDK stage: the mruby/c WASM leg runs UX .rb sources through
# the mruby/c VM under Node — the same toolchain dashboard-agent uses.
FROM emscripten/emsdk:7.0.5@sha256:b65cf3fb6a6737d45401458342164e1e5a1f20b5917bc4dc6c445bae6a0f10c1 AS emscripten

# mruby/mrubyc build stage: mrbc compiles UX .rb sources into bytecode
# linked into the mruby/c WASM VM. Same pins as firmware-agent
# (mruby 4.1.1, mrubyc master for the emscripten HAL).
FROM ${BASE_IMAGE} AS mruby

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG MRUBY_VERSION=4.1.1
ARG MRUBY_SHA256=6cda5e4653568443f92006a0e46febd746098bd789ebac1feafa2498b953f299
ARG MRUBYC_REF=2dec4802b09be1fc12f388d3c9267ffd9dc6c404
ARG MRUBYC_SHA256=0860de6a2b4e8adf682e14f3e0f1df7114abdb8749be23ea39cf0133f5b16b84

COPY --chmod=0755 docker/apt-sources-fallback /usr/local/bin/
RUN apt-sources-fallback \
        bison \
        build-essential \
        ca-certificates \
        curl \
        ruby \
    && rm -rf /var/lib/apt/lists/*

RUN curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/mruby.tar.gz \
        "https://github.com/mruby/mruby/releases/download/${MRUBY_VERSION}/mruby-${MRUBY_VERSION}.tar.gz" \
    && echo "${MRUBY_SHA256}  /tmp/mruby.tar.gz" | sha256sum --check \
    && mkdir -p /opt/mruby-src /opt/mruby/bin \
    && tar -xzf /tmp/mruby.tar.gz -C /opt/mruby-src --strip-components=1 \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/mrubyc.tar.gz \
        "https://github.com/mrubyc/mrubyc/archive/${MRUBYC_REF}.tar.gz" \
    && echo "${MRUBYC_SHA256}  /tmp/mrubyc.tar.gz" | sha256sum --check \
    && mkdir -p /opt/mrubyc \
    && tar -xzf /tmp/mrubyc.tar.gz -C /opt/mrubyc --strip-components=1 \
    && rm /tmp/mruby.tar.gz /tmp/mrubyc.tar.gz

WORKDIR /opt/mruby-src
RUN ruby ./minirake -j"$(nproc)" && cp build/host/bin/mrbc /opt/mruby/bin/mrbc \
    && PATH=/opt/mruby/bin:$PATH CFLAGS="-DMRBC_SUPPORT_OP_EXT=1" make -C /opt/mrubyc

FROM ${BASE_IMAGE} AS sim-tools

ARG DEBIAN_FRONTEND=noninteractive
ARG IMAGE_REVISION=unknown
# Re-declare the global solver pins so the install layer can use them.
ARG UV_VERSION
ARG NGSPICE_VERSION
ARG NGSPICE_DEB_URL
ARG NGSPICE_DEB_SHA256
ARG CALCULIX_CCX_VERSION
ARG CALCULIX_CCX_DEB_URL
ARG CALCULIX_CCX_DEB_SHA256
# npm bundled with the emsdk stage's node 24.19.0 vendors undici < 6.29.1
# (CVE-2026-109383, CVE-2026-109869, CVE-2026-87018); patched in place
# below from a sha256-verified registry tarball (latest npm 12.2.2 now
# vendors the fix, but the pinned emsdk stage still bundles the old npm,
# so the swap stays until the stage rebases).
ARG UNDICI_VERSION=6.29.2
# sha256 of https://registry.npmjs.org/undici/-/undici-6.29.2.tgz
ARG UNDICI_SHA256=34fa0efc6d579df3d7519bdcd17ada0d9f5dfe5f655b76481a2bd5c9e43e76fb
# Emscripten tooling in the emsdk stage vendors cross-spawn 7.0.6
# (CVE-2026-137199); patched in place below from a sha256-verified registry
# tarball until the emsdk stage rebases onto a fixed version.
ARG CROSS_SPAWN_VERSION=7.1.2
# sha256 of https://registry.npmjs.org/cross-spawn/-/cross-spawn-7.1.2.tgz
ARG CROSS_SPAWN_SHA256=0410553aef3843250cad63603c4d808217ac1ed9f16381879b8617696f64c101
# npm's vendored tar 7.x line remains ABI/API-compatible with the npm trees
# here; tar 8 removes the callback/Node-stream API npm and pacote use.
ARG TAR_VERSION=7.5.24
# sha256 of https://registry.npmjs.org/tar/-/tar-7.5.24.tgz
ARG TAR_SHA256=c6720e7bb10839d1bc01261741b12ec0e5f46d16f15f5e5691ce6bae561d85f6
ARG HTTP_CACHE_SEMANTICS_VERSION=4.3.0
# sha256 of https://registry.npmjs.org/http-cache-semantics/-/http-cache-semantics-4.3.0.tgz
ARG HTTP_CACHE_SEMANTICS_SHA256=d75e1e6a11587954da5e2f0e2b5c4b397a16d28cc2f7bdf64e9027fc2fe593ee
ARG WS_VERSION=8.23.4
ARG WS_SHA256=59990f8b4b3109a7ad3ce00796bf5bfc59a87e2897e9d104b799e0517339ac76
# The emsdk stage still vendors vite 8.3.5 (CVE-2026-140097). Patch vite and
# the rolldown package/binding it requires in place from sha256-verified
# registry tarballs until the emsdk stage rebases.
ARG VITE_VERSION=8.3.8
ARG VITE_SHA256=96b14ea41f889b70b1ccf74dd5861e365816fce8632c5073ce8d70c90509738b
ARG ROLLDOWN_VERSION=1.2.19
ARG ROLLDOWN_SHA256=f9a8f5065c938c361c9cc5cabc8da4e378fdd13d36bd63c56892a0fa2da9d43c
ARG ROLLDOWN_BINDING_SHA256=0e190f8d423a92ec707b65712372556f6740db159491e2df1da89d012f71d83e

# Fail the build when the left side of a verification pipe (curl|sha256sum)
# breaks instead of silently passing the right side (hadolint DL4006).
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ENV DEBIAN_FRONTEND=${DEBIAN_FRONTEND} \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python \
    PATH=/opt/simulation-agent/.venv/bin:/opt/uv-python/bin:/opt/mruby/bin:/opt/emsdk:/opt/emsdk/upstream/emscripten:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    PYTHONPYCACHEPREFIX=/tmp/sim-pycache \
    SIM_MRUBYC_DIR=/opt/mrubyc \
    EMSDK=/opt/emsdk \
    SIM_REQUIRED_TOOLS=ngspice,ccx

LABEL org.opencontainers.image.source="https://github.com/VibeBB/simulation-agent" \
      org.opencontainers.image.licenses="BSD-3-Clause" \
      org.opencontainers.image.revision="${IMAGE_REVISION}" \
      sim.uv.version="${UV_VERSION}" \
      sim.ngspice.version="${NGSPICE_VERSION}" \
      sim.calculix-ccx.version="${CALCULIX_CCX_VERSION}"

COPY --from=uv /uv /uvx /usr/local/bin/
COPY --from=emscripten /emsdk /opt/emsdk
COPY --from=mruby /opt/mruby /opt/mruby
COPY --from=mruby /opt/mrubyc /opt/mrubyc
COPY --chmod=0755 docker/apt-sources-fallback /usr/local/bin/

# Node for the mruby/c WASM leg: the emsdk stage bundles its own node
# under /opt/emsdk/node/*/bin; link it onto PATH.
RUN ln -sf /opt/emsdk/node/*/bin/node /usr/local/bin/node \
    && ln -sf /opt/emsdk/node/*/bin/npm /usr/local/bin/npm \
    && node --version && emcc --version | head -1 && mrbc -h 2>&1 | head -1 || true

# archive.ubuntu.com's port-80 front end has repeated outages (2026-08/09/10);
# apt-sources-fallback swaps the deb822 sources to Canonical's EC2 mirror
# whenever the resolute indexes or package downloads fail to land.
RUN apt-sources-fallback \
        ca-certificates \
        curl \
        python3 \
        python3-venv \
    && rm -rf /var/lib/apt/lists/*

# The pinned emsdk stage vendors vite 8.3.5; the CVE-2026-140097 fixed
# package is patched in place below. Its bundled npm
# still vendors undici < 6.29.1; patched in place via a
# sha256-verified tarball swap — and fail the build if a landed
# version is still vulnerable.
RUN for npm_root in /opt/emsdk/node/*/lib/node_modules/npm/node_modules; do \
        test -d "$npm_root/undici" \
        && curl --fail --location --silent --show-error \
            --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
            --output /tmp/undici.tgz \
            "https://registry.npmjs.org/undici/-/undici-${UNDICI_VERSION}.tgz" \
        && echo "${UNDICI_SHA256}  /tmp/undici.tgz" | sha256sum --check \
        && rm -rf "${npm_root}/undici" \
        && mkdir -p "${npm_root}/undici" \
        && tar -xzf /tmp/undici.tgz -C "${npm_root}/undici" --strip-components=1 \
        && rm -f /tmp/undici.tgz \
        && grep -F "\"version\": \"${UNDICI_VERSION}\"" "${npm_root}/undici/package.json"; \
    done \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/cross-spawn.tgz \
        "https://registry.npmjs.org/cross-spawn/-/cross-spawn-${CROSS_SPAWN_VERSION}.tgz" \
    && echo "${CROSS_SPAWN_SHA256}  /tmp/cross-spawn.tgz" | sha256sum --check \
    && find /opt/emsdk -type d -name cross-spawn > /tmp/cross-spawn.list \
    && test -s /tmp/cross-spawn.list \
    && failed=0 \
    && while IFS= read -r target; do \
        rm -rf "${target}" \
        && mkdir -p "${target}" \
        && tar -xzf /tmp/cross-spawn.tgz -C "${target}" --strip-components=1 \
        && grep -F "\"version\": \"${CROSS_SPAWN_VERSION}\"" "${target}/package.json" \
        || failed=1; \
    done < /tmp/cross-spawn.list \
    && test "${failed}" -eq 0 \
    && rm -f /tmp/cross-spawn.tgz /tmp/cross-spawn.list \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/node-tar.tgz "https://registry.npmjs.org/tar/-/tar-${TAR_VERSION}.tgz" \
    && echo "${TAR_SHA256}  /tmp/node-tar.tgz" | sha256sum --check \
    && find /opt/emsdk -type d -path '*/npm/node_modules/tar' > /tmp/node-tar.list \
    && test -s /tmp/node-tar.list \
    && failed=0 \
    && while IFS= read -r target; do \
        rm -rf "${target}" \
        && mkdir -p "${target}" \
        && tar -xzf /tmp/node-tar.tgz -C "${target}" --strip-components=1 \
        && grep -F "\"version\": \"${TAR_VERSION}\"" "${target}/package.json" \
        || failed=1; \
    done < /tmp/node-tar.list \
    && test "${failed}" -eq 0 \
    && rm -f /tmp/node-tar.tgz /tmp/node-tar.list \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/http-cache-semantics.tgz \
        "https://registry.npmjs.org/http-cache-semantics/-/http-cache-semantics-${HTTP_CACHE_SEMANTICS_VERSION}.tgz" \
    && echo "${HTTP_CACHE_SEMANTICS_SHA256}  /tmp/http-cache-semantics.tgz" | sha256sum --check \
    && find /opt/emsdk -type d -path '*/npm/node_modules/http-cache-semantics' > /tmp/http-cache-semantics.list \
    && test -s /tmp/http-cache-semantics.list \
    && failed=0 \
    && while IFS= read -r target; do \
        rm -rf "${target}" \
        && mkdir -p "${target}" \
        && tar -xzf /tmp/http-cache-semantics.tgz -C "${target}" --strip-components=1 \
        && grep -F "\"version\": \"${HTTP_CACHE_SEMANTICS_VERSION}\"" "${target}/package.json" \
        || failed=1; \
    done < /tmp/http-cache-semantics.list \
    && test "${failed}" -eq 0 \
    && rm -f /tmp/http-cache-semantics.tgz /tmp/http-cache-semantics.list \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/ws.tgz "https://registry.npmjs.org/ws/-/ws-${WS_VERSION}.tgz" \
    && echo "${WS_SHA256}  /tmp/ws.tgz" | sha256sum --check \
    && target=/opt/emsdk/upstream/emscripten/node_modules/ws \
    && test -f "${target}/package.json" \
    && rm -rf "${target}" \
    && mkdir -p "${target}" \
    && tar -xzf /tmp/ws.tgz -C "${target}" --strip-components=1 \
    && grep -F "\"version\": \"${WS_VERSION}\"" "${target}/package.json" \
    && rm -f /tmp/ws.tgz

# vite 8.3.8 carries the CVE-2026-140097 fix and requires rolldown 1.2.19.
# Preserve vite's nested dependency closure (notably its picomatch 4.x copy)
# while replacing the sha256-verified package payloads in the vendored tree.
RUN curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/vite.tgz "https://registry.npmjs.org/vite/-/vite-${VITE_VERSION}.tgz" \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/rolldown.tgz "https://registry.npmjs.org/rolldown/-/rolldown-${ROLLDOWN_VERSION}.tgz" \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/rolldown-binding.tgz "https://registry.npmjs.org/@rolldown/binding-linux-x64-gnu/-/binding-linux-x64-gnu-${ROLLDOWN_VERSION}.tgz" \
    && echo "${VITE_SHA256}  /tmp/vite.tgz" | sha256sum --check \
    && echo "${ROLLDOWN_SHA256}  /tmp/rolldown.tgz" | sha256sum --check \
    && echo "${ROLLDOWN_BINDING_SHA256}  /tmp/rolldown-binding.tgz" | sha256sum --check \
    && root=/opt/emsdk/upstream/emscripten/node_modules \
    && target="${root}/vite" \
    && test -f "${target}/package.json" \
    && if [ -d "${target}/node_modules" ]; then cp -a "${target}/node_modules" /tmp/vite-node_modules; fi \
    && rm -rf "${target}" \
    && mkdir -p "${target}" \
    && tar -xzf /tmp/vite.tgz -C "${target}" --strip-components=1 \
    && if [ -d /tmp/vite-node_modules ]; then mv /tmp/vite-node_modules "${target}/node_modules"; fi \
    && grep -F "\"version\": \"${VITE_VERSION}\"" "${target}/package.json" \
    && target="${root}/rolldown" \
    && test -f "${target}/package.json" \
    && rm -rf "${target}" \
    && mkdir -p "${target}" \
    && tar -xzf /tmp/rolldown.tgz -C "${target}" --strip-components=1 \
    && grep -F "\"version\": \"${ROLLDOWN_VERSION}\"" "${target}/package.json" \
    && target="${root}/@rolldown/binding-linux-x64-gnu" \
    && test -f "${target}/package.json" \
    && rm -rf "${target}" \
    && mkdir -p "${target}" \
    && tar -xzf /tmp/rolldown-binding.tgz -C "${target}" --strip-components=1 \
    && grep -F "\"version\": \"${ROLLDOWN_VERSION}\"" "${target}/package.json" \
    && rm -f /tmp/vite.tgz /tmp/rolldown.tgz /tmp/rolldown-binding.tgz

# Solvers (GPL; run as unmodified subprocesses) from the checksum-pinned
# Debian sid .debs: the sid pins reach ngspice 47 and CalculiX 2.23 while
# the resolute apt channel is at ngspice 45.2 / calculix-ccx 2.21.
RUN curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/ngspice.deb \
        "${NGSPICE_DEB_URL}" \
    && curl --fail --location --silent --show-error \
        --retry 8 --retry-delay 20 --retry-max-time 600 --retry-all-errors \
        --output /tmp/calculix-ccx.deb \
        "${CALCULIX_CCX_DEB_URL}" \
    && echo "${NGSPICE_DEB_SHA256}  /tmp/ngspice.deb" | sha256sum --check \
    && echo "${CALCULIX_CCX_DEB_SHA256}  /tmp/calculix-ccx.deb" | sha256sum --check \
    && apt-sources-fallback /tmp/ngspice.deb /tmp/calculix-ccx.deb \
    # Apply every Debian/Ubuntu security fix published after the pinned
    # base digest so the publish Trivy gate cannot trip on fixable
    # findings (apt always pulls the latest published fix).
    && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update \
    && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/* /tmp/ngspice.deb /tmp/calculix-ccx.deb \
    && mkdir -p /usr/share/doc/solvers \
    && printf '%s\n' \
        "source=Debian unstable pool via snapshot.debian.org" \
        "ngspice=${NGSPICE_VERSION} sha256=${NGSPICE_DEB_SHA256}" \
        "calculix-ccx=${CALCULIX_CCX_VERSION} sha256=${CALCULIX_CCX_DEB_SHA256}" \
        > /usr/share/doc/solvers/SOURCE \
    && (ngspice --version || true) 2>&1 | head -1 \
    && (ccx -v || true) 2>&1 | head -2

WORKDIR /opt/simulation-agent
COPY pyproject.toml uv.lock README.md LICENSE /opt/simulation-agent/
COPY src /opt/simulation-agent/src
COPY plugins/sim /opt/simulation-agent/plugins/sim
COPY examples /opt/simulation-agent/examples

# The uv-managed CPython bundles pip with vendored copies of urllib3,
# msgpack, and setuptools that nothing in the image invokes — dependencies
# install via uv and the entrypoint venv is pip-less — so strip the payload
# instead of shipping unused vulnerable vendored packages.
RUN uv python install 3.14 \
    && uv sync --frozen --no-dev --no-group sdk-check --python 3.12 \
    && rm -rf /opt/uv-python/bin/pip* \
              /opt/uv-python/cpython-*/bin/pip* \
              /opt/uv-python/cpython-*/lib/python3.*/site-packages/pip \
              /opt/uv-python/cpython-*/lib/python3.*/site-packages/pip-*.dist-info \
              /opt/uv-python/cpython-*/lib/python3.*/ensurepip \
              /root/.cache/uv \
    && SIM_REQUIRED_TOOLS=ngspice,ccx python -m sim doctor --strict

# Tighten the login.defs umask to 027 (Lynis AUTH-9328): the image has no
# interactive users, so files created at runtime stay group-readable only.
RUN printf 'UMASK 027\n' >> /etc/login.defs

RUN if ! getent group sim >/dev/null; then groupadd --system sim; fi \
    && useradd --system --uid 10001 --gid sim --create-home --shell /usr/sbin/nologin sim \
    && chown -R sim:sim /opt/simulation-agent

WORKDIR /workspace

# Refresh apt security fixes after the heavy dependency layers. The publish
# workflow passes a per-run cache buster so this intentionally cheap layer
# cannot reuse a stale cached apt archive state.
ARG SECURITY_UPDATE_CACHE_BUSTER=local
RUN : "${SECURITY_UPDATE_CACHE_BUSTER}" \
    && for attempt in 1 2 3 4 5; do \
        apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 update \
        && apt-get -o Acquire::Retries=5 -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30 upgrade -y --no-install-recommends \
        && rm -rf /var/lib/apt/lists/* \
        && break; \
        [ "$attempt" = 5 ] && exit 1; \
        echo "::warning::apt security-refresh attempt ${attempt} failed; retrying"; \
        sleep $((attempt * 30)); \
    done

USER sim
ENTRYPOINT ["python", "-m", "sim"]

FROM ${BASE_IMAGE} AS openems-build

ARG DEBIAN_FRONTEND=noninteractive
ARG OPENEMS_COMMIT=22f9a3936d9fd33b5ec325853c59b43bd0eb9ea7

ENV DEBIAN_FRONTEND=${DEBIAN_FRONTEND}

COPY --chmod=0755 docker/apt-sources-fallback /usr/local/bin/

RUN apt-sources-fallback \
        build-essential \
        ca-certificates \
        cmake \
        git \
        libcgal-dev \
        libboost-all-dev \
        libfftw3-dev \
        libhdf5-dev \
        libopenmpi-dev \
        libreadline-dev \
        libtinyxml-dev \
        libvtk9-dev \
        libxml2-dev \
        python3-dev \
        python3-numpy \
        python3-h5py \
        swig \
    && rm -rf /var/lib/apt/lists/*

RUN git clone https://github.com/thliebig/openEMS-Project.git /tmp/openEMS-Project \
    && git -C /tmp/openEMS-Project checkout --detach "${OPENEMS_COMMIT}" \
    && git -C /tmp/openEMS-Project submodule update --init --recursive \
    && cmake -S /tmp/openEMS-Project -B /tmp/openEMS-Project/build \
        -DBUILD_APPCSXCAD=NO \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_PREFIX=/usr/local \
        -DWITH_MPI=OFF \
    && cmake --build /tmp/openEMS-Project/build --parallel 2 \
    && cmake --install /tmp/openEMS-Project/build

RUN apt-sources-fallback \
        cython3 \
        python3-pip \
        python3-setuptools \
    && rm -rf /var/lib/apt/lists/*

RUN CSXCAD_INSTALL_PATH=/usr/local \
    OPENEMS_INSTALL_PATH=/usr/local \
    CSXCAD_NOSCM=1 \
    OPENEMS_NOSCM=1 \
    python3 -m pip install --break-system-packages --no-build-isolation --no-deps \
        --no-cache-dir /tmp/openEMS-Project/CSXCAD/python \
    && CSXCAD_INSTALL_PATH=/usr/local \
        OPENEMS_INSTALL_PATH=/usr/local \
        CSXCAD_NOSCM=1 \
        OPENEMS_NOSCM=1 \
        python3 -m pip install --break-system-packages --no-build-isolation --no-deps \
            --no-cache-dir /tmp/openEMS-Project/openEMS/python

FROM sim-tools AS sim-tools-em

ARG DEBIAN_FRONTEND=noninteractive
ARG KICAD_RFSIM_COMMIT=5143601169b81980f046620fad4b1c74815c586a

USER root

RUN apt-sources-fallback \
        git \
        libboost-program-options1.90.0 \
        libboost-thread1.90.0 \
        libhdf5-310 \
        libtinyxml2.6.2v5 \
        libvtk9.5 \
        python3-numpy \
        python3-h5py \
    && rm -rf /var/lib/apt/lists/*

COPY --from=openems-build /usr/local /usr/local

RUN ldconfig

RUN git init /opt/kicad-rfsim \
    && git -C /opt/kicad-rfsim remote add origin https://github.com/NBalciunas/kicad-rfsim.git \
    && git -C /opt/kicad-rfsim fetch --depth=1 origin "${KICAD_RFSIM_COMMIT}" \
    && git -C /opt/kicad-rfsim checkout --detach FETCH_HEAD

ENV SIM_REQUIRED_TOOLS=ngspice,ccx,openems,kicad_rfsim \
    SIM_OPENEMS_PYTHON=/usr/bin/python3 \
    SIM_RFSIM_RUNNER=/opt/kicad-rfsim/plugins/runner.py

RUN /usr/bin/python3 -c "import CSXCAD, openEMS, numpy, h5py" \
    && python -m sim doctor --strict

USER sim

# CIS Docker DS-0026: the image is a batch CLI, not a long-running service —
# mark the absence of a probe explicitly instead of leaving it undefined.
HEALTHCHECK NONE
