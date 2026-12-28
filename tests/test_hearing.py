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

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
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
check("the floor follows the room: down when it is quiet, up over a song, never above the person", [v.moving_floor(-28, x) for x in (-60, -45, -40, -32, -20)] == [-44, -37, -32, -32, -32])
seg = v.Segmenter(-38, -28)
seg._find = lambda audio, options: []
for _ in range(100):
    seg.feed(np.full(1600, 10 ** (-34 / 20), np.float32), 0.0)
check("a song that plays raises the floor of the listener", abs(seg.floor + 32) < 0.1, seg.floor)
for _ in range(100):
    seg.feed(np.full(1600, 10 ** (-60 / 20), np.float32), 0.0)
check("and silence lowers it again", abs(seg.floor + 44) < 0.1, seg.floor)
check("a quiet room: the usual status line", v.why_silent(False, -44, -28) is None and v.why_silent(False, -34, -28) is None)
check("something too soft is said", "quieter than you" in (v.why_silent(True, -44, -28) or ""))
check("a loud room is said", "Turn the music down" in (v.why_silent(False, -32, -28) or "") and v.why_silent(False, -38, None) is None)
own_name = grammar.without_own_name_as_singer
check("the name is no singer", own_name("Jupiter, play Believer by Jupiter.") == "Jupiter, play Believer" and own_name("Jupiter, play Jupiter by Holst") == "Jupiter, play Jupiter by Holst")
check("but dictated words stay whole", all(own_name(x) == x for x in ("Jupiter, write this song is by Jupiter", "Jupiter, open notepad and write play it by Jupiter", "this is by Jupiter")))
check("without the person's level the floor stays", v.Segmenter(-38).floor == -38)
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


names = grammar.Names.load(os.path.join(APP, "apps.json"))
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
# Spoken Hindi is read a second time without the hint, when the first reading made nothing clear (Listener.in_hindi)
h = fresh()
h.brain = True
h.recognizer.quick, h.recognizer.chosen = True, "hi"
h.recognizer.fit = lambda sentences: [0.0] * len(sentences)
check("Hindi: the second reading helps", hear(h, "Jupiter, goner, rug due.", again="जूपिटर, गाना रोक दो")[0]["do"] == ["pause"])
check("Hindi: the name may be misspelled in the second reading", hear(h, "Jupiter, goner, rug due.", again="जुपीटर गाना रोक दो")[0]["do"] == ["pause"])
got, shown = hear(h, "goner, rug due.", again="Jupiter, गाना रोक दो")
check("Hindi: the second reading cannot bring the name", got is None)
got, shown = hear(h, "Jupiter, goner, rug due.", again="Jupiter, haan karo")
check("Hindi: nor a yes", not got or got["action"] != "yes", got)
got, shown = hear(h, "Jupiter, salary sath hazaar.", again="Jupiter, मेरी सैलरी साठ हज़ार है")
check("Hindi: private in the second reading only: nothing goes out", not got or got["action"] not in ("think", "task"), got)
got, shown = hear(h, "Jupiter, meri salary saath hazaar hai.", again="Jupiter, गाना रोक दो")
check("Hindi: private in the first reading stays private", not got or got["action"] not in ("think", "task", "media"), got)
check("Hindi: a clear order is read once", hear(h, "Jupiter, open Brave.", again="Jupiter, गाना रोक दो")[0]["action"] == "open")
got, shown = hear(h, "Jupiter, write kal milte hain.", again="Jupiter, गाना रोक दो")
check("Hindi: words to write stay as they were", got and got["action"] == "write", got)
# The sound compared with simple orders (Listener.nearest_order). The stand-in says how well each sentence fits.
def fits_best(order, by=20.0, read=0.0):
    return lambda sentences: [read, read] + [(-5.0 if order in x else -5.0 - by) for x in sentences[2:]]
