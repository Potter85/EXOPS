# Licenze e servizi di terzi

Il codice originale EXOPS è GPL-3.0-or-later. La licenza non si estende al codice, ai dati, ai marchi o ai servizi di terzi. Nessun SDK, asset proprietario o registro privato del simulatore è incluso nel repository.

- **Python / Node.js / npm:** runtime e strumenti installati separatamente, secondo le rispettive licenze. EXOPS core usa esclusivamente la libreria standard Python; il bridge AI usa le API standard Node.
- **Sign in with ChatGPT DevKit:** [repository ufficiale](https://github.com/openai/sign-in-with-chatgpt-devkit) e [licenza al commit fissato](https://github.com/openai/sign-in-with-chatgpt-devkit/blob/0a36fefeb913055c8c7a1a29b63d82b96b2e841a/LICENSE). Il DevKit ha licenza non commerciale distinta; l'interfaccia AI è opzionale e il core funziona senza di essa. La licenza del DevKit distingue il software scritto indipendentemente che comunica attraverso un'interfaccia. Non si attribuiscono al DevKit diritti GPL, né si limita l'uso commerciale del codice EXOPS GPL. Non distribuire un pacchetto combinato con il DevKit senza valutare la compatibilità delle licenze, gli obblighi di redistribuzione e le condizioni del servizio.
- **VATSIM / VATSpy:** [VATSIM](https://vatsim.net/), [VATSpy data project](https://github.com/vatsimnetwork/vatspy-data-project). Le geometrie sono scaricate a runtime; rispettare i termini delle fonti e le licenze del dataset. EXOPS non ridistribuisce il dataset.
- **Hoppie:** [ACARS](https://www.hoppie.nl/acars/), servizio esterno per simulazione, soggetto alle proprie regole.
- **SimBrief / Navigraph:** [SimBrief](https://www.simbrief.com/); accesso alle funzioni pubbliche o autorizzate secondo i termini del servizio; nessun SDK proprietario incluso.
- **Aviation Weather Center / D-ATIS relay:** [AWC](https://aviationweather.gov/) e [datis.clowd.io](https://datis.clowd.io/); fonti remote distinte da VATSIM. Verificare condizioni prima di ridistribuire i loro dati.
- **X-Plane / Hot Start Challenger 650 / MTBF:** programmi separati. EXOPS comunica con API/dataref o legge file locali solo su richiesta; non redistribuisce il codice degli aeromobili o dello script MTBF.

Nessuna affiliazione, sponsorizzazione o approvazione dei servizi citati è implicata. EXOPS è destinato esclusivamente alla simulazione, non all'aviazione reale.
