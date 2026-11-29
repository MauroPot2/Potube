from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import queue
import threading
import signal
from potube.updater import resolve_engine
from collections import deque
from pathlib import Path
from typing import Callable, Iterable, Optional

SUPPORTED_QUALITIES = ("128", "192", "256", "320")
SUPPORTED_BROWSERS = (
    "brave",
    "chrome",
    "chromium",
    "edge",
    "firefox",
    "safari",
    "vivaldi",
)


def configure_bundled_tools() -> None:
    if getattr(sys, "frozen", False):
        root = Path(sys.executable).parent
        tools = str(root / "tools")
        if tools not in os.environ.get("PATH", "").split(os.pathsep):
            os.environ["PATH"] = tools + os.pathsep + os.environ.get("PATH", "")
        if sys.platform == "darwin":
            for directory in ("/opt/homebrew/bin", "/usr/local/bin"):
                if directory not in os.environ.get("PATH", "").split(os.pathsep):
                    os.environ["PATH"] += os.pathsep + directory


def default_output_folder() -> Path:
    configured = os.environ.get("POTUBE_MUSIC_DIR")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / "Music"


def _resolve_output_folder(output_folder: Optional[str]) -> Path:
    folder = Path(output_folder).expanduser() if output_folder else default_output_folder()
    return folder.resolve()


