# Dipendenze e aggiornamenti

## Core (obbligatorio)

- Python >= 3.10, con sqlite3 e libreria standard. Nessuna dipendenza PyPI; non occorre pip, un virtualenv o Node per usare ATC, meteo, ACARS e interfaccia web.
- Debian: `sudo apt install python3 ca-certificates`. Git serve allo sviluppo; systemd utente è facoltativo.
- X-Plane e i servizi esterni restano separati; nessun plugin da installare.

## AI (facoltativa)

Node.js >= 22.12 (preferire release LTS ancora supportata e aggiornata), npm, git, libsecret-tools, xdg-utils e un portachiavi Secret Service attivo. Su Debian: `sudo apt install git libsecret-tools xdg-utils ca-certificates`; controllare la versione Node/npm prima di installare. Non eseguire come root.

`./setup-ai.sh` installa il DevKit ufficiale nel percorso dati XDG di EXOPS, solo se non è già presente. Il commit è fissato a `0a36fefeb913055c8c7a1a29b63d82b96b2e841a`; il blob del lockfile upstream è verificato. Il programma applica una correzione locale mirata a undici 7.30.2 e verifica le integrità via npm ci, senza installare tutti gli esempi Electron e senza lifecycle script di installazione. L'audit npm (soglia high) deve riuscire prima della build. Una nuova installazione viene preparata in una directory temporanea e pubblicata solo dopo la build. Non viene distribuito il DevKit né il suo lockfile modificato. La copia locale contiene una nota della modifica; gli inventari/notices upstream restano quelli originali e non sono adatti a redistribuire una build modificata.

`./setup-ai.sh --check` verifica un'installazione esistente: commit, build, albero npm locale e audit del lockfile; non esegue npm ci e non riscrive le credenziali. Anche l'avvio di setup senza argomenti si limita all'audit se il checkout esiste. Un esito non zero (compresi errori di rete) significa che la verifica non è passata: non ignorarlo. Il controllo non sostituisce un audit completo del sistema, di Node.js stesso o delle dipendenze di sistema.

Se una vecchia installazione è vulnerabile, non ripristinarla con npm ci e non usare npm audit fix --force. Arrestare le operazioni AI, conservare la vecchia cartella SDK come backup con un nome distinto (senza spostare il percorso di configurazione o credenziali), quindi eseguire setup per una nuova installazione e ./exops ai-status e ./exops ai-check. In caso di errore lasciare AI disattivata; il core rimane utilizzabile.

## Correzione undici

Il lockfile upstream fissa undici a 7.29.1 (dipendenza opzionale di @electron/get). La patch locale fissa 7.30.2 per affrontare, fra gli altri, [GHSA-2m5v-pch6-74hx](https://github.com/advisories/GHSA-2m5v-pch6-74hx) e [GHSA-mqg3-3v4r-cm32](https://github.com/advisories/GHSA-mqg3-3v4r-cm32). La modifica è limitata all'unica voce attesa e conserva gli altri pin; le nuove vulnerabilità richiedono aggiornamento e revisione. Il registry npm deve corrispondere all'integrità SHA-512 registrata. L'audit può includere voci degli altri workspace non installati, per prudenza.

## Processo di aggiornamento

1. Verificare upstream, licenze, changelog e advisory; modificare il pin SDK/lockfile e la patch solo dopo revisione.
2. Eseguire test offline e un'installazione pulita AI in un ambiente isolato, quindi npm audit e un collaudo manuale con credenziali proprie.
3. Non caricare node_modules, SDK, token, configurazioni o database sul repository.
4. GitHub Actions esegue test offline su Python 3.10 e 3.12 con Node 22; Dependabot controlla settimanalmente le GitHub Actions. Non aggiorna automaticamente il DevKit esterno.
