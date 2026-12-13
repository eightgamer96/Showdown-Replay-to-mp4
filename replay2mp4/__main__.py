"""Entry point: window by default, command line if arguments are given."""

import argparse
import os
import sys

from . import recorder
from .i18n import t


def cli(argv):
    p = argparse.ArgumentParser(prog="replay2mp4",
                                description="Pokémon Showdown replay → MP4")
    p.add_argument("source", help="replay URL or downloaded .html file")
    p.add_argument("-o", "--output")
    p.add_argument("--speed", choices=recorder.SPEEDS, default="fast")
    p.add_argument("--quality", choices=list(recorder.QUALITIES), default="1080p")
    p.add_argument("--fps", type=int, choices=[30, 60], default=30)
    p.add_argument("--p2", action="store_true", help="watch from player 2's side")
    p.add_argument("--log", action="store_true", help="include the battle text log")
    p.add_argument("--layout", choices=recorder.LAYOUTS + ["both"], default="horizontal",
                   help="horizontal (YouTube), vertical 9:16 (TikTok/Reels/Shorts) or both")
    p.add_argument("--audio", choices=recorder.AUDIO_MODES, default="all",
                   help="all (music + effects), effects (no music) or none")
    a = p.parse_args(argv)
    layouts = recorder.LAYOUTS if a.layout == "both" else [a.layout]
    jobs = []
    for lay in layouts:
        out = a.output or recorder.default_filename(a.source, lay)
        if a.output and len(layouts) > 1 and lay == "vertical":
            root, ext = os.path.splitext(a.output)
            out = root + "_vertical" + (ext or ".mp4")
        jobs.append(recorder.Options(source=a.source, output=out, speed=a.speed,
                                     quality=a.quality, fps=a.fps, p2=a.p2,
                                     with_log=a.log, layout=lay, audio=a.audio))

    def show(key, params):
        if key == "st_recording" and params.get("turns"):
            key = "st_recording_of"
        print(t(key, **params), flush=True)

    try:
        for opt in jobs:
            recorder.record(opt, progress=show)
    except recorder.RecorderError as ex:
        print(t(ex.key, **ex.kwargs), file=sys.stderr)
        return 1
    return 0


def main():
    if len(sys.argv) > 1:
        sys.exit(cli(sys.argv[1:]))
    from .gui import main as gui_main
    gui_main()


if __name__ == "__main__":
    main()
