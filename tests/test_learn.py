"""Teaching by voice, the whole way: the words, helpers.py, the file that helper.ps1 writes, and the taught words said afterwards. Nothing is opened."""
import json, os, re, subprocess, sys, tempfile

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
import grammar as g

sys.stdout.reconfigure(encoding="utf-8")
here = SENTENCES
names = g.Names.load(os.path.join(APP, "apps.json"))
wrong = 0


def check(name, ok, got=""):
    global wrong
    wrong += not ok
    print(f"{'ok   ' if ok else 'FAIL '} {name}{'' if ok else f': {got}'}")


def say(text):
    return g.command("Jupiter, " + text, names) or {}


def does(text):
    r = say(text)
    steps = r["steps"] if r.get("action") == "routine" else [{**r, "then": None}, *(r.get("then") or [])] if r else []
    return "|".join(f"{s['action']} {s.get('site') or s.get('app') or ''}{','.join(s['do']) if isinstance(s.get('do'), list) else s.get('do') or ''}{s.get('query') or ''}".strip() for s in steps)


TAUGHT = ["when I say movie time, open Hotstar and set the volume to 60", "when I say lights down, brightness 20", "when I say hot shot, I mean Hotstar", "when I say my cousin's channel, I mean Zebra Crossing Tales",
          "जब मैं मस्ती बोलूं तो YouTube खोलो", "when I say café time, play lofi on Spotify", "when I say open sesame, show the desktop", "when I say chill, open hot shot"]
