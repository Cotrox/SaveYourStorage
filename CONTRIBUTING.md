# Contribuire a SaveYourStorage

Installa Python 3.13 con Tcl/Tk e avvia il progetto con `.\start.bat`.
Per generare i tre file di distribuzione usa PowerShell e il Windows SDK.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SYS_BUILD_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
.\build_windows.ps1
```

Lo script trova `makeappx.exe` nel Windows SDK. Puoi indicarlo con `-MakeAppx`.
Usa il compilatore Inno Setup già disponibile o scarica una copia verificata
in `build\inno-setup`. Puoi anche indicare il compilatore con `-InnoSetup`.

La build genera `SaveYourStorage.msix`, `SaveYourStorage-Standalone.exe` e
`SaveYourStorage-Setup.exe` in `dist\`. La cartella `dist\SaveYourStorage\`
contiene i file usati per comporre i due installer. Con
`.\build_windows.ps1 -PackageOnly` puoi generare i pacchetti partendo da
una build PyInstaller già pronta.

## Struttura

| Percorso | Funzione |
| --- | --- |
| `server.py` | Avvio, API HTTP locali e selezione file |
| `scanner.py` e `engine.py` | Metadati e orchestrazione di FFprobe e FFmpeg |
| `duplicates.py` | Scansione dei duplicati e quarantena |
| `windows_context.py` | Installazione e rimozione del comando di Esplora file |
| `web/` e `assets/` | Interfaccia e risorse grafiche |
| `scripts/` | Generazione delle icone e download manuale per sviluppo |
| `packaging/` | Configurazione PyInstaller, MSIX e setup Windows |
| `.github/workflows/` | Build e distribuzione della versione portabile |

## Distribuzione

Un tag come `v1.0.0` genera una release con il pacchetto MSIX, l'eseguibile
portabile e il setup. Un avvio manuale del workflow genera i tre file tra
gli artefatti di GitHub Actions. I pacchetti usano la versione in `VERSION`.
FFmpeg e FFprobe vengono installati sul PC dell'utente dopo il suo consenso,
oppure rilevati se già disponibili.

La build genera un MSIX senza firma se non riceve un certificato. Per firmarlo
passa `-Publisher` con il soggetto del certificato e `-Certificate` con il
percorso del file PFX. Conserva certificati e chiavi fuori dal repository.

Usa file di prova sintetici o redistribuibili e verifica che gli originali
restino intatti dopo l'elaborazione.
