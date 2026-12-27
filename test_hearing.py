"""Tests what voice_listen.py listens to: near sound, one person's voice, and only after the name.
No microphone. Made-up sound, with stand-ins for Whisper and for the voice check. The real ones: test_together.ps1."""

import contextlib
import io
import json
import os
import queue
import sys
import tempfile

import numpy as np

import grammar
import speaker
import voice_listen as v

wrong = 0


def check(name, ok, detail=""):
    global wrong
    wrong += not ok
    print(f"{'ok   ' if ok else 'FAIL '} {name}  {detail}")


def tone(seconds, decibels, pitch=150):
    t = np.arange(int(v.RATE * seconds)) / v.RATE
    return (np.sin(2 * np.pi * pitch * t) * 10 ** (decibels / 20) * np.sqrt(2)).astype(np.float32)


# ---- Near and far sound ----
me, far = tone(1.0, -20), tone(1.0, -36, 220)
check("loudness is right", abs(np.median(v.loudness(me)) + 20) < 0.5)
check("a voice is measured by its loudest second", abs(v.voice_level(np.concatenate([far, me, far, far])) + 20) < 1)
floor = v.floor_for(-20, -36)
out = v.nearby(np.concatenate([far, far, me, far, far]), floor)
r = v.RATE
check("a far hum alone is silent", not v.nearby(np.concatenate([far, far]), floor).any())
check("the near voice is kept whole", np.array_equal(out[2 * r : 3 * r], me))
check("the hum before and after it is gone", not out[: int(1.6 * r)].any() and not out[int(3.4 * r) :].any())
soft = np.concatenate([tone(0.4, -20), tone(0.2, -34), tone(0.4, -20)])
check("a soft syllable inside a word is kept", np.array_equal(v.nearby(soft, floor), soft))
click = np.concatenate([far, tone(0.01, -14), far])
check("a click does not open the way for the hum", not v.nearby(click, floor).any())
check("without a floor nothing changes", v.nearby(far, None) is far)
check("short and empty sound is fine", len(v.nearby(far[:100], floor)) == 100 and len(v.nearby(far[:0], floor)) == 0)
check("a loud room raises the floor, but never above the person", [v.floor_for(-20, x) for x in (-60, -31, -28, -21)] == [-30, -28, -26, -26])

# ---- The limits of the voice check ----
check("short phrases have a lower limit", speaker.limit(0.3) < speaker.limit(1.0) < speaker.limit(3.0))
usual, steady = [0.2, 0.3, 0.17, 0.31, 0.16, 0.28], [0.4, 0.42, 0.45, 0.4, 0.41, 0.43]
check("an ordinary voice keeps the limit", speaker.strictness(usual) == 0)
check("a voice that varies gets a lower one, but not much", -0.08 <= speaker.strictness([0.05, 0.02, 0.1, 0.04]) < 0)
check("a steady voice gets a higher one, but not much", abs(speaker.strictness(steady) - 0.08) < 1e-9)
check("one bad line changes nothing", speaker.strictness([0.17, -0.3, 0.3, 0.28]) == 0)
check("a different voice changes nothing", speaker.strictness(steady, [-0.3]) == speaker.strictness(steady))
check("a voice that is a little alike raises it", abs(speaker.strictness(steady, [0.1]) - 0.15) < 1e-9)
check("the person's own voice in the test does not raise it", speaker.strictness(steady, [0.38]) == speaker.strictness(steady))
same = type("Same", (), {"describe": lambda self, speech: np.eye(192)[0]})()
strict, normal = (speaker.Person(same, np.eye(192)[0], shift) for shift in (0.08, 0.0))
gap = [normal.margin(np.zeros(int(s * v.RATE))) - strict.margin(np.zeros(int(s * v.RATE))) for s in (0.5, 0.9, 1.2, 2.0)]
check("short phrases are not judged more strictly", np.allclose(gap, [0, 0, 0.04, 0.08]), str(np.round(gap, 3)))


