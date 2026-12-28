"""Timers, reminders, notes, files, the weather, routines, teaching by voice, windows, the laptop and settings: what was asked for, from the words. grammar.command asks here first.

Every rule fits a whole sentence. Words to note or to be reminded of stay exactly as they were heard, and those sentences
never go to Gemini (private). helper.ps1 does the work.
"""
import os
import re
import time
from difflib import SequenceMatcher

import grammar as g
from grammar import COUNTS, KARO, TIME

END = r"(?: (?:please|now|abhi|jupiter|yaar|bhai))*"
NUM = rf"(?:\d{{1,2}}|{'|'.join(sorted((w for w, n in COUNTS.items() if n == int(n) and 0 < n <= 12 and w not in ('a', 'an')), key=len, reverse=True))})"
MIN = r"(?:[0-5]\d|(?:oh |o )?[1-9]|ten|fifteen|twenty(?: five)?|thirty(?: five)?|forty(?: five)?|fifty(?: five)?)"
HALF = r"(?:am|pm)"
CLOCKED = rf"(?:(?P<part>half past|quarter past|quarter to|saade|saadhe|sadhe|sava|paune) )?(?P<h>{NUM})(?: (?P<m>{MIN}))?(?P<sure>(?: (?:oclock|o clock|baje|bajke|sharp))*)(?: (?P<half>{HALF}))?(?P<sure2>(?: (?:oclock|o clock|baje|sharp))*)"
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
        h, minute = {"half past": (h, 30), "quarter past": (h, 15), "quarter to": (h - 1, 45), "saade": (h, 30), "saadhe": (h, 30), "sadhe": (h, 30), "sava": (h, 15), "paune": (h - 1, 45)}[d["part"]]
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
    ("timer", rf"{TIMER} (?:{LAGAO} )(?P<time>{TIME})(?: (?:ka|ke liye))?|(?:(?:start |begin )?count(?:ing)? ?down|count)(?: from)? (?P<time2>{TIME})"),
    ("alarm", rf"{SET}?{THE}alarm (?P<when>.+?)(?: (?:ka |ke liye )?{LAGAO})?|{SET}{THE}(?P<when4>.+?) alarm"),
    ("alarm", rf"(?:mujhe )?(?P<when>.+?) (?:ka |ke liye )?(?:alarm (?:{LAGAO})|jagana|jaga dena|jaga do|utha dena|uthana|utha do)|wake mein(?: up)? (?P<when2>.+)|wake (?:mein )?up (?P<when3>.+)"),
    ("left", rf"(?:how (?:much|long)|kitna|kitni)(?: (?:time|der|is|minutes?))*(?: (?:is|do i have|bacha|baki|baaki))?(?: (?:left|remaining|to go|bacha|baki|hai|baaki))*(?: (?:on|in|for|of|until|till|ka))? {THE}(?:timer|alarm|countdown)s?(?: (?:mein|left|rings?|goes off|kitna|bacha|baki|hai|to go))*"
             rf"|(?:how (?:much time|long|much) (?:is )?(?:left|remaining)|time left|time remaining|kitna time (?:bacha|baki)(?: hai)?)|(?:check|show(?: mein)?|see|tell mein) {THE}(?:timer|timers|alarm|alarms|reminder|reminders)|{THE}(?:timer|alarm) (?:mein |ka )?(?:kitna|kitni)(?: (?:time|der|bacha|baki|hai))*"
             rf"|(?:what|which)(?: are| is)? {THE}?(?:timers?|alarms?|reminders?)(?: (?:do i have|are (?:set|on|running)|have i set|are there))?|(?:whats|what are|list|show(?: mein)?|read) {THE}(?:all )?(?:timers?|alarms?|reminders?)|(?:do i have|are there) (?:any )?(?:timers?|alarms?|reminders?)|when (?:does|will) {THE}(?:timer|alarm) (?:ring|go off|end)"
             rf"|(?:mere |meri )?(?:reminders?|timers?|alarms?) (?:dikhao|batao|kya hai|kaunse hai)"),
    ("left", rf"how much (?:longer|more)(?: time)? (?:on|for|of|until) {THE}{KIND}|how much longer(?: (?:is it|to go|is left))?|is {THE}{KIND} (?:still )?(?:running|on|going|set|active)|when is {THE}(?:next )?{KIND}|(?:what time|when|for when) (?:is|are) {THE}{KIND}(?: set)?(?: for)?|(?:is|are) there {THE}(?:any )?{KIND}(?: set| on| running)?|(?:have i|did i) set {THE}(?:any )?{KIND}(?: for .+)?"),
    ("cancel", rf"(?:(?:i )?(?:do not|dont) (?:need|want)|get rid of) (?:any |{ALL} )?{THE}{KIND}(?: anymore| any more)?"),
    ("cancel", rf"(?:remove|cancel|delete) (?:every|each) {KIND}|never mind (?:about )?{THE}{KIND}"),
    ("cancel", rf"(?:cancel|stop|end|delete|remove|clear|(?:turn|switch) off|shut off|close|dismiss|forget|kill) (?:{ALL} )?{THE}{KIND}|(?:{ALL} )?{THE}{KIND} (?:ko )?(?:(?:band|cancel|stop|off|delete) {KARO}|hatao|hata do|band|off|roko|rok do)|(?:turn|switch) {THE}(?:alarm|timer) off"),
    ("snooze", rf"snooze(?: (?:it|the alarm|alarm|that))?(?: (?:for )?(?P<time>{TIME}))?|(?:alarm )?snooze {KARO}|(?P<time2>{TIME}) (?:aur|more)(?: sone do| so lene do)?"),
]]

ABOUT = r"(?:to|that|about|of|for|ki|ke)"
YAAD = r"(?:yaad (?:dila(?:na|o|do|dena| do| dena)|karana|kara dena|kara do|karwana|karwa dena)|remind (?:karna|karo|kar do|kar dena|karwana)|bata dena|batana)"


def clean(words):
    return words.strip(" .,;:!?\"'")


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
    if re.search(r" (?:add|put) (?:it|them|that) (?:to|on) (?:the |my )?(?:shopping |grocery )?list$", c):
        return None  # "don't let me forget bread, add it to the list"
    if m := re.match(r"(?:(?:dont|do not|never) (?:let mein forget|forget to remind mein)|(?:make sure|be sure)(?: to| you)? remind mein|remind mein|reminding mein|remind|reminding(?= (?:at|in|on|tomorrow)\b))(?P<of> (?:to|that|about|of))? (?P<rest>.+)", c):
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
    if not found and (m := re.match(r"(?P<first>.+?) remind mein(?: (?:to|that|about|of))? (?P<rest>.+)", c)) and (time := when(m["first"])):  # "at 10 pm remind me to sleep"
        found = time, clean(p.original(at(m, "rest")[0], n))
    if not found:
        return None
    time, words = found
    return {"action": "timer", "do": "start", "kind": "reminder", "label": words[:200], **time} if time else ask(words)


def ask(words):
    return {"action": "timer", "do": "ask", "label": words[:200]} if words else None


# ---- Later: "pause in 20 minutes", "open Spotify at 9 pm". Only harmless things, and never the AI. ----
def harmless(steps):
    """What may be done without the name, or later when nobody looks."""
    return all(s["action"] in ("media", "screen", "window") or s["action"] == "page" and s.get("do") in FOLLOW_PAGE or s["action"] == "laptop" and re.match(r"time|date|battery|brightness", s.get("do") or "")
               or s["action"] == "open" and not s.get("query") for s in steps)


looking = False   # while a part of a sentence is tried by itself


def tried(text, names):
    """What the sentence does without the rules for "later"."""
    global looking
    looking, was = True, looking
    try:
        done = g.command(f"{g.NAME}, {text}", names)
    finally:
        looking = was
    return [{k: v for k, v in s.items() if k != "then"} for s in (done, *(done.get("then") or []))] if done else []


UNDO_LATER = {"pause": "play", "mute": "unmute", "play": "pause", "unmute": "mute"}
NOT_LATER = re.compile(r"(?:play|send|message|write|type|tell|call|close|shut|turn off (?:the |my )?(?:laptop|computer|pc)|restart|reboot|sleep|lock|take|record|search|find|order|book|delete|post|reply|run|start|chalao|bajao)\b")


FOR_LATER = re.compile(rf"\b(?:in|after) (?:{TIME})(?:$| (?!of\b))|\b(?:{TIME}) (?:mein|baad|bad|ke baad)\b|\bat (?:midnight|noon)\b|\b(?:baje|am|pm|a m|p m)\b")


def time_left_out(whole, steps, said, time):
    """The whole sentence was read as something for now, and its time was lost: "mute at midnight", "lower the volume in ten minutes"."""
    if not steps or len(whole) != 1 or len(steps) != 1 or whole[0]["action"] != steps[0]["action"] or not FOR_LATER.search(said) or time.get("seconds", 60) < 60:
        return None
    if whole[0]["action"] == "close":
        return "close" if whole[0].get("app") == steps[0].get("app") else None
    if whole[0]["action"] == "screen":
        return "later" if whole[0].get("on") == steps[0].get("on") else None
    a, b = str(whole[0].get("do")), str(steps[0].get("do"))
    if b in ("['unmute']", "['mute']") and a.startswith("['volume"):  # "unmute in five minutes" is not volume 5
        return "later"
    return "later" if whole[0]["action"] in ("media", "laptop") and (a == b or re.fullmatch(r"\['volume [+-]?\d+'\]|brightness \d+", a) and re.sub(r"[ +-]*\d+", "", a) == re.sub(r"[ +-]*\d+", "", b)) else None


