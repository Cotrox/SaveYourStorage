<div align="center">
  <img src="assets/cotrox-avatar.png" alt="Avatar di Cotrox" width="112" height="112">
  <h1>SaveYourStorage</h1>
  <p>Ottimizza video e immagini e trova i file duplicati su Windows.</p>
</div>

SaveYourStorage analizza i file con **FFprobe** e li elabora con **FFmpeg** sul
tuo PC. Puoi lavorare su un singolo file o elaborare una cartella in serie.
L'interfaccia si apre in una finestra di Microsoft Edge o nel browser predefinito
e dialoga con un server in ascolto solo su `127.0.0.1`.

## Installazione su Windows

### Pacchetti per Windows x64

| File | Come si usa |
| --- | --- |
| `Setup/SaveYourStorage.exe` | Installa per l'utente corrente, aggiunge il collegamento al menu Start e consente la rimozione da **Impostazioni → App installate**. |
| `Portable/SaveYourStorage.exe` | Avvia l'app direttamente. Contiene il runtime e le risorse dell'app in un unico file. |
| `Store/SaveYourStorage.msix` | Pacchetto da caricare in Partner Center per Microsoft Store. |

Su GitHub Releases, l'installer si chiama `SaveYourStorage-Setup.exe` e
l'eseguibile portabile `SaveYourStorage-Standalone.exe`.

L'ottimizzazione richiede FFmpeg e FFprobe. L'app propone una versione precisa
dei componenti e verifica lo SHA-256 prima di installarli in
`%LOCALAPPDATA%\SaveYourStorage\components`. In sviluppo puoi anche usare
una copia già disponibile nel `PATH`.

### Avvio dal codice sorgente

1. Installa **Python 3.14.10 x64** con Tcl/Tk (per le finestre di selezione) e abilita
   **Add Python to PATH** durante l'installazione.
2. Scarica il codice, estrailo e apri PowerShell nella cartella del progetto.
3. Avvia l'app con `.\start.bat` oppure `python server.py --desktop`.
4. Se mancano i componenti, installali dal primo avvio o da **Impostazioni**.

L'avvio dal sorgente usa la libreria standard di Python. Le dipendenze in
`requirements.txt` servono per creare l'eseguibile e rigenerare le icone.

## Usare SaveYourStorage

### Ottimizza media

1. Seleziona un file o una cartella. La scansione delle cartelle comprende
   anche le sottocartelle.
2. Scegli formato, qualità e cartella di destinazione. Il valore iniziale è
   `SaveYourStorage_Output` accanto al primo file della coda.
3. Per i video puoi cambiare velocità, mantenere alcuni intervalli a velocità
   normale, rimuovere l'audio, ridimensionare o ritagliare l'inquadratura.
   Se carichi un solo video puoi anche scegliere inizio e fine dalla
   timeline. La riproduzione dell'anteprima dipende dai codec del browser.
4. Premi **Avvia Ottimizzazione**. L'app scrive copie elaborate e mostra la
   variazione dello spazio occupato a fine lavoro. Le dimensioni finali
   dipendono dal contenuto, dal codec e dalle impostazioni.

L'elaborazione e l'anteprima restano sul PC. L'app accede alla rete per
scaricare i componenti su richiesta e quando apri i link di supporto. Consulta
l'[informativa sulla privacy](PRIVACY.md).

### Duplicati

1. Nella scheda **Duplicati**, scegli una cartella. L'app cerca nelle
   sottocartelle e raggruppa i file con lo stesso contenuto tramite SHA-256,
   anche quando hanno nomi diversi. La scansione funziona senza FFmpeg.
2. Espandi un gruppo per confrontare nomi, percorsi e date di modifica. Il
   report mostra anteprime per i formati immagine, video e audio riproducibili
   nel browser e per i file di testo comuni.
3. Usa il suggerimento iniziale, scegli manualmente le copie da conservare o
   applica un criterio a tutti i gruppi. Il suggerimento privilegia il file
   più vicino alla cartella selezionata e, a pari livello, la modifica meno recente.
4. Se confermi **Sposta in quarantena**, l'app ricontrolla i file e sposta le
   copie selezionate in `SaveYourStorage_Quarantena` dentro la cartella scelta.
   Puoi ripristinarle riportandole nella posizione originale. I file in
   quarantena occupano spazio fino alla loro rimozione manuale.

## Menu contestuale di Esplora file

Dalla cartella che contiene il file portabile, apri PowerShell ed esegui:

```powershell
Start-Process -FilePath .\SaveYourStorage.exe -ArgumentList '--install-context-menu' -Wait
```

Se scarichi il portabile da GitHub Releases, usa il nome
`SaveYourStorage-Standalone.exe` nel comando. Se usi la versione installata,
passa lo stesso argomento al file
`SaveYourStorage.exe` nella cartella di installazione. Dal sorgente puoi
eseguire `python server.py --install-context-menu`. La voce **Comprimi con
SaveYourStorage** viene aggiunta
per l'utente corrente e compare per un singolo video o immagine supportati.
Su Windows 11 cercala in **Mostra altre opzioni**. La voce apre l'app con il
file già caricato. Premi **Avvia Ottimizzazione** dopo aver scelto le impostazioni.

Per rimuoverla, ripeti il comando con `--remove-context-menu`. Se sposti
l'app in un'altra cartella, ripeti la registrazione dalla nuova posizione.

## Supporta il progetto

Se SaveYourStorage ti fa risparmiare tempo o spazio su disco, puoi sostenere
lo sviluppo con una donazione. [Offri un caffè su Ko-fi](https://ko-fi.com/cotrox)
oppure [dona tramite PayPal](https://www.paypal.com/paypalme/graficarulez).

## Sviluppo e licenze

Il progetto è sviluppato da **Cotrox**. Il codice è distribuito con licenza
[MIT](LICENSE). Per compilare o contribuire, leggi [CONTRIBUTING.md](CONTRIBUTING.md).
Le licenze dei componenti esterni sono descritte in
[THIRD-PARTY-NOTICES](THIRD-PARTY-NOTICES).
Le istruzioni per la pubblicazione sono in [Microsoft Store](packaging/STORE.md).