h.recognizer.fit = fits_best("गाना रोक")
check("Hindi in noise: the order that fits the sound", hear(h, "Jupiter, gana rop do.", again="जूपिटर, गाना रोप्टो")[0]["do"] == ["pause"])
h.recognizer.fit = fits_best("गाना रोक", by=4)
got, shown = hear(h, "Jupiter, gana rop do.", again="जूपिटर, गाना रोप्टो")
check("Hindi in noise: not when another order fits nearly as well", not got or got["action"] != "media", got)
h.recognizer.fit = fits_best("गाना रोक", read=20.0)
got, shown = hear(h, "Jupiter, gana rop do.", again="जूपिटर, गाना रोप्टो")
check("Hindi in noise: not when what was read fits much better", not got or got["action"] != "media", got)
h.recognizer.fit = fits_best("")
got, shown = hear(h, "Jupiter, papa ki kidney.", again="जूपिटर, पापा की किडनी खराब है")
check("Hindi in noise: never for something private", not got or got["action"] not in ("media", "think", "task", "open", "close"), got)
h.recognizer.fit = lambda sentences: [0.0] * len(sentences)
h.recognizer.chosen = "en"
for strict, said, want in ((False, "Jupiter, Meera wears a wig.", "think"), (True, "Jupiter, Meera wears a wig.", "show"), (True, "Jupiter, the capital of Brazil.", "think"), (True, "Jupiter, open Brave.", "open")):
    h.strict = lambda: strict
    got, shown = hear(h, said)
    check(f"strict privacy {'on' if strict else 'off'}: {said}", got and got["action"] == want, got)
h.strict = lambda: False
got, shown = hear(h, "Jupiter, bank balance is 200 rupees.")
check("a private sentence is no task for the app in front", got and got["action"] == "show", got)
got, shown = hear(h, "Jupiter, how to open a bank account?")
check("a question stays one", got and got["action"] == "task", got)
got, shown = hear(h, "Jupiter, goner, rug due.", again="जूपिटर, गाना रोक दो")
check("English is not read a second time for this", not got or got["action"] != "media", got)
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
# Other people get an answer, when that is on: hello back, and no to everything else
y = fresh()
y.guests = lambda: True


def guest(text, margin=-0.5, long=1.5, after=10.0):
    clock[0] += after
    y.recognizer.text, y.recognizer.score, y.recognizer.again, y.person.next = text, -0.1, "", margin
    phrase, told, shown = v.Phrase(np.zeros(int(16000 * long), np.float32), clock[0] + long, long, long, clock[0]), io.StringIO(), io.StringIO()
    clock[0] += long
    with contextlib.redirect_stdout(told), contextlib.redirect_stderr(shown):
        y.handle(phrase)
    return "|".join(json.loads(l).get("do") if json.loads(l)["action"] == "guest" else json.loads(l)["action"] for l in told.getvalue().splitlines()) + ("" if not shown.getvalue() else " shown")


for t in ("Hi Jupiter", "Hello, Jupiter!", "Hey Jupiter.", "Jupiter", "Jupiter, how are you?", "How are you, Jupiter?", "Good morning, Jupiter.", "Jupiter, who are you?", "Namaste Jupiter"):
    check(f"somebody else: {t}", guest(t) == "hi", guest(t))
for t in ("Jupiter, open Brave.", "Jupiter, play Believer on Spotify", "Hey Jupiter, shut down the laptop.", "Jupiter, volume 100", "Jupiter, tell Neha I am late", "Jupiter, what is on my list", "Jupiter, my name is Sam", "Jupiter, when I say red, pause"):
    check(f"somebody else: {t}", guest(t) == "no", guest(t))
check("a short piece, or a voice that is only a little different: asked, not sent away", guest("Jupiter, pause", long=0.7) == "unsure" and guest("Jupiter, open Brave.", margin=-0.12) == "unsure")
for t in ("Open Brave.", "I like Jupiter", "Jupiter is a planet", "What a nice day.", "We talked about Jupiter yesterday", "Jupiter, stop", "Jupiter, yes do it"):
    check(f"no answer to: {t}", guest(t) == "", guest(t))
check("not twice within seconds", (guest("Hi Jupiter"), guest("Hi Jupiter", after=1), guest("Jupiter, open Brave.", after=1)) == ("hi", "", "no"))
check("perhaps the person: hello without the name", guest("Hi Jupiter", margin=-0.04) == "hi shown")
spoken = [2e9, 0.0, False, False]
y.talk = lambda: tuple(spoken)
spoken[:2] = [clock[0], clock[0] + 100]  # Jupiter speaks for these 100 seconds
check("its own greeting is no guest", guest("Hi! I am Jupiter, Sam's personal assistant.") == "" and guest("Jupiter, open Brave.") == "")
spoken[1] = clock[0] + 10.4  # it ends just before the phrase begins
check("nor its echo", guest("Hi Jupiter") == "")
spoken[:2] = [0.0, 0.0]
check("later it answers again", guest("Hi Jupiter") == "hi")
working[0] = True
check("while the engine works, nobody else gets an answer", guest("Hi Jupiter") == "" and guest("Jupiter, open Brave.").replace(" shown", "") == "")
check("but anybody may stop it", guest("Jupiter, stop").startswith("no"))
working[0] = False
y.why = True
got = guest("Jupiter, open Brave.", margin=-0.25, after=30)
check("the log gets the reason and a number, no words", got == "no|missed", got)
y.why = False
R = grammar.helpers.recent
R.clear()
y.recognizer.score = -0.1
guest("Jupiter, open Spotify.")
guest("Jupiter, open Spotify.", margin=-0.04)
check("what others say is not remembered", R == [], R)
for t, never in (("Jupiter, do it again", "open"), ("Jupiter, save that as x", "add"), ("Jupiter, no, I meant Brave", "open")):
    got = hear(y, t)[0] or {}
    check(f"so the person cannot repeat it by mistake: {t}", never not in (got.get("action"), got.get("do")), got)