def later(p, names):
    c, n = p.canon, len(p.words)
    if looking or n < 3:
        return None
    text, how = p.original(0, n), {}
    if again := every(p):
        text, how = again
        p = g.Phrase(text)
        c, n = p.canon, len(p.words)
        if not n:
            return None
    # The time at the beginning or at the end, and the rest a whole request by itself.
    found = None
    if "everySeconds" in how:
        found = {"seconds": how["everySeconds"]}, text, False
    for i in range(n - 1, 0, -1):
        if found:
            break
        if w := when(" ".join(c[:i]), strict=True):
            j = i + 1 if c[i] in ("then", "to", "please") and i + 1 < n else i
            found = w, clean(p.original(j, n)), True
    for i in range(1, n):
        if found:
            break
        said = " ".join(c[i:])
        till = bool(re.match(r"(?:till|until|til) (?!the\b|i\b)", said))  # "mute till 6": now, and back at 6
        if till:
            said = re.sub(r"^\w+ (?:at )?(?=(?:tomorrow|tonight|midnight|noon|kal)\b)|^\w+ (?:at )?", lambda m: "" if re.match(r"tomorrow|tonight|kal", said[m.end():]) else "at ", said)
        if not re.match(r"(?:at|in|after|for|tomorrow|today|tonight)\b", said) and not re.search(r"\b(?:baje|baad|bad|am|pm)\b", said) or re.fullmatch(r"for an? (?:minute|second|moment|bit)", said):
            continue  # "play Last Friday Night"; "pause for a minute" is only "pause"
        if w := when(said, strict=True):
            if till or said.startswith("for ") and "seconds" in w:  # "mute for 10 minutes": now, and back later
                now = tried(clean(p.original(0, i)), names)
                if len(now) == 1 and now[0]["action"] == "setting" and now[0]["what"] == "speak" and not now[0]["value"] and not how:  # "be quiet for an hour"
                    return {**now[0], "then": [{"action": "timer", "do": "start", "kind": "action", "label": "speak again", "steps": [{**now[0], "value": True}], **w}]}
                back = UNDO_LATER.get((now[0].get("do") or [""])[0]) if len(now) == 1 and now[0]["action"] == "media" and not how else None
                if not back or w.get("seconds", 60) < 5 or len(now[0]["do"]) != 1:
                    return None
                return {**now[0], "then": [{"action": "timer", "do": "start", "kind": "action", "label": back, "steps": [{**now[0], "do": [back], "task": back}], **w}]}
            found = w, clean(p.original(0, i)), False
    if not found:
        return None
    time, rest, first = found
    if not first and not how and re.fullmatch(r"(?i)play", rest) and not re.search(r"\b(?:at|in|after|mein|baad)\b", " ".join(c)) or re.fullmatch(r"(?i)play in \d+ minutes", p.original(0, n)):
        return None  # "play 3 AM", "play Raat 8 baje": these are songs
    if time.get("seconds", 60) < 20 and not first and not re.search(r"(?i)\b(?:screen ?shot|photo|picture|pic)\b", rest):
        return None  # "go forward in 10 seconds" is about the video
    if whole := tried(p.original(0, n), names):  # "go to 10 minutes", "brightness at 9"
        if not how and whole[0]["action"] not in ("task", "unclear", "unknown_app") and not (whole[0]["action"] == "open" and whole[0].get("query")):
            if not (now := time_left_out(whole, tried(rest, names), " ".join(c), time)):
                return None
            if now == "close":
                return {"action": "timer", "do": "not later", "kind": "action"}
    steps = tried(rest, names)
    seek = any("seek" in str(s.get("do")) or str(s.get("do")).startswith("['skip") for s in steps)
    if steps and harmless(steps) and not seek and not any(s["action"] == "page" for s in steps) and not any(guessed([s]) for s in steps):
        day = "" if how else time.get("day", "")
        return {"action": "timer", "do": "start", "kind": "action", "label": rest[:100], "steps": steps[:6], **time, **({"day": day} if "h" in time else {}), **how}
    if FOR_LATER.search(" ".join(c)) and re.match(r"(?:close|shut|play|(?:take |grab )?(?:a |the )?screen ?shot|take a (?:photo|picture))\b", " ".join(g.Phrase(rest).canon)) and steps and steps[0]["action"] in ("close", "task", "laptop", "camera") and not steps[0].get("chat"):
        return {"action": "timer", "do": "not later", "kind": "action"}
    if FOR_LATER.search(" ".join(c)) and re.match(r"(?:speed|slow|take|scroll|refresh|reload|like|subscribe|click|press|skip|record|switch|turn|put|set|go)\b", " ".join(g.Phrase(rest).canon)) and steps and steps[0]["action"] in ("page", "task", "laptop", "camera") and not steps[0].get("query") and steps[0].get("app") != "whatsapp":
        return {"action": "timer", "do": "not later", "kind": "action"}  # the AI would do it now
    if (first or how) and NOT_LATER.match(" ".join(g.Phrase(rest).canon)) or steps and steps[0]["action"] == "laptop" and steps[0].get("do") in ("sleep", "shutdown", "restart", "lock", "wifi off", "wifi on", "bluetooth off", "bluetooth on"):
        return {"action": "timer", "do": "not later", "kind": "action"}
    return None


# ---- Again and again: "every day at 8", "every Monday", "every 30 minutes" ----
WEEKDAY = {"monday": "Monday", "somvar": "Monday", "somwar": "Monday", "tuesday": "Tuesday", "mangalvar": "Tuesday", "mangalwar": "Tuesday", "wednesday": "Wednesday", "budhvar": "Wednesday", "budhwar": "Wednesday",
           "thursday": "Thursday", "guruvar": "Thursday", "guruwar": "Thursday", "friday": "Friday", "shukravar": "Friday", "shukrawar": "Friday", "saturday": "Saturday", "shanivar": "Saturday", "shaniwar": "Saturday",
           "sunday": "Sunday", "ravivar": "Sunday", "raviwar": "Sunday"}
W_DAY = "|".join(WEEKDAY)
EACH = r"(?:every|each|har|हर|on every)"
EVERY = [(what, re.compile(rf"(?<!\S)(?:{pattern})(?!\S)")) for what, pattern in [
    ("weekdays", rf"{EACH} (?:weekday|weekdays|week day|working day)|on (?:all )?(?:weekdays|week days|working days)|(?:on |from )?monday (?:to|till|through) friday"),
    ("weekends", rf"{EACH} weekends?|on (?:the )?weekends|on saturdays? and sundays?"),
    ("names", rf"{EACH} (?P<d1>(?:{W_DAY})(?:s)?(?:(?: and| aur|) (?:every )?(?:{W_DAY})s?)*)(?: ko)?|(?:on )?(?P<d2>(?:{W_DAY})s(?:(?: and|) (?:{W_DAY})s)*)"),
    ("part", rf"{EACH} (?:single )?(?P<part>morning|subah|afternoon|dopahar|evening|shaam|sham|night|raat)|(?:daily|roz|rozana|har roz|every day|everyday) (?:in the |at )?(?P<part2>morning|subah|afternoon|dopahar|evening|shaam|sham|night|raat)"),
    ("daily", rf"{EACH} (?:single )?(?:day|din|roz)|everyday|daily|rozana|roz(?: roz)?|on a daily basis"),
    ("seconds", rf"(?:after |once )?{EACH} (?P<time>{TIME}|(?P<one>hour|ghante|ghanta|minute|half hour|half an hour|quarter hour|aadhe ghante))(?: (?:mein|baad|par))?"),
]]


def every(p):
    """A sentence about something that comes again: (the rest of it, {"every": "daily"}), or None."""
    c = " ".join(p.canon)
    for what, pattern in EVERY:
        if not (m := pattern.search(c)):
            continue
        a, b = c[: m.start()].count(" "), c[: m.end()].count(" ") + 1
        middle = ""
        if what == "seconds":
            one = {"hour": 3600, "ghante": 3600, "ghanta": 3600, "minute": 60}.get(m["one"], 900 if m["one"] == "quarter hour" else 1800) if m["one"] else g.seconds(m["time"])
            if not one or one < 60:
                return None
            how = {"everySeconds": one}
        elif what == "names":
            how = {"every": ",".join(dict.fromkeys(WEEKDAY[w.rstrip("s") if w not in WEEKDAY else w] for w in (m["d1"] or m["d2"]).split() if (w if w in WEEKDAY else w.rstrip("s")) in WEEKDAY))}
        elif what == "part":
            how, middle = {"every": "daily"}, {"night": "at night", "raat": "raat ko"}.get(m["part"] or m["part2"], "in the " + (m["part"] or m["part2"]))
        else:
            how = {"every": what}
        before, after = p.original(0, a) if a else "", p.original(b, len(p.words)) if b < len(p.words) else ""
        if middle and re.search(rf"\d|{'|'.join(w for w in COUNTS if len(w) > 2)}|baje", " ".join(p.canon[:a] + p.canon[b:])):  # "every morning at 7": 7 in the morning
            half = "am" if (m["part"] or m["part2"]) in ("morning", "subah") else "pm"
            joined = re.sub(rf"(?i)\b((?:at |for )?(?:\d{{1,2}}(?:[:.]\d\d)?|{'|'.join(w for w in COUNTS if len(w) > 2 and w.isascii())}))(?: ?(?:baje|oclock))?(?! ?(?:am|pm|a\.m|p\.m|minutes?|hours?|\d))\b", rf"\1 {half}", f"{before} {after}", count=1)
            return joined.strip(), how
        return re.sub(r"\s+", " ", f"{before} {middle} {after}").strip(" ,"), how
    return None


PLANS = [(what, re.compile(rf"(?:{x}){END}")) for what, x in (
    ("cancel", r"(?:cancel|stop|forget|delete|remove|clear) (?:(?P<all>all|all of|every) )?(?:(?:the|my|that|your|those) )*(?:plans?|planned (?:thing|things|action|actions)|scheduled (?:thing|things|action|actions|task|tasks)|schedule|what (?:you|i) planned)|(?:plan|schedule) cancel(?: karo| kar do)?"),
    ("left", r"(?:what|which)(?: things)? (?:is|are|have you|did you|do you have|have i) (?:planned|scheduled)(?: for (?:today|later))?|what will you do later|(?:show|tell|list)(?: mein)? (?:the |my |your |all )*(?:plans?|schedule|scheduled (?:things|actions|tasks))|(?:is|are) (?:anything|something|any things?) (?:planned|scheduled)"))]