# ---- Who may say what. The stand-ins take the words and the voice from a table. ----
class FakeWhisper:
    named, plain = "named", "plain"

    def listen(self, audio):
        self.heard += 1

    def read(self, hint):
        self.hints.append(hint)
        return self.text if hint or not self.again else self.again, self.score, self.silent


class FakePerson:
    def margin(self, speech):
        self.lengths.append(len(speech))
        return self.next


names = grammar.Names.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "apps.json"))
clock = [1000.0]
working = [False]


def fresh():
    w, p = FakeWhisper(), FakePerson()
    w.heard, w.hints, w.score, w.silent, p.lengths = 0, [], -0.1, 0.0, []
    working[0] = False
    clock[0] += 1000
    return v.Listener(w, names, person=p, running=lambda: working[0])


def hear(listener, text, margin=0.2, after=3.0, score=-0.1, again=""):
    """Say text, some seconds after the last phrase. Returns (what went to assistant.ps1, what is on the screen).
    again: what is read without the hint, when that differs."""
    clock[0] += after
    listener.recognizer.again = again
    listener.recognizer.text, listener.recognizer.score, listener.person.next = text, score, margin
    phrase = v.Phrase(np.zeros(16000, np.float32), clock[0] + 1.0, 1.0, 0.8, clock[0])
    clock[0] += 1.0
    told, shown = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(told), contextlib.redirect_stderr(shown):
        listener.handle(phrase)
    lines = [json.loads(x) for x in told.getvalue().splitlines()]
    for x in lines:
        x.pop("at")
    return lines[0] if len(lines) == 1 else lines or None, shown.getvalue()


BRAVE = {"action": "open", "app": "brave"}
OTHER, UNSURE = -0.3, -0.04
x = fresh()
check("the person, with the name", hear(x, "Jupiter, open Brave.")[0] == BRAVE)
real_command = grammar.command
grammar.command = lambda *a: [][0]
got, shown = hear(x, "Jupiter, open Brave.")
grammar.command = real_command
check("a mistake in one sentence does not end the listener", got is None and "could not work with that" in shown and hear(x, "Jupiter, open Brave.")[0] == BRAVE)
check("two requests are two lines, in their order", hear(x, "Jupiter, close Spotify and open Brave.")[0] == [{"action": "close", "app": "spotify"}, BRAVE])
got, shown = hear(x, "Open Brave.")
check("without the name nothing happens, and it says why", got is None and "Say my name first" in shown)
got, shown = hear(x, "I was thinking about dinner tonight.")
check("ordinary talk is not shown on the screen", got is None and shown == "" and x.status() == "  (left out: 1 without my name)")
heard = x.recognizer.heard
got, shown = hear(x, "Jupiter, open Brave.", OTHER)
check("another voice does nothing and is not even turned into words", got is None and shown == "" and x.recognizer.heard == heard)
got, shown = hear(x, "Jupiter, open Brave.", UNSURE)
check("an unsure voice is asked to repeat", got is None and "not sure that was your voice" in shown)
check("an unsure voice without a command is left alone", hear(x, "What a nice day.", UNSURE) == (None, ""))

x = fresh()
check("the name alone is answered", hear(x, "Jupiter.")[0] == {"action": "called"})
check("then a command needs no name", hear(x, "Open Brave.")[0] == BRAVE and x.recognizer.hints[-1] == "plain")
check("but only one", hear(x, "Open Brave.")[0] is None)
hear(x, "Jupiter.")
check("and only for a few seconds", hear(x, "Open Brave.", after=v.CALL + 1)[0] is None)
check("a hum that looks a little like the name is not a call", hear(x, "Jupiter.", score=-0.5, again="Hmm.") == (None, ""))
hear(x, "Jupiter.")
check("another voice cannot use the call", hear(x, "Open Brave.", OTHER)[0] is None)
check("and does not use it up", hear(x, "Open Brave.", after=1)[0] == BRAVE)
hear(x, "Jupiter.")
check("nor does an unsure voice", hear(x, "Open Brave.", UNSURE)[0] is None and hear(x, "Open Brave.", after=1)[0] == BRAVE)
check("the name and the command are compared together", x.person.lengths[-1] == 32000)