y.guests = lambda: False
check("it can be turned off", guest("Hi Jupiter") == "")
z = fresh()
for t in ("Hi Jupiter.", "Hello Jupiter", "How are you, Jupiter?", "Jupiter, how are you?"):
    got = hear(z, t)[0]
    check(f"the person: {t}", got and got["action"] == "called" and got.get("text"), got)
check("the name alone, and hey, only call it", hear(z, "Jupiter.")[0] == {"action": "called"} and hear(z, "Hey Jupiter")[0] == {"action": "called"})
check("thank you, Jupiter", (hear(z, "Thank you, Jupiter.")[0] or {}).get("kind") == "talk")
check("but not every sentence that ends so", hear(z, "I like Jupiter.")[0] is None and hear(z, "Open Jupiter.")[0] is None)
got = hear(z, "Jupiter, I am bored.")[0]
check("after its question the answer needs no name", got["kind"] == "talk" and got["text"].endswith("?") and hear(z, "A joke.", after=3.0)[0].get("kind") == "talk", got)
for t, want in (("Jupiter, open Brave. Jupiter, open Brave.", BRAVE), ("Jupiter, open Brave. Jupiter, open Brave", BRAVE), ("Jupiter, open Brave? Jupiter, open Brave?", BRAVE), ("Jupiter, open Brave, Jupiter, open Brave.", BRAVE), ("Jupiter, open Brave! Jupiter open Brave!", BRAVE)):
    got = hear(z, t)[0]
    check("written twice, done once", got == want, got)
check("two different ones stay", grammar.without_own_name_as_singer("Jupiter, pause. Jupiter, mute.") == "Jupiter, pause. Jupiter, mute." and grammar.without_own_name_as_singer("Jupiter, play Bye Bye Bye.") == "Jupiter, play Bye Bye Bye.")
keys = [set(c) for t in ("cancel my 7 am alarm", "move the alarm to 8", "remind me every day at 8 to drink water", "how are you", "open Spotify at 9 pm", "volume 30") for c in [grammar.command("Jupiter, " + t, names)]]
check("no request uses the listener's own word \"at\"", all(keys) and not any({"at", "said"} & k for k in keys), keys)
b = fresh()
b.brain = True
for t in ("I think my brother took it", "maybe something with ghosts in it", "what do you think about cricket"):
    first = hear(b, "Jupiter, I am bored.")[0]
    got = hear(b, t, after=3.0)[0]
    check(f"without the name nothing unclear goes to the AI: {t}", first["kind"] == "talk" and "said" not in first and not got, got)
got = (hear(b, "Jupiter, I am bored."), hear(b, "Play Believer on Spotify.", after=3.0)[0])[1]
check("a clear request does", got and got["action"] == "task" and not got.get("said"), got)
got = (hear(b, "Jupiter, I am bored."), hear(b, "Jupiter, what do you think about cricket?", after=3.0)[0])[1]
check("and with the name it may ask the AI", got and got["action"] == "think", got)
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
task = {"action": "task", "task": "calculate 5 plus 6 times 7", "app": "calculator"}
check("a task for the AI", hear(x, "Jupiter, calculate 5 plus 6 times 7.")[0] == task)
check("somebody else cannot agree to it", hear(x, "Yes, do it.", OTHER)[0] is None)
got, shown = hear(x, "Yes, do it.", UNSURE)
check("an unsure yes does not count", got is None and '"Jupiter, yes do it"' in shown)
check("okay is not a yes, and it says what is", "To agree" in hear(x, "Okay.")[1])
check("the person can, without the name", hear(x, "Yes, do it.")[0] == {"action": "yes", "named": False})
check("a second yes is ordinary talk again", hear(x, "Yes.")[0] is None)
hear(x, "Jupiter, calculate 5 plus 6 times 7.")
check("a yes much later does not count", hear(x, "Yes, do it.", after=v.ANSWER + 1)[0] is None)
hear(x, "Jupiter, calculate 5 plus 6 times 7.")
check("an unclear yes does not count", hear(x, "Yes, do it.", score=-0.9)[0] is None)

