"""Entry point: window by default, command line if arguments are given."""

import argparse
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
    a = p.parse_args(argv)
    opt = recorder.Options(source=a.source,
                           output=a.output or recorder.default_filename(a.source),
                           speed=a.speed, quality=a.quality, fps=a.fps,
                           p2=a.p2, with_log=a.log)

    def show(key, params):
        if key == "st_recording" and params.get("turns"):
            key = "st_recording_of"
        print(t(key, **params), flush=True)

    try:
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
