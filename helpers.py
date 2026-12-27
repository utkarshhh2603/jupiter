"""Timers, reminders, notes, files, the weather, routines, windows, the laptop and settings: what was asked for, from the words. grammar.command asks here first.

Every rule fits a whole sentence. Words to note or to be reminded of stay exactly as they were heard, and those sentences
never go to Gemini (private). helper.ps1 does the work.
"""
import os
import re

import grammar as g
from grammar import COUNTS, KARO, TIME

END = r"(?: (?:please|now|abhi|jupiter|yaar|bhai))*"
NUM = rf"(?:\d{{1,2}}|{'|'.join(sorted((w for w, n in COUNTS.items() if n == int(n) and 0 < n <= 12 and w not in ('a', 'an')), key=len, reverse=True))})"
MIN = r"(?:[0-5]\d|(?:oh |o )?[1-9]|ten|fifteen|twenty(?: five)?|thirty(?: five)?|forty(?: five)?|fifty(?: five)?)"
HALF = r"(?:am|pm)"
CLOCKED = rf"(?:(?P<part>half past|quarter past|quarter to|saade|sadhe|sava|paune) )?(?P<h>{NUM})(?: (?P<m>{MIN}))?(?P<sure>(?: (?:oclock|o clock|baje|bajke|sharp))*)(?: (?P<half>{HALF}))?(?P<sure2>(?: (?:oclock|o clock|baje|sharp))*)"
DAYTIME = r"(?:(?:in the |this |the |at )?(?P<time{}>morning|afternoon|evening|night|tonight|noon|midnight|subah|dopahar|dophar|shaam|sham|raat)(?: (?:ko|mein|ke|at))?)"
WEEK = "monday tuesday wednesday thursday friday saturday sunday".split()
DAY = rf"(?:(?:on |next |this )?(?P<day{{}}>today|tomorrow|aaj|kal|{'|'.join(WEEK)})(?: (?:ko|at))?)"


OF_THE_DAY = rf"(?:{DAY.format(1)} )?(?:{DAYTIME.format(1)} )?(?:(?P<at>at|by|around|for|before) )?{CLOCKED}(?: {DAYTIME.format(2)})?(?: {DAY.format(2)})?(?: {DAYTIME.format(5)})?(?: (?:ko|par|ka|ke liye|tak))?"


SOON = rf"(?:(?:in|after|for)(?: (?:another|the next|about|exactly))? (?P<soon>{TIME})(?: from(?: now)?)?|(?P<soon2>{TIME}) (?:ke )?(?:baad|mein|later|from now|from|bad))"
VAGUE = rf"(?:{DAY.format(3)}(?: {DAYTIME.format(3)})?|{DAYTIME.format(4)})"
WHEN = re.compile(rf"(?:{SOON}|{OF_THE_DAY}|{VAGUE})")
PART_OF_DAY = {"morning": "am", "subah": "am", "afternoon": "pm", "dopahar": "pm", "dophar": "pm", "evening": "pm", "shaam": "pm", "sham": "pm", "night": "pm", "tonight": "pm", "raat": "pm"}
USUAL = {"morning": 9, "subah": 9, "afternoon": 14, "dopahar": 14, "dophar": 14, "evening": 18, "shaam": 18, "sham": 18, "night": 21, "tonight": 20, "raat": 21, "noon": 12, "midnight": 0}


def number(words):
    return int(words) if words.isdigit() else int(sum(int(w) if w.isdigit() else COUNTS.get(w, 0) for w in words.split() if w not in ("oh", "o")))


def when(said, strict=False):
    """ "tomorrow at half past 6 in the evening" is {"h": 18, "m": 30, "half": "", "day": "tomorrow"}. None: no time.
    strict: only with a word that shows it is one ("at 6", "6 baje", "6 pm").
    half: "either" when it can be the morning or the evening. seconds: "in 10 minutes"."""
    m = WHEN.fullmatch(said)
    if not m:
        return None
    d = m.groupdict()
    if soon := d["soon"] or d["soon2"]:
        return {"seconds": s} if (s := g.seconds(soon)) else None
    day = next((d[k] for k in ("day1", "day2", "day3") if d[k]), "")
    day = {"aaj": "today", "kal": "tomorrow"}.get(day, day)
    time = next((d[k] for k in ("time1", "time2", "time3", "time4", "time5") if d[k]), "")
    if d["h"] is None:
        if time in ("night", "tonight", "") and not time:
            return {"h": 9, "m": 0, "half": "", "day": day}
        return {"h": USUAL[time], "m": 0, "half": "", "day": day or ("today" if time == "tonight" else "")}
    if strict and not (d["at"] or d["sure"] or d["sure2"] or d["half"] or time or day):
        return None
    h, minute = number(d["h"]), number(d["m"]) if d["m"] else 0
    if d["part"]:
        if d["m"]:
            return None
        h, minute = {"half past": (h, 30), "quarter past": (h, 15), "quarter to": (h - 1, 45), "saade": (h, 30), "sadhe": (h, 30), "sava": (h, 15), "paune": (h - 1, 45)}[d["part"]]
        h = h or 12
    if h > 23 or minute > 59:
        return None
    half = d["half"] or PART_OF_DAY.get(time, "")
    if time in ("night", "tonight", "raat") and not d["half"] and (h == 12 or h < 5):
        half = "am"  # "at 12 in the night"
    if h > 12 or h == 0:
        return {"h": h, "m": minute, "half": "", "day": day}
    if half:
        return {"h": h % 12 + (12 if half == "pm" else 0), "m": minute, "half": "", "day": day}
    if time == "noon" or time == "midnight":
        return {"h": USUAL[time], "m": 0, "half": "", "day": day}
    return {"h": h, "m": minute, "half": "either", "day": day}


