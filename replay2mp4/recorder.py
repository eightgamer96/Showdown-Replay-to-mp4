"""
Core recorder: opens a Pokémon Showdown replay (URL or downloaded .html file)
in a headless browser, plays it and encodes the frames to an MP4 file.

How it stays smooth
-------------------
Recording the screen in real time drops frames whenever the computer is busy,
which shows up as stutter. Instead, the page's clock is controlled: time is
paused and advanced exactly one frame (1/30 or 1/60 s) at a time, and a
screenshot is taken after each step. Every frame is therefore exact, however
fast or slow the computer is.

Showdown animates everything with JavaScript timers (jQuery), which follow
that clock. Pokémon sprites are animated GIFs, which do not: the browser plays
them in real time. So GIFs are intercepted, decoded into frames (Pillow) and
swapped on each step according to the same clock.

The battle is pinned to the top-left corner, the viewport is made exactly the
size of the battle (640x360 CSS px) and rendered at 2x or 3x pixel density for
720p or 1080p.
"""

from __future__ import annotations

import base64
import io
import queue
import threading
import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

SPEEDS = ["hyperfast", "fast", "normal", "slow", "reallyslow"]
QUALITIES = {"720p": 720, "1080p": 1080}  # short side of the video, in pixels
LAYOUTS = ["horizontal", "vertical"]
AUDIO_MODES = ["all", "effects", "none"]  # music + effects, effects only, silent
SAMPLE_RATE = 48000

BATTLE_W, BATTLE_H = 640, 360
LOG_W = 300

# Vertical (9:16) layout, in CSS px: 640 wide, so Showdown never shrinks the
# battle. Header on top, battle at full width, battle log filling the rest.
# Header + battle sit inside the area TikTok/Reels/Shorts leave uncovered.
V_H = 1138          # 640 * 16 / 9
V_HEADER = 210

# The battle object lives in window.battle (replay website) or in
# Replays.battle (downloaded replay files, replay-embed.js).
JS_BATTLE = "(window.battle || (typeof Replays !== 'undefined' && Replays.battle) || null)"


class RecorderError(Exception):
    """Error with a message that can be shown to the user."""

    def __init__(self, key: str, **kwargs):
        self.key = key
        self.kwargs = kwargs
        super().__init__(key)


@dataclass
class Options:
    source: str
    output: str
    speed: str = "fast"
    quality: str = "1080p"
    fps: int = 30
    p2: bool = False
    with_log: bool = False
    layout: str = "horizontal"
    audio: str = "all"
    max_minutes: float = 40


Progress = Callable[[str, dict], None]  # (message key, params)


# --------------------------------------------------------------------- helpers

def _clean_path(text: str) -> str:
    return text.strip().strip('"').strip("'")


def is_local_file(source: str) -> bool:
    p = _clean_path(source)
    return p.lower().endswith((".html", ".htm")) and os.path.isfile(p)


def resolve_source(source: str, p2: bool) -> str:
    source = source.strip()
    if not source:
        raise RecorderError("err_no_source")
    if is_local_file(source):
        return Path(_clean_path(source)).resolve().as_uri()
    if not source.startswith("http") and _clean_path(source).lower().endswith((".html", ".htm")):
        raise RecorderError("err_file_not_found", path=_clean_path(source))
    if not source.startswith("http"):
        # Allow pasting only the replay id, e.g. gen9vgc2025regh-123456789
        source = "https://replay.pokemonshowdown.com/" + source
    if not any(h in source for h in ("pokemonshowdown.com", "psim.us", os.environ.get("REPLAY2MP4_TEST_HOST", "\0"))):
        raise RecorderError("err_not_showdown")
    base = source.split("#")[0].split("?")[0]
    return base + ("?p2" if p2 else "")


def default_filename(source: str, layout: str = "horizontal") -> str:
    if is_local_file(source):
        stem = Path(_clean_path(source)).stem
    else:
        stem = source.strip().rstrip("/").split("/")[-1].split("?")[0]
    stem = re.sub(r"[^A-Za-z0-9_-]", "", stem) or "replay"
    return stem + ("_vertical" if layout == "vertical" else "") + ".mp4"


def ffmpeg_path() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        exe = shutil.which("ffmpeg")
        if exe:
            return exe
    raise RecorderError("err_no_ffmpeg")


