# EXOPS — Executive Flight Operations

EXOPS is a lightweight executive aviation operations center for desktop flight simulation. It provides ACARS dispatch, VATSIM flight following, airport weather and an AviTab-friendly local web dashboard. Python 3.10 or newer and the standard library are sufficient for the core application. No additional simulator plugin is required.

**For flight simulation only. Never use EXOPS for real-world aviation or navigation.**

The original EXOPS code is licensed under the GNU General Public License, version 3 or later ([GPL-3.0-or-later](LICENSE)). The optional ChatGPT DevKit is not bundled and retains its own license. See [Dependencies](DEPENDENCIES.md) and [Third-party notices](THIRD_PARTY_NOTICES.md).

## Debian package and desktop launcher

The Debian package is a preview based on EXOPS 0.4.7. Download the Debian package from the GitHub release and install it with `sudo apt install ./exops_0.4.7*preview5_all.deb`. After installation open **EXOPS** from the application menu, or run `exops`. This starts the local dashboard if needed and opens the default browser. Click **Start operations** in Services to start the dispatcher. A second launch reuses a running EXOPS dashboard.

For a first installation, configure your SimBrief alias and your own Hoppie addresses in a terminal with `exops configure`, then enter your Hoppie code locally with `exops set-hoppie`. Existing configuration and credentials are reused. Do not share your Hoppie code. The dashboard can also be opened in AviTab at `http://127.0.0.1:8765/`. The server runs in the background after the browser closes; stop operations in Services when done. The launcher logs to `~/.cache/exops/web-server.log` (or the XDG cache directory). To stop an installed systemd user service, run `systemctl --user stop exops-web.service`. A server started by the menu remains active until your session ends. If an older EXOPS instance already occupies port 8765, the launcher opens that instance; stop it first to use the packaged version.

Optional AI remains separate and is not installed by the package: run `/usr/share/exops/setup-ai.sh` as your normal user, then `exops ai-login`. See DEPENDENCIES.md. Build the package from this source tree with `packaging/build-deb.sh`; this requires `dpkg-deb`.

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

## OFP and planned procedures

When a SimBrief OFP is imported, EXOPS downloads its PDF to a private temporary directory, preferably under XDG_RUNTIME_DIR; /tmp is the fallback. It is associated with that exact import and displayed from the local copy without another download. Starting a new import removes the previous temporary PDF even if the import fails. After a reboot the previous PDF is not offered, including when startup automatically imports the same unchanged plan. Generate a new SimBrief plan for the next flight. To explicitly retrieve the old plan again, run `exops import-ofp`. Some systems may retain abandoned /tmp files after an unclean shutdown, but per-boot isolation prevents them from being reused. If the PDF download fails, the flight plan still imports; the PDF tab indicates it is unavailable. The OFP tab renders pages as images using `pdfinfo` and `pdftoppm` from `poppler-utils`, so AviTab does not require an embedded PDF plug-in. Pages are rendered from the temporary PDF on request; use the page and zoom controls. The original PDF remains available through the link. On a source checkout install the tools with `sudo apt install poppler-utils`. The Procedures tab displays planned origin and destination runways, SID, STAR and transitions when supplied by SimBrief, plus the planned route and AIRAC. Missing items are labelled not provided. SimBrief may not supply a planned approach: this version does not infer one and does not provide navigational charts. Planned procedures are not verified against the aircraft FMS, charts or ATC.

## Fuel uplift estimate

On Operations, EXOPS subtracts the live simulator fuel on board from the ramp/block fuel in the last imported SimBrief OFP. KG and LB plans are supported; values are converted to kilograms before calculating. On the ground, the result is divided by the density to estimate the litres to add. The display updates as fuel is added. A negative difference is shown as zero uplift with an excess warning; review the plan. If OFP data, units, simulator data or ground state are unavailable, no uplift is calculated. This is an estimate for simulation only: confirm the imported OFP, aircraft indications, fuel supplier density and any extra fuel.

For the Hot Start CL650, EXOPS uses the four FSCU 1 fuel quantity words (main left/right, auxiliary and tail). It may read the same controller through L-DCU-2 if the direct data is unavailable. This indication is experimental: it was compared with EICAS in one observation, and ARINC validity flags have not been independently verified. Compare it with EICAS; display rounding may differ. If the indication is unavailable or implausible, no generic X-Plane fuel total is substituted. Other aircraft use the generic X-Plane total.

The default density is 0.800 kg/L and can be edited in the browser; the browser stores it locally when allowed. **It is an assumed value, not a measured local fuel density.** No verified density dataref is available in this version.

## Online operations

- **Flight plan:** imports a SimBrief OFP separately from the aircraft FMS. EXOPS does not verify or modify the active FMS route.
- **Flight following:** displays all identified online VATSIM positions for departure, the remaining planned route and destination. Multiple positions at an airport can appear simultaneously, for example LIRN_GND, LIRN_TWR and LIRN_APP. Automatic ACARS alerts retain the 100 NM / 15 minute threshold; the full display is not restricted to that threshold.
- **ATC sectors:** CTR and FSS positions use VATSpy geometry. Where available, EXOPS matches a sector; otherwise it explicitly identifies broader coverage. Geometry may omit subsectors, altitude limits or actual controller responsibilities. Distances and estimated entry times are indicative, not ATC instructions. Positions without matching geometry may be absent.
- **CPDLC:** logon addresses are shown only when explicitly published in controller information. The pilot remains responsible for logon and radio communications.
- **Automatic notifications:** no periodic messages for missing ATC or controller disconnections. Unchanged reports are suppressed.
- **D-ATIS:** VATSIM only. If unavailable, send a single METAR, not a combined METAR/TAF bulletin.
- **Weather:** METAR from VATSIM first, otherwise recent airport reports from the local X-Plane 12 Real Weather cache (use `EXOPS_XPLANE_DIR` for a custom installation path). The cached report is a weather input, not a measurement of current simulated conditions. No automatic TAF; request it separately via ACARS (Aviation Weather Center). Automatic METAR updates ignore changes limited to observation time, source or remarks. Long METARs use one ACARS message with an explicit omission/truncation notice. Direct Navigraph access is not implemented.
- **Aircraft integration:** read-only position, speed, altitude, onboard fuel, gross mass, ground/airborne state, identity and CL650 fuel flow. There is no automatic monitoring of N1/N2, ITT, oil, pressurization or MTBF. Optional `check-systems` and `check-maintenance` diagnostics run only on explicit request. EXOPS does not write to X-Plane or MTBF.
- **Dashboard:** Operations, ACARS, ATC/WX and Services. The route map is schematic, not a navigation chart.

ATC flight following requires an imported SimBrief plan, simulator position and an active ATC Watch. If the aircraft cannot be aligned with the saved route, EXOPS can still show mapped centres covering its current position, marked POSITION ONLY; it cannot infer controllers further ahead. The ATC/WX status reports missing plan, simulator position, VATSIM feed or VATSpy geometry.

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