THE = r"(?:(?:the|my|a|an|this|that|current|ye|mera|meri|ek|another|new|one) )*"
SET = r"(?:(?:set|start|put|make|create|begin|give mein|add|keep|turn on|run)(?: up)? )"
LAGAO = rf"(?:lagao|laga do|laga dena|lagana|set {KARO}|start {KARO}|chalu {KARO}|{KARO}|shuru {KARO}|on {KARO})"
KIND = r"(?:timer|timers|time are|alarm|alarms|reminder|reminders|countdown|stopwatch)"
ALL = r"(?:all(?: of)?(?: (?:the|my))*|every|both|sab|sabhi|saare|sare)"
TIMER = r"(?:timer|countdown|time are)"
ASK = r"(?:remind mein|reminder|yaad dila\w*|mujhe yaad)"

TIMER_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("timer", rf"{SET}?{THE}(?:(?P<label>(?!timer|countdown)[^ ]+(?: [^ ]+)?) )??{TIMER} (?:(?:for|of|to|on|in) )?(?P<time>{TIME})(?: (?:for|to) (?P<label2>.+?))?(?: {LAGAO})?"),
    ("timer", rf"{SET}?{THE}(?P<time>{TIME}) (?:ka |ke |ki |wala )?(?:(?P<label>(?!timer|countdown)[^ ]+) )?{TIMER}(?: (?:for|to) (?P<label2>.+?))?(?: {LAGAO})?"),
    ("timer", rf"{TIMER} (?:{LAGAO} )(?P<time>{TIME})(?: (?:ka|ke liye))?|(?:count ?down|count)(?: from)? (?P<time2>{TIME})"),
    ("alarm", rf"{SET}?{THE}alarm (?P<when>.+?)(?: (?:ka |ke liye )?{LAGAO})?|{SET}{THE}(?P<when4>.+?) alarm"),
    ("alarm", rf"(?:mujhe )?(?P<when>.+?) (?:ka |ke liye )?(?:alarm (?:{LAGAO})|jagana|jaga dena|jaga do|utha dena|uthana|utha do)|wake mein(?: up)? (?P<when2>.+)|wake (?:mein )?up (?P<when3>.+)"),
    ("left", rf"(?:how (?:much|long)|kitna|kitni)(?: (?:time|der|is|minutes?))*(?: (?:is|do i have|bacha|baki|baaki))?(?: (?:left|remaining|to go|bacha|baki|hai|baaki))*(?: (?:on|in|for|of|until|till|ka))? {THE}(?:timer|alarm|countdown)s?(?: (?:mein|left|rings?|goes off|kitna|bacha|baki|hai|to go))*"
             rf"|(?:how (?:much time|long|much) (?:is )?(?:left|remaining)|time left|time remaining|kitna time (?:bacha|baki)(?: hai)?)|(?:check|show(?: mein)?|see|tell mein) {THE}(?:timer|timers|alarm|alarms|reminder|reminders)|{THE}(?:timer|alarm) (?:mein |ka )?(?:kitna|kitni)(?: (?:time|der|bacha|baki|hai))*"
             rf"|(?:what|which)(?: are| is)? {THE}?(?:timers?|alarms?|reminders?)(?: (?:do i have|are (?:set|on|running)|have i set|are there))?|(?:whats|what are|list|show(?: mein)?|read) {THE}(?:all )?(?:timers?|alarms?|reminders?)|(?:do i have|are there) (?:any )?(?:timers?|alarms?|reminders?)|when (?:does|will) {THE}(?:timer|alarm) (?:ring|go off|end)"
             rf"|(?:mere |meri )?(?:reminders?|timers?|alarms?) (?:dikhao|batao|kya hai|kaunse hai)"),
    ("cancel", rf"(?:cancel|stop|end|delete|remove|clear|(?:turn|switch) off|shut off|close|dismiss|forget|kill) (?:{ALL} )?{THE}{KIND}|(?:{ALL} )?{THE}{KIND} (?:ko )?(?:(?:band|cancel|stop|off|delete) {KARO}|hatao|hata do|band|off|roko|rok do)|(?:turn|switch) {THE}(?:alarm|timer) off"),
    ("snooze", rf"snooze(?: (?:it|the alarm|alarm|that))?(?: (?:for )?(?P<time>{TIME}))?|(?:alarm )?snooze {KARO}|(?P<time2>{TIME}) (?:aur|more)(?: sone do| so lene do)?"),
]]

ABOUT = r"(?:to|that|about|of|for|ki|ke)"
YAAD = r"(?:yaad (?:dila(?:na|o|do|dena| do| dena)|karana|kara dena|kara do|karwana|karwa dena)|remind (?:karna|karo|kar do|kar dena|karwana)|bata dena|batana)"


def clean(words):
    return words.strip(" .,;:!\"'")


def timed_words(p, a, b, want_when=False):
    """Words a to b with a time at one of the ends: (time, the other words). A time at the end counts only when it is surely one."""
    c = p.canon
    best = None
    for i in range(b, a, -1):  # at the beginning: "in 10 minutes to check the rice"
        w = when(" ".join(c[a:i]), strict=i < b)
        if w:
            j = i + 1 if i < b and re.fullmatch(ABOUT, c[i]) else i
            if j == i and i < b and not want_when:
                continue
            best = (w, clean(p.original(j, b)))
            break
    if best:
        return best
    for i in range(a + 1, b):  # at the end: "call mom at 6"
        if w := when(" ".join(c[i:b]), strict=True):
            j = i - 1 if c[i - 1] in ("ke", "ka", "ki") and i - 1 > a else i
            return w, clean(p.original(a, j))
    return None, clean(p.original(a, b))