with tempfile.TemporaryDirectory() as home:
    r = g.helpers.routines
    r.path = os.path.join(home, "my-routines.txt")
    before = {t: does(t) for t in ("open hot shot", "movie time")}
    steps = []
    for t in TAUGHT[:-1]:
        steps.append(say(t))
    check("every sentence is understood as teaching", all(s.get("action") == "learn" and s["do"] in ("add", "alias") for s in steps), [s.get("do") for s in steps])

    def write(cmds):  # the way assistant.ps1 gets them: one JSON line each, in ASCII
        script = f". '{os.path.join(APP, 'helper.ps1')}'; $script:helperHome = '{home}'; foreach ($l in @($input)) {{ if ($l) {{ (Invoke-Learn ($l | ConvertFrom-Json)).Ok }} }}"
        out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], input="\n".join(json.dumps(c) for c in cmds) + "\n", capture_output=True, text=True)
        return out.stdout.split(), out.stderr

    out, err = write(steps)
    check("helper.ps1 writes them all", out == ["True"] * len(steps), (out, err[:300]))
    check("movie time", does("movie time") == "open hotstar|media volume 60" and say("movie time").get("name") == "movie time", does("movie time"))
    check("with other words around it", does("start movie time please") == does("movie time") == does("movietime"), does("movietime"))
    check("a little misheard", does("moovie time") == does("movy time") == does("movie time"), does("moovie time"))
    check("but not something else", does("move it down") != does("movie time") and does("lights of the town") != does("lights down") and does("open the movie Interstellar") != does("movie time"))
    write([say("when I say game on, volume 70"), say("when I say watch now, volume 50")])
    check("a name that ends in on or now", does("game on") == does("game on please") == does("start game on") == "media volume 70" and does("watch now") == "media volume 50", (does("game on"), does("watch now")))
    check("but not a part of it", does("game") != "media volume 70", does("game"))
    check("lights down", does("lights down") == "laptop brightness 20", does("lights down"))
    check("in Hindi letters", does("मस्ती") == "open youtube", does("मस्ती"))
    check("letters with an accent", does("café time").startswith("task spotify"), does("café time"))
    check("another word for an app", does("open hot shot") == "open hotstar" and does("close the hot shot") == "close hotstar", (before, does("open hot shot"), does("close the hot shot")))
    check("another word for a channel", "Zebra Crossing Tales" in str(say("play the latest video of my cousin's channel on YouTube")), say("play the latest video of my cousin's channel on YouTube"))
    check("words to write stay as they were said", say("write hot shot").get("text") == "hot shot", say("write hot shot"))
    check("notes too", say("add hot shot to my list").get("items") == ["hot shot"], say("add hot shot to my list"))
    # "Save that as ...": what was asked for last
    h = g.helpers
    def ask(*texts):
        h.recent.clear()
        for t in texts:
            c = say(t)
            h.did(t, [{**c, "then": None}, *(c.get("then") or [])] if c else [], h.clock())
    ask()
    check("nothing to save yet", say("save that as cinema").get("do") == "what", say("save that as cinema"))
    ask("open Spotify", "open Hotstar and set the volume to 60")
    want = {"action": "learn", "do": "add", "name": "cinema", "text": "open Hotstar and set the volume to 60"}
    for t in ("save that as cinema", "call that cinema", "remember this as cinema", "do that when I say cinema", "when I say cinema, do that", "when I say cinema do what I just did", "save what I just said as cinema", "ok save it as cinema"):
        check(t, say(t) == want, say(t))
    check("the last two", say("save the last two things as cinema").get("text") == "open Spotify, open Hotstar and set the volume to 60", say("save the last two things as cinema"))
    check("more than there were", say("save the last four things as cinema").get("do") == "what")
    check("a name that does something already", say("save that as pause").get("do") == "taken", say("save that as pause"))
    write([say("save the last two things as cinema")])
    check("and then it works", does("cinema") == "open spotify|open hotstar|media volume 60", does("cinema"))
    h.did("something unclear", [{"action": "think"}], h.clock())
    check("what the AI had to guess is not saved", say("save that as party").get("do") == "what", say("save that as party"))
    ask("volume up")
    check("do it again", does("do it again") == does("repeat that once more") == does("same again") == does("phir se karo") == does("volume up"), (does("do it again"), does("same again"), does("phir se karo")))
    ask("play lofi on Spotify")
    check("but not what the AI does", say("do it again").get("do") == "redo no", say("do it again"))
    h.recent[:] = [(h.clock() - 1000, *h.recent[0][1:])]
    check("nor what is long ago", say("do it again").get("do") == "redo nothing", say("do it again"))
    ask("write hello there"); check("dictated words are not kept", h.recent == [], h.recent)
    ask("open Spotify")
    check("other sentences stay", say("play that").get("action") != "learn" and say("call Neha").get("action") != "learn" and say("save the file").get("action") != "learn" and say("say that again").get("do") == "again", (say("play that"), say("save the file")))
    for before_it, t, want in [("open Brave", "no, I meant Spotify", "open spotify"), ("open Brave", "I said Notepad", "open notepad"), ("open Brave", "know I meant Spotify", "open spotify"), ("open Brave", "not Brave, Spotify", "open spotify"), ("open Brave", "Spotify, not Brave", "open spotify"),
                               ("close Brave", "I meant Spotify", "close spotify"), ("volume 20", "wait, make it 40", "media volume 40"), ("volume 20", "I meant 50", "media volume 50"), ("volume 20", "no, 35", "media volume 35")]:
        h.recent.clear()
        ask(before_it)
        check(f"{before_it}: {t}", does(t) == want, (does(t), say(t)))
    h.recent.clear()
    ask("play Believer on Spotify")
    x = say("no, I meant YouTube")
    check("the same song on the other app", x and x["action"] == "task" and x.get("query") == "Believer" and x["app"] == "youtube", x)
    x = say("I meant the one by Imagine Dragons")
    check("other words are not an app", not x or x["action"] != "open", x)
    def then(first, t):
        h.answers.last = (0.0, "")
        c = say(first)
        h.did(first, [c], h.clock())
        x = say(t) or {}
        return x.get("text") or x.get("place") or x.get("action")
    for first, t, want in [("what time is it in London", "and in Tokyo?", "Tokyo"), ("time in Dubai", "what about New York", "New York"), ("20 percent off 1500", "what about 30 percent?", "The price is 1050. You save 450."),
                           ("20 percent off 1500", "and on 2000", "The price is 1600. You save 400."), ("18% GST on 500", "and for 800", "The tax is 144. Together that is 944."), ("5 feet in cm", "and in inches", "5 feet is 60 inches."),
                           ("5 feet in cm", "what about 6 feet", "6 feet is 182.88 centimetres."), ("square root of 144", "and 169", "The square root of 169 is 13."), ("split 1200 between 4 people", "what about 5", "Each pays 240."),
                           ("split 1200 between 4 people", "what about 6 people?", "Each pays 200."), ("20 percent off 1500", "and on 2000 rupees", "The price is 1600. You save 400."), ("is 17 a prime number", "and 21", "21 is not a prime number. It is 3 times 7."), ("10 miles in km", "how about 20 miles", "20 miles is 32.19 kilometres.")]:
        got = then(first, t)
        check(f"{first}: {t}", got == want, got)
    check("when is one, and the other", "1 January" in (then("when is Christmas", "and New Year") or ""), then("when is Christmas", "and New Year"))
    then("20 percent off 1500", "what about 30 percent?")
    h.did("what about 30 percent?", [say("what about 30 percent?")], h.clock())
    check("and on from there", say("and on 2000").get("text") == "The price is 1400. You save 600.", say("and on 2000"))
    # A pause cut the correction off: it comes as a sentence of its own.
    def second(a, b):
        h.recent.clear()
        c = say(a)
        h.did(a, [{k: v for k, v in s.items() if k != "then"} for s in [c, *c.get("then", [])]] if c else [], h.clock())
        c = say(b) or {}
        return " ".join(str(c[k]) for k in ("action", "do", "label", "query", "what", "day", "h", "seconds", "instead") if c.get(k))
    for a, b, want in [("set a timer for 5 minutes", "no, ten minutes", "timer start 600 True"), ("set a timer for 5 minutes", "make it 10", "timer start 600 True"), ("wake me at 6 am", "no, 7", "timer start 7 True"),
                       ("wake me at 6 am", "sorry, 7 am", "timer start 7 True"), ("remind me at 6 pm to call mom", "no, at 7 pm", "timer start call mom 19 True"), ("remind me in 5 minutes to call mom", "I meant 10", "timer start call mom 600 True"),
                       ("weather today", "no, tomorrow", "weather show tomorrow"), ("add eggs to my list", "I meant milk", "note remove eggs"), ("play Believer", "no, I meant Thunder", "task Thunder"),
                       ("play Believer on YouTube", "I said Thunder", "task Thunder"), ("set a timer for 5 minutes", "no, thanks", "no"), ("set a timer for 5 minutes", "set a timer for 10 minutes", "timer start 600"),
                       ("volume 20", "make it 40", "media ['volume 40']"), ("wake me at 6 am", "make it 7 instead", "timer start 7 True"), ("wake me at 6 am", "not 6, 7", "timer start 7 True"), ("open Brave", "I said Spotify not Brave", "open"), ("open Brave", "no, I meant Spotify", "open")]:
        check(f"{a} / {b}", second(a, b) == want, second(a, b))
    x = second("play Believer", "I mean it is nice")
    check("no title: I mean it is nice", x.startswith("show"), x)
    h.recent.clear()
    for t in ("is it safe to eat raw eggs", "are bananas good for you", "was Einstein German", "can cats swim"):  # Whisper does not always hear the question mark
        check(f"a question without its mark: {t}", g.for_brain(say(t), "Jupiter, " + t, True) == (t, True), g.for_brain(say(t), "Jupiter, " + t, True))
    for t in ("Jupiter is the biggest planet", "Jupiter was seen last night", "Jupiter can be seen tonight", "Jupiter has many moons"):
        check(f"the planet: {t}", g.for_brain(g.command(t, names), t) == ("", False), g.for_brain(g.command(t, names), t))
    for t in ["give Rahul a message that the code is 5512", "buzz Neha that I am outside", "let my landlord know the rent is late", "forward this to Priya", "tell my wife I will be late", "Rahul se kaho ki paise bhej de", "Priya ko bata dena ki main nahi aa raha", "mom ko bol dena khana kha liya", "drop a line to Aman that I am sick", "write Neha that I miss her", "get word to Rahul that the deal is off", "ask Rohit on WhatsApp if he has my money", "ping Rahul that I left", "drop Rahul a message saying I'll be late", "reply to Rahul saying okay", "Rahul ko likho ki kal milte hain", "mummy ko message bhejo ki main pahunch gaya", "write to Rahul on WhatsApp, see you soon", "let mom know I am safe"]:  # words of a message are not sent as an unclear request
        check(f"not to the AI: {t}", g.for_brain(say(t), "Jupiter, " + t, True) == ("", False), g.for_brain(say(t), "Jupiter, " + t, True))
    for t in ["pata hai duniya ka sabse lamba pul kaunsa hai", "yaar koi accha joke sunao", "mere liye ek kahani sunao", "mujhe Python sikhna hai", "bhai black hole kya hota hai", "mujhe ek accha phone batao", "India ka pehla president kaun tha", "mere laptop ko fast kaise karun", "mujhe Goa jaana hai, kab jaana sahi rahega", "yaar kuch mazedaar batao", "duniya mein kitne desh hain", "sabse tez jaanwar kaunsa hai", "chai kaise banti hai", "Taj Mahal kisne banaya tha", "mere phone mein space kaise banau", "Virat Kohli kitne saal ka hai", "sapne kyun aate hain", "Diwali kab hai", "koi acchi film batao", "bukhar mein kya khana chahiye", "chand par pehla aadmi kaun tha", "mujhe hasao", "gussa kaise control karein", "ek paheli pucho", "Hindi mein apple ko kya kehte hain", "paani ka formula kya hai", "cricket ke rules samjhao", "kal ka match kaun jeeta", "sardi ka gharelu ilaaj batao", "blood pressure normal kitna hota hai", "breakup ke baad kya karna chahiye", "loan kaise milta hai", "IPL kab shuru hoga", "mujhe ek riddle do", "exam ki taiyari kaise karun", "sabse sasta phone kaunsa hai", "Shah Rukh Khan ki age kya hai", "moon landing ke baare mein batao", "ghar pe pizza kaise banate hain", "interview ke liye tips do", "English mein dhanyavaad kaise bolte hain"]:  # questions in Hindi still get an answer
        check(f"asked: {t}", g.for_brain(say(t), "Jupiter, " + t, True)[0], g.for_brain(say(t), "Jupiter, " + t, True))
    # A name used twice in one file: the second one silently takes the place of the first (it happened three times).
    import ast
    for f in ("grammar.py", "helpers.py", "answers.py", "everyday.py", "talk.py", "personal.py", "mended.py", "hindi.py", "voice_listen.py"):
        seen, twice = set(), []
        for node in ast.parse(open(os.path.join(APP, f), encoding="utf-8").read()).body:
            for n in [node.name] if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else [t.id for t in node.targets if isinstance(t, ast.Name)] if isinstance(node, ast.Assign) else []:
                on_purpose = isinstance(node, ast.Assign) and any(isinstance(x, ast.Name) and x.id == n for x in ast.walk(node.value))  # ORDER = {**ORDER, ...}
                twice += [n] if n in seen and not on_purpose else []
                seen.add(n)
        check(f"no name twice in {f}", not twice, twice)
    # Private statements: nothing is given to the AI, now or later. Questions still go there.
    lines = [x.split(" :: ")[1] for x in open(os.path.join(SENTENCES, "people_private.txt"), encoding="utf-8") if " :: " in x]
    for t in [x.strip() for row in lines for x in row.split(" | ")] + ["what is my roll number", "when is my appointment", "find my Aadhaar card", "open my bank statement"]:
        c = say(t)
        check(f"stays here: {t}", g.for_brain(c, t, True) == ("", False) and c and c["action"] != "task", (c, g.for_brain(c, t, True)))
    for t in ['what is the capital of France', 'who is the prime minister of India', 'tell me about diabetes', 'what are the symptoms of flu', 'how much is a flight to Goa', 'what is the best medicine for a headache', 'I have a question', 'I have an idea for a story', 'I have a question about the exam on Monday', 'my video is not loading', 'the video is on the wrong page', 'I want to know about train travel', 'how many people live at the North Pole', 'I have a cold drink', 'what is my IP address', 'the answer is 42', 'the score is 120']:
        c = say(t)
        check(f"may be asked: {t}", g.for_brain(c, t, True)[1], (c, g.for_brain(c, t, True)))
    for t in [x.strip() for line in open(os.path.join(SENTENCES, "people_ask.txt"), encoding="utf-8") if line[0] != "#" for x in line.split(" | ")]:
        c = say(t)
        check(f"a request: {t}", not c or c.get("kind") != "talk", c)
    tones = {"good": h.personal.GLAD, "bad": h.personal.SORRY, "safe": [h.personal.SAFE], "plain": h.personal.OURS[-4:], "loss": next(a for w, _, a in h.talk.RULES if w == "loss")}
    for line in open(os.path.join(SENTENCES, "people_tone.txt"), encoding="utf-8"):
        want, _, them = line.strip().partition(": ")
        for t in them.split(" | ") if want in tones else ():
            c = say(t) or {}
            check(f"{want}: {t}", c.get("text") in tones[want] and g.for_brain(c, t, True) == ("", False), c)
    # A date of birth: every way of going on with it is answered here, and nothing of it is passed on as an earlier request.
    for row in (["I was born on 3 June 2001", "what about 5 May 1999?"], ["I was born on 3 June 2001", "and 5 May?"], ["how old am I if I was born in 2001", "what about 1999"], ["my birthday is 3 June 2001", "and what about my sister, 7 July 2004"],
                ["how old am I", "3 June 2001"], ["how old am I", "born on 3rd June 2001"], ["my birthday", "it is 3 June"], ["I was born on 31 June 2001", "ok 30 June 2001"], ["my birthday is 3 June 2001", "and what about the 45th of June 1999"], ["my sister was born on 7 July 2004"]):
        h.answers.last = (0.0, "")
        for t in row:
            c = say(t) or {}
            check(f"stays here: {t}", c.get("kind") == "answer" and g.for_brain(c, t, True) == ("", False), (c, g.for_brain(c, t, True)))
            h.did(t, [c], h.clock())
    check("somebody else's birthday", (say("my sister's birthday is 7 July") or {}).get("text", "").startswith("That is in ") and (say("my sister was born on 7 July 2004") or {}).get("text", "").startswith("They are "), (say("my sister's birthday is 7 July"), say("my sister was born on 7 July 2004")))
    check("the age, after being asked for the date", (then("how old am I", "3 June 2001") or "").startswith("You are "), then("how old am I", "3 June 2001"))
    then("5 feet in cm", "volume 50")
    h.did("volume 50", [say("volume 50")], h.clock())
    check("over when something else was done", (say("what about 60") or {}).get("action") != "show", say("what about 60"))
    for t in ("remind me about my birthday on 3 June at 9 am", "play my birthday song", "add cake for my birthday on 3 June to my list"):
        check(f"no answer about age: {t}", (say(t) or {}).get("kind") != "answer", say(t))
    h.answers.last = (h.clock() - 500, "time in Dubai")
    check("not to an answer of long ago", (say("and in Tokyo") or {}).get("do") != "world", say("and in Tokyo"))
    h.answers.last = (h.clock(), "time in Dubai")
    check("other sentences stay", all((say(t) or {}).get("action") not in ("show", "own") for t in ("and pause", "and play Believer on Spotify", "what about the news")), [say(t) for t in ("and pause", "what about the news")])
    h.answers.last = (0.0, "")
    for t in ("Spotify not working", "not now, later", "not good", "Brave not Tuesday"):
        h.recent.clear()
        ask("close Brave")
        x = say(t) or {}
        check(f"not a correction: {t}", x.get("action") not in ("close", "open"), x)

    def after(*said):  # as in voice_listen.py: each request is remembered
        h.recent.clear()
        for t in said:
            c = say(t)
            h.did(t, [{k: v for k, v in s.items() if k != "then"} for s in [c, *c.get("then", [])]] if c else [], h.clock())
        return c
    check("save a corrected request: the request, not the correction", after("open Brave", "no, I meant Spotify", "save that as music").get("text") == "open Spotify", after("open Brave", "no, I meant Spotify", "save that as music"))
    check("save what was done again", after("volume up", "do it again", "save that as loud").get("text") == "volume up", after("volume up", "do it again", "save that as loud"))
    check("save a corrected volume", after("volume 20", "I meant 40", "save that as calm").get("text") == "volume 40", after("volume 20", "I meant 40", "save that as calm"))
    check("corrected twice", h.answers and tuple(after("open Brave", "no, I meant Spotify", "no, I meant Notepad")[k] for k in ("action", "app")) == ("open", "notepad"))
    after("open Brave", "no, I meant Spotify")
    check("and what is remembered is the request itself", h.recent[-1][1] == "open Spotify", h.recent[-1])
    x = after("play Believer on Spotify", "no, I meant YouTube", "I meant Spotify")
    check("a song, back again", x and x.get("query") == "Believer" and x["app"] == "spotify", x)
    h.recent.clear()
    for t in ("what was that reminder about the doctor", "is my reminder still there for the dentist", "the alarm did not ring this morning", "why did you not remind me about the rent", "how do reminders work", "rename my reminder to call Neha",
              "when is my next alarm", "push the reminder by an hour", "turn off the 8 pm reminder", "I missed the reminder about the bank", "reminder", "the medicine alarm", "that reminder has to be done by Friday", "where is the reminder that the bank will close at 4", "what was my reminder about the movie", "mera doctor wala reminder kahan gaya"):
        x = say(t)
        check(f"stays on the laptop: {t}", x and x["action"] in ("timer", "show", "note", "setting") and g.for_brain(x, "Jupiter, " + t) == ("", False), (x, g.for_brain(x, "Jupiter, " + t)))
    for t in ("play Alarm by Anne-Marie", "play the song Alarm on Spotify", "search alarm clock on YouTube"):
        x = say(t)
        check(f"a title is a title: {t}", x and x["action"] == "task" or x and x.get("query"), x)
    ask("message Neha that I am late")
    check("a message is never sent again somewhere else", not (say("I meant Spotify") or {}).get("task"), say("I meant Spotify"))
    h.recent[:] = [(h.clock() - 500, "open Brave", [{"action": "open", "app": "brave"}])]
    check("nor what is long ago", not say("I meant Spotify"), say("I meant Spotify"))
    h.recent.clear()
    chill = say(TAUGHT[-1])
    check("a taught word in what is taught next", chill.get("action") == "learn", chill)
    write([chill])
    check("and it works", does("chill") == "open hotstar", does("chill"))
    check("teaching the same name again is allowed", say("when I say movie time, pause").get("do") == "add", say("when I say movie time, pause"))
    check("its own name cannot be a step", say("when I say party, movie time").get("do") != "add", say("when I say party, movie time"))
    check("forget it, by name", say("forget movie time") == {"action": "learn", "do": "forget", "name": "movie time"}, say("forget movie time"))
    check("forget the other word", say("forget hot shot").get("do") == "forget", say("forget hot shot"))
    check("not without the name", not g.command("movie time", names) and not g.command("when I say movie time, pause", names))
    check("not in follow-ups", g.helpers.follow_up("when I say movie time, pause", names) is None and g.helpers.follow_up("movie time", names) is None)
    check("nothing of it goes to Gemini", all(g.for_brain(say(t), "Jupiter, " + t) == ("", False) for t in [*TAUGHT, "movie time", "forget movie time", "when I say red I am happy"]))
    check("ordinary commands are the same", does("open Spotify") == "open spotify" and does("volume 30") == "media volume 30")
    write([say("forget movie time"), say("forget everything I taught you")])
    check("after that it knows nothing", not r.load(names) and not r.words and does("open hot shot") == before["open hot shot"], (r.all, r.words))
    r.path = ""
    r.load(names)