# Browsers to try, in order. Installed Edge/Chrome first: they need no extra
# download and are the most stable on Windows. Then Playwright's Chromium.
BROWSERS = [
    ("Microsoft Edge", dict(channel="msedge")),
    ("Google Chrome", dict(channel="chrome")),
    ("Chromium", dict()),
    ("Chromium (compat)", dict(args=["--no-sandbox", "--disable-dev-shm-usage",
                                     "--disable-software-rasterizer"])),
    ("Microsoft Edge (window)", dict(channel="msedge", headless=False,
                                     args=["--window-position=-4000,-4000"])),
    ("Chromium (window)", dict(headless=False, args=["--window-position=-4000,-4000"])),
]


def _open_browser(pw, viewport, scale, progress: Progress):
    errors = []
    for name, opts in BROWSERS:
        opts = dict(opts)
        headless = opts.pop("headless", True)
        args = ["--disable-gpu", "--mute-audio", "--hide-scrollbars"] + opts.pop("args", [])
        browser = None
        try:
            progress("st_browser", {"name": name})
            browser = pw.chromium.launch(headless=headless, args=args, **opts)
            context = browser.new_context(viewport=viewport, device_scale_factor=scale,
                                          color_scheme="light")
            page = context.new_page()
            page.evaluate("1 + 1")
            return browser, context, page
        except Exception as ex:  # try the next one
            errors.append(f"{name}: {str(ex).splitlines()[0][:160]}")
            try:
                if browser:
                    browser.close()
            except Exception:
                pass
    raise RecorderError("err_no_browser", details="\n".join(errors))


def geometry(layout: str, quality: str, with_log: bool):
    """Returns (viewport css size, device scale factor, output size, log shown)."""
    short = QUALITIES.get(quality, 1080)
    if layout == "vertical":
        out_w, out_h = short, round(short * 16 / 9)
        return {"width": BATTLE_W, "height": V_H}, out_w / BATTLE_W, (out_w, out_h), True
    css_w = BATTLE_W + (LOG_W if with_log else 0)
    scale = short / BATTLE_H
    return {"width": css_w, "height": BATTLE_H}, scale, (round(css_w * scale), short), with_log


def _vertical_css() -> str:
    top = V_HEADER
    log_top = V_HEADER + BATTLE_H
    return f"""
    html, body {{ overflow: hidden !important; background: #0e1116 !important; }}
    body > *:not(#r2m-header):not(.battle):not(.battle-log) {{ visibility: hidden !important; }}
    .battle, .battle * {{ visibility: visible !important; }}
    .battle {{
        position: fixed !important; top: {top}px !important; left: 0 !important;
        width: {BATTLE_W}px !important; height: {BATTLE_H}px !important;
        margin: 0 !important; border: 0 !important; transform: none !important;
        z-index: 2147483600 !important;
    }}
    .battle-log:not(.battle-log-inline) {{
        visibility: visible !important;
        position: fixed !important; top: {log_top}px !important; left: 0 !important;
        right: auto !important; bottom: auto !important;
        width: {BATTLE_W}px !important; height: {V_H - log_top}px !important;
        margin: 0 !important; border: 0 !important; box-sizing: border-box !important;
        padding: 6px 10px 120px !important; z-index: 2147483600 !important;
        background: #eef2f5 !important; color: #000 !important;
        font-size: 17px !important; line-height: 1.35 !important; overflow: hidden !important;
    }}
    .battle-log:not(.battle-log-inline) * {{ visibility: visible !important; }}
    .battle-log .chat {{ font-size: 15px !important; }}
    .battle-log h2 {{ font-size: 21px !important; }}
    .battle-log-add, .battle-log-inline, #replay-undercontrols, iframe {{ display: none !important; }}
    #r2m-header {{
        position: fixed; top: 0; left: 0; width: {BATTLE_W}px; height: {V_HEADER}px;
        box-sizing: border-box; padding: 78px 28px 0; z-index: 2147483601;
        background: linear-gradient(180deg, #0e1116 0%, #161b24 100%);
        font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif; color: #fff;
        text-align: center; visibility: visible !important;
    }}
    #r2m-header * {{ visibility: visible !important; }}
    #r2m-header .fmt {{ font-size: 17px; letter-spacing: .08em; text-transform: uppercase;
        color: #9aa4b2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
    #r2m-header .vs {{ display: flex; align-items: center; justify-content: center;
        gap: 18px; margin-top: 12px; }}
    #r2m-header .p {{ flex: 1 1 0; font-size: 34px; font-weight: 700; white-space: nowrap;
        overflow: hidden; text-overflow: ellipsis; }}
    #r2m-header .p1 {{ text-align: right; color: #7cc0ff; }}
    #r2m-header .p2 {{ text-align: left; color: #ff8a8a; }}
    #r2m-header .x {{ flex: none; font-size: 22px; font-weight: 800; color: #0e1116;
        background: #f5c542; border-radius: 8px; padding: 2px 10px; }}
    """