def reminder(p):
    """ "remind me at 6 to call mom", "remind me to call mom at 6", "mujhe 10 minute baad yaad dilana ki chai banani hai"."""
    c = " ".join(p.canon)
    at = lambda m, group: p.span(m, group)
    n = len(p.words)
    while n and p.canon[n - 1] in ("please", "jupiter"):
        n -= 1
    found = None
    if m := re.match(r"(?:remind mein|remind)(?P<of> (?:to|that|about|of))? (?P<rest>.+)", c):
        a = at(m, "rest")[0]
        found = timed_words(p, a, n, want_when=not m["of"]) if a < n else None
        if found and not m["of"] and not found[0]:
            return None if re.match(r"(?:of|who|what|why|how)\b", m["rest"]) else ask(found[1])
    elif m := re.match(rf"{SET}?{THE}(?:reminder)(?P<of> (?:to|that|about|of|for))? (?P<rest>.+)", c):
        a = at(m, "rest")[0]
        if not re.match(rf"(?:off|on|{LAGAO})\b", m["rest"]):
            found = timed_words(p, a, n, want_when=True)
    elif m := re.search(rf"^(?:mujhe |muje )?(?P<first>.+? )?{YAAD}(?P<rest> .+)?$", " ".join(p.canon[:n])):
        time, words = None, ""
        if m["first"]:
            a, b = at(m, "first")
            time, words = timed_words(p, a, b, want_when=True)
            if not time and re.search(r"\b(?:bata\w*)\b", m[0]):
                return None  # "mujhe weather batana" is no reminder
        if m["rest"]:
            a, b = at(m, "rest")
            a = next(i for i in range(max(0, a), n) if p._starts[i] >= m.start("rest"))
            if p.canon[a] in ("ki", "ke", "to", "that"):
                a += 1
            if time:
                rest = clean(p.original(a, n))
            else:
                time, rest = timed_words(p, a, n, want_when=True)
            words = " ".join(x for x in (words, rest) if x)
        words = re.sub(r"(?i)^(?:ki|to)\s+|\s+(?:ke liye|ka|ki|ko|ke)$", "", words)
        if not time and not m["rest"] and not m["first"]:
            return None
        found = time, words
    if not found:
        return None
    time, words = found
    return {"action": "timer", "do": "start", "kind": "reminder", "label": words[:200], **time} if time else ask(words)


def ask(words):
    return {"action": "timer", "do": "ask", "label": words[:200]} if words else None


def timer(p):
    if p.canon and p.canon[0] in ("open", "close", "play", "search", "write", "type", "send"):
        return None
    if done := reminder(p):
        return done
    c = " ".join(p.canon)
    for what, pattern in TIMER_RULES:
        if not (m := pattern.fullmatch(c)):
            continue
        d = m.groupdict()
        first = lambda *names: next((d[k] for k in names if d.get(k)), None)
        if what == "timer":
            group = "label" if d.get("label") else "label2"
            label = clean(p.original(*p.span(m, group))) if d.get(group) else ""
            if g.seconds(first("time", "time2")):
                return {"action": "timer", "do": "start", "kind": "timer", "label": label[:60], "seconds": g.seconds(first("time", "time2"))}
        elif what == "alarm":
            said = re.sub(r"^(?:for|at|to|on) (?=(?:in|after|today|tomorrow|kal|aaj|the|subah|shaam)\b)", "", first("when", "when2", "when3", "when4"))
            if time := when(said) or when("at " + said):
                return {"action": "timer", "do": "start", "kind": "alarm", "label": "", **time}
        elif what == "cancel":
            kind = next((k for k in ("alarm", "reminder") if k in c), "timer")
            return {"action": "timer", "do": "cancel", "kind": kind, "all": bool(re.search(rf"\b(?:{ALL}|{kind}s)\b", c))}
        elif what == "snooze":
            return {"action": "timer", "do": "snooze", "seconds": g.seconds(first("time", "time2") or "") or 300}
        else:
            return {"action": "timer", "do": "left"}
    return None


