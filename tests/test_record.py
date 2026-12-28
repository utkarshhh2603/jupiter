"""Tests screen_record.py with a made-up picture. The screen is never recorded."""
import os
import sys
import tempfile
import threading
import warnings

warnings.simplefilter("ignore")
import av

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
import screen_record as r

bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("ok   " if ok else "FAIL ", name, "" if ok else detail)


with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "a.mp4")
    seconds, why = r.record(f, minutes=2.5 / 60, test_picture=True)
    c = av.open(f)
    frames = [x.time for x in c.decode(video=0)]
    c.close()
    check("a film with its limit", why == "long" and 2 <= seconds <= 3 and len(frames) > 40 and abs(frames[-1] - seconds) < 0.3, (seconds, why, len(frames), frames[-1:]))
    check("in the right order", frames == sorted(set(frames)))
    stop = threading.Event()
    threading.Timer(1, stop.set).start()
    check("stopped", r.record(os.path.join(d, "b.mp4"), test_picture=True, stop=stop)[1] == "asked")
    space = iter([9 * 1024**3, 1024**3])
    check("the disk gets full while it records", r.record(os.path.join(d, "c.mp4"), test_picture=True, free=lambda p: next(space))[1] == "full")
    try:
        r.record(os.path.join(d, "e.mp4"), test_picture=True, free=lambda p: 1024**3)
        check("a full disk", False)
    except RuntimeError as e:
        check("a full disk: it does not start", "almost full" in str(e) and not os.path.exists(os.path.join(d, "e.mp4")), e)
print("all passed" if not bad else f"{bad} failed")
sys.exit(bool(bad))
