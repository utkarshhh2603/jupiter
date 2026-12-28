"""The learned names (library.py), without sound: only made-up lists and well-known.txt, never the person's own list.
    python test_library.py
Measured with recordings of computer voices (names of the list, new wording, light noise): 151 of 236 right before,
220 after. 112 other titles: 59 before, 86 after, and no learned name was put in for another one."""

import os
import struct
import sys
import tempfile

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
import grammar
import library

sys.stdout.reconfigure(encoding="utf-8")
wrong = 0


def check(what, ok, more=""):
    global wrong
    wrong += not ok
    print(("ok    " if ok else "WRONG ") + what, "" if ok else more)


mine = [{"name": "Szoboszlai", "kind": "name"}, {"name": "Time", "kind": "song", "by": "Pink Floyd"}, {"name": "Perfect Day", "kind": "song", "by": "Lou Reed"},
        {"name": "Pehla Nasha", "kind": "song", "by": "Udit Narayan"}, {"name": "Phoebe Bridgers", "kind": "singer"}, {"name": "Step By Step", "kind": "song", "by": "Whitney Houston"}, {"name": "Moon Song", "kind": "song", "by": "Karen O"}, {"name": "Steps", "kind": "singer"}, {"name": "Some Nights", "kind": "song"}]
lib = library.Library(mine, ["Seedhe Maut", "Tanmay Bhatt"], library.famous())
bad = lambda texts: [-10.0] + [-60.0] * (len(texts) - 1)  # none of the names fits the sound
good = lambda texts: [-10.0] + [-9.0] * (len(texts) - 1)
sentence = "Jupiter, play {}."


def meant(said, fit, sure=0.0):
    return lib.better(sentence.format(said), said, fit, sure)


check("a name that fits the sound is put in", meant("Phoebe Bridges", good) == "Phoebe Bridgers", meant("Phoebe Bridges", good))
check("not when the sound says otherwise", meant("Thunder Road", bad) is None, meant("Thunder Road", bad))
check("a garbled title that Whisper was not sure of", meant("pella nusher", bad, -0.5) == "Pehla Nasha", meant("pella nusher", bad, -0.5))
check("unsure and only a little alike: it stays", lib.better("find Lofi Beats on YouTube", "Lofi Beats", bad, -0.28) is None, lib.better("find Lofi Beats on YouTube", "Lofi Beats", bad, -0.28))
check("the same words when it was sure", meant("pella nusher", bad, -0.05) is None)
check("one word of a longer title is not that title", meant("Perfect", good) != "Perfect Day", meant("Perfect", good))
for said, trap in {"sunflower oil": "Sunflower", "lord ganesh": "Lorde", "divine nine": "Divine", "imagine this": "Imagine", "time travel movies": "Time", "king cobra": "King"}.items():
    only = lambda texts, trap=trap: [-10.0] + [-9.0 if x == sentence.format(trap) else -60.0 for x in texts[1:]]
    check(f"no word gets lost: {said}", meant(said, only) is None, meant(said, only))
famous = library.Library([{"name": "Pritam", "kind": "singer"}], [], library.famous())
flat = lambda texts: [-1.0] + [-60.0] * (len(texts) - 1)
for asked, said, want in (("play the weekend", "the weekend", "The Weeknd"), ("play M&M", "M&M", "Eminem"), ("play freedom", "freedom", None),
                             ("play something by freedom", "freedom", "Pritam"), ("play freedom songs", "freedom", "Pritam"), ("play something by marshmallow", "marshmallow", None), ("show me videos of gorillas", "gorillas", None)):
    got = famous.better(asked, said, flat)
    check(f"sounds like: {asked}", got == want, got)
lib.usual = {"photography", "banking", "meditation"}.__contains__
for said, want in {"photography": None, "meditation": None, "pellanasha": "Pehla Nasha"}.items():
    check(f"an ordinary word stays: {said}", meant(said, good) == want, meant(said, good))
