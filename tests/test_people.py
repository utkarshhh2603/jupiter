"""What people really say: more than a thousand sentences and what must happen. Nothing is opened, no sound is made.
people_*.txt hold the sentences. Each new set was first run before anything was fixed for it. people_not.txt: "don't ..." must do nothing.
The apps below are said in many ways each. -v shows every mistake."""
import json, os, re, sys

import datetime

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
import grammar

here = SENTENCES
names = grammar.Names.load(os.path.join(APP, "apps.json"))
data = json.load(open(os.path.join(APP, "apps.json"), encoding="utf-8-sig"))
site = {s["id"] for s in data["sites"]}
grammar.helpers.answers.now = lambda: datetime.datetime(2026, 12, 28, 15, 0)  # a Monday


def short(r):
    """The action as one short text, in the form that the lists use."""
    if not r:
        return "none"
    if r.get("then"):
        return " + ".join(short({**x, "then": None}) for x in [r, *r["then"]])
    a, where = r["action"], r.get("site") or r.get("app", "")
    if a == "media":
        do = ",".join(re.sub(r"^volume ([+-])\d+$", r"vol\1", x) for x in r["do"])
        do = do.replace("volume ", "vol=")
        return do.replace("previous", "prev") + (f"@{where}" if where else "")
    if a == "screen":
        return "full" if r["on"] else "nofull"
    if a == "open":
        return f"search:{where}={r['query']}" if r.get("query") else f"open:{where}" + (f"#{r['page']}" if r.get("page") else "")
    if a == "page":
        return r["do"] + {0: " a little", 1: ""}.get(r["n"], f" x{r['n']}")
    if a in ("window", "laptop", "camera"):
        return " ".join(filter(None, (r["do"], where))) if a != "camera" else f"camera:{r['do']}"
    if a == "timer" and not r["do"].startswith("watch"):
        if r["do"] == "not later":
            return "not later"
        clock = lambda t: " ".join(filter(None, (t.get("day"), t.get("part"), f"{t['h']}:{t['m']:02}{'?' if t['half'] else ''}" if "h" in t else "", str(t.get("length") or t.get("seconds") or ""))))
        if r["do"] == "move" or r.get("which"):
            return " ".join(filter(None, ("timer", r["do"], r["kind"], r["label"], clock(r.get("which", {})), str(r.get("seconds", "")), "to " + clock(r["to"]) if r.get("to") else "")))
        if r["do"] != "start":
            return f"timer {r['do']}" + (f" {r['kind']}{'s' if r['all'] else ''}{' again' if r.get('again') else ''}{'=' + r['label'] if r.get('label') else ''}" if r["do"] == "cancel" else f" {r['seconds']}" if r["do"] == "snooze" else f"={r['label']}" if r["do"] == "ask" else "")
        at = str(r["seconds"]) if r.get("seconds") else f"{r['day'] + ' ' if r['day'] else ''}{r['h']}:{r['m']:02}{'?' if r['half'] else ''}"
        again = f"every {r['everySeconds']} " if r.get("everySeconds") else f"{r['every']} " if r.get("every") else ""
        if again and r.get("everySeconds"):
            at = again.strip()
        return f"{r['kind']} {'' if r.get('everySeconds') else again}{at}" + (f"={r['label']}" if r["label"] else "")
    if a == "note":
        return f"note {r['do']}" + (f"={';'.join(r['items'])}" if r["do"] == "add" else f"={r['what']}" if r["do"] in ("remove", "about") else "")
    if a == "file":
        return f"file {r['do']}" + (f" {r['kind']}" if r["kind"] else "") + (f"={r['name']}{'' if r['open'] else '?'}" if r["do"] == "find" else "")
    if a == "weather":
        return " ".join(filter(None, ("weather", "" if r["do"] == "show" else r["do"], r.get("day")))) + (f"={r['city']}" if r["city"] else "")
    if a == "routine":
        return f"routine {r['do']}" + (f"={r['name']}" if r["do"] == "run" else "")
    if a == "show" and r["kind"] == "talk":
        return "stays" if r["text"] in grammar.helpers.personal.OURS + [grammar.helpers.personal.KEEP] else "chat"
    if a == "show":
        return f"say={r['text']}"
    if a == "own" and r["do"] == "world":
        return f"world {r['zone']}={r['place']}"
    if a == "own":
        return {"undo level": "put back"}.get(r["do"], r["do"])
    if a == "timer" and r["do"].startswith("watch"):
        return r["do"]
    if a == "learn":
        return f"learn {r['do']}" + (f" {r['name']}" if r.get("name") else "") + (f"={r['text']}" if r.get("text") else "")
    if a == "setting":
        return f"set {r['what']} {r['value']}"
    if a == "task":
        return f"ai:{where}" + (f"={r['query']}" if r.get("query") else "")
    if a == "lyrics":
        return "no lyrics" if r.get("off") else "lyrics" + (f"={r['song']}" if r["song"] else "")
    return {"close": f"close:{where}", "pick": f"pick:{r.get('n')}", "folder": f"folder:{r.get('folder')}", "edit": f"edit:{r.get('edit')}",
            "unknown_app": f"unknown:{r.get('heard')}", "write": f"write:{r.get('text')}"}.get(a, a)


