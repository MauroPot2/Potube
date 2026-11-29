"""Minimal desktop interface for Potube."""
import os
import sys
import json
from datetime import datetime
from pathlib import Path
from potube import __version__
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from urllib.parse import urlsplit

from potube.downloader import download_audio_from_url, default_output_folder, SUPPORTED_QUALITIES, configure_bundled_tools, doctor
from potube.updater import check_updates, install_update, rollback, update_suggested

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


def save_settings(folder, quality, theme=None):
    try:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps({"folder": folder, "quality": quality, "theme": theme or ctk.get_appearance_mode()}), encoding="utf-8")
        temp.replace(path)
    except OSError:
        pass


def main():
    smoke_test = "--smoke-test" in sys.argv
    settings = load_settings()
    theme = settings.get("theme", "Dark")
    ctk.set_appearance_mode(theme if theme in ("Light", "Dark") else "Dark")
    ctk.set_default_color_theme("blue")
    root = ctk.CTk()
    root.title(f"PoTube — {__version__}")
    root.geometry("700x590")
    root.minsize(600, 550)
    accent = ("#C52E42", "#DC4054")
    hover = ("#A92135", "#B72B40")
    muted = ("#5E6470", "#A4A8B2")
    surface = ("#FFFFFF", "#24252B")
    secondary = ("#E8EAF0", "#363840")
    ink = ("#22242A", "#F1F2F5")
    frame = ctk.CTkScrollableFrame(root, fg_color="transparent", corner_radius=0)
    frame.pack(fill="both", expand=True, padx=22, pady=16)
    frame.grid_columnconfigure(0, weight=1)
    url = tk.StringVar()
    folder = tk.StringVar(value=str(settings.get("folder") or default_output_folder()))
    quality = tk.StringVar(value=settings.get("quality") if settings.get("quality") in SUPPORTED_QUALITIES else "192")
    playlist = tk.BooleanVar()
    cover = tk.BooleanVar()
    status = tk.StringVar(value="Pronto per il download")
    percent = tk.StringVar(value="0%")
    events = queue.Queue()
    stop = threading.Event()
    busy = False
    updating = False
    recent = []
    retry_args = None
    retry_requested = False
    active_args = None
    header = ctk.CTkFrame(frame, fg_color="transparent")
    header.grid(row=0, column=0, sticky="ew", pady=(0,16))
    header.grid_columnconfigure(1, weight=1)
    ctk.CTkLabel(header, text="P", width=48, height=48, corner_radius=12,
                 fg_color=accent, text_color="white", font=ctk.CTkFont(size=28, weight="bold")).grid(row=0,column=0,rowspan=2,padx=(0,12))
    ctk.CTkLabel(header, text="PoTube", font=ctk.CTkFont(size=28, weight="bold")).grid(row=0,column=1,sticky="w")
    ctk.CTkLabel(header, text="Audio downloader", text_color=muted).grid(row=1,column=1,sticky="w")
    def change_theme(value):
        ctk.set_appearance_mode(value)
        save_settings(folder.get(), quality.get(), value)
    theme_picker = ctk.CTkSegmentedButton(header, values=["Light","Dark"], command=change_theme, selected_color=accent, selected_hover_color=hover)
    theme_picker.grid(row=0,column=2,rowspan=2,sticky="e")
    theme_picker.set(ctk.get_appearance_mode())
    card = ctk.CTkFrame(frame, fg_color=surface, corner_radius=16)
    card.grid(row=1,column=0,sticky="ew")
    card.grid_columnconfigure(0,weight=1)
    ctk.CTkLabel(card,text="Nuovo download",font=ctk.CTkFont(size=20,weight="bold")).grid(row=0,column=0,columnspan=2,sticky="w",padx=18,pady=(16,0))
    ctk.CTkLabel(card,text="Scarica solo contenuti autorizzati.",text_color=muted).grid(row=1,column=0,columnspan=2,sticky="w",padx=18,pady=(0,10))
    ctk.CTkLabel(card,text="Link YouTube",text_color=muted).grid(row=2,column=0,sticky="w",padx=18)
    entry = ctk.CTkEntry(card,textvariable=url,height=40,corner_radius=9)
    entry.grid(row=3,column=0,sticky="ew",padx=(18,8),pady=(3,10))
    def paste():
        try:
            url.set(root.clipboard_get().strip())
        except tk.TclError:
            pass
    paste_button = ctk.CTkButton(card,text="Incolla",width=88,height=40,fg_color=secondary,text_color=ink,hover_color=("#D5D8E0","#454852"),command=paste)
    paste_button.grid(row=3,column=1,padx=(0,18),pady=(3,10))
    ctk.CTkLabel(card,text="Qualità MP3 · kbps",text_color=muted).grid(row=4,column=0,sticky="w",padx=18)
    quality_picker = ctk.CTkSegmentedButton(card,values=list(SUPPORTED_QUALITIES),variable=quality,selected_color=accent,selected_hover_color=hover,height=34)
    quality_picker.grid(row=5,column=0,columnspan=2,sticky="ew",padx=18,pady=(3,10))
    options = ctk.CTkFrame(card,fg_color="transparent")
    options.grid(row=6,column=0,columnspan=2,sticky="ew",padx=18,pady=(0,10))
    cover_switch = ctk.CTkSwitch(options,text="Copertina",variable=cover,progress_color=accent)
    cover_switch.pack(side="left",padx=(0,20))
    playlist_switch = ctk.CTkSwitch(options,text="Playlist",variable=playlist,progress_color=accent)
    playlist_switch.pack(side="left")
    ctk.CTkLabel(card,text="Destinazione",text_color=muted).grid(row=7,column=0,sticky="w",padx=18)
    folder_entry = ctk.CTkEntry(card,textvariable=folder,height=38)
    folder_entry.grid(row=8,column=0,sticky="ew",padx=(18,8),pady=(3,12))
    def browse():
        selected = filedialog.askdirectory(parent=root)
        if selected:
            folder.set(selected)
    browse_button = ctk.CTkButton(card,text="Sfoglia",width=88,height=38,fg_color=secondary,text_color=ink,hover_color=("#D5D8E0","#454852"),command=browse)
    browse_button.grid(row=8,column=1,padx=(0,18),pady=(3,12))
    state_card = ctk.CTkFrame(frame,fg_color=surface,corner_radius=16)
    state_card.grid(row=2,column=0,sticky="ew",pady=(12,0))
    state_card.grid_columnconfigure(0,weight=1)
    ctk.CTkLabel(state_card,textvariable=status,font=ctk.CTkFont(size=14,weight="bold"),wraplength=430).grid(row=0,column=0,sticky="w",padx=16,pady=(12,3))
    ctk.CTkLabel(state_card,textvariable=percent,text_color=muted).grid(row=0,column=1,sticky="e",padx=16,pady=(12,3))
    bar = ctk.CTkProgressBar(state_card,progress_color=accent,height=7)
    bar.set(0)
    bar.grid(row=1,column=0,columnspan=2,sticky="ew",padx=16,pady=(4,12))
    log = ctk.CTkTextbox(frame,height=155,wrap="word",state="disabled",font=ctk.CTkFont(family="Courier",size=12))
    log_visible = False
    def toggle_log():
        nonlocal log_visible
        log_visible = not log_visible
        if log_visible:
            log.grid(row=4,column=0,sticky="ew",pady=(4,8))
        else:
            log.grid_remove()
        details.configure(text="Nascondi dettagli" if log_visible else "Mostra dettagli tecnici")
    footer = ctk.CTkFrame(frame,fg_color="transparent")
    footer.grid(row=3,column=0,sticky="ew",pady=(8,0))
    details = ctk.CTkButton(footer,text="Mostra dettagli tecnici",fg_color="transparent",text_color=muted,hover_color=secondary,command=toggle_log)
    details.pack(side="left")
    ctk.CTkLabel(footer,text=f"by MauroPot · {__version__}",text_color=muted).pack(side="right")
    fields = [entry, folder_entry, paste_button, browse_button, quality_picker, cover_switch, playlist_switch]
    def lock_fields(locked):
        for widget in fields:
            widget.configure(state="disabled" if locked else "normal")
    def start(args_override=None):
        nonlocal busy, active_args, retry_args
        if busy or updating:
            return
        recent.clear()
        link = args_override["url"] if args_override else url.get().strip()
        destination = args_override["output_folder"] if args_override else folder.get().strip()
        if not valid_url(link) or not destination:
            status.set("Inserisci un link YouTube valido e una cartella.")
            return
        args = dict(url=link, quality=quality.get(), playlist=playlist.get(),
                    output_folder=folder.get(), embed_thumbnail=cover.get())
        if args_override is not None:
            args = args_override
            url.set(args["url"])
            folder.set(args["output_folder"])
            quality.set(args["quality"])
            quality_picker.set(args["quality"])
            playlist.set(args["playlist"])
            cover.set(args["embed_thumbnail"])
        active_args = args.copy()
        retry_args = None
        retry_button.configure(state="disabled")
        save_settings(folder.get(), quality.get())
        log.configure(state="normal")
        log.delete("1.0", "end")
        log.configure(state="disabled")
        busy = True
        stop.clear()
        bar.stop()
        bar.configure(mode="determinate")
        bar.set(0)
        bar.configure(progress_color=accent)
        percent.set("0%")
        lock_fields(True)
        status.set("Download in corso...")
        launch.configure(state="disabled")
        update_button.configure(state="disabled")
        rollback_button.configure(state="disabled")
        diagnostics_button.configure(state="disabled")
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
        nonlocal busy, updating, retry_args, retry_requested
        for _ in range(100):
            try:
                kind, value = events.get_nowait()
            except queue.Empty:
                break
            if kind == "update_check":
                current, latest, available = value
                if available and confirm("Aggiornamento yt-dlp", f"Installato: {current or 'non presente'}\nDisponibile: {latest}\nInstallare il motore ufficiale verificato?", "Aggiorna"):
                    run_update(lambda: install_update(latest, lambda line: events.put(("update_log", line)), lambda p: events.put(("update_progress", p))))
                else:
                    finish_update("Aggiornamento non eseguito" if available else f"yt-dlp aggiornato: {latest}")
            elif kind == "update_done":
                changed, message = value
                retry = retry_args if changed and retry_requested else None
                finish_update(message)
                if retry is not None:
                    start(retry)
            elif kind == "diagnostics":
                finish_update("Diagnostica completata")
                show_text("Diagnostica", value)
            elif kind == "update_progress":
                bar.stop()
                bar.configure(mode="determinate")
                bar.set(value / 100)
                percent.set(f"{value}%")
            elif kind == "update_error":
                finish_update("Aggiornamento non riuscito")
                messagebox.showerror("PoTube", str(value), parent=root)
            elif kind == "update_log":
                status.set(value)
            elif kind == "done":
                bar.stop()
                bar.configure(mode="determinate")
                busy = False
                lock_fields(False)
                launch.configure(state="normal")
                update_button.configure(state="normal")
                rollback_button.configure(state="normal")
                diagnostics_button.configure(state="normal")
                cancel.configure(state="disabled")
                status.set("Completato" if value == 0 else "Annullato" if value == 130 else "Errore: consulta il log.")
                if value == 0:
                    bar.set(1)
                    bar.configure(progress_color=("#16834B","#43C980"))
                    percent.set("100%")
                    record_history(active_args)
                elif value != 130:
                    bar.configure(progress_color=accent)
                    if not log_visible:
                        toggle_log()
                    if update_suggested("\n".join(recent)):
                        status.set("Possibile incompatibilità: verifica aggiornamenti")
                        retry_args = active_args
                        retry_button.configure(state="normal")
            else:
                recent.append(value)
                if len(recent) > 100:
                    recent.pop(0)
                log.configure(state="normal")
                log.insert("end", value + "\n")
                if int(log.index("end-1c").split(".")[0]) > 500:
                    log.delete("1.0", "101.0")
                log.see("end")
                log.configure(state="disabled")
                match = re.search(r"\\[download\\]\\s+(\\d+(?:\\.\\d+)?)%", value)
                if stop.is_set():
                    continue
                if match:
                    bar.stop()
                    bar.configure(mode="determinate")
                    bar.set(min(1, float(match.group(1))/100))
                    percent.set(f"{match.group(1)}%")
                    status.set(f"Download del file: {match.group(1)}%")
                elif value.startswith(("[ExtractAudio]", "[Metadata]", "[EmbedThumbnail]")):
                    status.set("Elaborazione MP3...")
                    bar.configure(mode="indeterminate")
                    percent.set("…")
                    bar.start()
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
    launch = ctk.CTkButton(card,text="Scarica MP3",height=44,corner_radius=10,fg_color=accent,hover_color=hover,font=ctk.CTkFont(size=15,weight="bold"),command=start)
    launch.grid(row=9,column=0,columnspan=2,sticky="ew",padx=18,pady=(0,16))
    actions = ctk.CTkFrame(state_card,fg_color="transparent")
    actions.grid(row=2,column=0,columnspan=2,sticky="ew",padx=16,pady=(0,12))
    def request_cancel():
        stop.set()
        status.set("Annullamento in corso...")
        cancel.configure(state="disabled")
    cancel = ctk.CTkButton(actions,text="Annulla",command=request_cancel,state="disabled",fg_color=secondary,text_color=ink,hover_color=("#D5D8E0","#454852"))
    cancel.pack(side="left")
    ctk.CTkButton(actions,text="Apri cartella",command=open_folder,fg_color=secondary,text_color=ink,hover_color=("#D5D8E0","#454852")).pack(side="right")
    def finish_update(message):
        nonlocal updating, retry_requested
        updating = False
        retry_requested = False
        lock_fields(False)
        launch.configure(state="normal")
        update_button.configure(state="normal")
        rollback_button.configure(state="normal")
        diagnostics_button.configure(state="normal")
        retry_button.configure(state="normal" if retry_args else "disabled")
        bar.stop()
        bar.configure(mode="determinate")
        bar.set(0)
        percent.set("0%")
        status.set(message)

    def run_update(action):
        def worker():
            try:
                changed = action()
                events.put(("update_done", (changed, "Operazione completata. Puoi riprovare il download." if changed else "Nessuna modifica necessaria.")))
            except Exception as exc:
                events.put(("update_error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def begin_update():
        nonlocal updating
        if busy or updating:
            return False
        updating = True
        lock_fields(True)
        launch.configure(state="disabled")
        update_button.configure(state="disabled")
        rollback_button.configure(state="disabled")
        diagnostics_button.configure(state="disabled")
        retry_button.configure(state="disabled")
        status.set("Verifica del motore yt-dlp...")
        percent.set("…")
        bar.configure(mode="indeterminate", progress_color=accent)
        bar.start()
        return True

    def check_engine(retry=False):
        nonlocal retry_requested
        if not begin_update():
            return
        retry_requested = retry
        def worker():
            try:
                configure_bundled_tools()
                events.put(("update_check", check_updates()))
            except Exception as exc:
                events.put(("update_error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def restore_engine():
        if busy or updating:
            return
        if confirm("Ripristino", "Ripristinare il motore precedente?", "Ripristina") and begin_update():
            configure_bundled_tools()
            run_update(rollback)

    maintenance = ctk.CTkFrame(frame, fg_color="transparent")
    maintenance.grid(row=5, column=0, sticky="ew", pady=(4,8))
    update_button = ctk.CTkButton(maintenance, text="Verifica aggiornamenti", command=check_engine,
                                  fg_color=secondary, text_color=ink, hover_color=("#D5D8E0","#454852"))
    update_button.pack(side="left")
    rollback_button = ctk.CTkButton(maintenance, text="Ripristina motore", command=restore_engine,
                                    fg_color=secondary, text_color=ink, hover_color=("#D5D8E0","#454852"))
    rollback_button.pack(side="right")
    def confirm(title, body, action):
        dialog = ctk.CTkToplevel(root)
        dialog.title(title)
        dialog.geometry("430x240")
        dialog.transient(root)
        answer = [False]
        ctk.CTkLabel(dialog, text=title, font=ctk.CTkFont(size=20, weight="bold")).pack(anchor="w", padx=24, pady=(22,8))
        ctk.CTkLabel(dialog, text=body, wraplength=380, justify="left").pack(anchor="w", padx=24)
        buttons = ctk.CTkFrame(dialog, fg_color="transparent")
        buttons.pack(side="bottom", fill="x", padx=24, pady=20)
        def accept():
            answer[0] = True
            dialog.destroy()
        ctk.CTkButton(buttons, text="Annulla", command=dialog.destroy, fg_color=secondary, text_color=ink).pack(side="left")
        ctk.CTkButton(buttons, text=action, command=accept, fg_color=accent, hover_color=hover).pack(side="right")
        dialog.wait_visibility()
        dialog.grab_set()
        root.wait_window(dialog)
        return answer[0]

    def show_text(title, value):
        dialog = ctk.CTkToplevel(root)
        dialog.title(title)
        dialog.geometry("570x400")
        dialog.transient(root)
        content = ctk.CTkTextbox(dialog, wrap="word")
        content.pack(fill="both", expand=True, padx=16, pady=16)
        content.insert("1.0", value)
        content.configure(state="disabled")
        ctk.CTkButton(dialog, text="Chiudi", command=dialog.destroy, fg_color=accent).pack(pady=(0,16))

    def history_path():
        return settings_path().with_name("history.json")

    def load_history():
        try:
            data = json.loads(history_path().read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def record_history(args):
        if not args:
            return
        try:
            path = history_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            items = [{"date": datetime.now().isoformat(timespec="minutes"), "quality": args["quality"], "playlist": args["playlist"]}] + load_history()
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(items[:30]), encoding="utf-8")
            temp.replace(path)
        except OSError:
            pass

    def show_history():
        rows = [f"{item.get('date', '')}  ·  MP3 {item.get('quality', '')} kbps  ·  {'Playlist' if item.get('playlist') else 'Singolo'}" for item in load_history() if isinstance(item, dict)]
        show_text("Storico locale", "\n".join(rows) or "Nessun download registrato.")

    def diagnostics():
        if not begin_update():
            return
        def worker():
            try:
                lines = []
                doctor(folder_value, on_output=lines.append)
                events.put(("diagnostics", "\n".join(lines)))
            except Exception as exc:
                events.put(("update_error", str(exc)))
        folder_value = folder.get()
        threading.Thread(target=worker, daemon=True).start()

    more = ctk.CTkFrame(frame, fg_color="transparent")
    more.grid(row=6, column=0, sticky="ew", pady=(0,8))
    diagnostics_button = ctk.CTkButton(more, text="Diagnostica", command=diagnostics, fg_color=secondary, text_color=ink)
    diagnostics_button.pack(side="left")
    ctk.CTkButton(more, text="Storico", command=show_history, fg_color=secondary, text_color=ink).pack(side="right")
    retry_button = ctk.CTkButton(frame, text="Aggiorna e riprova", command=lambda: check_engine(True), fg_color=accent, state="disabled")
    retry_button.grid(row=7, column=0, sticky="ew", pady=(0,8))
    def close():
        if updating:
            messagebox.showinfo("PoTube", "Attendi la fine dell’aggiornamento prima di chiudere.", parent=root)
            return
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