x = fresh()
working[0] = True
check("while the AI works, the person can say stop", hear(x, "Stop.")[0] == {"action": "no", "named": False})
check("or no", hear(x, "No.")[0] == {"action": "no", "named": False})
check("somebody else can say stop", hear(x, "Stop, stop!", OTHER)[0] == {"action": "no"})
check("and nothing else", [hear(x, t, OTHER)[0] for t in ("Jupiter, open Brave.", "Yes, do it.", "No.", "Jupiter, stop listening.")] == [None] * 4)
x = fresh()
x.brain = True  # brain.ps1 is there to ask
got = hear(x, "Jupiter, play something else by them.")[0]
check("a guess of the rules goes to the brain, with the guess", got["action"] == "think" and got["said"] == "play something else by them" and got["rules"][0]["app"] == "spotify")
check("what no rule knows too", hear(x, "Jupiter, is it going to flood tomorrow?")[0] == {"action": "think", "said": "is it going to flood tomorrow?", "rules": []})
check("a clear command does not, but its words are kept for later", hear(x, "Jupiter, open Brave.")[0] == {**BRAVE, "said": "open Brave"})
for text in ("Jupiter, tell Rahul I am late.", "Jupiter, write my dear friend.", "Jupiter, reply to the other one.", "Jupiter, message somebody else on WhatsApp.", "Jupiter, delete the other one."):
    got = hear(x, text)[0]
    check(f"never for the brain: {text}", not got or got["action"] != "think" and "said" not in got)
for text in ("Jupiter, let Rahul know I'm late.", "Jupiter, inform mom I'll be late.", "Jupiter, wish Priya happy birthday.", "Jupiter, call mom.", "Jupiter, remind me to take my medicine.", "Jupiter, make a note that the key is under the mat.",
             "Jupiter, Rahul se kaho main late hoon.", "Jupiter, invite Neha to dinner.", "Jupiter, let my boss know I am sick."):
    got = hear(x, text)[0]
    check(f"nor a message in other words: {text}", not got or got["action"] != "think" and "said" not in got)
check("but a wish for music is", hear(x, "Jupiter, let me know who sings this.")[0]["action"] == "think")
check("one word is passed on: it can answer a question", hear(x, "Jupiter, Kesariya.")[0] == {"action": "think", "said": "Kesariya", "rules": []})
check("talk about the planet is not sent", hear(x, "Jupiter is the biggest planet.")[0] is None)
check("nor what has no name in front", hear(x, "Play something else by them.")[0] is None and hear(x, "Will it rain today?")[0] is None)
check("nor another voice, nor an unsure one", hear(x, "Jupiter, play something else by them.", OTHER)[0] is None and hear(x, "Jupiter, play something else by them.", UNSURE)[0] is None)
check("nor unclear sound", hear(x, "Jupiter, is it going to flood tomorrow?", score=-0.6, again="Hmm hmm.")[0] is None)
working[0] = True
check("while the AI works there is no thinking", hear(x, "Jupiter, play something else by them.")[0]["action"] == "task")
x = fresh()
check("without a brain nothing changes", hear(x, "Jupiter, play something else by them.")[0]["action"] == "task" and hear(x, "Jupiter, is it going to flood tomorrow?")[0] is None)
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
# ---- Jupiter's own voice, and alarms ----
x = fresh()
talk = [0.0, 0.0, False, False]
x.talk = lambda: tuple(talk)
talk[0], talk[1] = clock[0] + 2, float("inf")
check("its own voice is left out, and not called another person's", hear(x, "Jupiter, open Brave.", OTHER) == (None, "") and x.status() == "  (left out: 1 from my own voice)")
check("the person can speak over it", hear(x, "Jupiter, open Brave.")[0] == BRAVE)
talk[1] = clock[0]
check("a while after it has spoken others are others again", hear(x, "Hello.", OTHER)[0] is None and x.status() == "  (left out: 1 from other voices)")
check("no alarm: stop needs the name", hear(x, "Stop.")[0] is None)
talk[2] = True
check("an alarm rings: stop needs no name", hear(x, "Stop.")[0] == {"action": "no", "named": False})
check("but only from the person", hear(x, "Stop.", OTHER)[0] is None)
talk[2] = False
check("no question any more", hear(x, "Yes, do it.", again="Yes, do it.")[0] is None)
talk[3] = True
check("a question is open, however long ago the request was", hear(x, "Yes, do it.", again="Yes, do it.")[0] == {"action": "yes", "named": False} and hear(x, "No.")[0] == {"action": "no", "named": False})
check("but only for the person", hear(x, "Yes, do it.", OTHER, again="Yes, do it.")[0] is None)
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "talk")
    check("no file yet", v.talk_times(f) == (0.0, 0.0, False, False) == v.talk_times(None))
    for said, want in (("10.5 0.000 0 0", (10.5, float("inf"), False, False)), ("10.5 12.000 1 1", (10.5, 12.0, True, True)), ("", (0.0, 0.0, False, False)), ("10.5", (0.0, 0.0, False, False))):
        open(f, "w").write(said)
        check(f"the file says {said!r}", v.talk_times(f) == want)