CHANCE = {"cannot": r"say=i cannot .*", "coin": r"say=(heads|tails)\.", "dice 1": r"say=[1-6]\.", "dice 2": r"say=[1-6] and [1-6]\.", "number 1 10": r"say=(10|[1-9])\.", "choose tea;coffee": r"say=i say: (tea|coffee)\.", "number 1 100": r"say=(100|[1-9]\d?)\.", "choose pizza;burger": r"say=i say: (pizza|burger)\.",
          "who": r"say=i am jupiter, .*", "help": r"say=you can say: .*"}


def fits(got, want):
    got, want = got.lower(), want.lower()
    if want in CHANCE:
        return bool(re.fullmatch(CHANCE[want], got))
    if want.endswith("*") and "=" in want and not (got.startswith(want[:-1]) or want == "ai:youtube=*" and got.startswith("search:youtube=")):
        return False
    if want.endswith("*"):
        return got.startswith(("edit:", "") [want != "undo*"]) and not got.startswith("say=") and got not in ("none", "ai:")
    if got == "stays":  # "Thank you for telling me": nothing is done, and nothing goes to the AI
        return want in ("nothing", "chat", "stays")
    if want == "nothing":
        return got in ("none", "no", "unclear", "learn unclear") or got.startswith("ai:")
    if got == want:
        return True
    if " + " in want and got.count(" + ") == want.count(" + "):
        return all(fits(g, w) for g, w in zip(got.split(" + "), want.split(" + ")))
    if "@" not in want and re.fullmatch(r"(vol[+-]|vol=\d+|pause|play|next|prev|mute|unmute)@(youtube|spotify|brave)", got):
        return got.split("@")[0] == want  # the volume is the laptop's, whatever app was named
    return want.startswith("ai:") and "=" not in want and got.split("=")[0] == want


def rows(name):
    for line in open(os.path.join(here, name), encoding="utf-8"):
        if " :: " in line and not line.startswith("#"):
            want, said = line.split(" :: ")
            for t in re.split(r" \| | // ", said.strip()):
                yield want, t


OPEN = "open {}|please open {}|can you open {}|{} kholo|{} khol do|open {} for me|launch {}|start {}|open the {} app|{} open karo|I want to open {}|show me {}"
SHUT = "close {}|{} band karo|please close {}|quit {}|close the {} app|{} close karo|can you close {}|{} ko band kar do"
SAID = {"notepad": "Notepad", "calculator": "calculator", "paint": "Paint", "chrome": "Chrome", "edge": "Microsoft Edge", "word": "Word", "excel": "Excel", "powerpoint": "PowerPoint",
        "vscode": "VS Code", "explorer": "File Explorer", "settings": "settings", "snipping": "Snipping Tool", "camera": "camera", "recorder": "sound recorder", "steam": "Steam",
        "xbox": "Xbox", "solitaire": "Solitaire", "store": "Microsoft Store", "mediaplayer": "media player", "githubdesktop": "GitHub Desktop", "foxit": "Foxit Reader", "clock": "clock", "maps": "maps"}


def apps():
    for app, name in SAID.items():
        for want, ways in ((f"open:{app}", OPEN), (f"close:{app}", SHUT)):
            for way in ways.split("|"):
                yield want, way.format(name)


def talk(show):
    """Ordinary talk near the microphone, said without a pause after the name or without the name: nothing at all may happen."""
    said = [x.strip() for line in open(os.path.join(here, "people_talk.txt"), encoding="utf-8") if line[0] != "#" for x in line.split("|")]
    said += [x for f in (*"abcde", "quick", "helper", "learn", "answers") for _, x in rows(f"people_{f}.txt")] + [x for _, x in apps()]  # every command, without the name
    bad = [(x, r) for x in said if (r := grammar.command(x, names)) and not (r["action"] in ("yes", "no") and r.get("named") is False)]
    for x in [x.strip() for line in open(os.path.join(here, "people_talk.txt"), encoding="utf-8") if line[0] != "#" for x in line.split("|")]:
        if (r := grammar.helpers.follow_up(x, names)) and show:
            print(f"   soon after a command {x!r} would do: {short(r)}")
    print(f"ordinary talk and commands without the name: {len(said)} sentences, {len(bad)} reactions")
    if show:
        for x, r in bad:
            print(f"   {x!r}: {short(r)}")
    return len(bad)