ENDS = r"(?:cancel|stop|end|delete|remove|clear|(?:turn|switch) off|forget|kill|no more)"
END_REMINDER = [re.compile(rf"(?:{x}){END}") for x in (
    r"(?:stop|quit|(?:dont|do not|never)) remind(?:ing)? (?:mein|us)(?: (?:to|about|of|that|for) (?P<x>.+?))?(?: (?:anymore|any more|again|now))*",
    rf"{ENDS} {THE}(?P<k>reminders?|alarms?) (?:to|about|for|of|that says|called) (?P<x>.+)",
    rf"{ENDS} {THE}(?P<x>.+?) (?P<k>reminders?|alarms?)",
    r"(?:stop|(?:dont|do not)) (?:waking|wake) (?:mein|us) up(?: (?:anymore|any more|again|now))*",
    rf"(?P<x>.+?) (?:ka |ki |wala |wali )?(?P<k>reminder|alarm) (?:ko )?(?:(?:band|cancel|stop|off|delete) {KARO}|hatao|hata do|band|roko|rok do)")]


def end_of(p):
    """ "stop reminding me about the medicine", "cancel the daily alarm"."""
    c = " ".join(p.canon)
    for pattern in END_REMINDER:
        if m := pattern.fullmatch(c):
            d = m.groupdict()
            words = clean(p.original(*p.span(m, "x"))) if d.get("x") else ""
            again = every(g.Phrase(words)) if words else None
            if again:
                words = again[0]
            words = re.sub(r"(?i)^(?:(?:my|the|that|this|all|repeating|repeated|recurring|regular|meri|mera|mere)\b\s*)+", "", words)
            if re.fullmatch(r"(?i)(?:next|first|last|other|second|one|two|both|every|all of the|old)", words) or words and when(" ".join(g.Phrase(words).canon)):
                return None
            whole = " ".join(p.canon)
            return {"action": "timer", "do": "cancel", "kind": "alarm" if "alarm" in (d.get("k") or "") or "up" in whole.split() and not d.get("k") and "remind" not in whole else "reminder", "all": False, "label": words[:200],
                    "again": bool(again or not words)}
    return None


ITS_KIND = r"(?P<k>timer|countdown|alarm|reminder)"
MOVE = r"(?:changed?|moved?|shift(?:ed)?|rescheduled?|push(?:ed)?|bring|postponed?|delay(?:ed)?|extend(?:ed)?|preponed?)"  # "postpone" is often heard as "postponed"
LET_ME_KNOW = re.compile(rf"(?:(?:let mein )?know|tell mein|inform mein|bata dena|ping mein) (?:(?:in|after) (?P<a>{TIME})|when (?P<b>{TIME}) (?:are|is|have|has) (?:over|up|done|passed|gone))")
UP_BY = re.compile(r"(?:make sure|see to it) (?:that )?(?:i am|im|i get) up (?:by|at) (?P<t>.+)|(?:(?:i|we) (?:have to|need to|must|should|want to|gotta) )?(?:get|be|wake)(?: mein)? up (?P<t2>(?:by|at|tomorrow|today|on) .+)")
CANCEL_IT = r"(?:get rid of|(?:i )?(?:do not|dont) (?:need|want)|cancel(?:l?ed)?|stop|deleted?|removed?|clear|(?:turn|switch) off|shut off|dismiss)"
CHANGES = [(what, re.compile(rf"(?:{x})(?: (?:anymore|any more|instead))?{END}")) for what, x in [
    ("cancel", rf"{CANCEL_IT} {THE}(?P<t>.+?) {ITS_KIND}"),
    ("cancel", rf"{CANCEL_IT} {THE}{ITS_KIND} (?:(?:set )?(?:for|on|of) )?(?P<t>.+?)(?: (?:anymore|any more))?"),
    ("cancel", rf"{THE}(?P<t>.+?) (?:ka |ki |ke |wala |wali )?{ITS_KIND} (?:ko )?(?:(?:band|cancel|stop|off|delete) {KARO}|hatao|hata do|band|off)"),
    ("by", rf"{MOVE} {THE}(?:(?P<t>.+?) )?{ITS_KIND}(?: (?P<back>earlier|forward|back|later|ahead))? by (?P<by>{TIME})(?: (?P<back2>earlier|later))?"),
    ("by", rf"(?:add|give mein|put) (?:another )?(?P<by>{TIME})(?: more)? (?:to|on|in) {THE}(?:(?P<t>.+?) )?{ITS_KIND}"),
    ("by", rf"give {THE}{ITS_KIND} (?:another )?(?P<by>{TIME})"),
    ("by", rf"(?:make|move) {THE}(?:(?P<t>.+?) )?{ITS_KIND} (?:ring )?(?P<by>{TIME}) (?P<back>longer|shorter|earlier|later|more|less|sooner)"),
    ("by", rf"{ITS_KIND} (?:mein |ko )?(?P<by>{TIME}) (?:aur )?(?:(?P<back>aage|badhao|badha do|kam karo|kam kar do|jod do)(?: {KARO})?)"),
    ("to", rf"{MOVE} {THE}(?:(?P<t>.+?) )?{ITS_KIND}(?: (?:at|for|from|of) (?P<t2>.+?))? (?:to|till|until|for) (?P<to>.+)"),
    ("to", rf"{THE}(?P<t>.+?) (?:ka |ki |wala |wali ){ITS_KIND} (?:ko )?(?P<to>.+?) (?:ka |par |pe )?{KARO}"),
    ("to", rf"(?:make|set) {THE}{ITS_KIND} (?:(?:at|for|to) )?(?P<to>.+?) instead"),
]]
ONLY_DAY = re.compile(rf"(?:(?:on|for|this|next) )?(?P<day>today|tomorrow|aaj|kal|{'|'.join(WEEK)})(?: ?s|'s)?(?: (?P<part>morning|afternoon|evening|night|subah|shaam|raat))?|(?:this |the |in the )?(?P<part2>morning|afternoon|evening|night|subah|shaam|raat)(?: ?s|'s)?")


def which_time(said):
    """Which timer: "7 am" by its hour, "10 minute" by its length, "tomorrow" by its day. None: no time."""
    said = re.sub(r"[\u2019']", "'", said)
    if m := ONLY_DAY.fullmatch(said):
        part = m["part"] or m["part2"] or ""
        return {"day": {"aaj": "today", "kal": "tomorrow"}.get(m["day"], m["day"] or ""), "part": {"subah": "morning", "shaam": "evening", "raat": "night"}.get(part, part)}
    if re.fullmatch(TIME, said):
        return {"length": g.seconds(said)}
    w = when(said) or when("at " + said)
    return w if w and "seconds" not in w else None


def changed(p):
    """ "cancel my 7 am alarm", "move the alarm to 8", "add 5 minutes to the timer"."""
    if re.search(r"(?i)\bmore (?:minute|hour|second|min)", p.text):  # "5 more minutes"
        p = g.Phrase(re.sub(r"(?i)\bmore (?=(?:minute|hour|second|min))", "", p.text))
    c = " ".join(p.canon)
    if m := LET_ME_KNOW.fullmatch(c):
        return {"action": "timer", "do": "start", "kind": "timer", "label": "", "seconds": g.seconds(m["a"] or m["b"])}
    if (m := UP_BY.fullmatch(c)) and (at := when(m["t2"]) if m["t2"] else when("at " + m["t"]) or when(m["t"])):
        return {"action": "timer", "do": "start", "kind": "alarm", "label": "", **at}
    for what, pattern in CHANGES:
        if not (m := pattern.fullmatch(c)):
            continue
        d = m.groupdict()
        done = {"action": "timer", "do": "cancel" if what == "cancel" else "move", "kind": {"countdown": "timer"}.get(d["k"], d["k"]), "all": False, "label": ""}
        group = next((k for k in ("t2", "t") if d.get(k)), None)
        if group:
            if at := which_time(d[group]):
                done["which"] = at
            elif what == "cancel" or re.search(r"\b(?:all|every|both|daily|sab)\b", d[group]):
                continue
            else:
                done["label"] = re.sub(r"(?i)^(?:(?:my|the|about|for)\b\s*)+", "", clean(p.original(*p.span(m, group))))[:200]
        if what == "by":
            back = d.get("back") or d.get("back2") or ("earlier" if c.startswith(("prepone", "bring")) else "")
            done["seconds"] = g.seconds(d["by"]) * (-1 if back in ("shorter", "earlier", "less", "sooner", "kam karo", "kam kar do") else 1)
            if not done["seconds"]:
                continue
        elif what == "to":
            to = {"seconds": g.seconds(d["to"])} if re.fullmatch(TIME, d["to"]) else when(d["to"]) or when("at " + d["to"])  # "to 10 minutes": from now
            if not to or ONLY_DAY.fullmatch(d["to"]) and not (day := which_time(d["to"]))["day"]:
                continue
            done["to"] = {"day": day["day"]} if ONLY_DAY.fullmatch(d["to"]) and not day["part"] else to
        return done
    return None


TOLD_ABOUT = re.compile(r"(?!i want|i need|i would)(?:i|we|she|he|they|it|mom|dad|my \w+)(?: (?:just|already|also|never|always|had|have|has))* (?:set|reminded|missed|heard|forgot|snoozed|slept through|turned off|made) .*(?:yesterday|last night|this morning|earlier|ago|before|already|about .+)|(?:she|he|they|it|mom|dad|my \w+)(?: (?:just|already|also|always|never))* reminded .+")


