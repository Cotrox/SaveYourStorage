# Contribuire a SaveYourStorage

Installa la versione x64 indicata in [`.python-version`](.python-version) con Tcl/Tk e avvia il progetto con `.\start.bat`.
Per generare i tre file di distribuzione usa PowerShell e il Windows SDK.
Prima della build configura l'identità di Partner Center in
`packaging/store.local.psd1` seguendo la [guida Microsoft Store](packaging/STORE.md).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SYS_BUILD_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build_windows.ps1
```

Lo script trova `makeappx.exe` nel Windows SDK. Puoi indicarlo con `-MakeAppx`.
Usa il compilatore Inno Setup già disponibile o scarica una copia verificata
in `build\inno-setup`. Puoi anche indicare il compilatore con `-InnoSetup`.

La build genera `dist\Setup\SaveYourStorage.exe` (installer),
`dist\Portable\SaveYourStorage.exe` (portabile) e
`dist\Store\SaveYourStorage.msix` (Microsoft Store). I file intermedi di
PyInstaller si trovano in `build\staging\`. Con
`.\build_windows.ps1 -PackageOnly` puoi riutilizzare una build PyInstaller
già pronta. Per una build di prova senza identità Partner Center, usa
`-LocalMsix`. L'MSIX di prova viene salvato in `dist\Local\SaveYourStorage.msix`.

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
| `.github/workflows/` | Build e distribuzione Windows |

## Distribuzione

Per la build su GitHub Actions, imposta il segreto del repository
`STORE_CONFIG` con il contenuto di `packaging/store.local.psd1`. Il workflow
conserva i tre file di distribuzione, con le rispettive cartelle, nell'artefatto
`SaveYourStorage-win-x64`. Un tag come `v1.0.0` pubblica anche
`SaveYourStorage-Standalone.exe` e `SaveYourStorage-Setup.exe` su GitHub Releases.
I pacchetti usano la versione in `VERSION`.
FFmpeg e FFprobe vengono scaricati in una versione verificata dopo il consenso
dell'utente. L'avvio dal sorgente rileva anche i binari locali o nel `PATH`.

Per il pacchetto destinato a Partner Center usa [le istruzioni Microsoft Store](packaging/STORE.md).
Conserva i dati di Partner Center in `packaging/store.local.psd1` e i certificati,
le chiavi e gli appunti nelle posizioni escluse da Git.

Usa file di prova sintetici o redistribuibili e verifica che gli originali
restino intatti dopo l'elaborazione.