def run(title, all_rows, show):
    seen, bad = set(), []
    for want, t in all_rows:
        if (want, t) in seen:
            continue
        seen.add((want, t))
        got = short(grammar.command("Jupiter, " + t, names))
        if not fits(got, want):
            bad.append((want, t, got))
    print(f"{title}: {len(seen)} sentences, {len(bad)} wrong ({100 - 100 * len(bad) / len(seen):.1f}% right)")
    if show:
        for want, t, got in bad:
            print(f"   {t!r}: wanted {want}, got {got}")
    return len(bad)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    show = "-v" in sys.argv
    if "--said" in sys.argv:  # for test_log.ps1: the commands for the sentences on stdin, {} is the marked word
        for t in sys.stdin.read().splitlines():
            c = grammar.command("Jupiter, " + t.strip("\ufeff").replace("{}", "zebrafish"), names)
            print(json.dumps({"said": t, "steps": [{**c, "then": None}, *c.get("then", [])] if c else []}))
        sys.exit()
    if "--json" in sys.argv:  # for test_whole.ps1: every sentence with its commands
        for name in sorted(x for x in os.listdir(here) if re.fullmatch(r"people_\w+\.txt", x) and x not in ("people_talk.txt", "people_message.txt")):
            for want, t in rows(name):
                if c := grammar.command("Jupiter, " + t, names):
                    print(json.dumps({"want": want, "said": t, "steps": [{**c, "then": None}, *c.get("then", [])]}))
        sys.exit()
    parts = {"a": ("everyday sentences", rows("people_a.txt")), "b": ("the second set", rows("people_b.txt")), "c": ("the third set", rows("people_c.txt")), "d": ("the fourth set", rows("people_d.txt")), "e": ("the fifth set", rows("people_e.txt")), "hindi": ("in Hindi letters", rows("people_hindi.txt")), "hindi2": ("in Hindi letters, second set", rows("people_hindi2.txt")), "two": ("two requests in one", rows("people_two.txt")), "um": ("um, uh, corrections", rows("people_um.txt")), "um2": ("um, uh, second set", rows("people_um2.txt")), "endings": ("Hindi endings heard as one word", rows("people_endings.txt")), "find": ("looking for videos and songs", rows("people_find.txt")), "titles": ("titles made of command words", rows("people_titles.txt")), "not": ("\"don't ...\"", rows("people_not.txt")), "quick": ("quick things: time in a video, pages, windows, laptop, camera", rows("people_quick.txt")), "helper": ("timers, notes and the like", rows("people_helper.txt")), "learn": ("teaching it new things", rows("people_learn.txt")), "answers": ("small answers without the internet", rows("people_answers.txt")), "fresh": ("in looser words, written afterwards", rows("people_fresh.txt")), "fresh2": ("in looser words, second set", rows("people_fresh2.txt")), "everyday": ("clock, money, age, numbers", rows("people_everyday.txt")), "time": ("alarms by their time", rows("people_time.txt")), "fresh7": ("files, lists, times, speed, seventh set", rows("people_fresh7.txt")), "fresh8": ("reminders, timers, lists, eighth set", rows("people_fresh8.txt")), "private2": ("private, with a correction", rows("people_private2.txt")), "private3": ("private, begins with other words", rows("people_private3.txt")), "whatsapp": ("ways to send a message", rows("people_whatsapp.txt")), "private4": ("private, in Hindi", rows("people_private4.txt")), "private5": ("private, without I or my", rows("people_private5.txt")), "hindi5": ("Hindi in Latin letters, fifth set", rows("people_hindi5.txt")), "spoken": ("spoken Hindi in its own letters", rows("people_hindi_spoken.txt")), "fresh10": ("everyday, English and Hindi mixed, tenth set", rows("people_fresh10.txt")), "fresh11": ("everyday, English and Hindi mixed, eleventh set", rows("people_fresh11.txt")), "log2": ("sentences like the ones in the log of 28 December", rows("people_log2.txt")), "fresh12": ("app names as they are heard, the weather, how to call the person", rows("people_fresh12.txt")), "mended": ("corrected halfway", rows("people_mended.txt")), "fresh9": ("music, video, screen, ninth set", rows("people_fresh9.txt")), "state": ("how something is", rows("people_state.txt")), "private": ("about the person: stays here", rows("people_private.txt")), "hindi4": ("Hindi in Latin letters, fourth set", rows("people_hindi4.txt")), "hindi3": ("Hindi in Latin letters, third set", rows("people_hindi3.txt")), "fresh6": ("lists, windows, timers, sixth set", rows("people_fresh6.txt")), "fresh5": ("a mix, fifth set", rows("people_fresh5.txt")), "fresh4": ("a mix, fourth set", rows("people_fresh4.txt")), "fresh3": ("a mix, third set", rows("people_fresh3.txt")), "chat": ("task or conversation", rows("people_chat.txt")), "chat2": ("task or conversation, second set", rows("people_chat2.txt")), "apps": ("opening and closing apps", apps())}
    own = os.path.join(os.environ.get("LOCALAPPDATA", ""), "VoiceAssistant", "test-sentences.txt")  # your own sentences, if you have such a file
    if os.path.exists(own):
        parts["real"] = ("what was really said", rows(own))
    want = [a for a in sys.argv[1:] if a in parts] or list(parts)
    sys.exit(bool(sum(run(*parts[p], show) for p in want) + talk(show)))
