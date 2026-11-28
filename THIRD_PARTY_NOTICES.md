# Third-party notices and services

The original EXOPS code is GPL-3.0-or-later. That license does not extend to third-party code, data, trademarks or services. No third-party SDK, proprietary asset or private simulator record is bundled in this repository.

- **Python / Node.js / npm:** separately installed runtimes and tools subject to their respective licenses. EXOPS core uses only the Python standard library; the AI bridge uses standard Node APIs.
- **Sign in with ChatGPT DevKit:** [official repository](https://github.com/openai/sign-in-with-chatgpt-devkit) and [license at the pinned commit](https://github.com/openai/sign-in-with-chatgpt-devkit/blob/0a36fefeb913055c8c7a1a29b63d82b96b2e841a/LICENSE). The DevKit has a separate noncommercial license. The AI interface is optional and the core works without it. The DevKit license distinguishes independently authored software that communicates through an interface. No GPL rights are granted over the DevKit, and no noncommercial restriction is imposed on the original GPL-licensed EXOPS code. Do not redistribute a combined package with the DevKit without reviewing license compatibility, redistribution obligations and service terms.
- **VATSIM / VATSpy:** [VATSIM](https://vatsim.net/) and [VATSpy data project](https://github.com/vatsimnetwork/vatspy-data-project). Geometry is downloaded at runtime. Respect the source terms and dataset licenses. EXOPS does not bundle the dataset.
- **Hoppie:** [ACARS](https://www.hoppie.nl/acars/), an external simulation service governed by its own rules.
- **SimBrief / Navigraph:** [SimBrief](https://www.simbrief.com/). Access public or authorized functions according to service terms; no proprietary SDK is bundled.
- **Aviation Weather Center / D-ATIS relay:** [AWC](https://aviationweather.gov/) and [datis.clowd.io](https://datis.clowd.io/), external sources distinct from VATSIM. Review their terms before redistributing data.
- **X-Plane / Hot Start Challenger 650 / MTBF:** separate programs. EXOPS reads APIs/datarefs and optionally reads local diagnostic files; it does not redistribute aircraft code or the MTBF script.

No affiliation, sponsorship or endorsement by these services is implied. EXOPS is for flight simulation only, never real-world aviation.