TALKING = r"(?:talk|talking|speak|speaking|read|reading|say|saying|answer|answering)"
SETTINGS = [(what, value, re.compile(rf"(?:{pattern}){END}")) for what, value, pattern in [
    ("speak", False, rf"(?:be|stay|keep|remain) (?:quiet|silent)|shut up|(?:stop|no) (?:talking|speaking)(?: (?:to mein|aloud|out loud|loudly|back))?|(?:dont|do not|never) (?:talk|speak|answer aloud|answer out loud)(?: (?:to mein|aloud|out loud|back|anymore|again|loudly))*|(?:turn|switch) off (?:your|the) (?:voice|speech)|(?:your )?voice off|chup (?:raho|ho jao|karo|rahna)|chup|mat bolo|bolna band {KARO}|(?:only|just) (?:show|write)(?: mein)? (?:the |your )?answers?"),
    ("speak", True, rf"(?:you can |start |please )?(?:talk|speak|talking|speaking|answer)(?: to mein)? (?:again|aloud|out loud|loudly)(?: again)?|(?:start|you can|you may) (?:talk|speak|talking|speaking)(?: (?:now|to mein|aloud|again))*|(?:turn|switch) on (?:your|the) (?:voice|speech)|(?:your )?voice on|talk to mein(?: again)?|(?:phir se |wapas )?bolna (?:shuru|chalu|start) {KARO}|(?:phir se|wapas) bolo|say (?:the |your )?answers (?:aloud|out loud)"),
    ("follow", False, r"(?:always )?(?:need|wait for|require|want) (?:your|my|the) name(?: (?:always|again|every time|each time))?|(?:only (?:listen|answer|work|reply|react)(?: to mein)?|(?:listen|answer|work|reply|react)(?: to mein)? only) (?:with|to|after|when i say) (?:your|the) name|(?:dont|do not|never) (?:listen|answer|react|work)(?: to mein)? without (?:your|the) name|(?:turn|switch) off (?:the )?follow ?ups?|follow ?ups? off|no (?:more )?follow ?ups?"),
    ("follow", True, r"(?:you )?(?:dont|do not) (?:always )?need (?:your|the) name(?: (?:always|again|every time|each time))?|(?:listen|answer|work)(?: to mein)? without (?:your|the) name|(?:turn|switch) on (?:the )?follow ?ups?|follow ?ups? on|allow follow ?ups?"),
    ("autostart", False, rf"(?:dont|do not|never|stop) (?:start|starting|open|opening|run|running)(?: up)?(?: (?:yourself|automatically|by yourself))? (?:with|when|at|on|after) (?:the |my )?(?:windows|laptop|computer|pc|startup|start ?up|login|sign in|i sign in|i log in|boot)(?: (?:starts|start|turns on|opens|boots|on))?|(?:turn|switch) off auto ?start|auto ?start off"),
    ("autostart", True, rf"(?:always )?(?:start|open|run)(?: up)?(?: (?:yourself|automatically|by yourself))? (?:with|when|at|on|after) (?:the |my )?(?:windows|laptop|computer|pc|startup|start ?up|login|sign in|i sign in|i log in|boot)(?: (?:starts|start|turns on|opens|boots|on))?|(?:turn|switch) on auto ?start|auto ?start on"),
    ("dot", False, r"(?:hide|remove|close|(?:turn|switch) off) (?:the |your |that )?(?:little |small )?(?:dot|status light)|(?:dot|status light) off|(?:dont|do not) show (?:the |your )?(?:dot|status light)"),
    ("dot", True, r"(?:show(?: mein)?|bring back|(?:turn|switch) on) (?:the |your )?(?:status )?(?:dot|status light)(?: again)?|dot on"),
]]


def setting(p, names):
    c = " ".join(p.canon)
    for what, value, pattern in SETTINGS:
        if pattern.fullmatch(c):
            return {"action": "setting", "what": what, "value": value}
    return None


PC = r"(?:(?:the|my|this|your) )*(?:laptop|computer|pc|system|machine|windows|device)"
WIFI = r"(?:(?:the|my|laptop|ka|ki) )*(?:wi ?fi|internet|net|wife i)"
TOOTH = r"(?:(?:the|my|laptop|ka|ki) )*blue ?tooth"
POWER_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("lock", rf"lock(?: (?:{PC}|(?:the |my )?(?:screen|display)|it))?|(?:{PC}|screen) (?:ko )?lock {KARO}|lock {KARO}"),
    ("sleep", rf"(?:go to )?sleep(?: mode)?|(?:put|send|make) {PC} (?:to |in |into |on )?sleep(?: mode)?|(?:put|send) {PC} to bed|{PC} (?:ko )?(?:sleep|sula do|sula dena|sulao)(?: (?:mode|par|mein|{KARO}|daalo|dalo))*|sleep {KARO}"),
    ("shutdown", rf"(?:shut ?down|(?:turn|switch|power) off|power down|shut) {PC}|shut ?down(?: {KARO})?|(?:turn|switch|shut) {PC} (?:off|down)|{PC} (?:ko )?(?:(?:band|off|shut ?down|switch off) {KARO}|shut ?down)"),
    ("restart", rf"(?:restart|re start|reboot) {PC}|reboot|(?:{PC} )(?:ko )?(?:restart|reboot)(?: {KARO})?|(?:turn|switch) {PC} off and on(?: again)?"),
    ("wifi off", rf"(?:turn|switch) off {WIFI}|(?:turn|switch) {WIFI} off|{WIFI} (?:ko )?(?:off|(?:band|off) {KARO})|(?:disable|disconnect|stop) {WIFI}"),
    ("wifi on", rf"(?:turn|switch) on {WIFI}(?: again)?|(?:turn|switch) {WIFI} (?:back )?on(?: again)?|{WIFI} (?:ko )?(?:on|(?:chalu|on|start) {KARO})|(?:enable|connect(?: to)?|start) {WIFI}"),
    ("bluetooth off", rf"(?:turn|switch) off {TOOTH}|(?:turn|switch) {TOOTH} off|{TOOTH} (?:ko )?(?:off|(?:band|off) {KARO})|(?:disable|disconnect|stop) {TOOTH}"),
    ("bluetooth on", rf"(?:turn|switch) on {TOOTH}(?: again)?|(?:turn|switch) {TOOTH} (?:back )?on(?: again)?|{TOOTH} (?:ko )?(?:on|(?:chalu|on|start) {KARO})|(?:enable|start) {TOOTH}"),
    ("wifi", rf"(?:is )?{WIFI} (?:on|working|connected)(?: or off)?\?|is {WIFI} (?:on|working|connected)(?: or off)?|(?:check|show) {WIFI}"),
    ("bluetooth", rf"is {TOOTH} (?:on|working|connected)(?: or off)?|(?:check|show) {TOOTH}"),
]]
ASKS_FIRST = ("sleep", "shutdown", "restart")


def power(p):
    c = " ".join(p.canon)
    for what, pattern in POWER_RULES:
        if pattern.fullmatch(c):
            return {"action": "laptop", "do": what, **({"ask": True} if what in ASKS_FIRST else {})}
    return None


