#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
umask 077
usage() {
  echo "Usage: ./setup-ai.sh [--check]"
  echo "Default: install the pinned optional SDK only if absent; otherwise audit it without reinstalling."
}
case "$#:$*" in
  0:) mode=install ;;
  1:--check) mode=check ;;
  1:--help|1:-h) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac
for cmd in node npm git secret-tool xdg-open; do
  command -v "$cmd" >/dev/null || { echo "Missing $cmd. See DEPENDENCIES.md." >&2; exit 1; }
done
node -e 'const [a,b]=process.versions.node.split(".").map(Number);if(a<22||(a===22&&b<12))process.exit(1)' || { echo 'Node.js >=22.12 required (use a supported LTS release).' >&2; exit 1; }
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
base=${XDG_DATA_HOME:-$HOME/.local/share}/exops
dir=$base/siwc-devkit
pin=0a36fefeb913055c8c7a1a29b63d82b96b2e841a
origin=https://github.com/openai/sign-in-with-chatgpt-devkit.git

audit() {
  # Fail closed for high/critical advisories or an unavailable audit service.
  npm audit --audit-level=high --registry=https://registry.npmjs.org/
}

if [ -e "$dir" ] || [ -L "$dir" ]; then
  [ -d "$dir/.git" ] || { echo "Existing SDK path is not a Git checkout; not modifying it." >&2; exit 1; }
  cd "$dir"
  actual=$(git rev-parse HEAD)
  printf 'Installed SDK commit: %s\nExpected SDK commit:  %s\n' "$actual" "$pin"
  [ "$actual" = "$pin" ] || { echo "Unreviewed SDK revision; not changing the existing installation." >&2; exit 1; }
  [ -f packages/local/dist/index.js ] && [ -f package-lock.json ] || { echo "SDK build or lockfile missing; see DEPENDENCIES.md." >&2; exit 1; }
  # Report the installed tree as well as the lockfile; never run npm ci here.
  npm ls --workspace=@siwc/local --include-workspace-root --all >/dev/null
  audit
  echo 'Existing SDK audited. No files or credentials reinstalled.'
  exit 0
fi
[ "$mode" != check ] || { echo 'Optional SDK not installed.' >&2; exit 1; }
mkdir -p "$base"
chmod 700 "$base"
stage=$(mktemp -d "$base/.siwc-setup.XXXXXX")
trap 'rm -rf -- "$stage"' 0
trap 'exit 1' HUP INT TERM
git init -q "$stage/checkout"
cd "$stage/checkout"
git remote add origin "$origin"
git fetch --depth 1 origin "$pin"
git checkout --detach "$pin"
[ "$(git rev-parse HEAD)" = "$pin" ]
[ "$(git hash-object package-lock.json)" = "85cdbc7cb6e3faed7a8c8c9193ec6ff2bedf8c60" ] || { echo 'Unexpected upstream lockfile; refusing to install.' >&2; exit 1; }
node "$root/scripts/prepare-ai-lock.mjs" package-lock.json
# Install only the local SDK and the root build tools, not the Electron examples.
# No install lifecycle scripts; npm ci enforces the reviewed lockfile/integrities.
npm ci --workspace=@siwc/local --include-workspace-root --ignore-scripts --no-audit --registry=https://registry.npmjs.org/
audit
npm run build -w @siwc/local
[ -f packages/local/dist/index.js ]
printf '%s\n' 'EXOPS local installation: package-lock.json updated for undici 7.30.2. Upstream SDK remains under its own licence. Not for redistribution.' > EXOPS-LOCAL-CHANGES.txt
cd "$base"
# Never overwrite a concurrently installed or existing SDK.
mv -T --no-clobber "$stage/checkout" "$dir"
[ ! -e "$stage/checkout" ] || { echo 'Another SDK installation already exists; leaving it untouched.' >&2; exit 1; }
echo 'Optional SDK installed and audited. Run ./exops ai-login.'