HEADER_JS = """([fmt, a, b]) => {
    let h = document.getElementById('r2m-header');
    if (!h) { h = document.createElement('div'); h.id = 'r2m-header'; document.body.appendChild(h); }
    h.innerHTML = '<div class="fmt"></div><div class="vs"><div class="p p1"></div>'
        + '<div class="x">VS</div><div class="p p2"></div></div>';
    h.querySelector('.fmt').textContent = fmt;
    h.querySelector('.p1').textContent = a;
    h.querySelector('.p2').textContent = b;
}"""


def _pin_css(with_log: bool) -> str:
    """CSS that pins the battle (and optionally the log) to the top-left corner."""
    css = f"""
    html, body {{ overflow: hidden !important; }}
    .battle {{
        position: fixed !important; top: 0 !important; left: 0 !important;
        width: {BATTLE_W}px !important; height: {BATTLE_H}px !important;
        margin: 0 !important; border: 0 !important; z-index: 2147483600 !important;
    }}
    #replay-undercontrols, .ad, [id^="pw-"], [class*="ramp"], iframe {{ display: none !important; }}
    """
    if with_log:
        css += f"""
    .battle-log:not(.battle-log-inline) {{
        position: fixed !important; top: 0 !important; left: {BATTLE_W}px !important;
        right: auto !important; width: {LOG_W}px !important; height: {BATTLE_H}px !important;
        margin: 0 !important; border: 0 !important; border-left: 1px solid #AAA !important;
        box-sizing: border-box !important; z-index: 2147483600 !important;
        background: #EEF2F5 !important; color: #000 !important;
    }}
    """
    return css




# ------------------------------------------------------------- animated GIFs

def _decode_gif(data: bytes) -> Optional[dict]:
    """Split an animated GIF into PNG frames + durations (ms). None if static."""
    try:
        from PIL import Image, ImageSequence
        im = Image.open(io.BytesIO(data))
        if getattr(im, "n_frames", 1) <= 1 or im.n_frames > 400:
            return None
        frames, durations = [], []
        for fr in ImageSequence.Iterator(im):
            d = fr.info.get("duration", 100) or 100
            durations.append(100 if d <= 10 else d)  # same rule as browsers
            buf = io.BytesIO()
            fr.convert("RGBA").save(buf, "PNG", compress_level=1)
            frames.append(base64.b64encode(buf.getvalue()).decode("ascii"))
        return {"d": durations, "f": frames}
    except Exception:
        return None


# Runs in the page before any of its scripts.
PAGE_SCRIPT = r"""
(() => {
  const R = window.__r2m = { gifs: {}, ours: new Set() };
  R.add = async (metas) => {
    const waits = [];
    for (const [url, m] of Object.entries(metas)) {
      if (R.gifs[url]) continue;
      const urls = m.f.map(b64 => {
        const bin = atob(b64), arr = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
        const u = URL.createObjectURL(new Blob([arr], { type: 'image/png' }));
        R.ours.add(u);
        const img = new Image(); img.src = u;
        waits.push(img.decode().catch(() => {}));
        return u;
      });
      const total = m.d.reduce((a, b) => a + b, 0);
      R.gifs[url] = { d: m.d, urls, total };
    }
    await Promise.all(waits);
  };
  R.frameAt = (g, t) => {
    let x = t % g.total;
    for (let i = 0; i < g.d.length; i++) { if (x < g.d[i]) return i; x -= g.d[i]; }
    return g.d.length - 1;
  };
  // Swap every animated GIF <img> to the frame for virtual time t.
  R.apply = (t) => {
    for (const img of document.images) {
      const cur = img.getAttribute('src');
      if (!cur) continue;
      if (!R.ours.has(cur)) img.__r2mOrig = img.src;      // new or changed by the page
      const g = R.gifs[img.__r2mOrig];
      if (!g) continue;
      const u = g.urls[R.frameAt(g, t)];
      if (cur !== u) img.src = u;
    }
  };
  R.allLoaded = () => {
    for (const img of document.images) {
      if (!img.complete && img.offsetParent !== null) return false;
    }
    return true;
  };
})();
"""


