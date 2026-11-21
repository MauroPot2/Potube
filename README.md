# Potube

Utility da terminale scritta in Python per estrarre e convertire in MP3 l'audio di contenuti che si è autorizzati a scaricare. Utilizza `yt-dlp` per l'acquisizione e `ffmpeg` per la conversione.

## Requisiti

- Python 3.9 o superiore
- `yt-dlp`
- `ffmpeg`

Su macOS:

~~~bash
brew install yt-dlp ffmpeg pipx
~~~

## Installazione

Per rendere disponibile il comando nel terminale:

~~~bash
git clone https://github.com/MauroPot2/Potube.git
cd Potube
pipx install -e .
~~~

Per lo sviluppo locale si può utilizzare un ambiente virtuale e `pip install -e .`.

## Utilizzo

~~~bash
potube "URL"
potube "URL" -q 320
potube "URL_PLAYLIST" --playlist
potube "URL" --output ~/Music
potube "URL" --thumbnail
potube --doctor
~~~

I bitrate MP3 supportati sono 128, 192, 256 e 320 kbps. Aumentare il bitrate in uscita non migliora la qualità della sorgente.

Il flag `--browser` consente, quando necessario, di leggere i cookie di un browser supportato. Utilizzarlo solo su un dispositivo di fiducia e quando strettamente necessario.

## Test

~~~bash
python -m unittest discover -s tests -v
~~~

Il progetto include test automatici e una CLI registrata tramite `pyproject.toml`.

## Utilizzo responsabile

Usare Potube soltanto su materiali propri, con una licenza che consenta il download oppure con autorizzazione esplicita. Rispettare diritti d'autore e termini dei servizi di origine.