SIDE = r"(?:(?:on|to|at|in|towards) )?(?:the )?(?:{}) ?(?:hand )?(?:side|half)?(?: (?:of|on) (?:the |my )?screen)?(?: (?:mein|par|side|ko))*"
LEFT, RIGHT = SIDE.format("left|baaye|baaen|baye"), SIDE.format("right|daaye|daayen|daye")
PLACE = r"(?:put|move|snap|place|keep|open|show(?: mein)?|bring|drag|dock|send|set|and|aur|or)"
PUT = rf"(?:{KARO}|rakho|rakh do|lagao|laga do|kholo|khol do|le jao|dikhao)"
THIS_ONE = r"(?:(?:the|this|that|my|current|ye|iss) )*(?:window|app|it|this|that)"
FRONT = [re.compile(rf"(?:{pattern}){END}") for pattern in (
    r"(?:switch|change|jump|move)(?: (?:back|over))? to (?P<app>.+?)(?: (?:window|app))?", r"(?:bring|put|get) (?P<app>.+?)(?: (?:window|app))? (?:to|in) (?:the )?front", r"focus(?: on)? (?P<app>.+)", r"(?P<app>.+?) (?:ko )?(?:saamne|samne|aage) (?:lao|la do|laao)")]
OTHER_WINDOW = re.compile(rf"(?:(?:switch|change|go|jump)(?: back)?(?: to)? )(?:the |my )?(?:(?:other|last|previous|next) )?(?:window|app)s?|(?:the )?(?:other|last|previous|next) (?:window|app)|alt tab|dusri window(?: dikhao| kholo)?{END}")


def side(p, names, i, j):
    """ "Brave on the left": {"action": "window", "do": "left", "app": "brave"}."""
    c = p.canon
    while i < j and re.fullmatch(PLACE, c[i]):
        i += 1
    while j > i and re.fullmatch(PUT, c[j - 1]) or j - 1 > i and re.fullmatch(PUT, " ".join(c[j - 2 : j])):
        j -= 1 if re.fullmatch(PUT, c[j - 1]) else 2
    for do, rule in (("left", LEFT), ("right", RIGHT)):
        for k in range(i + 1, j):
            if not re.fullmatch(rule, " ".join(c[k:j])):
                continue
            words = " ".join(c[i:k])
            if re.fullmatch(THIS_ONE, words) or words in ("ko",):
                return {"action": "window", "do": do, "app": ""}
            if app := app_of(p, names, i, k - 1 if c[k - 1] == "ko" and k - 1 > i else k):
                return {"action": "window", "do": do, "app": app}
    return None


def app_of(p, names, i, j):
    while i < j and p.canon[i] in ("the", "my", "both"):
        i += 1
    entry = names.exact(p.folded[i:j]) if i < j else None
    return entry["id"] if entry and "id" in entry else None


def windows(p, names):
    c, n = p.canon, len(p.words)
    while n and c[n - 1] in ("please", "now", "jupiter"):
        n -= 1
    line = " ".join(c[:n])
    if OTHER_WINDOW.fullmatch(line):
        return {"action": "window", "do": "other", "app": ""}
    for pattern in FRONT:
        if m := pattern.fullmatch(line):
            app = app_of(p, names, *p.span(m, "app"))
            entry = names.by_id.get(app)
            if entry and not entry.get("whole") and entry["launch"]["kind"] != "page":  # those are opened in the window that is there anyway
                return {"action": "window", "do": "front", "app": app}
    if m := re.fullmatch(rf"(?:{PLACE} |split (?:the )?screen (?:with |between )?)?(?P<a>.+?) (?:and|aur|or) (?P<b>.+?) (?:side by side|next to each other|together|split screen(?: mein)?|in split screen|ek saath|saath mein|saath saath)(?: {PUT})?|split (?:the )?screen (?:with |between )?(?P<a2>.+?) (?:and|aur|or) (?P<b2>.+)", line):
        two = [app_of(p, names, *p.span(m, g)) for g in (("a", "b") if m["a"] else ("a2", "b2"))]
        if all(two) and two[0] != two[1] and not re.match(r"(?:open|play)\b.*\btogether$", line):
            return {"action": "window", "do": "left", "app": two[0], "then": [{"action": "window", "do": "right", "app": two[1]}]}
    if not re.search(r"\b(?:left|right|baaye|baaen|baye|daaye|daayen|daye)\b", line):
        return None
    if one := side(p, names, 0, n):
        return one
    for k in range(1, n - 1):
        if re.search(r"\b(?:left|right|baaye|baaen|baye|daaye|daayen|daye)\b", " ".join(c[:k])):
            a, b = side(p, names, 0, k), side(p, names, k + (c[k] in ("and", "aur", "or")), n)
            if a and b and a["do"] != b["do"]:
                return {**a, "then": [b]}
    return None