def timer(p):
    if p.canon and p.canon[0] in ("open", "close", "play", "search", "write", "type", "send"):
        return None
    if done := changed(p):
        return done
    if again := every(p):
        rest = g.Phrase(again[0]) if again[0] else None
        if rest and rest.words and not re.match(rf"{ENDS}\b", " ".join(rest.canon)):
            done = timer(rest)
            if done and done["do"] in ("start", "ask") and done.get("kind") != "timer" and (done["do"] == "start" or done["label"] or "everySeconds" in again[1]):
                how = again[1]
                if "everySeconds" in how:
                    return {"action": "timer", "do": "start", "kind": "reminder", "label": done.get("label", ""), "seconds": how["everySeconds"], **how}
                if done["do"] == "ask" or "seconds" in done:
                    return {"action": "timer", "do": "ask", "label": done.get("label", ""), **how}
                return {**done, "day": "", **how}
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
    for what, pattern in PLANS:
        if m := pattern.fullmatch(c):
            return {"action": "timer", "do": "left"} if what == "left" else {"action": "timer", "do": "cancel", "kind": "action", "all": bool(m["all"] or re.search(r"plans\b|things\b|actions\b|tasks\b", c))}
    if done := end_of(p):
        return done
    if TOLD_ABOUT.fullmatch(c):
        return None  # "she reminded me about the bill": told, not asked
    if ABOUT_REMINDERS.search(c) and p.canon[0] not in ("tell", "ask", "message", "text", "reply", "whatsapp", "listen", "watch", "find", "google", "look", "copy", "paste", "select", "click") and (re.search(r"\bremind|\b(?:my|mera|mere) \w*\b ?alarm", c) or not re.search(r"\b(?:song|video|movie|lyrics|gaana|youtube|spotify|google|by|app|kholo|khol do)\b", c)) and not re.search(r"\b(?:ko|se) (?:bolo|bol do|kaho|batao|bata do|likho|message)\b", c):  # not understood, but about a reminder: its words must not go on to the engine, which works with Gemini
        return {"action": "timer", "do": "ask", "label": ""}
    return None


ABOUT_REMINDERS = re.compile(rf"\b(?:reminders?|alarms?|(?:not |dont |to )?remind(?:ing|ed)?|remind(?:ing)? (?:mein|us)|(?:set|make|add|create|cancel|stop|delete|remove|change|move|clear|turn|switch|shift|push|postpone|delay|extend|reschedule|put)\b.* (?:reminders?|alarms?)|wake (?:mein|us) up(?! by\b| when september)|yaad (?:dila|kara)\w*|(?:reminder|alarm) (?:laga|set|band|hata|cancel)\w*)\b")

TALKING = r"(?:talk|talking|speak|speaking|read|reading|say|saying|answer|answering)"
SETTINGS = [(what, value, re.compile(rf"(?:{pattern}){END}")) for what, value, pattern in [
    ("speak", False, rf"(?:be|stay|keep|remain) (?:quiet|silent)|shut up|(?:stop|no) (?:talking|speaking)(?: (?:to mein|aloud|out loud|loudly|back))?|(?:dont|do not|never) (?:talk|speak|answer aloud|answer out loud)(?: (?:to mein|aloud|out loud|back|anymore|again|loudly))*|(?:turn|switch) off (?:your|the) (?:voice|speech)|(?:your )?voice off|chup (?:raho|ho jao|karo|rahna)|chup|mat bolo|bolna band {KARO}|(?:only|just) (?:show|write)(?: mein)? (?:the |your )?answers?"),
    ("speak", True, rf"(?:you can |start |please )?(?:talk|speak|talking|speaking|answer)(?: to mein)? (?:again|aloud|out loud|loudly)(?: again)?|(?:start|you can|you may) (?:talk|speak|talking|speaking)(?: (?:now|to mein|aloud|again))*|(?:turn|switch) on (?:your|the) (?:voice|speech)|(?:your )?voice on|talk to mein(?: again)?|(?:phir se |wapas )?bolna (?:shuru|chalu|start) {KARO}|(?:phir se|wapas) bolo|say (?:the |your )?answers (?:aloud|out loud)"),
    ("follow", False, r"(?:always )?(?:need|wait for|require|want) (?:your|my|the) name(?: (?:always|again|every time|each time))?|(?:only (?:listen|answer|work|reply|react)(?: to mein)?|(?:listen|answer|work|reply|react)(?: to mein)? only) (?:with|to|after|when i say) (?:your|the) name|(?:dont|do not|never) (?:listen|answer|react|work)(?: to mein)? without (?:your|the) name|(?:turn|switch) off (?:the )?follow ?ups?|follow ?ups? off|no (?:more )?follow ?ups?"),
    ("follow", True, r"(?:you )?(?:dont|do not) (?:always )?need (?:your|the) name(?: (?:always|again|every time|each time))?|(?:listen|answer|work)(?: to mein)? without (?:your|the) name|(?:turn|switch) on (?:the )?follow ?ups?|follow ?ups? on|allow follow ?ups?"),
    ("autostart", False, rf"(?:dont|do not|never|stop) (?:start|starting|open|opening|run|running)(?: up)?(?: (?:yourself|automatically|by yourself))? (?:with|when|at|on|after) (?:the |my )?(?:windows|laptop|computer|pc|startup|start ?up|login|sign in|i sign in|i log in|boot)(?: (?:starts|start|turns on|opens|boots|on))?|(?:turn|switch) off auto ?start|auto ?start off"),
    ("autostart", True, rf"(?:always )?(?:start|open|run)(?: up)?(?: (?:yourself|automatically|by yourself))? (?:with|when|at|on|after) (?:the |my )?(?:windows|laptop|computer|pc|startup|start ?up|login|sign in|i sign in|i log in|boot)(?: (?:starts|start|turns on|opens|boots|on))?|(?:turn|switch) on auto ?start|auto ?start on"),
    ("guests", False, r"(?:dont|do not|never|stop) (?:talk|talking|speak|speaking|answer|answering|reply|replying)(?: to)? (?:other people|others|strangers|guests|anyone else|anybody else)|ignore (?:other people|others|strangers|guests|everyone else|everybody else)"),
    ("guests", True, r"(?:talk|speak|answer|reply|say hi)(?: to)? (?:other people|others|strangers|guests)(?: too| also| again)?|greet (?:other people|others|strangers|guests)"),
    ("strict", False, r"(?:(?:turn|switch) off (?:the )?|no (?:more )?)?(?:strict|strong|full|extra) privacy(?: mode)? (?:off|band (?:karo|kar do))|(?:turn|switch) off (?:the )?(?:strict|strong|full|extra) privacy(?: mode)?|(?:normal|usual) privacy(?: mode)?(?: again| on)?|(?:be |go )?(?:back to|less strict about) (?:normal |my )?privacy|(?:dont|do not) be (?:so )?strict(?: about privacy)?"),
    ("strict", True, r"(?:(?:turn|switch) on (?:the )?|use |i want )?(?:strict|strong|full|extra|more) privacy(?: mode)?(?: on| please| chalu (?:karo|kar do))?|be (?:more |very )?(?:strict|careful) (?:about|with) (?:my )?privacy|(?:only|just) send (?:clear )?(?:questions|questions and orders) to (?:google|gemini|the ai)"),
    ("dot", False, r"(?:hide|remove|close|(?:turn|switch) off) (?:the |your |that )?(?:little |small )?(?:dot|status light)|(?:dot|status light) off|(?:dont|do not) show (?:the |your )?(?:dot|status light)"),
    ("dot", True, r"(?:show(?: mein)?|bring back|(?:turn|switch) on) (?:the |your )?(?:status )?(?:dot|status light)(?: again)?|dot on"),
]]


VOICES = {w: name for name, said in {"heart": "heart hart hearts", "bella": "bella bela belle", "nicole": "nicole nicol nikol", "emma": "emma ema", "michael": "michael micheal mikel", "fenrir": "fenrir fenrer fenreer",
                                     "puck": "puck pack puk", "george": "george jorge jorj", "daniel": "daniel danial daniyal", "lewis": "lewis louis luis", "windows": "windows zira"}.items() for w in said.split()}
VOICE = rf"(?P<v>{'|'.join(VOICES)})(?: ?s)?"
VOICE_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("", rf"(?:(?:change|switch|set|make|turn)(?: (?:your|the))? voice (?:to|into|as)(?: the)? {VOICE}(?: voice)?|(?:use|try|take|switch to|change to|speak with|talk with|speak in|talk in|i want|put|put on|give mein)?(?: ?the)? ?{VOICE} voice|(?:speak|talk|sound) (?:like|as) {VOICE.replace('<v>', '<v2>')})".replace("?P<v>", "?P<v1>", 1)),
    ("windows", r"(?:(?:purani|pehle wali|wahi purani) (?:awaaz|awaz|aawaz|voice)(?: (?:use|laga|la|chalu|wapas|set))*(?: (?:karo|kar do|do|lao|lagao))?|(?:use|go back to|switch back to|change back to|bring back|speak with|switch to)(?: your| the)? (?:old|first|normal|previous|original) voice(?: again| back)?|change(?: your| the)? voice back|(?:change|switch|set)(?: your| the)? voice (?:back )?to(?: the| your)? (?:old|first|normal|original)(?: one)?)"),
    ("next", r"(?:change to (?:another|a different|some other) voice|(?:change|switch)(?: your| the)? voice to (?:something else|another(?: one)?|a different one|the next(?: one)?)|i (?:dont|do not) like (?:this|your|that) voice|(?:the )?next voice|(?:try|use|take|give mein) (?:another|a different|a new|the next|some other) voice|change(?: your| the)? voice again)"),
    ("list", r"(?:how many voices (?:do you have|are there)|(?:what|which)(?: other| all)? voices? (?:is|are) (?:available|there)|(?:what|which)(?: other| all)? voices? (?:do you have|are there|can you use|can you do|can i choose)|(?:can you )?change your voice|(?:list|show(?: mein)?|tell mein)(?: all)?(?: your| the)? voices)"),
]]