x = fresh()
check("yes and no in ordinary talk do nothing", [hear(x, t)[0] for t in ("Yes.", "No.", "Stop.")] == [None] * 3)
task = {"action": "freefall", "task": "work out 5 plus 5 in calculator", "app": "calculator"}
check("a task for the AI", hear(x, "Jupiter, work out 5 plus 5 in calculator.")[0] == task)
check("somebody else cannot agree to it", hear(x, "Yes, do it.", OTHER)[0] is None)
got, shown = hear(x, "Yes, do it.", UNSURE)
check("an unsure yes does not count", got is None and '"Jupiter, yes do it"' in shown)
check("okay is not a yes, and it says what is", "To agree" in hear(x, "Okay.")[1])
check("the person can, without the name", hear(x, "Yes, do it.")[0] == {"action": "yes", "named": False})
check("a second yes is ordinary talk again", hear(x, "Yes.")[0] is None)
hear(x, "Jupiter, work out 5 plus 5 in calculator.")
check("a yes much later does not count", hear(x, "Yes, do it.", after=v.ANSWER + 1)[0] is None)
hear(x, "Jupiter, work out 5 plus 5 in calculator.")
check("an unclear yes does not count", hear(x, "Yes, do it.", score=-0.9)[0] is None)

x = fresh()
working[0] = True
check("while the AI works, the person can say stop", hear(x, "Stop.")[0] == {"action": "no", "named": False})
check("or no", hear(x, "No.")[0] == {"action": "no", "named": False})
check("somebody else can say stop", hear(x, "Stop, stop!", OTHER)[0] == {"action": "no"})
check("and nothing else", [hear(x, t, OTHER)[0] for t in ("Jupiter, open Brave.", "Yes, do it.", "No.", "Jupiter, stop listening.")] == [None] * 4)
x = fresh()
x.person = None
x.person = type("Anybody", (), {"next": 0})()
x.whose = lambda phrase, called: 1.0
check("with -AnyVoice the name is still needed", hear(x, "Open Brave.")[0] is None and hear(x, "Jupiter, open Brave.")[0] == BRAVE)
check("sound without words is left out", hear(x, "")[0] is None and "without clear words" in x.status())


# ---- A microphone that disappears and comes back, with a stand-in for the sound library ----
class FakeSound:
    class default:
        hostapi = 0

    def __init__(self):
        self.devices = [{"name": "Speakers", "max_input_channels": 0, "hostapi": 0}, {"name": "Headset", "max_input_channels": 1, "hostapi": 0}, {"name": "Microphone Array (x)", "max_input_channels": 2, "hostapi": 0}]
        self.opened, self.fail, self.restarts = [], 0, 0

    def query_devices(self, number=None, kind=None):
        return self.devices if number is None else self.devices[number]

    def InputStream(self, device, callback, **_):
        if self.fail:
            self.fail -= 1
            raise OSError("no device")
        name, sound = self.devices[device]["name"], self

        class Stream:
            latency = 0.1

            def start(self):
                sound.opened.append(name)
                callback(np.zeros((1600, 1), np.float32), 1600, None, None)

            def close(self):
                pass

        return Stream()

    def _terminate(self):
        self.restarts += 1

    def _initialize(self):
        pass


sound = FakeSound()
shown = io.StringIO()
with contextlib.redirect_stderr(shown):
    mic = v.Microphone(sound, 1, wait=0.05, pause=0.01)
    mic.get()
    mic.get()  # nothing comes any more: it is opened again
    check("a microphone that stops is opened again", sound.opened == ["Headset", "Headset"] and mic.gaps == 1 and "stopped" in shown.getvalue() and "works again" in shown.getvalue())
    sound.fail = 3
    mic.get()
    check("it keeps trying until that works", sound.opened[-1] == "Headset" and mic.gaps == 5, f"{mic.gaps}")
    del sound.devices[1]
    mic.get()
    check("without the headset the laptop's own microphone is used", sound.opened[-1] == "Microphone Array (x)")

