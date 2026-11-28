# EXOPS 0.4.4 — Online Operations & Economy

Solo simulazione. Versione alleggerita di EXOPS 0.4.2. Python 3.10+, libreria standard. Nessuna nuova dipendenza o plugin.

## Avvio

Ferma il vecchio server con Ctrl+C (oppure `systemctl --user stop exops-web.service` se già installato). Estrai lo ZIP, entra in `exops-0.4.4` ed esegui:

```bash
chmod +x exops install-web-service.sh
./exops --version
./exops web
```

Apri manualmente `http://127.0.0.1:8765/` in AviTab o Firefox. Da Services seleziona import OFP, ATC Watch, ATIS Watch ed eventualmente AI, conferma i consensi e premi Start operations. Credenziali e database precedenti riutilizzati. Non reinstallare il DevKit AI. Se usi il servizio systemd, esegui `./install-web-service.sh` dalla nuova cartella dopo il collaudo; assicurati che Node sia nel PATH se usi AI.

## Novità 0.4.4 — controllori VATSIM

Nel pannello ATC / WX sono elencate separatamente tutte le posizioni online individuate per partenza, rotta residua e destinazione: ad esempio LIRN_GND, LIRN_TWR e LIRN_APP possono comparire insieme. La lista completa non è più limitata ai controllori entro 100 NM o 15 minuti; tale soglia rimane per gli avvisi automatici ACARS. Frequenze e nominativi provengono da VATSIM. Per CTR/FSS si usano le geometrie VATSpy: corrispondenza al settore quando disponibile, altrimenti area superiore esplicitamente segnalata. Le distanze, le ETA e le coperture sono stime: VATSpy non contiene necessariamente ogni sottosettore e non fornisce una verifica completa di quota o competenza effettiva. Non costituiscono istruzioni o assegnazioni ATC. Posizioni senza geometria corrispondente possono non comparire. I codici CPDLC sono riportati solo quando dichiarati nel testo del controllore. Richiede piano SimBrief importato, posizione del simulatore e ATC Watch attivo.

## Cambiamenti

- Interfaccia Operations, ACARS, Economy, ATC/WX, Services. Niente monitoraggio automatico di ITT, N1/N2, olio, pressurizzazione o MTBF. Solo posizione, velocità, quota, carburante, peso, fase terra/volo, identità e flusso carburante CL650. Nessuna scrittura nel simulatore o in MTBF. I comandi diagnostici opzionali check-systems e check-maintenance restano disponibili in sola lettura, solo se avviati manualmente. Il registro tecnico precedente resta nel database ma non è mostrato.
- D-ATIS: VATSIM, poi relay reale USA dove disponibile, altrimenti METAR/TAF distinti da ATIS. METAR: API VATSIM, fallback Aviation Weather Center. TAF: AWC. Fonte riportata. Navigraph diretto non implementato (accesso autorizzato da verificare).
- Nessuna notifica automatica per assenza o disconnessione di ATC, bollettini identici soppressi come prima. Frequenze e logon CPDLC pubblicati. Copertura FIR e ETA indicativi.
- Economy: registro manuale persistente in EUR, per competenza, non un bilancio completo. Inserire riferimento univoco (es. TST85-20261128-01), descrizione, ricavo charter, carburante consumato in kg, costo EUR/kg, manutenzioni completate e altri costi. Per manutenzione separata usare un proprio riferimento e ricavo/carburante zero. Il costo carburante è consumo × prezzo, non costo dell'intero rifornimento. Non contabilizzare due volte il carburante acquistato. Se il prezzo Hot Start è in altra valuta/unità, convertirlo prima. Non è implementato un inventario del carburante, né il recupero automatico dei prezzi, la tariffazione automatica dei passeggeri o l'importazione di fatture MTBF. Il margine è ricavi meno costi inseriti; non include costi non registrati. Nessun addebito reale, nessun invio del registro a ChatGPT. I riferimenti duplicati sono rifiutati. Non esiste ancora modifica/cancellazione via web: controllare prima di registrare.

Per istruzioni CDU e funzioni di base vedi README-v0.3.1-reference.md. Per dettagli storici vedi README-v0.4.2-reference.md; la manutenzione descritta lì NON è attiva automaticamente nella 0.4.4. 

## Collaudo

`python3 -m unittest discover -s tests -q`. Test offline; accesso online e rendering AviTab da verificare sul PC dell'utente.
