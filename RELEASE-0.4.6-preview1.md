# EXOPS v0.4.6 preview 1

- Adds a Debian package with an application menu launcher and the `exops` command.
- Shows an estimated ground fuel uplift in litres based on SimBrief block fuel and live onboard fuel, with support for kg and lb OFPs.
- Uses an editable assumed fuel density (default 0.800 kg/L), not a measured local density or a verified aircraft dataref.
- Keeps settings and credentials in the existing per-user directories.

**Preview:** offline tests and isolated packaging checks passed. The package, X-Plane readings and fuel uplift have not yet been validated on a user's live simulator. Confirm the current OFP, density and aircraft indications. For simulation only.