# ---- Files: by name, only on this laptop ----
FILE = r"(?:files?|documents?|docs?|pdfs?|presentations?|ppts?|spreadsheets?|excel sheets?|word files?|folders?)"
KINDS = {"pdf": "pdf", "ppt": "presentation", "presentation": "presentation", "doc": "document", "document": "", "spreadsheet": "sheet", "excel sheet": "sheet", "word file": "document", "folder": "folder", "file": ""}
NEWEST = r"(?:latest|last|newest|recent|most recent|new|naya|nayi|aakhri)"
OPENS = r"(?:open|show(?: mein)?|find|play)"
LATEST = re.compile(rf"(?:(?:{OPENS}|where is|get) )?(?:(?:the|my) )*(?:{NEWEST} (?:(?P<type>file|pdf|document|video|song|picture|photo|image) )?(?:download|downloaded(?: (?P<type2>file|pdf|document|video|song|picture|photo|image))?|(?P<type3>file|pdf|document|picture|image) (?:in|from|of) (?:the |my )?downloads?)|(?:(?P<type4>file|pdf|document|video|song|picture|photo|image) )(?:that |which )?i (?:just |have just |last )?downloaded(?: last| just now)?)(?: (?:kholo|khol do|dikhao|{KARO}))?{END}")
SHOTS = re.compile(rf"(?:(?:{OPENS}|where is) )?(?:(?:the|my) )*(?:{NEWEST} )(?P<what>screenshot|photo|picture)(?: (?:kholo|dikhao|i took|that i took))?{END}")
FIND = [re.compile(rf"(?:{pattern}){END}") for pattern in (
    rf"(?P<verb>find|locate|where is|open|show(?: mein)?|look for|search|search for|dhundo) (?:(?:the|my|a|mein) )*(?P<type>{FILE})(?: (?:called|named|with the name|by the name|with name))? (?P<name>.+)",
    rf"(?P<verb>find|locate|where is|open|show(?: mein)?|look for) (?:(?:the|my|mein) )+(?P<name>.+?) (?P<type>{FILE})",
    rf"(?P<name>.+?) (?:naam (?:ki|ka|wali|wala) |wali |wala |ki |ka )?(?P<type>{FILE}) (?:ko )?(?P<verb>kholo|khol do|dhundo|dhund do|dikhao)")]
NO_NAME = re.compile(r"(?:on|in|from|folders?|files?|app|new|blank|empty|a|the|this|that|it|explorer|manager|my|all|first|second|third|next|previous|same|download(?:s|ed)?|desktop|documents|pictures|videos|music)(?: .*)?|.* (?:on|in|se|pe|par|from) (?:google|youtube|brave|chrome|spotify|the internet|whatsapp|notepad|word|excel)|.* and .*(?:write|type|read|tell|send|summar).*")


NUMBERS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "pehli": 1, "dusri": 2, "teesri": 3}
NUMBERED = re.compile(rf"(?:(?:open|show(?: mein)?|find) )?(?:the )?(?P<n>{'|'.join(NUMBERS)}) (?:file|document|pdf|folder)(?: (?:kholo|khol do|dikhao))?{END}")


def files(p, names):
    c = " ".join(p.canon)
    if m := NUMBERED.fullmatch(c):
        return {"action": "pick", "n": NUMBERS[m["n"]], "task": c, "file": True}
    if m := LATEST.fullmatch(c):
        kind = next((m[k] for k in ("type", "type2", "type3", "type4") if m[k]), "file")
        return {"action": "file", "do": "latest", "kind": {"file": "", "photo": "picture", "image": "picture"}.get(kind, kind)}
    if m := SHOTS.fullmatch(c):
        return {"action": "file", "do": "latest", "kind": "screenshot" if m["what"] == "screenshot" else "photo"}
    n = len(p.words)
    if any(names.exact(p.folded[i:j]) for i in range(min(3, n)) for j in range(max(i + 2, n - 2), n + 1)):
        return None  # an app: "open PDF reader", "open file explorer"
    for pattern in FIND:
        if not (m := pattern.fullmatch(c)) or NO_NAME.fullmatch(m["name"]):
            continue
        a, b = p.span(m, "name")
        if m["type"].startswith("folder") and p.folded[b - 1] in g.FOLDERS and all(w in ("my", "the", "mera", "mere", "meri") for w in p.canon[a : b - 1]):
            return None  # "open my downloads folder" has its own rule
        if m["verb"] in ("search", "search for", "look for") and not m["type"].startswith("file"):
            continue  # "search for pdf editor" is for the internet
        if names.exact(p.folded[a:b]) and not re.search(r"file", m["type"]):
            return None
        kind = re.sub(r"s$", "", m["type"])
        return {"action": "file", "do": "find", "name": clean(p.original(a, b))[:100], "kind": KINDS.get(kind, ""), "open": m["verb"] in ("open", "kholo", "khol do")}
    return None


# ---- Notes: one list. Only what comes with "note" or "my list". ----
LIST = r"(?:(?:the|my|a|meri|mere|mera) )+(?:(?:shopping|grocery|to do|todo|task) )?(?:list|notes?)|(?:shopping|grocery|to do|todo) list|list|notes"
NOTE_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("show", rf"(?:(?:whats|what is|what do i have|what all is)(?: there)? (?:on|in)|show(?: mein)?|read(?: out| mein)?|tell mein|open|see|check) (?:{LIST})|(?:{LIST}) (?:mein kya (?:kya )?hai|dikhao|padho|padh do|batao|kholo)|what (?:are|did i) (?:my notes|note(?: down)?)"),
    ("clear", rf"(?:clear|empty|delete|erase|wipe|reset|remove) (?:everything (?:on|from|in) )?(?:all (?:of )?)?(?:{LIST})|(?:{LIST}) (?:ko )?(?:khali|saaf|clear|delete) {KARO}"),
    ("restore", rf"(?:bring back|restore|get back|undo) (?:{LIST})|(?:{LIST}) wapas (?:lao|la do)"),
    ("remove", rf"(?:remove|delete|take|cross|strike|erase|cut) (?P<what>.+?) (?:from|off|off of|out of|off from) (?:{LIST})|(?:{LIST}) (?:se|mein se) (?P<what2>.+?) (?:ko )?(?:hatao|hata do|nikalo|nikal do|delete {KARO})|(?:cross off|tick off) (?P<what3>.+?)(?: (?:on|from) (?:{LIST}))?"),
    ("add", rf"(?:add|put|write|include|save) (?P<what>.+?) (?:to|on|in|into|onto) (?:{LIST})|(?:{LIST}) (?:mein |par )(?P<what2>.+?) (?:ko )?(?:add {KARO}|daalo|daal do|dalo|dal do|likho|likh do|jodo|jod do)|add to (?:{LIST})(?: that)? (?P<what3>.+)"),
    ("note", rf"(?:please )?(?:make|take|write|add|create|save) (?:a |down a )?note(?: (?:that|of|saying|to|about))? (?P<what>.+)|note (?:down |that |down that |this down |{KARO} (?:ki )?)(?P<what2>.+)|remember that (?P<what3>.+)|yaad rakhna (?:ki )?(?P<what4>.+)"),
]]
SECRET = re.compile(r"\b(?:pass ?words?|pass ?code|pin|otp|cvv|(?:credit|debit|atm) card|card number|account number)\b", re.I)