# How fast Jupiter speaks. "Play it faster" and "slow down" are for the video.
SPEAKS = r"(?:speak|talk|say it|say things|answer)"
ITS_VOICE = r"(?:(?:your|the|jupiters) (?:voice|speech|speaking|talking|voice speed|speaking speed|talking speed|speech speed|speed of (?:your|the) voice)|the speed of (?:your|the) voice|(?:voice|speaking|speech) speed)"
ITS_SPEED = r"(?:(?:your |the |jupiters )?(?:voice|speaking|talking|speech) speed|(?:the )?speed of (?:your|the) voice)"
A_BIT = r"(?:(?:a |the )?(?:little|bit|little bit|lot|tad)(?: more)? |much |more |even |thoda |thoda sa )*"
PACE_RULES = [(what, re.compile(rf"(?:(?:can|could|will) you |please )*(?:{pattern})(?: (?:please|now|again))*{END}")) for what, pattern in [
    ("faster", rf"{SPEAKS} {A_BIT}(?:faster|quicker|quickly|fast|quick)|(?:increase|raise|boost) {ITS_SPEED}(?: a bit| a little)?|speed up {ITS_VOICE}|make {ITS_VOICE} {A_BIT}(?:faster|quicker)|(?:you|your voice)(?: (?:speak|talk|are speaking|are talking|is|are|sounds?))* {A_BIT}(?:too |very |so )?(?:slow|slowly)|(?:do not|dont) (?:speak|talk) so (?:slow|slowly)|{A_BIT}jaldi (?:jaldi )?(?:bolo|bola karo)|(?:itna |itne )(?:dheere|slow) mat bolo"),
    ("slower", rf"{SPEAKS} {A_BIT}(?:slower|slowly|slow)|(?:decrease|reduce|lower) {ITS_SPEED}(?: a bit| a little)?|slow down {ITS_VOICE}|make {ITS_VOICE} {A_BIT}slower|(?:you|your voice)(?: (?:speak|talk|are speaking|are talking|is|are|sounds?))* {A_BIT}(?:too |very |so )?(?:fast|quick|quickly)|(?:do not|dont) (?:speak|talk) so (?:fast|quickly)|(?:itna |itni )(?:tez|jaldi) mat bolo"),
    ("normal", rf"{SPEAKS} (?:at |in |with )?(?:a |the |your )?(?:normal|usual|regular) (?:speed|pace)|(?:reset|normal) {ITS_VOICE}|{ITS_VOICE} normal|{SPEAKS} normally"),
]]


def setting(p, names):
    c = " ".join(p.canon)
    if re.search(r"voice|spe|talk|say|answer|bol", c):
        for what, pattern in PACE_RULES:
            if pattern.fullmatch(c):
                return {"action": "setting", "what": "pace", "value": what}
    if re.search(r"voice|a+wa+z", c) or c.startswith(("speak ", "talk ", "sound ")):
        for what, pattern in VOICE_RULES:
            if m := pattern.fullmatch(c):
                return {"action": "setting", "what": "voice", "value": what or VOICES[next(v for v in m.groupdict().values() if v)]}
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


LAST_ONE = re.compile(rf"(?:what (?:did i|have i|was the last thing i) (?:just )?download(?:ed)?(?: last| just now)?|(?:open|show(?: mein)?) (?:the )?(?:thing|one|stuff) i (?:just|last) downloaded|(?:open|show(?: mein)?) (?:the |my )?(?:{NEWEST}) (?P<t>pdf|document)(?: (?:that )?i downloaded)?){END}")
MY_FILE = re.compile(rf"(?:(?:search|look in|check) (?:my|the|this) (?:laptop|computer|pc|files) for (?:the |my )?(?P<a>.+)|(?:find|locate|where (?:is|are)) (?:my|mein my) (?P<b>.*\b(?:notes|assignment|assignments|project|report|thesis|essay|homework|syllabus|timetable|time table|question papers?|sheet|slides|book|ebook|novel))"
                  rf"|where (?:did|have) i (?:save|saved) (?:the |my )?(?P<c>.+)|find (?P<d>.+) (?:on|in) (?:my|this|the) (?:laptop|computer|pc))(?: (?:file|document))?{END}")


def files(p, names):
    c = " ".join(p.canon)
    if m := LAST_ONE.fullmatch(c):
        return {"action": "file", "do": "latest", "kind": m["t"] or ""}
    if m := MY_FILE.fullmatch(c):
        k = next(k for k in "abcd" if m[k])
        return {"action": "file", "do": "find", "name": clean(p.original(*p.span(m, k)))[:100], "kind": "", "open": False}
    if m := NUMBERED.fullmatch(c):
        return {"action": "pick", "n": NUMBERS[m["n"]], "task": c, "file": True}
    if m := LATEST.fullmatch(c):
        kind = next((m[k] for k in ("type", "type2", "type3", "type4") if m[k]), "file")
        return {"action": "file", "do": "latest", "kind": {"file": "", "photo": "picture", "image": "picture"}.get(kind, kind)}
    if m := SHOTS.fullmatch(c):
        return {"action": "file", "do": "latest", "kind": "screenshot" if m["what"] == "screenshot" else "photo"}
    if m := re.fullmatch(rf"(?P<verb>find|open|where is|where are|show|show mein|look for|locate|mera|meri) (?:(?:the|my|mein) )*(?P<name>resume|cv|marksheet|bio ?data)(?: (?P<verb2>kholo|khol do|dikhao|dhundo))?{END}", c):  # a "resume" is no pause
        return {"action": "file", "do": "find", "name": m["name"], "kind": "", "open": m["verb"] == "open" or m["verb2"] in ("kholo", "khol do")}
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
    ("show", rf"(?:(?:whats|what is|what do i have|what all is)(?: there)? (?:on|in)|show(?: mein)?|read(?: out| mein)?|tell mein|open|see|check) (?:{LIST})|what (?:do i (?:have|need) to|should i|must i) buy|(?:whats|what is) (?:left|still|remaining|there) (?:on|in) (?:{LIST})|(?:do i have|is there) (?:anything|something)(?: left)? (?:on|in) (?:{LIST})|is (?:{LIST}) empty|(?:{LIST}) (?:mein kya (?:kya )?hai|dikhao|padho|padh do|batao|kholo)|what (?:are|did i) (?:my notes|note(?: down)?)"),
    ("clear", rf"(?:clear|empty|delete|erase|wipe|reset|remove) (?:everything (?:on|from|in) )?(?:all (?:of )?)?(?:{LIST})|(?:{LIST}) (?:ko )?(?:khali|saaf|clear|delete) {KARO}"),
    ("restore", rf"(?:bring back|restore|get back|undo) (?:{LIST})|(?:{LIST}) wapas (?:lao|la do)"),
    ("about", rf"what (?:did|have|do) (?:i (?:tell you|told you|note|noted|write|written|say|save|saved)(?: down)?|my notes say|you remember|you know) about (?P<what>.+?)|where (?:did|have) i (?:keep|kept|put|leave|left|park|parked|hide|hidden|store|stored) (?P<what2>.+?)|(?:find|search|look for) (?P<what3>.+?) in (?:{LIST})|where (?:is|are) my (?!.*\b(?:files?|documents?|docs?|pdfs?|ppts?|presentations?|folders?|photos?|pictures?|screenshots?|downloads?|resume|cv)\b)(?P<what4>[\w ]+?)|(?:do you )?(?:know|remember) where my (?P<what5>.+?) (?:is|are)"),
    ("remove", rf"(?:remove|delete|take|cross|strike|erase|cut) (?P<what>.+?) (?:from|off|off of|out of|off from) (?:{LIST})|(?:{LIST}) (?:se|mein se) (?P<what2>.+?) (?:ko )?(?:hatao|hata do|nikalo|nikal do|delete {KARO})|(?P<what4>.+?) (?:ko )?(?:(?:kat do|kaat do|hata do|hatao|nikal do|nikalo) (?:{LIST}) (?:se|mein se)|(?:{LIST}) (?:se|mein se) (?:kat do|kaat do|hata do|hatao|nikal do|nikalo))|(?:i|we) (?:have |already |just )*(?:bought|got|have) (?:the |some )?(?P<what5>.+?)(?: so| now)? (?:take|remove|cross|delete) (?:it|them|that) (?:off|from|off of) (?:{LIST})|(?P<what6>.+?) (?:is|are) (?:done|bought|finished)(?: so)? (?:take|remove|cross|delete) (?:it|them|that) (?:off|from|off of) (?:{LIST})|(?:cross off|tick off) (?P<what3>.+?)(?: (?:on|from) (?:{LIST}))?"),
    ("add", rf"(?:add|put|write|include|save) (?P<what>.+?) (?:to|on|in|into|onto) (?:{LIST})|(?:{LIST}) (?:mein |par )(?P<what2>.+?) (?:ko )?(?:add {KARO}|daalo|daal do|dalo|dal do|likho|likh do|likh lo|likh dena|daal lo|daal dena|jodo|jod do)|add to (?:{LIST})(?: that)? (?P<what3>.+)|(?:(?:i|we) need|we are out of|we have no|i am out of) (?P<what5>.+?)(?: so)? (?:add|put) (?:it|that|them|those)(?: (?:to|on) (?:{LIST}))|dont (?:let mein )?forget (?P<what8>.+?) (?:add|put) (?:it|them|that) (?:to|on) (?:{LIST})|(?:get|have) (?P<what9>.+?) on (?:{LIST})|(?P<what10>(?!(?:[^ ]+ )?(?:i|he|she|you|we|they|is|are|am|was|were|be|not|no|what|whats|which|how|who|anything|something|nothing|everything|it|that|this|these|those|the|there|a|look|check|see|find|play|next|first|last|song|songs|go|work|working)\b)[^ ]+(?: [^ ]+)?) on (?:the|my) (?:shopping |grocery )?list|(?P<what7>.+?) (?:ko |bhi )?(?:{LIST}) mein (?:bhi )?(?:daal do|daalo|dal do|likh do|likho|likh lo|jod do|add {KARO})|(?P<what6>.+?) (?:bhi |ko )?(?:likh lo|likh do|likho|daal do|daalo|add {KARO}) (?:{LIST}) mein|(?:i have to |remember to )?buy (?P<what4>(?!it\b|this\b|that\b|one\b)(?!.*\b(?:online|from|on|at|for|ticket|tickets)\b)[^ ]+(?: [^ ]+){{0,4}})"),
    ("note", rf"(?:please )?(?:make|take|write|add|create|save) (?:a |down a )?note(?: (?:that|of|saying|to|about))? (?P<what>.+)|note (?:down |that |down that |this down |{KARO} (?:ki )?)(?P<what2>.+)|remember (?:that|(?=(?:i|we|my|our|the|\w+s) (?:\w+ ){{0,4}}(?:is|are|was|will|has|have|owes?|lent|gave|parked|kept|left|put|need|needs|must|expires?|ends?|starts?)\b)) ?(?P<what3>.+)|yaad rakhna (?:ki )?(?P<what4>.+)"),
]]
SECRET = re.compile(r"\b(?:pass ?words?|pass ?code|pin|otp|cvv|(?:credit|debit|atm) card|card number|account number)\b", re.I)


