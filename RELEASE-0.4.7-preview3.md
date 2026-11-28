# EXOPS v0.4.7 preview 3

- View the imported SimBrief operational flight plan PDF in a dedicated tab.
- Download the PDF at import time to a private temporary per-boot directory. A new import invalidates the old PDF; after a reboot the old PDF is not automatically restored. An explicit `exops import-ofp` may retrieve it again.
- See planned departure and arrival runways, SID, STAR, transitions, route and AIRAC when SimBrief provides them. No approach is invented; Navigraph charts are not included.
- Improve diagnostics when VATSIM controllers are absent; a centre covering the current aircraft position can be shown when the planned route is not aligned, clearly labelled as a position-only estimate.
- Retain the Debian package, application-menu launcher and ground fuel uplift estimate with manually adjustable assumed fuel density.

**Preview:** Offline automated tests and an isolated package smoke test passed. Live SimBrief download, PDF display in AviTab, VATSIM tracking and operation on a user's Debian desktop still need verification. Plans and route guidance are for flight simulation only, not real navigation.