def note(p):
    c = " ".join(p.canon)
    for what, pattern in NOTE_RULES:
        if not (m := pattern.fullmatch(c)):
            continue
        group = next((k for k, v in m.groupdict().items() if v), "")
        words = clean(p.original(*p.span(m, group))) if group else ""
        if what in ("add", "remove") and re.fullmatch(r"(?:this|that|it|the|this one)(?: (?:song|video|track|playlist|page|one))?|.*\b(?:song|video|playlist)\b.*", words, re.I):
            return None  # "add this song to my list" is about Spotify
        if re.match(r"(?:add|put)\b", words, re.I) and c.startswith("write "):
            return None  # dictated words
        if what in ("add", "note") and SECRET.search(words) and re.search(r"\d|\b(?:is|hai)\b", words):
            return {"action": "note", "do": "secret"}
        if what == "add":
            parts = [x for x in (clean(x) for x in re.split(r",\s*(?:and\s+)?|\s+(?:and|aur)\s+", words)) if x]
            return {"action": "note", "do": "add", "items": parts[:20] if all(len(x.split()) <= 4 for x in parts) else [words[:300]]}
        if what == "note":
            words = re.sub(r"(?i)^that\s+", "", words)
            return {"action": "note", "do": "add", "items": [words[:300]]}
        return {"action": "note", "do": what, **({"what": words[:300]} if what == "remove" else {})}
    return None


# ---- Weather ----
WEATHER = r"(?:weather|whether|temperature|temp|mausam|forecast|weather forecast)"
ON_DAY = rf"(?:today|tomorrow|tonight|now|right now|outside|aaj|kal|abhi|bahar|this evening|(?:on )?(?:{'|'.join(WEEK)}))"
RAIN = r"(?:rain|raining|rainy|barish|baarish|umbrella|chhata|chata)"
WEATHER_RULES = [re.compile(rf"(?:{pattern})(?: (?:please|kya|hai))*") for pattern in (
    rf"(?:(?:whats|what is|hows|how is|how|tell mein|show(?: mein)?|check|give mein|what will)(?: about)? )(?:(?:the|todays|tomorrows|current) )*{WEATHER}(?: (?:is|be|like|going to be))*(?: (?P<d>{ON_DAY}))*(?: (?:in|at|for|of) (?P<city>.+?))?(?: (?P<d2>{ON_DAY}))*(?: like)?(?: (?P<d3>{ON_DAY}))*",
    rf"(?P<d>{ON_DAY}) (?:ka |ke )?(?:(?P<city>[^ ]+) (?:mein |ka ))?{WEATHER}(?: (?:kaisa|kaisi|kya|kitna))?(?: (?:hai|rahega|hoga|batao|bata do))*|(?:(?P<city2>[^ ]+(?: [^ ]+)?) (?:mein |ka |ki ))?(?:(?P<d2>{ON_DAY}) (?:ka )?)?{WEATHER} (?:kaisa|kaisi|kya|kitna|batao|bata do)(?: (?:hai|rahega|hoga))*",
    rf"{WEATHER}(?: (?:in|of|for) (?P<city>.+?))(?: (?P<d>{ON_DAY}))?|{WEATHER} (?P<d2>{ON_DAY})|(?:todays|tomorrows) {WEATHER}",
    rf"(?P<rain>(?:will|is|does|can|should|do|going)(?: (?:it|there|i|we|be|going|to|need|take|carry|bring|an|the|any|have|my))* {RAIN}(?: (?:needed|there))?(?: (?P<d>{ON_DAY}))*(?: in (?P<city>.+?))?(?: (?P<d2>{ON_DAY}))*)",
    rf"(?P<rain>(?:(?:kya|in|mein) )*(?:(?P<d>{ON_DAY}) )?(?:kya )?(?:(?P<city>[^ ]+) mein )?(?:(?P<d2>{ON_DAY}) )?{RAIN} (?:hogi|hoga|hai|aayegi|ayegi|ho rahi hai|padegi|lagega))",
    rf"how (?:hot|cold|warm) (?:is|will)(?: it| be)*(?: (?P<d>{ON_DAY}))*(?: in (?P<city>.+?))?(?: (?P<d2>{ON_DAY}))*|is it (?:hot|cold|warm|sunny)(?: (?P<d3>{ON_DAY}))*")]
CITY = re.compile(rf"(?:my (?:city|town|location) is|i live in|i am in the city of|(?:set|change) (?:my |the )?(?:city|location) to|mera (?:city|shehar|sheher|shahar)) (?P<city>.+?)(?: hai)?{END}")


