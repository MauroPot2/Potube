"""Controlled updates of the official yt-dlp standalone executable."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

API = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
BASE = "https://github.com/yt-dlp/yt-dlp/releases/download"
MAX_BINARY = 150 * 1024 * 1024
VERSION = re.compile(r"\d{4}\.\d{2}\.\d{2}(?:\.\d+)?\Z")


def tools_dir():
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    elif platform.system() == "Darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    return root / "PoTube" / "tools"


def asset_name():
    system, machine = platform.system(), platform.machine().lower()
    if system == "Windows" and machine in ("amd64", "x86_64"):
        return "yt-dlp.exe"
    if system == "Darwin" and machine in ("arm64", "aarch64", "x86_64"):
        return "yt-dlp_macos"
    if system == "Linux" and machine in ("amd64", "x86_64"):
        return "yt-dlp_linux"
    if system == "Linux" and machine in ("arm64", "aarch64"):
        return "yt-dlp_linux_aarch64"
    raise RuntimeError("Piattaforma non supportata per aggiornamento automatico.")


def managed_path():
    return tools_dir() / ("yt-dlp.exe" if os.name == "nt" else "yt-dlp")


def resolve_engine():
    path = managed_path()
    if path.is_file():
        return str(path)
    return shutil.which("yt-dlp")


def read_version(executable):
    if not executable:
        return None
    result = subprocess.run([str(executable), "--ignore-config", "--version"], capture_output=True,
                            text=True, timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    value = result.stdout.strip()
    if result.returncode or not VERSION.fullmatch(value):
        raise RuntimeError("Impossibile verificare la versione di yt-dlp.")
    return value


def version_key(value):
    if not VERSION.fullmatch(value):
        raise ValueError("Versione non valida.")
    return tuple(map(int, value.split(".")))


def fetch(url, limit, on_progress=None):
    request = urllib.request.Request(url, headers={"User-Agent": "PoTube-updater", "Accept": "*/*"})
    with urllib.request.urlopen(request, timeout=25) as response:
        total = int(response.headers.get("Content-Length") or 0)
        data = bytearray()
        while True:
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            data.extend(chunk)
            if len(data) > limit:
                raise RuntimeError("Risposta troppo grande.")
            if on_progress and total > 0:
                on_progress(min(100, int(len(data) * 100 / total)))
    if len(data) > limit:
        raise RuntimeError("Risposta troppo grande.")
    return bytes(data)


def latest_version():
    tag = json.loads(fetch(API, 2 * 1024 * 1024))["tag_name"]
    if not isinstance(tag, str) or not VERSION.fullmatch(tag):
        raise RuntimeError("Release ufficiale non riconosciuta.")
    return tag


def check_updates(executable=None):
    try:
        current = read_version(executable or resolve_engine())
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        current = None
    latest = latest_version()
    return current, latest, current is None or version_key(latest) > version_key(current)


def expected_hash(manifest, name):
    for line in manifest.decode("utf-8").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name and re.fullmatch(r"[a-fA-F0-9]{64}", parts[0]):
            return parts[0].lower()
    raise RuntimeError("Checksum ufficiale mancante.")


def install_update(version, on_output=print, on_progress=None):
    if not VERSION.fullmatch(version):
        raise ValueError("Versione non valida.")
    try:
        current = read_version(resolve_engine())
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        current = None
    if current and version_key(version) <= version_key(current):
        return False
    name = asset_name()
    base = f"{BASE}/{version}"
    on_output("Scaricamento checksum ufficiale...")
    digest = expected_hash(fetch(f"{base}/SHA2-256SUMS", 1024 * 1024), name)
    on_output("Scaricamento motore yt-dlp...")
    data = fetch(f"{base}/{name}", MAX_BINARY, on_progress) if on_progress else fetch(f"{base}/{name}", MAX_BINARY)
    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError("Checksum non valido. Aggiornamento annullato.")
    target = managed_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    backup = target.with_name(target.stem + ".previous" + target.suffix)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        candidate = Path(tmp) / target.name
        candidate.write_bytes(data)
        candidate.chmod(0o700)
        if read_version(candidate) != version:
            raise RuntimeError("La versione scaricata non corrisponde alla release.")
        if target.exists():
            old = Path(tmp) / "backup"
            shutil.copy2(target, old)
            os.replace(old, backup)
        os.replace(candidate, target)
    on_output(f"Motore verificato e aggiornato: {version}")
    return True


def rollback():
    target = managed_path()
    backup = target.with_name(target.stem + ".previous" + target.suffix)
    if backup.is_file():
        read_version(backup)
        os.replace(backup, target)
        return True
    if target.is_file() and shutil.which("yt-dlp"):
        target.unlink()
        return True
    return False


def update_suggested(message):
    value = message.lower()
    ordinary = ("429", "too many requests", "private video", "video unavailable", "unsupported url",
                "permission denied", "no space left", "timed out", "unable to download webpage",
                "sign in to confirm", "ffmpeg not found")
    if any(item in value for item in ordinary):
        return False
    return any(item in value for item in ("signature extraction", "nsig extraction", "unable to extract",
                                          "signature solving", "challenge solving"))
