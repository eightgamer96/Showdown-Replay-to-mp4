"""Desktop window (tkinter + Sun Valley theme)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import recorder
from .i18n import t

APP_DIR_NAME = "ShowdownReplayToMP4"


# ------------------------------------------------------------------ utilities

def resource(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "assets" / name


def settings_file() -> Path:
    base = os.environ.get("APPDATA") or os.path.join(Path.home(), ".config")
    return Path(base) / APP_DIR_NAME / "settings.json"


def load_settings() -> dict:
    try:
        return json.loads(settings_file().read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data: dict):
    try:
        f = settings_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass


def default_folder() -> str:
    videos = Path.home() / "Videos"
    if not videos.is_dir():
        videos = Path.home()
    return str(videos / "Showdown")


def system_dark_mode() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except Exception:
        return False


def open_path(path: str, select: bool = False):
    try:
        if sys.platform == "win32":
            if select:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            else:
                os.startfile(path)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path] if select else ["open", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path) if select else path])
    except Exception:
        pass


# ---------------------------------------------------------------------- window

class App:
    PAD = 20

    def __init__(self, root: tk.Tk):
        self.root = root
        self.cfg = load_settings()
        self.worker: threading.Thread | None = None
        self.cancel_flag = False
        self.last_output: str | None = None
        self.part = ""

        root.title(t("title"))
        root.resizable(False, False)
        try:
            self._icon = tk.PhotoImage(file=str(resource("icon.png")))
            root.iconphoto(True, self._icon)
        except Exception:
            pass

        self.dark = system_dark_mode()
        try:
            import sv_ttk
            sv_ttk.set_theme("dark" if self.dark else "light")
        except Exception:
            pass

        style = ttk.Style()
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 17))
        muted = "#9a9a9a" if self.dark else "#6b6b6b"
        style.configure("Muted.TLabel", foreground=muted)
        self.muted = muted
        style.configure("Field.TLabel", font=("Segoe UI Semibold", 10))

        self.v_source = tk.StringVar()
        self.v_speed = tk.StringVar(value=t("speeds")[self.cfg.get("speed", "fast")])
        self.v_quality = tk.StringVar(value=self.cfg.get("quality", "1080p"))
        self.v_fps = tk.StringVar(value=str(self.cfg.get("fps", 30)))
        self.v_p2 = tk.BooleanVar(value=False)
        self.v_log = tk.BooleanVar(value=bool(self.cfg.get("with_log", False)))
        self.layout_key = self.cfg.get("layout", "horizontal")
        if self.layout_key not in ("horizontal", "vertical", "both"):
            self.layout_key = "horizontal"
        self.v_layout = tk.StringVar(value=t("layouts")[self.layout_key])
        audio_key = self.cfg.get("audio", "all")
        if audio_key not in recorder.AUDIO_MODES:
            audio_key = "all"
        self.v_audio = tk.StringVar(value=t("audios")[audio_key])
        self.v_folder = tk.StringVar(value=self.cfg.get("folder") or default_folder())
        self.v_status = tk.StringVar(value=t("ready"))

        self._build()
        self._prefill_from_clipboard()
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    # -------------------------------------------------------------- layout
    def _build(self):
        P = self.PAD
        f = ttk.Frame(self.root, padding=(P + 4, P, P + 4, P))
        f.grid(sticky="nsew")
        f.columnconfigure(0, weight=1)

        ttk.Label(f, text=t("title"), style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(f, text=t("subtitle"), style="Muted.TLabel", foreground=self.muted).grid(row=1, column=0, sticky="w",
                                                                     pady=(0, 16))

        # source
        ttk.Label(f, text=t("source"), style="Field.TLabel").grid(row=2, column=0, sticky="w")
        src = ttk.Frame(f)
        src.grid(row=3, column=0, sticky="we", pady=(4, 14))
        src.columnconfigure(0, weight=1)
        self.e_source = ttk.Entry(src, textvariable=self.v_source, width=58)
        self.e_source.grid(row=0, column=0, sticky="we")
        ttk.Button(src, text=t("browse"), command=self._pick_file).grid(row=0, column=1,
                                                                       padx=(8, 0))
        self.e_source.focus_set()

        # format + sound
        top = ttk.Frame(f)
        top.grid(row=4, column=0, rowspan=2, sticky="we", pady=(0, 14))
        lay = ttk.Frame(top)
        lay.grid(row=0, column=0, sticky="w")
        ttk.Label(lay, text=t("layout"), style="Field.TLabel").grid(row=0, column=0, sticky="w")
        self.c_layout = ttk.Combobox(lay, textvariable=self.v_layout, state="readonly", width=30,
                                     values=[t("layouts")[k] for k in ("horizontal", "vertical", "both")])
        self.c_layout.grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.c_layout.bind("<<ComboboxSelected>>", lambda _e: self._layout_changed())
        snd = ttk.Frame(top)
        snd.grid(row=0, column=1, sticky="w", padx=(16, 0))
        ttk.Label(snd, text=t("audio"), style="Field.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Combobox(snd, textvariable=self.v_audio, state="readonly", width=17,
                     values=[t("audios")[k] for k in recorder.AUDIO_MODES]).grid(
            row=1, column=0, sticky="w", pady=(4, 0))

        # options
        opts = ttk.Frame(f)
        opts.grid(row=6, column=0, sticky="we")
        speed_names = [t("speeds")[s] for s in recorder.SPEEDS]
        self._combo(opts, 0, t("speed"), self.v_speed, speed_names, 13)
        self._combo(opts, 1, t("quality"), self.v_quality, list(recorder.QUALITIES), 9)
        self._combo(opts, 2, t("fps"), self.v_fps, ["30", "60"], 6)

        checks = ttk.Frame(f)
        checks.grid(row=7, column=0, sticky="w", pady=(12, 14))
        ttk.Checkbutton(checks, text=t("p2"), variable=self.v_p2).grid(row=0, column=0,
                                                                     sticky="w")
        self.chk_log = ttk.Checkbutton(checks, text=t("log"), variable=self.v_log)
        self.chk_log.grid(row=1, column=0, sticky="w", pady=(4, 0))
        self.l_logv = ttk.Label(checks, text=t("log_vertical"), style="Muted.TLabel",
                                foreground=self.muted)
        self.l_logv.grid(row=2, column=0, sticky="w", padx=(28, 0))
        self._layout_changed()

        # output folder
        ttk.Label(f, text=t("folder"), style="Field.TLabel").grid(row=8, column=0, sticky="w")
        fold = ttk.Frame(f)
        fold.grid(row=9, column=0, sticky="we", pady=(4, 18))
        fold.columnconfigure(0, weight=1)
        ttk.Entry(fold, textvariable=self.v_folder, state="readonly").grid(row=0, column=0,
                                                                          sticky="we")
        ttk.Button(fold, text=t("change"), command=self._pick_folder).grid(row=0, column=1,
                                                                          padx=(8, 0))

        # action + progress
        self.b_create = ttk.Button(f, text=t("create"), style="Accent.TButton",
                                   command=self._start_or_cancel)
        self.b_create.grid(row=10, column=0, sticky="we", ipady=4)

        self.progress = ttk.Progressbar(f, mode="determinate", maximum=100)
        self.progress.grid(row=11, column=0, sticky="we", pady=(14, 6))
        ttk.Label(f, textvariable=self.v_status, wraplength=480).grid(row=12, column=0,
                                                                      sticky="w")
        ttk.Label(f, text=t("hint_realtime"), style="Muted.TLabel", foreground=self.muted,
                  wraplength=480).grid(
            row=13, column=0, sticky="w", pady=(2, 0))

        self.result = ttk.Frame(f)
        self.result.grid(row=14, column=0, sticky="w", pady=(12, 0))
        ttk.Button(self.result, text=t("open_video"),
                   command=lambda: self.last_output and open_path(self.last_output)).grid(
            row=0, column=0)
        ttk.Button(self.result, text=t("open_folder"),
                   command=lambda: self.last_output and open_path(self.last_output, True)).grid(
            row=0, column=1, padx=(8, 0))
        self.result.grid_remove()

        self.root.bind("<Return>", lambda _e: self._start_or_cancel())

    def _combo(self, parent, col, label, var, values, width):
        box = ttk.Frame(parent)
        box.grid(row=0, column=col, sticky="w", padx=(0 if col == 0 else 16, 0))
        ttk.Label(box, text=label, style="Field.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Combobox(box, textvariable=var, values=values, state="readonly",
                     width=width).grid(row=1, column=0, sticky="w", pady=(4, 0))

    # ------------------------------------------------------------- actions
    def _prefill_from_clipboard(self):
        try:
            clip = self.root.clipboard_get().strip()
        except Exception:
            return
        if clip.startswith("http") and "replay.pokemonshowdown.com/" in clip and "\n" not in clip:
            self.v_source.set(clip)
            self.e_source.icursor("end")

    def _pick_file(self):
        path = filedialog.askopenfilename(
            title=t("pick_file"),
            filetypes=[(t("replay_files"), "*.html *.htm"), (t("all_files"), "*.*")])
        if path:
            self.v_source.set(path)

    def _pick_folder(self):
        path = filedialog.askdirectory(title=t("pick_folder"),
                                       initialdir=self.v_folder.get() or str(Path.home()))
        if path:
            self.v_folder.set(path)

    def _layout_changed(self):
        names = t("layouts")
        self.layout_key = next((k for k, v in names.items() if v == self.v_layout.get()),
                               "horizontal")
        if self.layout_key == "vertical":
            self.chk_log.state(["disabled"])
        else:
            self.chk_log.state(["!disabled"])
        if self.layout_key == "horizontal":
            self.l_logv.grid_remove()
        else:
            self.l_logv.grid()

    def _audio_key(self) -> str:
        names = t("audios")
        return next((k for k, v in names.items() if v == self.v_audio.get()), "all")

    def _speed_key(self) -> str:
        names = t("speeds")
        return next((k for k, v in names.items() if v == self.v_speed.get()), "fast")

    def _set_busy(self, busy: bool):
        self.b_create.configure(text=t("cancel") if busy else t("create"))
        if busy:
            self.result.grid_remove()

    def _start_or_cancel(self):
        if self.worker and self.worker.is_alive():
            self.cancel_flag = True
            return
        source = self.v_source.get().strip()
        if not source:
            messagebox.showwarning(t("title"), t("err_no_source"))
            return
        folder = self.v_folder.get() or default_folder()
        layouts = (recorder.LAYOUTS if self.layout_key == "both" else [self.layout_key])
        jobs = []
        for lay in layouts:
            output = os.path.join(folder, recorder.default_filename(source, lay))
            if os.path.exists(output) and not messagebox.askyesno(
                    t("title"), t("overwrite", name=os.path.basename(output))):
                return
            jobs.append(recorder.Options(source=source, output=output, speed=self._speed_key(),
                                         quality=self.v_quality.get(), fps=int(self.v_fps.get()),
                                         p2=self.v_p2.get(), with_log=self.v_log.get(),
                                         layout=lay, audio=self._audio_key()))
        opt = jobs[0]
        self.cfg.update(speed=opt.speed, quality=opt.quality, fps=opt.fps,
                        with_log=self.v_log.get(), folder=folder, layout=self.layout_key,
                        audio=self._audio_key())
        save_settings(self.cfg)

        self.cancel_flag = False
        self._set_busy(True)
        self.progress.configure(mode="indeterminate", value=0)
        self.progress.start(12)
        self.worker = threading.Thread(target=self._run, args=(jobs,), daemon=True)
        self.worker.start()

    def _run(self, jobs):
        outputs = []
        opt = jobs[0]
        try:
            for i, opt in enumerate(jobs):
                self.part = (t("st_part", i=i + 1, n=len(jobs)) if len(jobs) > 1 else "")
                outputs.append(recorder.record(opt, progress=self._progress_cb,
                                               cancelled=lambda: self.cancel_flag))
            self.root.after(0, self._done, outputs)
        except recorder.RecorderError as ex:
            try:
                os.remove(opt.output)  # remove the incomplete video
            except OSError:
                pass
            self.root.after(0, self._failed, t(ex.key, **ex.kwargs), ex.key == "err_cancelled")
        except Exception as ex:  # noqa: BLE001
            self.root.after(0, self._failed, t("err_unexpected", details=str(ex)), False)

    def _progress_cb(self, key, params):
        self.root.after(0, self._show_progress, key, params)

    def _show_progress(self, key, params):
        if key == "st_recording":
            turns = params.get("turns") or 0
            if turns:
                if str(self.progress.cget("mode")) != "determinate":
                    self.progress.stop()
                    self.progress.configure(mode="determinate")
                self.progress.configure(value=min(100, 100 * params["turn"] / turns))
                self.v_status.set(self.part + t("st_recording_of", **params))
            else:
                self.v_status.set(self.part + t("st_recording", **params))
        elif key == "st_done":
            return
        else:
            self.v_status.set(self.part + t(key, **params))

    def _done(self, outputs):
        self.progress.stop()
        self.progress.configure(mode="determinate", value=100)
        self.last_output = outputs[-1]
        head = t("st_done") if len(outputs) == 1 else t("st_done_many", n=len(outputs))
        self.v_status.set(head + "\n" + "\n".join(os.path.basename(o) for o in outputs))
        self._set_busy(False)
        self.result.grid()

    def _failed(self, message, cancelled):
        self.progress.stop()
        self.progress.configure(mode="determinate", value=0)
        self._set_busy(False)
        self.v_status.set(message.splitlines()[0])
        if not cancelled:
            messagebox.showerror(t("error_title"), message)

    def _on_close(self):
        self.cancel_flag = True
        self.root.destroy()


def main():
    if sys.platform == "win32":
        try:  # crisp text on high-DPI screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()
