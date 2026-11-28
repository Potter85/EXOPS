# EXOPS — Executive Flight Operations

EXOPS is a lightweight executive aviation operations center for desktop flight simulation. It provides ACARS dispatch, VATSIM flight following, airport weather and an AviTab-friendly local web dashboard. Python 3.10 or newer and the standard library are sufficient for the core application. No additional simulator plugin is required.

**For flight simulation only. Never use EXOPS for real-world aviation or navigation.**

The original EXOPS code is licensed under the GNU General Public License, version 3 or later ([GPL-3.0-or-later](LICENSE)). The optional ChatGPT DevKit is not bundled and retains its own license. See [Dependencies](DEPENDENCIES.md) and [Third-party notices](THIRD_PARTY_NOTICES.md).

## Quick start

Stop any previous EXOPS server with Ctrl+C, or run `systemctl --user stop exops-web.service` if you installed the user service.

From a Git checkout or extracted release directory:

```sh
chmod +x exops install-web-service.sh setup-ai.sh
./exops --version
./exops configure
./exops set-hoppie
./exops web
```

Run the configuration and credential commands only if you have not already configured EXOPS, or need to change those settings. Existing credentials and databases are reused.

Open `http://127.0.0.1:8765/` in AviTab Browser or Firefox. In Services, select OFP import, ATC Watch, ATIS Watch and optionally the ChatGPT dispatcher. Confirm the requested permissions and press **Start operations**. The dashboard is local only; no external hosting is required.

For optional AI setup, use `./setup-ai.sh` on a fresh installation or `./setup-ai.sh --check` to audit an existing installation without reinstalling it. See [Dependencies](DEPENDENCIES.md). After testing the dashboard, optionally install the user service with `./install-web-service.sh`. Ensure Node is available in the service's PATH if using AI.

## Online operations

- **Flight plan:** imports a SimBrief OFP separately from the aircraft FMS. EXOPS does not verify or modify the active FMS route.
- **Flight following:** displays all identified online VATSIM positions for departure, the remaining planned route and destination. Multiple positions at an airport can appear simultaneously, for example LIRN_GND, LIRN_TWR and LIRN_APP. Automatic ACARS alerts retain the 100 NM / 15 minute threshold; the full display is not restricted to that threshold.
- **ATC sectors:** CTR and FSS positions use VATSpy geometry. Where available, EXOPS matches a sector; otherwise it explicitly identifies broader coverage. Geometry may omit subsectors, altitude limits or actual controller responsibilities. Distances and estimated entry times are indicative, not ATC instructions. Positions without matching geometry may be absent.
- **CPDLC:** logon addresses are shown only when explicitly published in controller information. The pilot remains responsible for logon and radio communications.
- **Automatic notifications:** no periodic messages for missing ATC or controller disconnections. Unchanged reports are suppressed.
- **D-ATIS:** VATSIM first, followed by the real-world US relay where available, then clearly identified METAR/TAF when no ATIS is available. Real-world ATIS is not a VATSIM clearance.
- **Weather:** METAR from VATSIM with Aviation Weather Center fallback; TAF from Aviation Weather Center. Sources are identified. Direct Navigraph access is not implemented.
- **Aircraft integration:** read-only position, speed, altitude, onboard fuel, gross mass, ground/airborne state, identity and CL650 fuel flow. There is no automatic monitoring of N1/N2, ITT, oil, pressurization or MTBF. Optional `check-systems` and `check-maintenance` diagnostics run only on explicit request. EXOPS does not write to X-Plane or MTBF.
- **Dashboard:** Operations, ACARS, ATC/WX and Services. The route map is schematic, not a navigation chart.

ATC flight following requires an imported SimBrief plan, simulator position and an active ATC Watch.

## Challenger 650 CDU

In the tested CL650 configuration, navigate to DATALINK → SEND MSG → CONTACT MSG. Enter the request in MESSAGE TITLE, your configured OPS station in CONTACT NUMBER, and your aircraft ACARS address in TO. Press SEND and review received messages in DATALINK → RCVD MSGS. Use only your own configured ACARS addresses.

Examples:

| Message title | Purpose |
| --- | --- |
| `REQ ATC` | Relevant online controllers |
| `REQ ATC AHEAD` | Controllers along the remaining route |
| `REQ CPDLC` | Published CPDLC logons |
| `REQ DEP ATIS` | Departure ATIS |
| `REQ ARR ATIS` | Arrival ATIS |
| `REQ METAR LIRF` | Airport METAR |
| `ATC WATCH ON` / `ATC WATCH OFF` | Toggle ATC notifications |
| `ATIS WATCH ON` / `ATIS WATCH OFF` | Toggle automatic ATIS |
| `REQ DEPARTURE BRIEFING` | AI briefing when enabled |
| `REQ ARRIVAL BRIEFING` | AI briefing when enabled |

## Dependencies and tests

The core requires no pip packages, Node.js, Electron, or ChatGPT DevKit. AI is optional and requires explicit consent. See [Dependencies](DEPENDENCIES.md) for supported installation and update procedures. Do not run `npm audit fix --force`.

```sh
python3 -m unittest discover -s tests -v
```

Tests run offline. Live service integration and AviTab rendering must also be checked in the simulator. No real service credentials are required for unit tests.