# ---- Going on without the name ----
x = fresh()
wants = [True]
x.follow = lambda: wants[0]
PAUSE = {"action": "media", "do": ["pause"], "app": "", "task": "pause"}
def did(got):
    return got and (got["action"], got.get("do") or got.get("app"))
check("no command before: the name is needed", hear(x, "Pause.")[0] is None)
hear(x, "Jupiter, open Brave.")
check("soon after a command it is not", did(hear(x, "Pause.")[0]) == ("media", ["pause"]))
check("and again after that one", did(hear(x, "Scroll down.")[0]) == ("page", "down"))
check("not in another voice", hear(x, "Pause.", OTHER)[0] is None)
check("not in a voice that is perhaps the person's", hear(x, "Pause.", UNSURE)[0] is None)
for t in ("Close Brave.", "Play lofi on YouTube.", "Write hello.", "Shut down.", "Take a picture.", "Add milk to my list.", "Press enter.", "Remind me at 6 to call home.", "Lock the laptop.", "Search for cats."):
    hear(x, "Jupiter, open Brave.")
    check(f"never without the name: {t}", hear(x, t)[0] is None)
x.brain = True
hear(x, "Jupiter, open Brave.")
check("other talk goes nowhere, also not to Gemini", hear(x, "Did you see the match last night?")[0] is None)
check("nor does what it did", "said" not in (hear(x, "Pause.")[0] or {"said": 1}))
x.brain = False
hear(x, "Jupiter, open Brave.")
check("after 8 seconds the name is needed again", hear(x, "Pause.", after=9)[0] is None)
hear(x, "Jupiter, write hello.")
check("after dictated words too", hear(x, "Pause.")[0] is None)
hear(x, "Jupiter, open Brave.")
working[0] = True
check("and while the engine works", hear(x, "Pause.")[0] is None)
working[0], wants[0] = False, False
hear(x, "Jupiter, open Brave.")
check("turned off", hear(x, "Pause.")[0] is None)
hear(x, "Jupiter, shut down the laptop.")
check("the yes to that needs no name", hear(x, "Yes, do it.", again="Yes, do it.")[0] == {"action": "yes", "named": False})
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "settings.json")
    check("no settings yet", v.setting("follow", True, f) is True)
    open(f, "w", encoding="utf-8-sig").write('{"follow": false}')
    check("a setting", v.setting("follow", True, f) is False and v.setting("x", 5, f) == 5)
    open(f, "w").write("{ broken")
    check("a broken file", v.setting("follow", True, f) is True)
    # ---- Routines ----
    f = os.path.join(d, "my-routines.txt")
    r = grammar.helpers.routines
    r.path = f
    check("no routines", (grammar.command("Jupiter, study mode", names) or {}).get("action") != "routine")
    open(f, "w", encoding="utf-8").write("# mine\nStudy mode: open Notepad, play lofi on YouTube, volume 20\nबस: pause\nbad: open Notepad, fly to the moon now, take a picture\nno colon here\n")
    got = grammar.command("Jupiter, start study mode please", names)
    check("a routine", got and [s["action"] for s in got["steps"]] == ["open", "task", "media"] and got["name"] == "Study mode", got)
    check("a step it does not know, and the camera, are left out and told", len(r.wrong) == 2 and "camera" not in [s["action"] for s in r.all[("bad",)][1]], r.wrong)
    check("its words never go to Gemini", grammar.for_brain(got, "study mode", False) == ("", False))
    check("in a sentence it is only a word", grammar.command("Jupiter, what is study mode in general", names) != got)
    r.path = ""
    r.load(names)
print(f"{wrong} wrong" if wrong else "all passed")
sys.exit(1 if wrong else 0)