for said, value in {"strict privacy": True, "turn on strict privacy": True, "be strict about privacy": True, "strict privacy off": False, "turn off strict privacy": False, "normal privacy": False, "strict privacy band karo": False}.items():
    check(f"setting: {said}", g.command("Jupiter, " + said, names) == {"action": "setting", "what": "strict", "value": value}, g.command("Jupiter, " + said, names))
# Strict privacy: only a question, an order or a topic goes to the AI (personal.asks)
for line in open(os.path.join(SENTENCES, "people_strict.txt"), encoding="utf-8"):
    if line.strip() and line[0] != "#":
        want, _, said = line.partition("::")
        for x in said.strip().split(" | "):
            check(f"strict privacy, {want.strip()}: {x}", g.helpers.personal.asks(g.helpers.hindi.latin(x)) == (want.strip() == "asks"))
for said in ("मुझे याद दिलाना", "रिमाइंडर लगा दो डॉक्टर वाला", "वो रिमाइंडर आगे कर दो", "लिस्ट वाली चीज़ हटा दो ना", "अलार्म की आवाज़ बदलो", "पासवर्ड भूल गया मैं", "मेरा पासवर्ड abc123 है", "राहुल को मैसेज कर दो कि मैं बीमार हूँ",
             "नेहा को बता देना पैसे भेज दिए", "याद रखना मेरी बाइक गेट तीन पर है", "ओटीपी 4532 है", "कार्ड नंबर नोट करो"):
    text = "Jupiter, " + said
    check(f"Hindi letters, private: {said}", g.for_brain(g.command(text, names), text, True)[0] == "")
print(f"{wrong} wrong" if wrong else "all passed")
sys.exit(1 if wrong else 0)
