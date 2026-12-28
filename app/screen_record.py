"""Records the main screen into an MP4 file, without sound. Started by quick.ps1, only when the person asks for it.
    python screen_record.py FILE [--minutes 60] [--test-picture]
It stops when a line (or the end) comes on stdin, after --minutes, or when the disk gets full. The first line it prints is "recording"
or "failed: ...", the last one is "saved SECONDS MEGABYTES WHY". Nothing leaves this computer."""
import argparse
import ctypes
import os
import shutil
import sys
import threading
import time
from fractions import Fraction

import av

FPS = 30
KEEP_FREE = 2 * 1024**3  # bytes that stay free on the disk
MOST = {"maxrate": "5M", "bufsize": "10M"}  # never more than about 38 MB a minute; a quiet screen takes much less
ENCODERS = [("h264_nvenc", {"preset": "p5", "rc": "vbr", "cq": "30", **MOST}), ("libx264", {"preset": "veryfast", "crf": "27", **MOST}), ("h264_mf", {})]


def screen():
    """The frames of the main screen, in real pixels, with the mouse pointer."""
    user = ctypes.windll.user32
    user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    size = f"{user.GetSystemMetrics(0)}x{user.GetSystemMetrics(1)}"
    return av.open("desktop", format="gdigrab", options={"framerate": str(FPS), "offset_x": "0", "offset_y": "0", "video_size": size, "draw_mouse": "1"})


def writer(path, width, height):
    """The file and its video, with the first encoder that really works here: first the graphics card, then the processor."""
    why = None
    for name, options in ENCODERS:
        try:
            probe = av.CodecContext.create(name, "w")
            probe.width, probe.height, probe.pix_fmt, probe.time_base, probe.framerate, probe.options = width, height, "yuv420p", Fraction(1, FPS), Fraction(FPS), dict(options)
            probe.open()
            del probe
            # Written in small pieces, so that the file can also be played when the laptop goes off in between.
            out = av.open(path, "w", format="mp4", options={"movflags": "frag_keyframe+empty_moov+default_base_moof"})
            video = out.add_stream(name, rate=FPS, options=dict(options))
            c = video.codec_context
            c.width, c.height, c.pix_fmt, c.time_base, c.gop_size = width, height, "yuv420p", Fraction(1, 1000), FPS * 2
            if name != "h264_mf":
                c.bit_rate = 0  # the quality decides, up to the most
            else:
                c.bit_rate = 4_000_000
            return out, video
        except Exception as e:
            why = e
    raise RuntimeError(f"no encoder works: {why}")


def record(path, minutes=60, test_picture=False, stop=None, free=lambda p: shutil.disk_usage(p).free):
    """Returns (seconds, why it ended)."""
    stop = stop or threading.Event()
    folder = os.path.dirname(os.path.abspath(path))
    if free(folder) < KEEP_FREE * 1.25:
        raise RuntimeError("the disk is almost full")
    source = av.open(f"testsrc=size=640x360:rate={FPS},realtime", format="lavfi") if test_picture else screen()
    out = None
    began = last = None
    looked, why = 0.0, "asked"
    try:
        for frame in source.decode(video=0):
            now = time.monotonic()
            if out is None:
                width, height = frame.width // 2 * 2, frame.height // 2 * 2
                out, video = writer(path, width, height)
                began = time.monotonic()
                now = began
                print("recording", flush=True)
            if stop.is_set():
                break
            if now - began >= minutes * 60:
                why = "long"
                break
            if now - looked > 3:
                looked = now
                if free(folder) < KEEP_FREE:
                    why = "full"
                    break
            at = int((now - began) * 1000)
            if last is not None and at <= last:
                continue
            last = at
            picture = frame.reformat(width, height, "yuv420p")
            picture.pts, picture.time_base = at, Fraction(1, 1000)
            out.mux(video.encode(picture))
    finally:
        try:
            if out:
                out.mux(video.encode(None))
        finally:
            if out:
                out.close()
            source.close()
    return (last or 0) / 1000, why


def main():
    a = argparse.ArgumentParser()
    a.add_argument("file")
    a.add_argument("--minutes", type=float, default=60)
    a.add_argument("--test-picture", action="store_true")
    a = a.parse_args()
    stop = threading.Event()

    def wait():
        sys.stdin.readline()
        stop.set()

    threading.Thread(target=wait, daemon=True).start()
    try:
        seconds, why = record(a.file, a.minutes, a.test_picture, stop)
    except Exception as e:
        print("failed:", " ".join(str(e).split())[:200], flush=True)
        os._exit(1)
    try:
        print(f"saved {seconds:.0f} {os.path.getsize(a.file) / 1048576:.1f} {why}", flush=True)
    except OSError:  # Jupiter was closed: the film is saved all the same
        pass
    os._exit(0)  # the thread still waits for a line


if __name__ == "__main__":
    main()