lib.usual = None
check("the same consonants are only a hint", meant("may the season", bad) is None, meant("may the season", bad))
check("a known name stays", meant("Time", good) is None and lib.known("time")["by"] == "Pink Floyd")
check("the person's own spelling wins", lib.known("Tanmay Bhatt")["kind"] == "own" and not lib.known("Tanmay Bhat"))
for said, want in {"अरिजीत सिंह": "Arijit Singh", "पहला नशा": "Pehla Nasha", "सीधे मौत": "Seedhe Maut", "तुम ही हो": "Tum Hi Ho", "गुलाबी आँखें": "Gulabi Aankhen",
                   "समाचार": None, "भजन": None, "शायरी": None, "दिल्ली": None, "क्रिकेट मैच": None, "पुराने गाने": None, "शादी के गाने": None}.items():
    check(f"in Hindi letters: {said}", meant(said, None) == want, meant(said, None))
for said, want in {"songs by Akon": "Akon", "Tanmay Bhatt's latest video": "Tanmay Bhatt", "something by Dave": "Dave", "Sidemen videos": "Sidemen", "Video Games": "Video Games", "lyrics of Time": "Time", "Latest Trends": "Latest Trends"}.items():
    check(f"the name in it: {said}", library.middle(said) == want, library.middle(said))


import types

import voice_listen

names = grammar.Names.load(os.path.join(APP, "apps.json"))
for said, want, fits in (("play Time by Pink Floyd", "Time by Pink Floyd", good), ("play Time by the pink void", "Time by Pink Floyd", good), ("play Time", "Time Pink Floyd", good), ("play Time on YouTube", "Time", good),
                         ("play Step By Step", "Step By Step Whitney Houston", good), ("play Stap by step", "Step By Step Whitney Houston", good), ("play Moon Song", "Moon Song Karen O", good), ("play Tu Jaane Na on YouTube", "Tu Jaane Na", good), ("search KR$NA on Spotify", "KR$NA", good),
                         ("put on some Phoebe Bridges", "Phoebe Bridgers", good), ("play Some Nights", "Some Nights", good), ("play Believer song", "Believer", good), ("play Thunder now", "Thunder", good), ("search Better Now on Spotify", "Better Now", good), ("play Time by Hans Zimmer", "Time by Hans Zimmer", bad), ("play something by Phoebe Bridges", "Phoebe Bridgers", good), ("play Perfect Day by Lou Reed on Spotify", "Perfect Day by Lou Reed", good)):
    ear = voice_listen.Listener(types.SimpleNamespace(quick=True, fit=fits), names, own=["Seedhe Maut"], learned=mine)
    text = f"Jupiter, {said}"
    command, _ = ear.meant(grammar.command(text, names), text, False, -0.1)
    got = command.get("query")
    check(f"in the listener: {said}", library.LEAD.sub("", got) == want, got)


class Broken:  # hears well, but the graphics card fails at the second listening
    quick, named, plain = True, "", ""

    def listen(self, audio):
        pass

    def read(self, hint):
        return "Jupiter, play Thunder Road on Spotify.", -0.1, 0.0

    def fit(self, sentences):
        raise RuntimeError("CUDA failed with error out of memory")


import contextlib
import io

with contextlib.redirect_stdout(io.StringIO()) as shown:
    phrase = types.SimpleNamespace(audio=None, spoken=2.0, began=0.0, ended=2.0, waited=0.0)
    voice_listen.Listener(Broken(), names, own=["Seedhe Maut"], learned=mine).handle(phrase)
check("a request is not lost when the graphics card fails at the second listening", '"query": "Thunder Road"' in shown.getvalue(), shown.getvalue())
command, _ = ear.meant(grammar.command("Jupiter, play Time on Spotify", names), "Jupiter, play Time on Spotify", False, -0.1)
check("the AI is told the singer", command["task"] == "play Time by Pink Floyd on Spotify", command)
command, text = ear.meant(grammar.command("Jupiter, write Phoebe Bridges", names), "Jupiter, write Phoebe Bridges", False, -0.1)
check("dictated words stay", command["text"] == "Phoebe Bridges", command)
wide = voice_listen.Listener(types.SimpleNamespace(quick=False, named="", plain=""), names, learned=mine)  # with the well-known names
for q, want in {"Ed Sheeran ka Perfect": "Perfect by Ed Sheeran", "एड शीरन का परफेक्ट": "परफेक्ट by Ed Sheeran", "अरिजीत सिंह का तुम ही हो": "Tum Hi Ho by Arijit Singh", "Badshah ka gaana Paagal": "Paagal by Badshah",
                "Dil Ka Rishta": "Dil Ka Rishta", "दिल का रिश्ता": "दिल का रिश्ता", "Pyaar Ka Punchnama": "Pyaar Ka Punchnama", "लाल दुपट्टा": "लाल दुपट्टा", "शीला की जवानी": "शीला की जवानी"}.items():
    said = f"Jupiter, {q} lagao"
    command, _ = wide.meant(grammar.command(said, names), said, False, -0.1)
    check(f"singer and title in Hindi: {q}", command.get("query") == want, command)
