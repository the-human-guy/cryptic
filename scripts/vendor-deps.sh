#!/usr/bin/env bash
# Download pinned third-party browser dependencies into ./vendor.
# Tarballs come from the npm registry and are verified against the registry's
# published sha512 integrity hash before anything is extracted.
#
# Usage: bash ./scripts/vendor-deps.sh
set -euo pipefail

cd "$(dirname "$0")/.."
VENDOR_DIR=./vendor
TMP_DIR=$(mktemp -d)
trap 'rm -rf "$TMP_DIR"' EXIT

# package@version  file-inside-package  destination
DEPS=(
  "react@18.3.1 umd/react.production.min.js react.production.min.js"
  "react-dom@18.3.1 umd/react-dom.production.min.js react-dom.production.min.js"
  "@babel/standalone@7.29.17 babel.min.js babel.min.js"
  "openpgp@6.3.3 dist/openpgp.min.js openpgp.min.js"
)

mkdir -p "$VENDOR_DIR"

for dep in "${DEPS[@]}"; do
  read -r spec file dest <<<"$dep"
  name=${spec%@*}
  version=${spec##*@}
  meta=$(curl -fsSL "https://registry.npmjs.org/${name}/${version}")
  tarball=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["dist"]["tarball"])' <<<"$meta")
  integrity=$(python3 -c 'import json,sys;print(json.load(sys.stdin)["dist"]["integrity"])' <<<"$meta")

  out="$TMP_DIR/pkg.tgz"
  curl -fsSL "$tarball" -o "$out"
  actual="sha512-$(openssl dgst -sha512 -binary "$out" | base64 -w0)"
  if [[ "$actual" != "$integrity" ]]; then
    echo "Integrity mismatch for $spec" >&2
    exit 1
  fi

  rm -rf "$TMP_DIR/package"
  tar -xzf "$out" -C "$TMP_DIR" "package/$file"
  cp "$TMP_DIR/package/$file" "$VENDOR_DIR/$dest"
  echo "$spec -> $VENDOR_DIR/$dest"
done

# classless.css is not published on npm; vendor/classless*.css are a snapshot of
# https://classless.de from Dec 2024, kept in git (font @imports of unused themes
# are commented out to avoid needless third-party requests).
