# Changelog

## 1.3.0rc1

- correzione rollback Windows e chiusura stream dopo annullamento
- dialoghi aggiornamento in italiano e progresso in percentuale
- diagnostica GUI, storico locale minimale e retry esplicito dopo aggiornamento
- packaging release candidate

## 1.3.0b4

- aggiornamento yt-dlp ufficiale con conferma, verifica SHA-256 e versione
- ripristino motore precedente e installazione per utente
- suggerimento aggiornamento per errori di estrazione selezionati
- comandi CLI di manutenzione e diagnostica Deno

## 1.3.0b3

- nuova interfaccia CustomTkinter con tema chiaro/scuro e accento rosso
- selettore qualità a segmenti, opzioni a interruttore e log espandibile
- stato del download e conversione distinti, campi bloccati durante il download
- preferenza tema salvata localmente
- packaging Windows con risorse CustomTkinter
- downloader invariato rispetto alla beta 2

## 1.3.0b2

- correzione callback di download GUI
- annullamento indipendente dalle righe di output e arresto del processo
- preferenze locali, log limitato e stato di conversione MP3
- protezione sovrascritture e timeout di rete
- versione unica condivisa tra CLI, GUI e pacchetto
- smoke test Windows, inventario versioni e checksum
- ripristino compatibilità CI Python 3.9

## Beta 1 (desktop, non versionata)

- prima interfaccia grafica Tkinter e pacchetto Windows portatile

## 1.2.0

- nuova diagnostica `potube --doctor`
- cartella di destinazione configurabile con `--output` o `POTUBE_MUSIC_DIR`
- supporto opzionale ai cookie del browser con `--browser`
- metadata MP3 incorporati di default e cover opzionale con `--thumbnail`
- gestione mirata degli errori di bot detection, rate limit e video non disponibili
- `potube --version`
- packaging moderno tramite `pyproject.toml`
- test automatici e GitHub Actions su Python 3.9 e 3.13
- compatibilità mantenuta con la vecchia sintassi `potube --url URL`

## 1.1.0

- migrazione da `pytubefix` a `yt-dlp`
- nuova sintassi `potube URL`
- qualità MP3 selezionabile
- supporto playlist
