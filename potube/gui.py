"""Minimal desktop interface for Potube."""
import os
import sys
import json
from pathlib import Path
from potube import __version__
import queue
import re
import threading
import tkinter as tk
from tkinter import ttk, filedialog
from urllib.parse import urlsplit

from potube.downloader import download_audio_from_url, default_output_folder, SUPPORTED_QUALITIES

def valid_url(value):
    try:
        parsed = urlsplit(value)
        return parsed.scheme in ("http", "https") and not parsed.username and not parsed.password and parsed.hostname in (
            "youtube.com", "www.youtube.com", "music.youtube.com", "youtu.be", "m.youtube.com"
        )
    except ValueError:
        return False

def settings_path():
    base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".config")))
    return base / "PoTube" / "settings.json"


def load_settings():
    try:
        value = json.loads(settings_path().read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(folder, quality):
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps({"folder": folder, "quality": quality}), encoding="utf-8")
        temp.replace(path)
    except OSError:
        pass


def main():
    smoke_test = "--smoke-test" in sys.argv
    settings = load_settings()
    root = tk.Tk()
    root.title(f"PoTube Desktop — {__version__}")
    root.geometry("640x510")
    root.minsize(540, 470)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TButton", padding=8)
    style.configure("Heading.TLabel", font=("Segoe UI", 22, "bold"))
    frame = ttk.Frame(root, padding=24)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(0, weight=1)
    ttk.Label(frame, text="PoTube", style="Heading.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Label(frame, text="Converti in MP3 i contenuti autorizzati.").grid(row=1, column=0, sticky="w", pady=(0, 16))
    url = tk.StringVar()
    folder = tk.StringVar(value=str(settings.get("folder") or default_output_folder()))
    quality = tk.StringVar(value=settings.get("quality") if settings.get("quality") in SUPPORTED_QUALITIES else "192")
    playlist = tk.BooleanVar()
    cover = tk.BooleanVar()
    status = tk.StringVar(value="Pronto")
    progress = tk.DoubleVar()
    events = queue.Queue()
    stop = threading.Event()
    busy = False
    ttk.Label(frame, text="Link YouTube").grid(row=2, column=0, sticky="w")
    entry = ttk.Entry(frame, textvariable=url)
    entry.grid(row=3, column=0, sticky="ew", pady=(4, 12))
    def paste():
        try:
            url.set(root.clipboard_get().strip())
        except tk.TclError:
            pass
    ttk.Button(frame, text="Incolla", command=paste).grid(row=3, column=1, padx=(8,0), sticky="n")
    ttk.Label(frame, text="Cartella di destinazione").grid(row=4, column=0, sticky="w")
    ttk.Entry(frame, textvariable=folder).grid(row=5, column=0, sticky="ew", pady=(4, 12))
    def browse():
        selected = filedialog.askdirectory()
        if selected:
            folder.set(selected)
    ttk.Button(frame, text="Sfoglia", command=browse).grid(row=5, column=1, padx=(8,0), sticky="n")
    options = ttk.Frame(frame)
    options.grid(row=6, column=0, columnspan=2, sticky="ew", pady=4)
    ttk.Label(options, text="MP3 kbps").pack(side="left")
    ttk.Combobox(options, textvariable=quality, values=SUPPORTED_QUALITIES, state="readonly", width=6).pack(side="left", padx=8)
    ttk.Checkbutton(options, text="Playlist", variable=playlist).pack(side="left", padx=8)
    ttk.Checkbutton(options, text="Copertina", variable=cover).pack(side="left")
    bar = ttk.Progressbar(frame, variable=progress, maximum=100)
    bar.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(12, 4))
    ttk.Label(frame, textvariable=status, wraplength=550).grid(row=9, column=0, columnspan=2, sticky="w")
    log = tk.Text(frame, height=7, wrap="word", state="disabled", font=("Consolas", 9))
    log.grid(row=10, column=0, columnspan=2, sticky="nsew", pady=8)
    frame.rowconfigure(10, weight=1)
    def start():
        nonlocal busy
        if busy:
            return
        link = url.get().strip()
        if not valid_url(link) or not folder.get().strip():
            status.set("Inserisci un link YouTube valido e una cartella.")
            return
        args = dict(url=link, quality=quality.get(), playlist=playlist.get(),
                    output_folder=folder.get(), embed_thumbnail=cover.get())
        save_settings(folder.get(), quality.get())
        log.configure(state="normal")
        log.delete("1.0", "end")
        log.configure(state="disabled")
        busy = True
        stop.clear()
        bar.stop()
        bar.configure(mode="determinate")
        progress.set(0)
        status.set("Download in corso...")
        launch.configure(state="disabled")
        cancel.configure(state="normal")
        def worker():
            try:
                code = download_audio_from_url(**args, on_output=lambda line: events.put(("log", line)), cancelled=stop.is_set)
            except Exception as exc:
                events.put(("log", str(exc)))
                code = 1
            events.put(("done", code))
        threading.Thread(target=worker, daemon=True).start()
    def poll():
        nonlocal busy
        for _ in range(100):
            try:
                kind, value = events.get_nowait()
            except queue.Empty:
                break
            if kind == "done":
                bar.stop()
                bar.configure(mode="determinate")
                busy = False
                launch.configure(state="normal")
                cancel.configure(state="disabled")
                status.set("Completato" if value == 0 else "Annullato" if value == 130 else "Errore: consulta il log.")
                if value == 0:
                    progress.set(100)
            else:
                log.configure(state="normal")
                log.insert("end", value + "\n")
                if int(log.index("end-1c").split(".")[0]) > 500:
                    log.delete("1.0", "101.0")
                log.see("end")
                log.configure(state="disabled")
                match = re.search(r"\\[download\\]\\s+(\\d+(?:\\.\\d+)?)%", value)
                if match:
                    bar.stop()
                    bar.configure(mode="determinate")
                    progress.set(float(match.group(1)))
                    status.set(f"Download del file: {match.group(1)}%")
                elif value.startswith(("[ExtractAudio]", "[Metadata]", "[EmbedThumbnail]")):
                    status.set("Elaborazione MP3...")
                    bar.configure(mode="indeterminate")
                    bar.start(15)
        root.after(100, poll)
    def open_folder():
        from pathlib import Path
        from tkinter import messagebox
        import subprocess
        import sys
        path = Path(folder.get()).expanduser()
        if not path.is_dir():
            messagebox.showinfo("PoTube", "La cartella non esiste ancora.")
            return
        if os.name == "nt":
            os.startfile(str(path))
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
    buttons = ttk.Frame(frame)
    buttons.grid(row=7, column=0, columnspan=2, sticky="ew", pady=8)
    launch = ttk.Button(buttons, text="Scarica MP3", command=start)
    launch.pack(side="left", fill="x", expand=True)
    def request_cancel():
        stop.set()
        status.set("Annullamento in corso...")
        cancel.configure(state="disabled")
    cancel = ttk.Button(buttons, text="Annulla", command=request_cancel, state="disabled")
    cancel.pack(side="left", padx=6)
    ttk.Button(buttons, text="Apri cartella", command=open_folder).pack(side="left")
    def close():
        if busy:
            stop.set()
            status.set("Annullamento in corso. Chiudi dopo la fine del download.")
        else:
            root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)
    root.after(100, poll)
    entry.focus_set()
    if smoke_test:
        root.update_idletasks()
        root.update()
        root.destroy()
    else:
        root.mainloop()

if __name__ == "__main__":
    main()
