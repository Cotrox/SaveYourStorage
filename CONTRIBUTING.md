# Contribuire a SaveYourStorage

Installa Python 3.13 con Tcl/Tk e avvia il progetto con `.\start.bat`.
Per verificare la build da PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean packaging\SaveYourStorage.spec
```

Se Python e PyInstaller sono già disponibili nello stesso ambiente puoi
usare `.\build_exe.bat`. La build produce
`dist\SaveYourStorage-Standalone.exe` e la cartella portabile
`dist\SaveYourStorage\`, usata anche per il pacchetto MSIX.
Avvia un eseguibile, apri un file multimediale di prova ed elabora una copia.
Prova la scansione duplicati e il menu contestuale con percorsi che contengono
spazi e caratteri accentati.

## Struttura

| Percorso | Funzione |
| --- | --- |
| `server.py` | Avvio, API HTTP locali e selezione file |
| `scanner.py` e `engine.py` | Metadati e orchestrazione di FFprobe e FFmpeg |
| `duplicates.py` | Scansione dei duplicati e quarantena |
| `windows_context.py` | Installazione e rimozione del comando di Esplora file |
| `web/` e `assets/` | Interfaccia e risorse grafiche |
| `scripts/` | Generazione delle icone e download manuale per sviluppo |
| `packaging/` | Configurazione PyInstaller e pacchetto MSIX |
| `.github/workflows/` | Build e distribuzione della versione portabile |

## Distribuzione

Un tag come `v1.0.0` genera una release con lo ZIP portabile e l'eseguibile
standalone. Un avvio manuale del workflow genera entrambi tra gli artefatti
di GitHub Actions.
FFmpeg e FFprobe vengono installati sul PC dell'utente dopo il suo consenso,
oppure rilevati se già disponibili.

Per costruire un MSIX in locale, installa Windows SDK e usa
`.\packaging\build_msix.ps1 -Version 1.0.0` dopo la build PyInstaller. Se
`makeappx.exe` non è nel PATH, passa il suo percorso con `-MakeAppx`.
Per firmare usa `-Publisher` con il publisher appropriato e `-Certificate`
con il percorso del certificato. Conserva certificati e chiavi fuori dal
repository.

Usa file di prova sintetici o redistribuibili e verifica che gli originali
restino intatti dopo l'elaborazione.