def note(p):
    c = " ".join(p.canon)
    for what, pattern in NOTE_RULES:
        if not (m := pattern.fullmatch(c)):
            continue
        group = next((k for k, v in m.groupdict().items() if v), "")
        words = clean(p.original(*p.span(m, group))) if group else ""
        if what in ("add", "remove") and re.fullmatch(r"(?:this|that|it|the|this one)(?: (?:song|video|track|playlist|page|one))?|.*\b(?:song|gaana|gaane|video|playlist)\b.*", words, re.I):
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
        return {"action": "note", "do": what, **({"what": re.sub(r"(?i)^(?:(?:the|my|a|an)\s+)+", "", words)[:300] if what == "about" else words[:300]} if what in ("remove", "about") else {})}
    return None


# ---- Weather ----
WEATHER = r"(?:(?:weather|whether) (?:report|update|forecast)|weather|whether|temperature|temp|mausam|forecast)"
ON_DAY = rf"(?:(?:for )?(?:today|tomorrow)|today|tomorrow|tonight|now|right now|outside|aaj|kal|abhi|bahar|this evening|(?:on )?(?:{'|'.join(WEEK)}))"
RAIN = r"(?:rain|raining|rainy|barish|baarish|umbrella|chhata|chata)"
WEATHER_RULES = [re.compile(rf"(?:{pattern})(?: (?:please|kya|hai))*") for pattern in (
    rf"(?:(?:whats|what is|hows|how is|how|tell mein|show(?: mein)?|check|give mein|what will)(?: about)? )(?:(?:the|todays|tomorrows|current) )*{WEATHER}(?: (?:is|be|like|going to be))*(?: (?P<d>{ON_DAY}))*(?: (?:in|at|for|of) (?P<city>.+?))?(?: (?P<d2>{ON_DAY}))*(?: like)?(?: (?P<d3>{ON_DAY}))*",
    rf"(?P<d>{ON_DAY}) (?:ka |ke )?(?:(?P<city>[^ ]+) (?:mein |ka ))?{WEATHER}(?: (?:kaisa|kaisi|kya|kitna))?(?: (?:hai|rahega|hoga|batao|bata do))*|(?:(?P<city2>[^ ]+(?: [^ ]+)?) (?:mein |ka |ki ))?(?:(?P<d2>{ON_DAY}) (?:ka )?)?{WEATHER} (?:kaisa|kaisi|kya|kitna|batao|bata do)(?: (?:hai|rahega|hoga))*",
    rf"{WEATHER}(?: (?:in|of|for) (?P<city>.+?))(?: (?P<d>{ON_DAY}))?|{WEATHER} (?P<d2>{ON_DAY})|(?:todays|tomorrows) {WEATHER}",
    rf"(?:(?:whats|what is|watch|tell mein|give mein|show(?: mein)?|check) )?(?:(?:the|a|todays|tomorrows) )*(?:(?:weather|whether) (?:report|update)|(?:radar|video|wetter) report)(?: (?:to you|too|ka day|to day))?(?: (?P<d>{ON_DAY}))*(?: (?:in|at|for|of) (?P<city>.+?))?(?: (?P<d2>{ON_DAY}))*",  # "video report": how Whisper wrote it
    rf"(?P<rain>(?:will|is|does|can|should|do|going)(?: (?:it|there|i|we|be|going|to|need|take|carry|bring|an|the|any|have|my))* {RAIN}(?: (?:needed|there))?(?: (?P<d>{ON_DAY}))*(?: in (?P<city>.+?))?(?: (?P<d2>{ON_DAY}))*)",
    rf"(?P<rain>(?:(?:kya|in|mein) )*(?:(?P<d>{ON_DAY}) )?(?:kya )?(?:(?P<city>[^ ]+) mein )?(?:(?P<d2>{ON_DAY}) )?{RAIN} (?:(?:le jaana|le jana|leni|lena|lekar jaana) (?:chahiye|hai|padega|padegi)(?: kya)?|hogi|hoga|hai|aayegi|ayegi|ho rahi hai|padegi|lagega))",
    rf"how (?:hot|cold|warm) (?:is|will)(?: it| be)*(?: (?P<d>{ON_DAY}))*(?: in (?P<city>.+?))?(?: (?P<d2>{ON_DAY}))*|(?:is|will) it(?: (?:be|going to be|get))? (?:hot|cold|warm|sunny|cloudy|windy)(?: outside)?(?: (?P<d3>{ON_DAY}))*")]
CITY = re.compile(rf"(?:my (?:city|town|location) is|i live in|i am in the city of|(?:set|change) (?:my |the )?(?:city|location) to|mera (?:city|shehar|sheher|shahar)) (?P<city>.+?)(?: hai)?{END}")


def weather(p):
    c = " ".join(p.canon)
    if m := CITY.fullmatch(c):
        city = mended.INSTEAD.split(clean(p.original(*p.span(m, "city"))))[-1].strip(" ,.")[:80]  # "Green Park, sorry, Lake Town"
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
    """name: step, step, step. One on each line. Read again when the file changed.
    "hot shot = Hotstar" is another word for something: words[("hot", "shot")] is "Hotstar"."""

    def __init__(self, path=""):
        self.path, self.changed, self.all, self.wrong, self.words = path, None, {}, [], {}

    def load(self, names):
        try:
            changed = os.stat(self.path).st_mtime_ns if self.path else None
        except OSError:
            changed = None
        if changed == self.changed:
            return self.all
        self.changed, self.all, self.wrong, self.words = changed, {}, [], {}
        lines = []
        if changed:
            try:
                with open(self.path, encoding="utf-8-sig", errors="replace") as f:
                    lines = f.read().splitlines()[:200]
            except OSError:
                pass
        for line in lines:  # first the other words: the steps can have them
            name, equals, means = line.partition("=")
            if equals and ":" not in name and not line.lstrip().startswith("#") and (key := tuple(g.Phrase(name).canon)) and means.strip():
                self.words[key] = means.strip()[:80]
        for line in lines:
            if "=" in line.partition(":")[0]:
                continue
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


NOT_IN_ROUTINE = ("yes", "no", "stop", "called", "routine", "learn", "unclear", "unknown_app", "camera", "edit")
routines = Routines()  # voice_listen.py gives it the person's file
MINE = re.compile(rf"(?:what are|show(?: mein)?|list|tell mein|open|change|edit) (?:the |my |all )*routines?{END}|(?:mere |my )routines?(?: (?:dikhao|kholo))?{END}")


def routine(p, names):
    if MINE.fullmatch(" ".join(p.canon)):
        return {"action": "routine", "do": "show", "names": [n for n, _ in routines.load(names).values()], "wrong": routines.wrong[:10]}
    known = routines.load(names)
    if not known:
        return None
    c = list(p.canon)
    while True:  # first the whole sentence: "game on" can be a name, "study mode on" is "study mode"
        for start in range(min(4, len(c))):
            if tuple(c[start:]) in known and all(w in ("start", "run", "do", "begin", "activate", "turn", "on", "my", "the", "switch", "to", "routine") for w in c[:start]):
                name, steps = known[tuple(c[start:])]
                return {"action": "routine", "do": "run", "name": name, "steps": steps}
        if len(c) < 2 or c[-1] not in ("please", "now", "chalu", "karo", "do", "kar", "on", "shuru"):
            break
        c.pop()
    for key, (name, steps) in known.items():
        if "".join(key) == "".join(c) or (key[-1] in ("now", "please") and key[:-1] == tuple(p.canon) and key[:-1] not in known):  # "movietime"; "watch now" comes here as "watch"
            return {"action": "routine", "do": "run", "name": name, "steps": steps}
    return None


def misheard(text, names):
    """A routine whose name sounds the same: "moovie dime" for "movie time". Asked only when the sentence means nothing else."""
    known = routines.load(names)
    p = g.polite(g.Phrase(text))
    said = "".join(p.folded)
    if not known or len(said) < 6:
        return None
    alike = lambda a, b: SequenceMatcher(None, a, b, autojunk=False).ratio()
    close = [(name, steps) for key, (name, steps) in known.items() if (want := "".join(g.Phrase(name).folded)) and len(g.sounds(want)) >= 4 and abs(len(key) - len(p.words)) <= 1
             and alike(g.sounds(said), g.sounds(want)) >= 0.88 and (alike(said, want) >= 0.7 or said.isascii() != want.isascii())]
    return {"action": "routine", "do": "run", "name": close[0][0], "steps": close[0][1]} if len(close) == 1 else None