def weather(p):
    c = " ".join(p.canon)
    if m := CITY.fullmatch(c):
        city = clean(p.original(*p.span(m, "city")))[:80]
        return {"action": "weather", "do": "city", "city": city} if city[:1] != city[:1].lower() or city[:1].lower() == city[:1].upper() else None  # "my city is beautiful"
    for pattern in WEATHER_RULES:
        if not (m := pattern.fullmatch(c)):
            continue
        d = m.groupdict()
        group = next((k for k in ("city", "city2") if d.get(k)), "")
        city = clean(p.original(*p.span(m, group))) if group else ""
        if re.fullmatch(rf"(?:{ON_DAY}|the|my|this|a|your|my city|my area|here|yahan|the world|mars|space|outside)(?: .*)?", city.lower()):
            city = "" if re.fullmatch(rf"{ON_DAY}|my city|my area|here|yahan|outside", city.lower()) else None
        if city is None or len(city.split()) > 4:
            return None
        day = re.search(rf"\b(?:tomorrows?|kal|{'|'.join(WEEK)})\b", c)
        day = {"tomorrows": "tomorrow", "kal": "tomorrow"}.get(day[0], day[0]) if day else ""
        return {"action": "weather", "do": "rain" if d.get("rain") else "show", "city": city, "day": day}
    return None


# ---- Routines: "study mode" does what the person wrote in my-routines.txt ----
class Routines:
    """name: step, step, step. One on each line. Read again when the file changed."""

    def __init__(self, path=""):
        self.path, self.changed, self.all, self.wrong = path, None, {}, []

    def load(self, names):
        try:
            changed = os.stat(self.path).st_mtime_ns if self.path else None
        except OSError:
            changed = None
        if changed == self.changed:
            return self.all
        self.changed, self.all, self.wrong = changed, {}, []
        lines = []
        if changed:
            try:
                with open(self.path, encoding="utf-8-sig", errors="replace") as f:
                    lines = f.read().splitlines()[:200]
            except OSError:
                pass
        for line in lines:
            name, colon, rest = line.partition(":")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key = tuple(g.Phrase(name).canon)
            steps = []
            for step in (x.strip() for x in rest.split(",")):
                done = g.command(f"{g.NAME}, {step}", names) if step else None
                parts = [{**done, "then": None}, *done.get("then", [])] if done else []
                if step and (not done or any(x["action"] in NOT_IN_ROUTINE for x in parts)):
                    self.wrong.append(f"{name.strip()}: {step}")
                    parts = []
                steps += [{k: v for k, v in x.items() if k != "then"} for x in parts]
            if colon and key and steps:
                self.all[key] = (name.strip(), steps[:12])
            elif not colon or not key:
                self.wrong.append(line.strip()[:80])
        return self.all


NOT_IN_ROUTINE = ("yes", "no", "stop", "called", "routine", "unclear", "unknown_app", "camera", "edit")
routines = Routines()  # voice_listen.py gives it the person's file
MINE = re.compile(rf"(?:what are|show(?: mein)?|list|tell mein|open|change|edit) (?:the |my |all )*routines?{END}|(?:mere |my )routines?(?: (?:dikhao|kholo))?{END}")


def routine(p, names):
    if MINE.fullmatch(" ".join(p.canon)):
        return {"action": "routine", "do": "show", "names": [n for n, _ in routines.load(names).values()], "wrong": routines.wrong[:10]}
    known = routines.load(names)
    if not known:
        return None
    c = list(p.canon)
    while len(c) > 1 and c[-1] in ("please", "now", "chalu", "karo", "do", "kar", "on", "shuru"):
        c.pop()
    for start in range(min(4, len(c))):
        if tuple(c[start:]) in known and all(w in ("start", "run", "do", "begin", "activate", "turn", "on", "my", "the", "switch", "to", "routine") for w in c[:start]):
            name, steps = known[tuple(c[start:])]
            return {"action": "routine", "do": "run", "name": name, "steps": steps}
    return None


def follow_up(text, names):
    """For a sentence without the name, soon after a command: only what does no harm when it was meant for somebody else. Everything else is None."""
    command = g.command(text, names, True)
    if not command:
        return None
    for s in [command, *command.get("then", [])]:
        a, do = s["action"], s.get("do")
        if not (a in ("media", "screen", "window") or a == "page" and do in FOLLOW_PAGE or a == "laptop" and re.match(r"time|date|battery|brightness", do) or a == "open" and not s.get("query")):
            return None
    return command


FOLLOW_PAGE = ("up", "down", "top", "bottom", "back", "forward", "next tab", "previous tab", "tab", "zoom in", "zoom out", "zoom normal", "skip ad", "subtitles on", "subtitles off", "next short", "previous short")


def private(step):
    """These never go to Gemini, whatever the words are."""
    return step["action"] in ("timer", "note", "file", "routine") or step["action"] == "weather" and step["do"] == "city"


def helper_command(text, names):
    """What a sentence without the name asks a helper to do, or None."""
    text = re.sub(r"(?i)(?<=[\d ])([ap])\.? ?m\b\.?", r"\1m", text)  # "6 p.m." and "6PM"
    text = re.sub(r"(?i)(\d)([ap]m)\b", r"\1 \2", text)
    text = re.sub(r"(?i)\bo['\u2019 ]?clock\b", "oclock", text)
    p = g.polite(g.Phrase(text))
    while len(p.words) > 1 and p.canon[0] in g.UMS:
        p = g.polite(g.Phrase(p.original(1, len(p.words))))
    if not p.words or len(p.words) > 60:
        return None
    return routine(p, names) or timer(p) or note(p) or setting(p, names) or power(p) or windows(p, names) or files(p, names) or weather(p)
