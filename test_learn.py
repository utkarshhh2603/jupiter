"""Teaching by voice, the whole way: the words, helpers.py, the file that helper.ps1 writes, and the taught words said afterwards. Nothing is opened."""
import json, os, re, subprocess, sys, tempfile

import grammar as g

sys.stdout.reconfigure(encoding="utf-8")
here = os.path.dirname(os.path.abspath(__file__))
names = g.Names.load(os.path.join(here, "apps.json"))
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
        script = f". '{os.path.join(here, 'helper.ps1')}'; $script:helperHome = '{home}'; foreach ($l in @($input)) {{ if ($l) {{ (Invoke-Learn ($l | ConvertFrom-Json)).Ok }} }}"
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
print(f"{wrong} wrong" if wrong else "all passed")
sys.exit(1 if wrong else 0)