# Showdown sends every sound effect (Pokémon cries, moves...) through
# BattleSound.playSound, and music through BattleBGM objects with loop points.
# Instead of playing them, write down what plays and when (virtual clock);
# the soundtrack is rebuilt from that list after recording.
SOUND_JS = r"""(mode) => {
  const R = window.__r2m;
  R.sounds = []; R.bgmSeq = 0;
  const BS = (typeof BattleSound !== 'undefined') ? BattleSound : window.BattleSound;
  if (!BS) return false;
  const client = (window.Config && Config.routes && Config.routes.client) || 'play.pokemonshowdown.com';
  const proto = location.protocol === 'http:' ? 'http:' : 'https:';
  const abs = (u) => {
    if (!u) return u;
    if (/^https?:/.test(u)) return u;
    if (u.startsWith('//')) return 'https:' + u;
    return proto + '//' + client + '/' + u.replace(/^\//, '');
  };
  BS.playSound = function (url, volume) {
    if (volume) R.sounds.push({k: 'fx', t: Date.now(), url: abs(url), vol: volume});
  };
  const patch = (bgm) => {
    if (!bgm || bgm.__r2m) return bgm;
    bgm.__r2m = ++R.bgmSeq;
    bgm.actuallyResume = function () {
      if (this !== BS.currentBgm()) return;
      if (this.isActuallyPlaying) return;
      this.isActuallyPlaying = true;
      R.sounds.push({k: 'on', t: Date.now(), id: this.__r2m, url: abs(this.url),
                     ls: this.loopstart, le: this.loopend, rw: !!this.willRewind,
                     vol: BS.bgmVolume});
      this.willRewind = false;
    };
    bgm.actuallyPause = function () {
      if (!this.isActuallyPlaying) return;
      this.isActuallyPlaying = false;
      R.sounds.push({k: 'off', t: Date.now(), id: this.__r2m});
    };
    bgm.updateTime = function () {};
    return bgm;
  };
  const load = BS.loadBgm.bind(BS);
  BS.loadBgm = function (...a) { return patch(load(...a)); };
  (BS.bgm || []).forEach(patch);
  if (mode === 'none') {
    try { BS.setMute(true); } catch (e) { BS.muted = true; }
  } else {
    BS.muted = false;
    if (!BS.effectVolume) BS.effectVolume = 50;
    if (!BS.bgmVolume) BS.bgmVolume = 50;
  }
  return true;
}"""


def _decode_audio(data: bytes) -> "object":
    """Any audio file -> mono float32 numpy array at SAMPLE_RATE."""
    import numpy as np
    creation = 0x08000000 if sys.platform == "win32" else 0
    r = subprocess.run([ffmpeg_path(), "-v", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "1",
                        "-ar", str(SAMPLE_RATE), "pipe:1"],
                       input=data, capture_output=True, creationflags=creation)
    if r.returncode != 0:
        return np.zeros(0, np.float32)
    return np.frombuffer(r.stdout, np.float32).copy()


