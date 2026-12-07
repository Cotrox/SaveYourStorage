# Pubblicare SaveYourStorage su Microsoft Store

## Configurazione in Partner Center

1. Se devi ancora creare l'account sviluppatore, iscriviti al programma **Windows and Xbox**. Se pubblichi a titolo personale, scegli **Individual** e indica i dati legali per la verifica. Come **Publisher Display Name** pubblico usa **Cotrox**, se disponibile.
2. Per un nuovo prodotto vai in **Apps and games → New product → MSIX or PWA app** e riserva **SaveYourStorage**, se disponibile. Per un prodotto esistente, verifica i nomi riservati in **Product management → Manage app name reservations**.
3. Apri **Product management → Product identity**. Copia `Package/Identity/Name` in `PackageIdentityName`, `Package/Identity/Publisher` in `Publisher` e `Package/Properties/PublisherDisplayName` in `PublisherDisplayName`, usando come base `store.example.psd1`. In `DisplayName` inserisci il nome esatto riservato per quel prodotto. Salva il file compilato come `packaging/store.local.psd1`, che Git ignora. Il nome riservato viene usato nel manifest MSIX e in Start. Il file da caricare si chiama `SaveYourStorage.msix`.
4. In **Start submission → Properties** scegli **Utilities + tools → File managers**. Pubblica [l'informativa](../PRIVACY.md) su una pagina HTTPS accessibile senza login, poi inserisci il suo URL in **Privacy policy URL**. Il campo facoltativo `PrivacyPolicyUrl` nel file locale serve come promemoria. L'URL è richiesto per la scheda Store. Puoi ospitare la sola informativa su una pagina pubblica anche quando il repository del codice è privato.
5. In **Pricing and availability** imposta **Free**. In **Store listings** aggiungi la scheda **Italiano (Italia)**, la descrizione qui sotto, il logo e uno screenshot della versione installata. Compila **Age ratings** e usa le note qui sotto in **Submission options → Notes for certification**.

## Build e verifica

1. Usa la versione Python x64 in [`.python-version`](../.python-version) con Tcl/Tk, installa le dipendenze di build ed esegui `python -m unittest discover -s tests -v`. Il [flusso di build locale](../CONTRIBUTING.md) permette di indicare l'eseguibile Python tramite `SYS_BUILD_PYTHON`.
2. Dalla root esegui `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build_windows.ps1`. Carica `dist\Store\SaveYourStorage.msix` in **Packages**. Microsoft firma il pacchetto durante la pubblicazione. Usa `-Certificate` per creare `dist\Store-Test\SaveYourStorage.msix` con un certificato di sviluppo. Il soggetto deve coincidere con il `Publisher` del pacchetto e il certificato pubblico deve essere attendibile sulla VM.
3. Su Windows x64 pulito esegui il Windows App Certification Kit e prova primo avvio, download e rimozione dei componenti, file singolo e cartella con video con audio, anteprime, annullamento, quarantena e ripristino manuale. Prova anche aggiornamento, chiusura e disinstallazione. Usa media sintetici o redistribuibili, nomi Unicode e percorsi con spazi.

## Descrizione suggerita

L'ottimizzazione di foto e video richiede FFmpeg e FFprobe. SaveYourStorage propone di scaricare e verificare i componenti al primo utilizzo. La ricerca di duplicati funziona subito.

Ottimizza foto e video sul PC, anche in serie. Confronta i file per trovare duplicati esatti e sposta le copie confermate in una cartella di quarantena, da cui puoi ripristinarle. Le donazioni facoltative si aprono nel browser e non sbloccano funzionalità.

## Note per la certificazione

SaveYourStorage è un'app desktop Win32 avviata senza elevazione. `runFullTrust` permette di avviare l'interfaccia locale, mostrare i selettori nativi di Windows, gestire i file autorizzati dall'utente ed eseguire FFmpeg e FFprobe come processi separati. Il server ascolta solo su `127.0.0.1` e le API richiedono un token temporaneo. Per verificare la conversione su un dispositivo pulito, accetta l'installazione di FFmpeg e FFprobe. Per verificare i duplicati, scegli una cartella di prova contenente due copie dello stesso file. I link di supporto aprono Ko-fi e PayPal nel browser.

[Account sviluppatore](https://learn.microsoft.com/en-us/windows/apps/publish/partner-center/open-a-developer-account?tabs=individual) · [Identità del prodotto](https://learn.microsoft.com/en-us/windows/apps/publish/view-app-identity-details) · [Checklist MSIX](https://learn.microsoft.com/en-us/windows/apps/publish/store-readiness-checklist)