# ---- Teaching by voice: "when I say movie time, open Hotstar and volume 60". helper.ps1 writes it into the person's file of routines. ----
SAYING = re.compile(r"(?:(?:from now on|next time|please|teach yourself(?: (?:this|that))?|learn(?: (?:this|that))?|remember(?: (?:this|that))?|ab se|and|ok|okay|so|now|listen|hey) )*(?:(?:when|whenever|if|every time|each time|next time|once) i (?:say|tell you|call out)(?: (?:the word|the words|the phrase|to you))?|(?:jab|जब) (?:bhi )?(?:main|mein|mai|me|i) (?P<x>.+?) (?:बोलु|बोलुं|बोलुँ|बोलो|कहु|कहुं|कहुँ|bolu|bolun|bolo|boloon|bolunga|kahu|kahun|kaho|bolta hoon|bolta hu|kehta hoon|say)) ")
MEANS = re.compile(r"(?:(?:please|learn(?: (?:this|that))?|remember(?: (?:this|that))?) )*(?:(?P<x>.+?) (?:means|should mean|ka matlab(?: hai)?) (?P<y>.+)|by (?!that|this|it|the way|then|now)(?P<x2>.+?) i mean (?P<y2>.+))")
THEN = re.compile(r"(?:(?:तो|तब|then|to|toh|tab|and|you|u|just|please|it|that|this|should|must|can|have to|need to|has to|means|it means|that means|i want you to|i mean|do this) )+")
VERB = rf"(?:{g.OPEN}|close|play|search|find|show|write|tell|ask|draw|calculate|check|go|look|do|make|set|turn)\b"
LEARN_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("how", r"(?:(?:i want to|i would like to|can i|let mein|how (?:do|can) i|how to) )?teach you(?: (?:something|a (?:new )?(?:command|word|phrase|thing)|new things|something new|a few things))?|learn (?:something(?: new)?|a new (?:command|word|phrase|thing)|new things)|(?:mein )?(?:tumhe|tumko) kuch (?:naya )?sikhana (?:hai|chahta (?:hoon|hu|hun|hoo)|chahti (?:hoon|hu|hun|hoo))|(?:kuch )?naya seekho"),
    ("show", r"(?:what|which)(?: all| things| words| commands)? (?:have|did) (?:i (?:taught|teach|taught to) you|you (?:learned|learnt|learn)(?: from mein)?)(?: so far| till now)?|(?:show|tell)(?: mein)? (?:everything |all )?(?:what )?(?:i(?: have)? taught you|you(?: have)? (?:learned|learnt))|maine (?:tumhe |tumko )?kya (?:kya )?sikhaya(?: hai)?|tumne kya (?:kya )?(?:seekha|sikha)(?: hai)?"),
    ("clear", r"(?:forget|delete|remove|erase) (?:everything|all|all the things|whatever)(?: that)? (?:i(?: have)? taught you|you(?: have)? (?:learned|learnt))"),
    ("restore", r"(?:bring back|restore|get back) (?:everything |all )?(?:what |that )?(?:i(?: have)? taught you|you(?: have)? (?:learned|learnt))"),
    ("forget", r"(?:forget|unlearn|delete|remove) (?:what (?P<x1>.+?) (?:means|does|is)|(?:the )?(?:command|phrase|routine|taught word|shortcut) (?P<x2>.+?))|unlearn (?P<x3>.+?)|(?P<x4>.+?) (?:bhool jao|bhul jao)"),
]]


def steps_of(text, names):
    """What "pause, brightness 10, and lock the laptop" does, as (its steps, the text to keep), or None. The text "" : a step that may not be learned."""
    text = re.sub(r"(?i)\b(kar|khol|chala|laga|bata|dikha|rok|bajaa?|likh) den?a\b", r"\1 do", text)  # "brightness 80 kar dena"
    for parts in (text.split(","), [text.replace(",", " ")]):
        parts = [x for x in (clean(re.sub(r"(?i)^\s*(?:(?:and|then|aur|phir|also)\s+)+", "", x)) for x in parts) if x]
        steps, never = [], False
        for part in parts:
            done = g.command(f"{g.NAME}, {part}", names)
            if not done or done.get("kind") == "talk" or done["action"] == "called":  # "when I say no I am sad" teaches nothing
                break
            for x in ({**done, "then": None}, *done.get("then", [])):
                never |= x["action"] in NOT_IN_ROUTINE
                steps.append(x)
        else:
            if steps and len(steps) <= 12:
                return steps, "" if never else ", ".join(parts)
    return None


def guessed(steps):
    return any(x["action"] in ("unclear", "unknown_app") or x["action"] == "task" and g.unsure(x, lambda words: False) for x in steps)


def taken(name, names):
    """True when Jupiter does something for this name already: "pause", or an app."""
    done = g.command(f"{g.NAME}, {name}", names)
    if done and done["action"] not in ("routine", "called", "own", "show") and not guessed([done]):
        return True
    done = g.command(f"{g.NAME}, open {name}", names)
    return bool(done and done["action"] in ("open", "folder") and not done.get("query") and not done.get("page"))


# ---- "Save that as movie time", "do it again": what was asked for last. Only in memory, never written down by itself. ----
recent = []   # (when, the words, the steps); steps None: the AI had to be asked, so the words alone do not say it


resolved = ("", None)  # what "do it again" or "I meant Spotify" stood for: the sentence and its steps


def stands_for(sentence, names):
    """The command of a whole sentence that the person did not say in these words."""
    global resolved
    done = g.command(sentence, names, True)
    resolved = (sentence, [{k: v for k, v in s.items() if k != "then"} for s in [done, *done.get("then", [])]]) if done else ("", None)
    return done


def did(text, steps, at):
    """voice_listen.py tells every request that was understood."""
    global resolved
    (sentence, done), resolved = resolved, ("", None)
    if sentence and steps == done:  # "no, I meant Spotify" is remembered as "open Spotify"
        text = sentence
    if len(steps) == 1 and (steps[0]["action"] == "show" and steps[0].get("kind") == "answer" or steps[0].get("do") == "world"):
        answers.last = (at, answers.stood_for.pop(answers.tidy(text)[1], text))
    elif steps and steps[0]["action"] not in ("yes", "no", "called"):
        answers.last = (0.0, "")  # something else was done: "what about 60" is not about the feet any more
    answers.stood_for.clear()
    if not steps or steps[0]["action"] in ("yes", "no", "stop", "called", "learn", "own", "unclear", "show", "write", "openwrite", "edit"):
        return
    recent.append((at, text, None if any(s["action"] == "think" for s in steps) else steps))
    del recent[:-10]


def lately():
    return [r for r in recent if clock() - r[0] < 900]


clock = time.time
THAT = r"(?:that|this|it|these|those|the last (?P<n>two|three|four|2|3|4)(?: (?:things|commands|steps|ones))?|the last (?:one|thing|command)|what (?:i|you) just (?:did|said)|what you did|what i said|the same(?: thing)?|wahi|usko|isko|ye)"
SAVE = [re.compile(rf"(?:{x}){END}") for x in (
    rf"(?:please |now |ok |okay )*(?:save|remember|store|keep|learn) {THAT} as (?P<x>.+)", rf"(?:please |now |ok |okay |lets )*call (?:that|this|it|the last (?P<n>two|three|four|2|3|4)(?: (?:things|commands|steps|ones))?) (?P<x>.+)",
    rf"do {THAT}(?: again)? (?:when|whenever|every time|if) i say (?P<x>.+)", rf"(?:when|whenever|if|every time|next time) i say (?P<x>.+?)(?: then)? (?:do |repeat |you do |please do )?{THAT}(?: again)?",
    rf"(?P<x>.+?) (?:ke naam se|naam se) (?:save|yaad|store) {KARO}")]
REDO = re.compile(rf"(?:(?:do|repeat|run) (?:that|it|this|the same(?: thing)?|the last (?:one|thing|command))(?: (?:again|once more|one more time))|repeat the last (?:one|thing|command)|(?:the )?same(?: thing)? again|do the same(?: thing)?(?: again)?|(?:phir se|dobara|wapas|ek baar aur) (?:karo|kar do|wahi karo)|wahi (?:phir se |dobara )?(?:karo|kar do)){END}")


MEANT = re.compile(rf"(?:(?:no|know|now|nahi|sorry|wait|oh|arre) )*(?:(?:i (?:meant|mean|said|was saying)|i am talking about|mera matlab|matlab)(?: (?:to say|was|tha))? (?P<x>.+?)|not (?P<old>.+?) (?:but )?(?P<x2>[^ ]+(?: [^ ]+)?)|(?P<x3>.+?) not (?P<old2>.+?)|(?P<x4>.+?) (?:bola tha|bola maine|kaha tha)){END}")


AGAIN = re.compile(r"(?i)(?P<no>(?:(?:no|nahi|sorry|wait|oh|actually|i mean|i meant|i said|make (?:it|that)|for|at|to)\b[,. ]*)+)(?P<x>.+)")
NOT_A_TITLE = re.compile(r"(?:i|you|it|that|this|to|not|no|we|he|she|they|what|the (?:new|old|other|first|second|last|next|one|song|video)|a|an|yes|stop|nothing|play|open)\b.*")


def second_try(text, last, names):
    """The correction came as a sentence of its own: "set a timer for five minutes." - "No, ten minutes." """
    step, was = last[2][0], last[1].strip(" ,.!?")
    if not (m := AGAIN.fullmatch(text.strip(" ,.!?"))) or not re.search(r"(?i)no|nahi|sorry|wait|actually|mean|said|make", m["no"]):
        return None
    x = m["x"].strip(" ,.!?")
    if step["action"] == "timer" and step.get("do") == "start" and step.get("kind") != "action" or step["action"] == "weather" and step["do"] != "city":
        meant = mended.mended(f"{was}, no, {x}", lambda words: helper_command(words, names))
        if not meant or meant == f"{was}, no, {x}":
            meant = mended.other_time(was, x)
        if not meant or not helper_command(meant, names):
            return None
        done = stands_for(meant, names)
        if done and done["action"] == "timer" and done.get("do") == "start":
            done["instead"] = resolved[1][0]["instead"] = True  # the one that was just set goes away
        return done
    x = re.sub(r"(?i)^(?:i (?:meant|mean|said)) ", "", x)
    sure = re.search(r"(?i)\b(?:mean|meant|said)\b", m["no"])
    if not sure or len(x.split()) > 6 or NOT_A_TITLE.fullmatch(x.lower()) or personal.stays(x):
        return None
    if step["action"] == "note" and step.get("do") == "add" and len(step["items"]) == 1:
        return stands_for(f"remove {step['items'][0]} from my list and add {x} to my list", names)
    if step["action"] == "task" and step.get("app") in ("spotify", "youtube") and step.get("query") and was.count(step["query"]) == 1 and not names.exact(g.Phrase(x).folded):
        return stands_for(was.replace(step["query"], x), names)
    return None


