# Image for the persistent format-hook container (see `fmt_up`/`fmt_down` in the Makefile
# and `.test/fmt-hook.sh`). Built once, then reused by a long-running container so the
# Claude Code PostToolUse hook can `docker exec` into it instantly on every edit.
#
# Tools are pinned static binaries, not uv/pip/cargo toolchains, to keep the image small
# and the build fast/cacheable (same pattern as the `actionlint` download in `packages_lint`).
FROM ubuntu:26.04

# Defaults match the Makefile's RUFF_VERSION/SHFMT_VERSION/TAPLO_VERSION `?=` values, so a
# standalone `docker build` (or `fmt_up` invoked without the Makefile) still works. `make
# lint_fmt_image` and `fmt_up` both pass the Makefile's current values explicitly, which
# override these -- the Makefile is the authoritative pin, this is just a fallback.
ARG TARGETARCH
ARG RUFF_VERSION=0.17.8
ARG SHFMT_VERSION=3.10.0
ARG TAPLO_VERSION=0.9.3

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN set -eu; \
    case "$TARGETARCH" in \
      amd64) rust_arch=x86_64; taplo_arch=x86_64; shfmt_arch=amd64 ;; \
      arm64) rust_arch=aarch64; taplo_arch=aarch64; shfmt_arch=arm64 ;; \
      *) echo "unsupported TARGETARCH: $TARGETARCH" >&2; exit 1 ;; \
    esac; \
    tmp=$(mktemp -d); cd "$tmp"; \
    curl -fsSL -o ruff.tar.gz \
      "https://github.com/astral-sh/ruff/releases/download/${RUFF_VERSION}/ruff-${rust_arch}-unknown-linux-gnu.tar.gz"; \
    tar -xzf ruff.tar.gz; \
    install -m 0755 "ruff-${rust_arch}-unknown-linux-gnu/ruff" /usr/local/bin/ruff; \
    curl -fsSL -o shfmt \
      "https://github.com/mvdan/sh/releases/download/v${SHFMT_VERSION}/shfmt_v${SHFMT_VERSION}_linux_${shfmt_arch}"; \
    install -m 0755 shfmt /usr/local/bin/shfmt; \
    curl -fsSL -o taplo.gz \
      "https://github.com/tamasfe/taplo/releases/download/${TAPLO_VERSION}/taplo-linux-${taplo_arch}.gz"; \
    gunzip taplo.gz; \
    install -m 0755 taplo /usr/local/bin/taplo; \
    cd /; rm -rf "$tmp"

# No CMD: `fmt_up` supplies `sleep infinity` for the long-running container;
# `lint_fmt_image` runs `--version` one-shots against this same image.
