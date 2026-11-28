# Changelog

## 0.4.7 preview 3

- Add an OFP PDF tab and a planned SID/STAR and runway summary.
- Download the PDF to a private per-boot temporary location; replace it on a new OFP import.
- Display current-sector estimates if the aircraft cannot be aligned with the imported route.
- Preview: live simulator and PDF rendering require user testing; no Navigraph charts or automatic approach selection.

## 0.4.6 preview 1

- Add a Debian package and application menu launcher.
- Show estimated ground fuel uplift from SimBrief block fuel and live fuel on board, with editable assumed density.
- No verified aircraft fuel-density dataref; simulator and desktop testing remain outstanding.

## 0.4.5 — Online Operations

- Focus on VATSIM flight following, CPDLC information, D-ATIS, weather, SimBrief and ACARS.
- Remove company accounting from the dashboard and backend. Existing local records are left untouched.
- Translate project documentation into English.
- Adopt GPL-3.0-or-later for original EXOPS code; keep the optional ChatGPT DevKit separately licensed.
- Pin optional AI dependencies, add non-destructive dependency checks, strengthen privacy exclusions and introduce offline CI.
- Retain read-only simulator telemetry and existing online operations.

Validation: offline tests on Python 3.10 and 3.12 with Node 22. Live simulator and optional SDK installation require separate verification.