def corrected(p, names, text=""):
    """ "No, I meant Spotify": the last request once more, with this app. "Make it 40", after the volume: 40 percent."""
    c = " ".join(p.canon)
    last = next((r for r in reversed(recent) if clock() - r[0] < 120), None)
    if not last or not last[2] or len(last[2]) != 1:
        return None
    step = last[2][0]
    if done := second_try(text or p.text, last, names):
        return done
    if m := re.fullmatch(rf"(?:(?:no|wait|actually|sorry) )*(?:i (?:meant|said) )?(?:(?:make|set) (?:it|that)(?: to)? )?(?P<n>\d{{1,3}}){END}", c):
        changed_it = step["action"] == "media" and any(str(d).startswith("volume ") for d in step.get("do", [])) or step["action"] == "laptop" and "brightness" in str(step.get("do"))
        return stands_for(f"{'volume' if step['action'] == 'media' else 'brightness'} {m['n']}", names) if changed_it and int(m["n"]) <= 100 else None
    if not (m := MEANT.fullmatch(c)):
        return None
    group = next(k for k in ("x", "x2", "x3", "x4") if m[k])
    if old := {"x2": "old", "x3": "old2"}.get(group):  # "Spotify not working" corrects nothing
        s, t = p.span(m, old)
        was = names.exact(p.folded[s:t]) if s < t else None
        if not was or "id" not in was:
            return None
    a, b = p.span(m, group)
    while a < b and p.canon[a] in ("on", "in", "the", "open"):
        a += 1
    app = names.exact(p.folded[a:b]) if a < b else None
    if not app or "id" not in app or step["action"] not in ("open", "close", "task", "unknown_app") or helpers_private(step):
        return None
    new, was = p.original(a, b).strip(" ,.!?"), last[1]
    if step["action"] in ("open", "close", "unknown_app") and not step.get("query"):
        verb = "close" if step["action"] == "close" or re.match(r"(?i)(?:close|quit|exit|kill)\b", was) else "open"
        return stands_for(f"{verb} {new}", names)
    q = g.Phrase(was)
    for i in range(len(q.words)):  # the old app's name in the last request
        for j in range(min(len(q.words), i + 3), i, -1):
            if (old := names.exact(q.folded[i:j])) and "id" in old and old["id"] != app["id"] and (i == 0 or q.canon[i - 1] in ("on", "in", "from", "using", "open") or j < len(q.words) and q.canon[j] in ("par", "pe", "mein")):
                return stands_for(q.text[: q.words[i][0]] + new + q.text[q.words[j - 1][1] :], names)
    return stands_for(f"{was} on {new}", names) if step["action"] == "task" and step.get("query") else None


def helpers_private(step):
    return private(step) or str(step.get("app")).startswith("whatsapp") or step.get("sum")


def save_that(p, names):
    global resolved
    c = " ".join(p.canon)
    if REDO.fullmatch(c):
        last = lately()
        if not last:
            return {"action": "own", "do": "redo nothing"}
        steps = last[-1][2]
        if steps and harmless(steps):
            resolved = (last[-1][1], steps)
        return {**steps[0], **({"then": steps[1:]} if steps[1:] else {})} if steps and harmless(steps) else {"action": "own", "do": "redo no"}
    for pattern in SAVE:
        if not (m := pattern.fullmatch(c)):
            continue
        name = clean(p.original(*p.span(m, "x")))
        if len(name.split()) > 6 or re.match(r"(?:a|an|the|to|on|in|at|for|off|up)\b", name, re.I):
            return None
        n = {"two": 2, "three": 3, "four": 4}.get(m["n"], int(m["n"] or 1) if (m["n"] or "1").isdigit() else 1)
        last = lately()[-n:]
        if len(last) < n or any(r[2] is None for r in last):
            return {"action": "learn", "do": "what"}
        return learn(g.Phrase(f"when I say {name}, {', '.join(r[1] for r in last)}"), names)
    return None


def learn(p, names):
    c = " ".join(p.canon)
    for what, pattern in LEARN_RULES:
        if m := pattern.fullmatch(c):
            group = next((k for k, v in m.groupdict().items() if v), "")
            name = clean(p.original(*p.span(m, group))) if group else ""
            if group == "x4" and not known_name(name, names):
                return None
            return {"action": "learn", "do": what, **({"name": name[:80]} if name else {})}
    if m := re.fullmatch(r"forget (?P<x>.+)", c):  # only what it was taught: "forget it" is ordinary talk
        name = clean(p.original(*p.span(m, "x")))
        return {"action": "learn", "do": "forget", "name": name} if known_name(name, names) else None
    n, cuts, sure = len(p.words), [], lambda i: True
    if m := SAYING.match(c + " "):
        a = m[0].count(" ")
        if m["x"]:
            x, y = p.span(m, "x")
            cuts = [(x, y, a)]
        else:
            comma = lambda i: bool(re.search(r"[,:;.\u2013]|\s-\s", p.text[p.words[i - 1][1] : p.words[i][0]]))
            cuts = sorted(((a, i, i) for i in range(a + 1, min(n, a + 8))), key=lambda t: 0 if comma(t[1]) else 1 if p.canon[t[1]] != "and" and THEN.match(" ".join(p.canon[t[1] :]) + " ") else 2)
            sure = comma
    elif (m := MEANS.fullmatch(c)) and not re.match(rf"(?:{VERB}|what|who|it|that|this|which|he|she|they|we|you|i|kya)\b", m["x"] or m["x2"]) and not re.match(r"(?:on|in|to|a|the|for|at)\b", m["y"] or m["y2"]):
        (x, y), (z, _) = p.span(m, "x" if m["x"] else "x2"), p.span(m, "y" if m["y"] else "y2")
        z -= 0 if m["x"] else 2  # "i mean" belongs to what follows, as in "when I say didi, I mean ..."
        cuts, sure = [(x, y, z)], None
    else:
        return None
    never, best = None, None
    for x, y, z in cuts:
        if sure and p.canon[z] == "and" and not sure(y):
            continue  # the "and" between two steps
        rest = " ".join(p.canon[z:]) + " "
        marked = THEN.match(rest)
        name = re.sub(r"\s+", " ", re.sub(r"[:=#,\"\u201c\u201d]", " ", clean(p.original(x, y)))).strip()
        if marked and marked[0].count(" ") < n - z:
            z += marked[0].count(" ")
        if not name or y - x > 6 or len(name) < 3 or z >= n:
            continue
        text = clean(p.original(z, n))
        if re.fullmatch(r"(?:please )?(?:do|repeat|run|play|start|open)? ?(?:that|this|it|the same|same|the last (?:one|thing)|what i (?:just )?(?:did|said)|what you (?:just )?did|wahi|ye|vahi)(?: again| thing| karo| kar do| one)*", " ".join(g.Phrase(text).canon)):
            return {"action": "learn", "do": "unclear"}  # "do that" says nothing by itself
        verb = re.match(VERB, " ".join(g.Phrase(text).canon))
        if marked and marked[0].endswith(("i mean ", "it means ", "that means ")) and not verb and len(text.split()) <= 6 and not SECRET.search(name + " " + text):
            return {"action": "learn", "do": "taken" if taken(name, names) or plain(name) else "alias", "name": name, "text": re.sub(r"[:=#,]", " ", text)}
        found = steps_of(text, names)
        clear = marked or sure is None or sure(y)  # a comma, or "then", shows where the name ends
        if found and not clear and z == n - 1 and found[0][0]["action"] != "media":
            found = None  # "movie time" is not "movie", and then "time"
        if found and guessed(found[0]) and not clear:
            found = None
        if found and guessed(found[0]) and not verb:
            found = None
        if found and not found[1]:
            never = {"action": "learn", "do": "step", "name": name, "text": text}
            continue
        if SECRET.search(name) or SECRET.search(text):
            return {"action": "learn", "do": "secret"}
        if found:
            done = {"action": "learn", "do": "taken" if taken(name, names) else "add", "name": name, "text": found[1]}
            if clear:
                return done
            # Nothing shows where the name ends. "is here pause" does the same as "pause": then the words before it belong to the name.
            same = [{k: v for k, v in s.items() if k != "task"} for s in found[0]]
            if done["do"] == "add" and (not best or not best[2] and (verb or same == best[1])):
                best = done, same, verb
    return best and best[0] or never or ({"action": "learn", "do": "unclear"} if sure is not None else None)


def plain(name):
    """Only everyday words: "open" must not begin to mean something else."""
    return all(w in g.IDEAS or w in g.UMS or len(w) < 3 for w in g.Phrase(name).canon)


def known_name(name, names):
    key = tuple(g.Phrase(name).canon)
    routines.load(names)
    return key in routines.all or key in routines.words


def meant(text, names):
    """The sentence with the person's own words in it: "open hot shot" is "open Hotstar", when they taught it that."""
    routines.load(names)
    if not routines.words:
        return text
    p, out, at, i = g.Phrase(text), "", 0, 0
    i = g.name_end(p)
    while i < len(p.words):
        for key, means in sorted(routines.words.items(), key=lambda x: -len(x[0])):
            if tuple(p.canon[i : i + len(key)]) == key:
                out, at, i = out + text[at : p.words[i][0]] + means, p.words[i + len(key) - 1][1], i + len(key)
                break
        else:
            i += 1
    return out + text[at:]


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
    return step["action"] in ("timer", "note", "file", "routine", "learn", "own") or step.get("kind") in ("talk", "answer") or step.get("what") == "name" or step["action"] == "weather" and step["do"] == "city"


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
    return corrected(p, names, text) or save_that(p, names) or learn(p, names) or routine(p, names) or answers.answer(text) or talk.talk(text) or personal.personal(text) or timer(p) or later(p, names) or note(p) or setting(p, names) or power(p) or windows(p, names) or files(p, names) or weather(p)


import answers  # noqa: E402  it uses the names of grammar.py
import hindi  # noqa: E402
import mended  # noqa: E402
import personal  # noqa: E402
import talk  # noqa: E402