def _tool_version(executable: str, args: Iterable[str]) -> str:
    try:
        result = subprocess.run(
            [executable, *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        return "versione non disponibile"

    text = (result.stdout or result.stderr).strip()
    return text.splitlines()[0] if text else "versione non disponibile"


def doctor(output_folder: Optional[str] = None, on_output=print) -> int:
    """Check the local environment without performing a download."""
    on_output("\n🩺 Potube doctor\n")

    ok = True
    configure_bundled_tools()
    yt_dlp = resolve_engine()
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")

    if yt_dlp:
        on_output(f"✅ yt-dlp: {_tool_version(yt_dlp, ['--version'])}")
    else:
        on_output("❌ yt-dlp: non trovato (macOS: brew install yt-dlp)")
        ok = False

    if ffmpeg:
        on_output(f"✅ ffmpeg: {_tool_version(ffmpeg, ['-version'])}")
    else:
        on_output("❌ ffmpeg: non trovato (macOS: brew install ffmpeg)")
        ok = False

    folder = _resolve_output_folder(output_folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        on_output(f"✅ output: {folder}")
    except OSError as error:
        on_output(f"❌ output: impossibile usare {folder} ({error})")
        ok = False

    on_output(f"FFprobe: {_tool_version(ffprobe, ['-version']) if ffprobe else 'non trovato'}")
    deno = shutil.which("deno")
    on_output(f"Deno: {_tool_version(deno, ['--version']) if deno else 'non trovato (opzionale, consigliato per YouTube)'}")
    on_output(f"✅ sistema: {platform.system()} {platform.release()}")
    on_output("\nTutto pronto." if ok else "\nCi sono problemi da correggere.")
    return 0 if ok else 1


def build_command(
    *,
    yt_dlp_path: str,
    url: str,
    quality: str = "192",
    playlist: bool = False,
    output_folder: Path,
    browser: Optional[str] = None,
    embed_metadata: bool = True,
    embed_thumbnail: bool = False,
) -> list[str]:
    if quality not in SUPPORTED_QUALITIES:
        raise ValueError(
            f"Qualità non supportata: {quality}. "
            f"Valori ammessi: {', '.join(SUPPORTED_QUALITIES)}"
        )

    if browser and browser not in SUPPORTED_BROWSERS:
        raise ValueError(
            f"Browser non supportato: {browser}. "
            f"Valori ammessi: {', '.join(SUPPORTED_BROWSERS)}"
        )

    if playlist:
        output_template = str(
            output_folder
            / "%(playlist_title)s"
            / "%(playlist_index)02d - %(title)s.%(ext)s"
        )
    else:
        output_template = str(output_folder / "%(title)s.%(ext)s")

    command = [
        yt_dlp_path,
        "--ignore-config",
        "--newline",
        "--no-overwrites",
        "--socket-timeout", "20",
        "--retries", "3",
        "--extract-audio",
        "--audio-format",
        "mp3",
        "--audio-quality",
        f"{quality}K",
        "--output",
        output_template,
    ]

    if embed_metadata:
        command.append("--embed-metadata")

    if embed_thumbnail:
        command.append("--embed-thumbnail")

    if browser:
        command.extend(["--cookies-from-browser", browser])

    command.append("--yes-playlist" if playlist else "--no-playlist")
    command.extend(["--", url])
    return command


def failure_hints(output: str, browser: Optional[str] = None) -> list[str]:
    text = output.lower()
    hints: list[str] = []

    if "sign in to confirm you’re not a bot" in text or "sign in to confirm you're not a bot" in text:
        hints.append("Disattiva VPN/proxy: gli IP condivisi vengono spesso bloccati da YouTube.")
        if browser:
            hints.append(f"I cookie di {browser} erano già abilitati; prova ad aggiornare yt-dlp.")
        else:
            hints.append("Se serve autenticazione, riprova con --browser chrome (o il browser che usi).")
    elif "http error 429" in text or "too many requests" in text:
        hints.append("YouTube sta limitando temporaneamente le richieste: evita VPN/proxy e riprova più tardi.")
    elif "video unavailable" in text or "private video" in text:
        hints.append("Il video può essere privato, rimosso, con restrizioni geografiche o non disponibile.")
    elif "unsupported url" in text:
        hints.append("Controlla l'URL: Potube è pensato principalmente per URL YouTube/YouTube Music.")
    else:
        hints.append("Aggiorna yt-dlp o scarica una build recente di PoTube.")

    return hints


def _stop_process(process) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           capture_output=True, timeout=5,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        process.kill()
        process.wait()


def download_audio_from_url(
    url: str,
    quality: str = "192",
    playlist: bool = False,
    output_folder: Optional[str] = None,
    browser: Optional[str] = None,
    embed_metadata: bool = True,
    embed_thumbnail: bool = False,
    on_output: Callable[[str], None] = print,
    cancelled: Optional[Callable[[], bool]] = None,
) -> int:
    configure_bundled_tools()
    if cancelled and cancelled():
        return 130
    if not url or not url.strip():
        on_output("\n❌ URL mancante.")
        return 2

    yt_dlp_path = resolve_engine()
    if not yt_dlp_path:
        on_output("\n❌ yt-dlp non è installato.\nSu macOS: brew install yt-dlp")
        return 1

    if not shutil.which("ffmpeg"):
        on_output("\n❌ ffmpeg non è installato.\nSu macOS: brew install ffmpeg")
        return 1

    folder = _resolve_output_folder(output_folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        on_output(f"\n❌ Impossibile creare la cartella di output {folder}: {error}")
        return 1

    command = build_command(
        yt_dlp_path=yt_dlp_path,
        url=url.strip(),
        quality=quality,
        playlist=playlist,
        output_folder=folder,
        browser=browser,
        embed_metadata=embed_metadata,
        embed_thumbnail=embed_thumbnail,
    )

    mode = "playlist" if playlist else "brano"
    on_output(f"\n🎵 Potube — download {mode}")
    on_output(f"🎚️ MP3: {quality} kbps")
    on_output(f"📁 Output: {folder}")
    if browser:
        on_output(f"🍪 Cookie browser: {browser}")
    on_output("")

    recent_output: deque[str] = deque(maxlen=100)
    process: Optional[subprocess.Popen[str]] = None

    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            start_new_session=os.name != "nt",
        )

        if process.stdout is not None:
            lines = queue.Queue()
            def read_lines():
                try:
                    for line in process.stdout:
                        lines.put(line)
                finally:
                    lines.put(None)
            reader = threading.Thread(target=read_lines, daemon=True)
            reader.start()
            while True:
                if cancelled and cancelled():
                    _stop_process(process)
                    reader.join(timeout=2)
                    if not reader.is_alive():
                        process.stdout.close()
                    return 130
                try:
                    line = lines.get(timeout=0.1)
                except queue.Empty:
                    continue
                if line is None:
                    break
                on_output(line.rstrip())
                recent_output.append(line)
            reader.join(timeout=1)
            process.stdout.close()

        return_code = process.wait()
    except KeyboardInterrupt:
        if process and process.poll() is None:
            _stop_process(process)
        on_output("\n\n⏹️ Download annullato.")
        return 130
    except OSError as error:
        on_output(f"\n❌ Impossibile avviare yt-dlp: {error}")
        return 1

    if return_code != 0:
        on_output("\n❌ Download non riuscito.")
        for hint in failure_hints("".join(recent_output), browser=browser):
            on_output(f"   • {hint}")
        on_output("   • Diagnostica ambiente: potube --doctor")
        return return_code or 1

    on_output(f"\n✅ Download completato.\n📁 {folder}")
    return 0
