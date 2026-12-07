# Contribuire a SaveYourStorage

Installa la versione x64 indicata in [`.python-version`](.python-version) con Tcl/Tk e avvia il progetto con `.\start.bat`.
Per generare i tre file di distribuzione usa PowerShell e il Windows SDK.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SYS_BUILD_PYTHON = (Resolve-Path .\.venv\Scripts\python.exe).Path
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build_windows.ps1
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

Un tag come `v1.0.0` pubblica l'eseguibile portabile e il setup. Il workflow
conserva anche un MSIX di prova tra gli artefatti di GitHub Actions. I pacchetti
usano la versione in `VERSION`.
FFmpeg e FFprobe vengono scaricati in una versione verificata dopo il consenso
dell'utente. L'avvio dal sorgente rileva anche i binari locali o nel `PATH`.

Per il pacchetto destinato a Partner Center usa [le istruzioni Microsoft Store](packaging/STORE.md).
Conserva i dati di Partner Center in `packaging/store.local.psd1` e i certificati,
le chiavi e gli appunti nelle posizioni escluse da Git.

Usa file di prova sintetici o redistribuibili e verifica che gli originali
restino intatti dopo l'elaborazione.