check("titles as they are said", [library.plain_title(x) for x in ("Shallow - From \"A Star Is Born\"", "Work It (feat. X)", "99 Problems")] == ["Shallow", "Work It", "99 Problems"])


# Learning again when one of the two gives nothing: its old names stay
import json
import tempfile

with tempfile.TemporaryDirectory() as folder:
    before = library.HOME, library.LEARNED, library.learn, library.load, sys.argv
    path = os.path.join(folder, "learned.json")
    library.HOME, library.LEARNED, sys.argv = folder, path, ["library.py"]
    library.load = lambda p=path, load=library.load: load(p)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"names": [{"name": "Old Song", "kind": "song"}, {"name": "Old Channel", "kind": "channel"}]}, f)
    library.learn = lambda pieces: ([{"name": "New Channel", "kind": "channel"}], {"songs": 0, "videos": 3, "searches": 0, "channels": 1})
    with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")):
        library.main()
    now = sorted(x["name"] for x in library.load())
    check("a source that gives nothing keeps its old names", now == ["New Channel", "Old Song"], now)
    with open(os.path.join(folder, "bad.txt"), "wb") as f:
        f.write(b"[song]\nBeliever, \xff\xfe\x00\x81")
    check("a damaged list of famous names", library.famous(os.path.join(folder, "bad.txt")) == [])
    os.remove(os.path.join(folder, "bad.txt"))
    check("no half list is left over", os.listdir(folder) == ["learned.json"], os.listdir(folder))
    library.HOME, library.LEARNED, library.learn, library.load, sys.argv = before


# Spotify's file format, with a made-up song
def pb(n, v):
    body = v.encode() if isinstance(v, str) else v
    return bytes([n << 3 | 2, len(body)]) + body


made = pb(2, pb(1, b"0123456789abcdef") + pb(2, "Some Title") + pb(4, pb(1, b"x" * 16) + pb(2, "Some Singer")))
check("a song is found in Spotify's data", library.song(made) == ("Some Title", ["Some Singer"]), library.song(made))
check("other data gives nothing", library.song(b"\xff\x00garbage") is None and library.song(b"") is None)
check("Snappy: copied parts", library.unpacked(bytes([9, 2 << 2]) + b"abc" + bytes([(6 - 4) << 2 | 1, 3])) == b"abcabcabc")
b = bytes([0, 2, 1]) + b"aaX" + bytes([1, 1, 1]) + b"bY" + struct.pack("<II", 0, 1)
check("a table block", list(library.entries(b)) == [(b"aa", b"X"), (b"ab", b"Y")], list(library.entries(b)))
with tempfile.TemporaryDirectory() as d:
    for name, data in {"empty": b"", "half": b'{"names": [{"na', "other": b"[1, 2]", "wrong": b'{"names": [1, {"x": 2}]}'}.items():
        with open(os.path.join(d, name), "wb") as f:
            f.write(data)
        check(f"a damaged list ({name}) is no list", library.load(os.path.join(d, name)) == [])
    check("no list yet", library.load(os.path.join(d, "none")) == [])
    library.SPOTIFY, library.BRAVE = [os.path.join(d, "*")], d
    check("no Brave and no Spotify", library.from_spotify(0) == [] and library.from_brave(0) == ([], [], []))
print("all passed" if not wrong else f"{wrong} wrong")
sys.exit(bool(wrong))