def build_soundtrack(events: list, t0: float, duration: float, files: dict,
                     mode: str, wav_path: str) -> bool:
    """Mixes the recorded sound events into a WAV file. Returns False if silent."""
    import wave
    import numpy as np

    n = int(round(duration * SAMPLE_RATE))
    track = np.zeros(n, np.float32)
    cache: dict = {}

    def pcm(url):
        if url not in cache:
            cache[url] = _decode_audio(files[url]) if url in files else np.zeros(0, np.float32)
        return cache[url]

    def at(t_ms):  # virtual time -> sample index in the video
        return int(round((t_ms - t0) / 1000 * SAMPLE_RATE))

    def add(samples, start, gain):
        if start < 0:
            samples = samples[-start:]
            start = 0
        end = min(n, start + len(samples))
        if end > start:
            track[start:end] += samples[:end - start] * gain

    any_sound = False
    for e in events:
        if e.get("k") == "fx":
            s = pcm(e["url"])
            if len(s):
                add(s, at(e["t"]), e.get("vol", 50) / 100)
                any_sound = True

    if mode == "all":
        pos: dict = {}       # bgm id -> position in the song (samples)
        active: dict = {}    # bgm id -> on-event
        end_t = t0 + duration * 1000

        def render(on, t_end):
            song = pcm(on["url"])
            if not len(song):
                return
            ls = int(on.get("ls", 0) / 1000 * SAMPLE_RATE)
            le = int(on.get("le", 0) / 1000 * SAMPLE_RATE)
            loops = 0 <= ls < le <= len(song)
            p = 0 if on["rw"] else pos.get(on["id"], 0)
            start, stop = at(on["t"]), at(t_end)
            length = max(0, stop - start)
            out = np.zeros(length, np.float32)
            i = 0
            while i < length:
                seg_end = le if loops else len(song)
                if p >= seg_end:
                    if not loops:
                        break
                    p = ls
                take = min(seg_end - p, length - i)
                out[i:i + take] = song[p:p + take]
                i += take
                p += take
            pos[on["id"]] = p
            add(out, start, on.get("vol", 50) / 100)

        for e in sorted(events, key=lambda x: x["t"]):
            if e.get("k") == "on":
                active[e["id"]] = e
            elif e.get("k") == "off" and e["id"] in active:
                render(active.pop(e["id"]), e["t"])
                any_sound = True
        for on in active.values():
            render(on, end_t)
            any_sound = True

    if not any_sound:
        return False
    # soft limiter: leave normal levels alone, round off peaks instead of clipping
    a = np.abs(track)
    knee = 0.8
    over = a > knee
    track[over] = np.sign(track[over]) * (knee + (1 - knee) * np.tanh((a[over] - knee) / (1 - knee)))
    pcm16 = (np.clip(track, -1, 1) * 32767).astype("<i2")
    with wave.open(wav_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm16.tobytes())
    return True


def _finalize(tmp: str, output: str) -> str:
    """Moves the finished temp file to its final name.

    The final file can be locked (open in a video player, or being synced by
    OneDrive). Retry for a few seconds, then save under a free name instead of
    failing. Returns the path actually written."""
    for _ in range(12):
        try:
            os.replace(tmp, output)
            return output
        except PermissionError:
            time.sleep(0.5)
    root, ext = os.path.splitext(output)
    for i in range(2, 100):
        alt = f"{root}_{i}{ext}"
        if os.path.exists(alt):
            continue
        try:
            os.replace(tmp, alt)
            return alt
        except PermissionError:
            continue
    raise RecorderError("err_locked", path=output)


class _Encoder:
    """Feeds JPEG frames to ffmpeg from a background thread."""

    def __init__(self, cmd):
        creation = 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                                     creationflags=creation)
        self.q: queue.Queue = queue.Queue(maxsize=90)
        self.count = 0
        self.failed = False
        self.err = b""
        self._t = threading.Thread(target=self._run, daemon=True)
        self._e = threading.Thread(target=self._read_err, daemon=True)
        self._t.start()
        self._e.start()

    def _read_err(self):
        self.err = self.proc.stderr.read()

    def _run(self):
        while True:
            item = self.q.get()
            if item is None:
                break
            if self.failed:
                continue
            try:
                self.proc.stdin.write(item)
                self.count += 1
            except (BrokenPipeError, OSError):
                self.failed = True

    def put(self, data: bytes):
        self.q.put(data)

    def close(self) -> int:
        self.q.put(None)
        self._t.join()
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        code = self.proc.wait()
        self._e.join(timeout=5)
        return code

    def kill(self):
        try:
            self.proc.kill()
        except Exception:
            pass

    def close_quietly(self):
        try:
            self.q.put_nowait(None)
        except Exception:
            pass
        try:
            self.proc.wait(timeout=5)
        except Exception:
            pass


# ---------------------------------------------------------------------- record

