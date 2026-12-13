"""UI strings. Spanish if the system language is Spanish, English otherwise."""

import locale
import os
import sys

STRINGS = {
    "es": {
        "title": "Showdown Replay → MP4",
        "subtitle": "Convierte repeticiones de Pokémon Showdown en vídeo",
        "source": "Enlace de la repetición o archivo descargado",
        "placeholder": "https://replay.pokemonshowdown.com/…",
        "browse": "Archivo…",
        "pick_file": "Elige la repetición descargada",
        "replay_files": "Repetición de Showdown",
        "all_files": "Todos los archivos",
        "speed": "Velocidad",
        "quality": "Calidad",
        "fps": "Fotogramas",
        "layout": "Formato",
        "layouts": {"horizontal": "Horizontal · YouTube", "vertical": "Vertical · TikTok, Reels, Shorts",
                    "both": "Los dos"},
        "log_vertical": "En vertical el registro siempre se muestra debajo del combate.",
        "audio": "Sonido",
        "audios": {"all": "Música y efectos", "effects": "Solo efectos", "none": "Sin sonido"},
        "st_audio": "Montando el sonido…",
        "st_part": "Vídeo {i} de {n} · ",
        "st_done_many": "¡Listo! {n} vídeos guardados.",
        "p2": "Ver desde el lado del jugador 2",
        "log": "Incluir el registro de texto del combate",
        "folder": "Guardar en",
        "change": "Cambiar…",
        "pick_folder": "Elige la carpeta donde guardar los vídeos",
        "create": "Crear vídeo",
        "cancel": "Cancelar",
        "open_video": "Abrir vídeo",
        "open_folder": "Abrir carpeta",
        "speeds": {"hyperfast": "Hiperrápida", "fast": "Rápida", "normal": "Normal",
                   "slow": "Lenta", "reallyslow": "Muy lenta"},
        "ready": "Pega un enlace o elige un archivo y pulsa «Crear vídeo».",
        "hint_realtime": "Cada fotograma se genera uno a uno para que el vídeo salga fluido. Puede tardar algo más que la propia repetición, sobre todo a 1080p y 60 fps.",
        "st_browser": "Abriendo el navegador ({name})…",
        "st_loading": "Cargando la repetición…",
        "st_recording": "Grabando {p1} vs. {p2} · turno {turn}",
        "st_recording_of": "Grabando {p1} vs. {p2} · turno {turn} de {turns}",
        "st_encoding": "Terminando el vídeo…",
        "st_done": "¡Listo! Vídeo guardado.",
        "done_title": "Vídeo creado",
        "error_title": "No se ha podido crear el vídeo",
        "overwrite": "Ya existe {name}. ¿Quieres reemplazarlo?",
        "err_no_source": "Pega un enlace de repetición o elige un archivo .html descargado.",
        "err_file_not_found": "No encuentro el archivo:\n{path}",
        "err_not_showdown": "Eso no parece un enlace de repetición de Pokémon Showdown.",
        "err_not_loaded": "La repetición no ha cargado. Comprueba el enlace o el archivo, "
                          "y que tienes conexión a internet (también hace falta con archivos "
                          "descargados, para cargar los gráficos).",
        "err_no_browser": "No he podido abrir ningún navegador. La app usa Microsoft Edge o "
                          "Google Chrome; comprueba que tienes alguno instalado.\n\nDetalles:\n{details}",
        "err_no_ffmpeg": "No se encuentra ffmpeg.",
        "err_ffmpeg": "Ha fallado la codificación del vídeo.\n\n{details}",
        "err_cancelled": "Grabación cancelada.",
        "err_locked": "No se puede guardar el vídeo porque el archivo está en uso:\n{path}\n\n"
                      "Cierra el reproductor si lo tienes abierto, o elige otra carpeta.",
        "err_unexpected": "Error inesperado:\n{details}",
    },
    "en": {
        "title": "Showdown Replay → MP4",
        "subtitle": "Turn Pokémon Showdown replays into video",
        "source": "Replay link or downloaded file",
        "placeholder": "https://replay.pokemonshowdown.com/…",
        "browse": "File…",
        "pick_file": "Choose the downloaded replay",
        "replay_files": "Showdown replay",
        "all_files": "All files",
        "speed": "Speed",
        "quality": "Quality",
        "fps": "Frame rate",
        "layout": "Format",
        "layouts": {"horizontal": "Horizontal · YouTube", "vertical": "Vertical · TikTok, Reels, Shorts",
                    "both": "Both"},
        "log_vertical": "In vertical videos the log is always shown below the battle.",
        "audio": "Sound",
        "audios": {"all": "Music and effects", "effects": "Effects only", "none": "No sound"},
        "st_audio": "Adding the sound…",
        "st_part": "Video {i} of {n} · ",
        "st_done_many": "Done! {n} videos saved.",
        "p2": "Watch from player 2's side",
        "log": "Include the battle text log",
        "folder": "Save to",
        "change": "Change…",
        "pick_folder": "Choose where to save videos",
        "create": "Create video",
        "cancel": "Cancel",
        "open_video": "Open video",
        "open_folder": "Open folder",
        "speeds": {"hyperfast": "Hyperfast", "fast": "Fast", "normal": "Normal",
                   "slow": "Slow", "reallyslow": "Really slow"},
        "ready": "Paste a link or choose a file, then click “Create video”.",
        "hint_realtime": "Frames are rendered one by one so the video is perfectly smooth. It may take a bit longer than the replay itself, especially at 1080p and 60 fps.",
        "st_browser": "Opening the browser ({name})…",
        "st_loading": "Loading the replay…",
        "st_recording": "Recording {p1} vs. {p2} · turn {turn}",
        "st_recording_of": "Recording {p1} vs. {p2} · turn {turn} of {turns}",
        "st_encoding": "Finishing the video…",
        "st_done": "Done! Video saved.",
        "done_title": "Video created",
        "error_title": "Couldn't create the video",
        "overwrite": "{name} already exists. Replace it?",
        "err_no_source": "Paste a replay link or choose a downloaded .html file.",
        "err_file_not_found": "File not found:\n{path}",
        "err_not_showdown": "That doesn't look like a Pokémon Showdown replay link.",
        "err_not_loaded": "The replay didn't load. Check the link or file and your internet "
                          "connection (downloaded files also need it to load the graphics).",
        "err_no_browser": "Couldn't open a browser. The app uses Microsoft Edge or Google "
                          "Chrome; make sure one of them is installed.\n\nDetails:\n{details}",
        "err_no_ffmpeg": "ffmpeg not found.",
        "err_ffmpeg": "Video encoding failed.\n\n{details}",
        "err_cancelled": "Recording cancelled.",
        "err_locked": "Can't save the video because the file is in use:\n{path}\n\n"
                      "Close it if it's open in a video player, or choose another folder.",
        "err_unexpected": "Unexpected error:\n{details}",
    },
}


def _detect() -> str:
    forced = os.environ.get("REPLAY2MP4_LANG")
    if forced in STRINGS:
        return forced
    codes = []
    if sys.platform == "win32":
        try:
            import ctypes
            lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            codes.append(locale.windows_locale.get(lcid, ""))
        except Exception:
            pass
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        codes.append(os.environ.get(var, ""))
    try:
        codes.append(locale.getlocale()[0] or "")
    except Exception:
        pass
    for c in codes:
        c = (c or "").lower()
        if c.startswith("es") or c.startswith("spanish"):
            return "es"
    return "en"


LANG = _detect()
T = STRINGS[LANG]


def t(key: str, **kw) -> str:
    s = T.get(key, key)
    try:
        return s.format(**kw) if kw else s
    except (KeyError, IndexError):
        return s
