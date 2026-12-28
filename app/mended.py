"""A sentence in which the person corrects themselves: "set a timer for five, no, ten minutes".

mended(text, understood) returns the sentence as it was meant, "" when they gave it up ("open Brave, no, forget it"), or the same
text. text comes without the assistant's name. Words to write or to send are never changed. understood(text) says whether a mended
sentence is a clear request; without that the old one stays."""

import re

import grammar as g

UM = re.compile(r"(?i)[,.]* *\b(?:u+m+|u+h+m*|erm+|hm+)\b[,.]*(?= |$)")
GIVE_UP = re.compile(r"(?:just |please |abhi )*(?:forget (?:it|that|about it|about that)|never ?mind|leave it|let it be|dont|do not|dont do (?:it|that)|nothing|cancel(?: it| that)?|stop(?: it)?|chhodo|chhod do|rehne do|rahne do|jaane do|kuch nahi|mat karo)(?: please| now| yaar)*")
NUMBER = rf"(?:\d[\d:.]*|{'|'.join(sorted((w for w in g.COUNTS if w not in ('a', 'an', 'do')), key=len, reverse=True))})"
UNIT = rf"(?:{g.HOURS}|{g.MINUTES}|{g.SECONDS}|am|pm|a\.m\.?|p\.m\.?|o'?clock|baje|percent|%)"
TIMES = rf"(?:(?:half|quarter) (?:past|to) )?{NUMBER}(?:[ -]{NUMBER})*(?: ?{UNIT})?"
DAYS = r"(?:(?:the )?day after tomorrow|today|tomorrow|tonight|aaj|kal|parso|monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?: (?:morning|afternoon|evening|night|subah|shaam|raat))?"
# "no, wait, I mean" between two pauses, or surely a correction. Commas are not always heard: "1 hour no 2 hours".
INSTEAD = re.compile(rf"(?i)(?:[,.;:\u2026-]+ *(?:(?:no|nahi|nahin|sorry|wait|oh|actually|rather|i mean|i meant)\b[,. ]*)+| +(?:no wait|no sorry|sorry no|i mean|i meant|no no)\b[,. ]*| +(?:no|sorry|nahi) (?=(?:{TIMES}|{DAYS})\b))")
SAME_KIND = [(re.compile(rf"(?i)(?P<head>.+? )(?P<old>{kind})"), re.compile(rf"(?i)(?:make (?:it|that) |set it (?:to |for )|for |at |to |on )?(?P<new>{kind})(?P<rest>(?: .+)?)")) for kind in (TIMES, DAYS)]
INSIDE = re.compile(rf"(?i)(?<=\b(?:at|in|by) )(?:{TIMES})(?= )")


def other_time(sentence, new):
    """ "remind me at 6 pm to call mom" with "7 pm" in place of its only time, or None."""
    found = list(INSIDE.finditer(sentence))
    if len(found) != 1 or not re.fullmatch(rf"(?i){TIMES}", new):
        return None
    old = found[0][0]
    unit = "" if re.search(rf"(?i){UNIT}$", new) or not (u := re.search(rf"(?i) ?{UNIT}$", old)) else u[0]
    return sentence[: found[0].start()] + new + unit + sentence[found[0].end() :]


ON_LIST = re.compile(r"(?i).+ (?:to|on|in) (?:my|the|our) (?:\w+ )?list")


def mended(text, understood):
    if g.OWN_WORDS.match(" ".join(g.polite(g.Phrase(text)).canon)):
        return text
    text = UM.sub("", text).strip(" ,") or text
    cuts = [m for m in INSTEAD.finditer(text) if text[: m.start()].strip(" ,.")]
    if not cuts:
        return text
    first, second = text[: cuts[-1].start()].strip(" ,."), text[cuts[-1].end() :].strip(" ,.!?")
    second = re.sub(r"(?i)^(?:yes|yeah|haan)[, ]+", "", second)
    if GIVE_UP.fullmatch(" ".join(g.Phrase(second).canon)):
        return ""
    for old, new in SAME_KIND:
        a, b = old.fullmatch(first), new.fullmatch(second)
        if a and b:
            unit = "" if re.search(rf"(?i){UNIT}$", b["new"]) or not (u := re.search(rf"(?i) ?{UNIT}$", a["old"])) else u[0]
            meant = a["head"] + b["new"] + unit + b["rest"]
            if understood(meant):
                return meant
    if " " not in first and re.match(r"[,.;:\u2026-]", cuts[-1][0]) and re.search(r"(?i)no|nahi|sorry|mean", cuts[-1][0]) and understood(first) and understood(second):
        return second  # "previous, no, next song"
    if (verb := re.match(r"(?i)(?:please )?(?:add|put) ", first)) and ON_LIST.fullmatch(second) and not re.match(r"(?i)(?:add|put) ", second):
        return verb[0] + second
    return f"{first}, no, {second}" if re.search(r"(?i)\byes\b|\byeah\b|\bhaan\b", text[cuts[-1].end() :]) and second else text