def record(opt: Options, progress: Progress = lambda k, p: None,
           cancelled: Callable[[], bool] = lambda: False) -> str:
    from playwright.sync_api import sync_playwright

    if opt.speed not in SPEEDS:
        raise ValueError("speed")
    vertical = opt.layout == "vertical"
    viewport, scale, (out_w, out_h), show_log = geometry(opt.layout, opt.quality, opt.with_log)
    fps = 60 if opt.fps >= 60 else 30
    url = resolve_source(opt.source, opt.p2)
    is_file = url.startswith("file:")
    output = os.path.abspath(opt.output)
    os.makedirs(os.path.dirname(output) or ".", exist_ok=True)
    audio_mode = opt.audio if opt.audio in AUDIO_MODES else "all"
    video_out = output + ".video.mp4"  # renamed to the final name at the end
    sound_events: list = []
    sound_files: dict = {}
    sound_t0 = 0.0

    encoder: Optional[_Encoder] = None

    with sync_playwright() as pw:
        browser, context, page = _open_browser(pw, viewport, scale, progress)
        try:
            # --- intercept animated GIFs so they can follow the virtual clock
            pending: dict = {}

            def on_gif(route):
                try:
                    resp = route.fetch()
                    body = resp.body()
                    route.fulfill(response=resp, body=body)
                except Exception:
                    try:
                        route.continue_()
                    except Exception:
                        pass
                    return
                meta = _decode_gif(body)
                if meta:
                    pending[route.request.url] = meta

            context.route(re.compile(r"\.gif(\?.*)?$", re.I), on_gif)
            context.add_init_script(PAGE_SCRIPT)
            page.clock.install()  # time still flows normally until paused

            progress("st_loading", {})
            page.goto(url, wait_until="domcontentloaded", timeout=90_000)
            try:
                page.wait_for_function(
                    f"() => {{ const b = {JS_BATTLE}; return !!(b && b.scene && b.p1 && b.p1.name); }}",
                    timeout=90_000)
            except Exception:
                raise RecorderError("err_not_loaded")

            page.add_style_tag(content=_vertical_css() if vertical else _pin_css(show_log))
            info = page.evaluate(
                """([speed, p2, isFile]) => {
                    const b = """ + JS_BATTLE + """;
                    const fade = {hyperfast: 40, fast: 50, normal: 300, slow: 500, reallyslow: 1000};
                    const delay = {hyperfast: 1, fast: 1, normal: 1, slow: 1000, reallyslow: 3000};
                    b.messageShownTime = delay[speed];
                    b.messageFadeTime = fade[speed];
                    try { b.scene.updateAcceleration(); } catch (e) {}
                    if (p2 && isFile && !b.viewpointSwitched) b.switchViewpoint();
                    const sel = document.querySelector('select[name=speed]');
                    if (sel) sel.value = speed;
                    const q = (b.stepQueue || []);
                    const turns = q.filter(l => l.startsWith('|turn|')).length;
                    return {p1: b.p1.name, p2: b.p2.name, turns, tier: b.tier || '',
                            switched: !!b.viewpointSwitched};
                }""",
                [opt.speed, opt.p2, is_file])

            hooked = page.evaluate(SOUND_JS, audio_mode)
            if not hooked:
                audio_mode = "none"  # no sound system found: silent video

            if vertical:
                near, far = info["p1"], info["p2"]
                if info["switched"] or (opt.p2 and not is_file):
                    near, far = far, near
                page.evaluate(HEADER_JS, [info["tier"], near, far])

            try:  # let sprites and backgrounds load
                page.wait_for_load_state("networkidle", timeout=8_000)
            except Exception:
                pass
            page.wait_for_timeout(500)

            # Was the battle really pinned at (0,0)? If not, crop.
            box = page.locator(".battle").first.bounding_box() or {}
            crop = None
            if not vertical and (abs(box.get("x", 0)) > 1 or abs(box.get("y", 0)) > 1):
                crop = box

            vf = [f"scale={out_w}:{out_h}:flags=lanczos", "setsar=1"]
            if crop:
                x, y = int(crop["x"] * scale), int(crop["y"] * scale)
                vf.insert(0, f"crop={round(BATTLE_W * scale)}:{round(BATTLE_H * scale)}:"
                             f"{max(0, x)}:{max(0, y)}")
            encoder = _Encoder([
                ffmpeg_path(), "-y", "-loglevel", "error",
                "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                "-vf", ",".join(vf + ["format=yuv420p"]),
                "-c:v", "libx264", "-preset", "fast", "-crf", "16",
                "-tune", "animation", "-r", str(fps), "-movflags", "+faststart", "-an", video_out,
            ])
            cdp = context.new_cdp_session(page)

            def push_gifs():
                if pending:
                    metas = dict(pending)
                    pending.clear()
                    page.evaluate("m => window.__r2m.add(m)", metas)

            # --- pause the clock: from now on, time only moves when we say so
            now_ms = page.evaluate("Date.now()")
            page.clock.pause_at((now_ms + 50) / 1000)
            push_gifs()

            FRAME_JS = """() => {
                const R = window.__r2m, b = """ + JS_BATTLE + """;
                if (R.t0 === undefined) R.t0 = Date.now();  // virtual time of frame 1
                R.apply(Date.now());
                const log = document.querySelector('.battle-log:not(.battle-log-inline)');
                if (log) log.scrollTop = log.scrollHeight;  // always show the latest lines
                // jQuery steps animations every 13 ms; step them exactly now
                try { if (window.jQuery && jQuery.timers.length) jQuery.fx.tick(); } catch (e) {}
                return {loaded: R.allLoaded(), end: !!b.atQueueEnd, turn: b.turn};
            }"""

            def capture() -> dict:
                push_gifs()
                st = page.evaluate(FRAME_JS)
                waited = 0
                while not st["loaded"] and waited < 4000:  # new sprite still loading
                    page.wait_for_timeout(15)
                    waited += 15
                    push_gifs()
                    st = page.evaluate(FRAME_JS)
                shot = cdp.send("Page.captureScreenshot", {
                    "format": "jpeg", "quality": 92, "optimizeForSpeed": True})
                if encoder.failed:
                    raise RecorderError("err_ffmpeg", details=encoder.err.decode("utf-8", "replace"))
                encoder.put(base64.b64decode(shot["data"]))
                return st

            def step(k: int):
                # advance the virtual clock to exactly frame k
                page.clock.run_for(round(k * 1000 / fps) - round((k - 1) * 1000 / fps))

            frame = 0
            for _ in range(round(fps * 0.4)):  # short still at the start
                frame += 1
                step(frame)
                capture()

            page.evaluate(f"() => {JS_BATTLE}.play()")
            progress("st_recording", {"p1": info["p1"], "p2": info["p2"],
                                      "turn": 0, "turns": info["turns"]})
            max_frames = int(opt.max_minutes * 60 * fps)
            last_turn, end_at = -1, None
            while True:
                frame += 1
                step(frame)
                st = capture()
                if st["turn"] != last_turn:
                    last_turn = st["turn"]
                    progress("st_recording", {"p1": info["p1"], "p2": info["p2"],
                                              "turn": last_turn, "turns": info["turns"]})
                if cancelled():
                    raise RecorderError("err_cancelled")
                if end_at is None and (st["end"] or frame >= max_frames):
                    end_at = frame + int(2.5 * fps)  # hold the final screen
                if end_at is not None and frame >= end_at:
                    break
            progress("st_encoding", {})

            if audio_mode != "none":
                got = page.evaluate("() => ({t0: window.__r2m.t0, s: window.__r2m.sounds || []})")
                sound_t0 = got["t0"] or 0
                sound_events = got["s"]
                if audio_mode == "effects":
                    sound_events = [e for e in sound_events if e.get("k") == "fx"]
                for u in {e["url"] for e in sound_events if e.get("url")}:
                    try:
                        r = context.request.get(u, timeout=30_000)
                        if r.ok:
                            sound_files[u] = r.body()
                    except Exception:
                        pass  # a missing sound is skipped, not fatal
        except BaseException:
            if encoder:
                encoder.kill()
                encoder.close_quietly()
            if video_out != output:
                try:
                    os.remove(video_out)
                except OSError:
                    pass
            raise
        finally:
            try:
                browser.close()
            except Exception:
                pass

    code = encoder.close()
    if code != 0 or encoder.count == 0:
        raise RecorderError("err_ffmpeg", details=encoder.err.decode("utf-8", "replace")[-1500:])

    wav = output + ".audio.wav"
    muxed = output + ".mux.mp4"
    try:
        final_tmp = video_out
        if audio_mode != "none":
            progress("st_audio", {})
            duration = encoder.count / fps
            if build_soundtrack(sound_events, sound_t0, duration, sound_files, audio_mode, wav):
                creation = 0x08000000 if sys.platform == "win32" else 0
                r = subprocess.run([
                    ffmpeg_path(), "-y", "-v", "error", "-i", video_out, "-i", wav,
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart",
                    "-f", "mp4", muxed], capture_output=True, creationflags=creation)
                if r.returncode != 0:
                    raise RecorderError("err_ffmpeg",
                                        details=r.stderr.decode("utf-8", "replace")[-1500:])
                final_tmp = muxed
        output = _finalize(final_tmp, output)
    finally:
        for f in (wav, video_out, muxed):
            if os.path.exists(f):
                try:
                    os.remove(f)
                except OSError:
                    pass

    progress("st_done", {"path": output})
    return output