# ---- Learning, with a stand-in recognizer. The second phrase is somebody else's words and must not count. ----
class Heard:
    named = "named"

    def __init__(self, texts):
        self.texts = texts

    def listen(self, audio):
        self.text = self.texts.pop(0)

    def read(self, hint):
        return self.text, 0.0, 0.0


class FakeSegmenter:
    """Every loud chunk is one phrase."""

    def __init__(self, floor=None):
        self.buffer = np.zeros(0)

    def feed(self, chunk, now):
        return v.Phrase(chunk, now, 1.5, 0.8) if len(chunk) > 8000 else None


class FakeVoice:
    """The pitch decides whose voice it is."""

    def describe(self, speech):
        n = np.full(192, 0.01)
        n[int(np.abs(np.fft.rfft(speech[:16000])).argmax()) // 40] = 1.0
        return n / np.linalg.norm(n)


class Chunks:
    """Phrases first, then a quiet room, in which somebody else may speak."""

    def __init__(self, phrases, others=()):
        self.phrases, self.rest = list(phrases), [tone(0.1, -50)] * 30 + list(others) + [tone(0.1, -50)] * 200

    def get(self):
        return (self.phrases or self.rest).pop(0), 0.0

    def empty(self):
        return True


real, v.Segmenter, v.time.sleep = v.Segmenter, FakeSegmenter, lambda s: None
lines = [f"Jupiter, {s}." for s in v.SENTENCES]


def teach(phrases, texts, others=()):
    shown = io.StringIO()
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stderr(shown):
        path = os.path.join(d, "sub", "my-voice.json")
        person = v.learn(Chunks(phrases, others), Heard(list(texts)), FakeVoice(), "My microphone", path)
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        again = speaker.load(FakeVoice(), "My microphone", path)
        headset = speaker.load(FakeVoice(), "Headset", path)
        with open(path, "w") as f:
            f.write("{broken")
        return person, saved, again, headset, speaker.load(FakeVoice(), "My microphone", path), shown.getvalue()


mine = [tone(1.5, x) for x in (-20, -20, -22, -21, -20, -20, -23)]
person, saved, again, headset, broken, shown = teach(mine, [lines[0], "what is for dinner"] + lines[1:])
check("it learns from the lines that were read, and says what it misheard", 'I heard "what is for dinner"' in shown and "1 of 6" in shown and "6 of 6" in shown)
check("the person is recognized, somebody else is not", person.margin(tone(1.5, -20)) > 0 > -speaker.DOUBT > person.margin(tone(1.5, -20, 900)))
check("loudness comes from the softer lines", abs(person.loudness + 22) < 0.6 and abs(person.floor + 32) < 0.6, f"{person.loudness:.1f} {person.floor:.1f}")
check("only numbers and the microphone's name are saved", sorted(saved) == ["floor", "loudness", "microphone", "shift", "voice"] and len(saved["voice"]) == 192)
check("it is used again for the same microphone", again is not None and abs(again.margin(tone(1.5, -20)) - person.margin(tone(1.5, -20))) < 0.001)
check("another microphone or a damaged file is learned anew", headset is None and broken is None)
check("alone is fine too", "Nobody else spoke" in shown)
shown = teach(mine[:6], lines, [tone(1.5, -24, 900)])[-1]
check("somebody else in the test is told apart", "I can tell your voices apart" in shown)
shown = teach(mine[:6], lines, [tone(1.5, -24)])[-1]
check("a voice like the person's is reported", "mix you up" in shown)
cough = mine[:3] + [tone(1.5, -20, 900)] + mine[3:6]
person, *_, shown = teach(cough, lines + ["Jupiter, open Brave and search for cats."])
check("a line in another voice is read again", "sounded different" in shown and person.margin(tone(1.5, -20)) > 0.3)
print(f"{wrong} wrong" if wrong else "all passed")
sys.exit(1 if wrong else 0)
