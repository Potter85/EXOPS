#!/bin/sh
# Build an architecture-independent local Debian package without root.
set -eu
root=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=${1:-"$root/dist"}
mkdir -p "$out"
out=$(CDPATH= cd -- "$out" && pwd)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT HUP INT TERM
mkdir -p "$stage/DEBIAN" "$stage/usr/bin" "$stage/usr/share/exops/web" "$stage/usr/share/exops/scripts" "$stage/usr/share/applications" "$stage/usr/share/icons/hicolor/scalable/apps" "$stage/usr/share/doc/exops"
cat > "$stage/DEBIAN/control" <<'EOF'
Package: exops
Version: 0.4.7~preview5
Section: games
Priority: optional
Architecture: all
Maintainer: EXOPS contributors <noreply@invalid.example>
Depends: python3 (>= 3.10), ca-certificates, xdg-utils, poppler-utils
Recommends: zenity
Description: Local flight simulation operations center
 EXOPS offers a local dashboard, ACARS and VATSIM flight following.
 For flight simulation only. Optional AI dependencies are not bundled.
EOF
install -m 755 "$root/packaging/exops-launch.py" "$stage/usr/bin/exops"
ln -s /usr/bin/exops "$stage/usr/share/exops/exops"
install -m 644 "$root"/exops.py "$root"/webops.py "$root"/telemetry.py "$root"/ops_watch.py "$root"/ofp_cache.py "$root"/ai_bridge.mjs "$stage/usr/share/exops/"
install -m 755 "$root"/setup-ai.sh "$root"/install-web-service.sh "$stage/usr/share/exops/"
install -m 644 "$root"/scripts/prepare-ai-lock.mjs "$stage/usr/share/exops/scripts/"
install -m 644 "$root"/web/* "$stage/usr/share/exops/web/"
install -m 644 "$root/packaging/exops.desktop" "$stage/usr/share/applications/exops.desktop"
install -m 644 "$root/packaging/exops.svg" "$stage/usr/share/icons/hicolor/scalable/apps/exops.svg"
install -m 644 "$root"/README.md "$root"/DEPENDENCIES.md "$root"/THIRD_PARTY_NOTICES.md "$root"/CHANGELOG.md "$stage/usr/share/doc/exops/"
install -m 644 "$root/LICENSE" "$stage/usr/share/doc/exops/copyright"
dpkg-deb --root-owner-group --build "$stage" "$out/exops_0.4.7~preview5_all.deb"
