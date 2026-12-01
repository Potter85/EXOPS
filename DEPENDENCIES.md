# Dependencies and updates

## Core (required)

- Python 3.10 or newer, including sqlite3 and the standard library. No PyPI dependencies; pip, a virtual environment and Node.js are not required for ATC, weather, ACARS or the web dashboard.
- Debian: `sudo apt install python3 ca-certificates`. The OFP page-image viewer also requires `poppler-utils` (installed automatically with the Debian package). Git is required for development. A systemd user service is optional.
- X-Plane and external services remain separate. No additional simulator plugin is required.

## AI (optional)

Node.js 22.12 or newer (prefer an actively supported and updated LTS release), npm, git, libsecret-tools, xdg-utils and a working Secret Service keyring. On Debian: `sudo apt install git libsecret-tools xdg-utils ca-certificates`; check the Node and npm versions before installing. Do not run setup as root.

`./setup-ai.sh` installs the official DevKit in the EXOPS XDG data directory only if it is not already present. The upstream commit is pinned to `0a36fefeb913055c8c7a1a29b63d82b96b2e841a`, and its upstream lockfile Git blob is verified. Setup applies a targeted local security update to undici 7.30.2 and uses npm ci to verify package integrity, without installing all Electron example workspaces or running installation lifecycle scripts. The npm audit must pass at the high severity threshold before the build. A new installation is staged in a temporary directory and published only after a successful build. Neither the DevKit nor its modified lockfile is redistributed. The local copy records the change; upstream notices and inventories remain unmodified and are not suitable for redistributing a modified build.

`./setup-ai.sh --check` checks an existing installation: the commit, build, installed local npm dependency tree and lockfile audit. It does not run npm ci or rewrite credentials. Running setup without arguments also performs only an audit when the checkout already exists. A nonzero exit status, including network failures, indicates that verification did not pass; do not ignore it. This check does not replace a full system, Node.js or operating-system dependency audit.

If an older installation is vulnerable, do not restore it with npm ci or use npm audit fix --force. Stop AI operations, retain the previous SDK directory under a different backup name (without moving configuration or credentials), and run setup for a clean installation, followed by `./exops ai-status` and `./exops ai-check`. If verification fails, leave AI disabled; the core remains usable.

## Undici security update

The upstream lockfile pins undici 7.29.1, an optional dependency of @electron/get. The local patch pins 7.30.2 to address, among others, [GHSA-2m5v-pch6-74hx](https://github.com/advisories/GHSA-2m5v-pch6-74hx) and [GHSA-mqg3-3v4r-cm32](https://github.com/advisories/GHSA-mqg3-3v4r-cm32). The update is limited to the expected lockfile entry and preserves other pins. Further vulnerabilities require review and updates. The npm registry package must match the recorded SHA-512 integrity. The audit may also include entries from other workspaces that are not installed, as a precaution.

## Update process

1. Review upstream changes, licenses, release notes and advisories before changing the SDK revision, lockfile or patch.
2. Run offline tests and a clean AI setup in an isolated environment, followed by npm audit and a manual test with your own credentials.
3. Never commit node_modules, SDK copies, tokens, configuration or databases.
4. GitHub Actions runs offline tests on Python 3.10 and 3.12 with Node 22. Dependabot checks GitHub Actions weekly; it does not automatically update the external DevKit.
