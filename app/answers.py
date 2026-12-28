"""Small answers that need no internet and no AI: units, dates, spelling, a coin, a dice, and what Jupiter is.
answer(text) returns a command for assistant.ps1, or None. Every rule fits a whole sentence; everything else goes on to the other rules."""
import calendar
import datetime
import random
import re
import sys

import everyday
import grammar as g

now = datetime.datetime.now  # the tests put a fixed time here

# ---- Numbers ----
WORDS = {w: n for w, n in g.COUNTS.items() if w.isascii()} | {"a": 1, "an": 1, "half": 0.5, "zero": 0}
W = "|".join(sorted((re.escape(w) for w in WORDS), key=len, reverse=True))
NUM = rf"(?:\d[\d,]*(?:\.\d+)?|(?:{W})(?:[ -](?:{W}))?(?: and (?:a half|a quarter))?|\d+ and (?:a half|a quarter))"


def value(said):
    said = said.strip().replace(",", "")
    more = 0.5 if said.endswith(" and a half") else 0.25 if said.endswith(" and a quarter") else 0
    said = re.sub(r" and a (?:half|quarter)$", "", said)
    if re.fullmatch(r"\d+(?:\.\d+)?", said):
        return float(said) + more
    n = 0
    for w in re.split(r"[ -]", said):
        n = n * WORDS[w] if n and w in ("hundred",) else n + WORDS[w]
    return n + more


def shown(x):
    if x == 0:
        return "0"
    if abs(x) < 0.01:
        return f"{x:.2g}" if abs(x) >= 0.0001 else f"{x:.8f}".rstrip("0").rstrip(".")
    return f"{x:.2f}".rstrip("0").rstrip(".")


# ---- Units: (one, many, how many of the first one of its kind, the ways to say it) ----
UNITS = {kind: rows for kind, rows in {
    "length": [("metre", "metres", 1, "m metre meter mtr"), ("centimetre", "centimetres", 0.01, "cm centimetre centimeter"), ("millimetre", "millimetres", 0.001, "mm millimetre millimeter"),
               ("kilometre", "kilometres", 1000, "km kilometre kilometer kms"), ("inch", "inches", 0.0254, "inch inches"), ("foot", "feet", 0.3048, "ft foot feet foots"),
               ("yard", "yards", 0.9144, "yard"), ("mile", "miles", 1609.344, "mile"), ("light year", "light years", 9.4607e15, "light-year lightyear")],
    "weight": [("kilogram", "kilograms", 1, "kg kilo kilogram kgs kilogramme"), ("gram", "grams", 0.001, "g gm gram gms gramme"), ("milligram", "milligrams", 1e-6, "mg milligram"),
               ("pound", "pounds", 0.45359237, "lb lbs pound"), ("ounce", "ounces", 0.028349523, "oz ounce"), ("tonne", "tonnes", 1000, "ton tonne"), ("quintal", "quintals", 100, "quintal")],
    "volume": [("litre", "litres", 1, "l litre liter ltr"), ("millilitre", "millilitres", 0.001, "ml millilitre milliliter"), ("gallon", "gallons", 3.785411784, "gallon"),
               ("cup", "cups", 0.2365882, "cup"), ("tablespoon", "tablespoons", 0.01478676, "tablespoon tbsp"), ("teaspoon", "teaspoons", 0.00492892, "teaspoon tsp")],
    "time": [("second", "seconds", 1, "second sec"), ("minute", "minutes", 60, "minute min"), ("hour", "hours", 3600, "hour hr ghanta ghante"), ("day", "days", 86400, "day din"), ("week", "weeks", 604800, "week hafta hafte")],
    "data": [("byte", "bytes", 1, "byte"), ("kilobyte", "kilobytes", 1024, "kb kilobyte"), ("megabyte", "megabytes", 1024**2, "mb megabyte"), ("gigabyte", "gigabytes", 1024**3, "gb gigabyte gig"), ("terabyte", "terabytes", 1024**4, "tb terabyte")],
    "speed": [("kilometre an hour", "kilometres an hour", 1, "kmph km/h kph"), ("mile an hour", "miles an hour", 1.609344, "mph")],
    "area": [("square metre", "square metres", 1, "sqm"), ("square foot", "square feet", 0.09290304, "sqft"), ("acre", "acres", 4046.8564224, "acre"), ("hectare", "hectares", 10000, "hectare")],
    "count": [("hundred", "hundred", 100, "hundred"), ("thousand", "thousand", 1000, "thousand hazaar hazar"), ("lakh", "lakh", 1e5, "lakh lac"), ("million", "million", 1e6, "million"), ("crore", "crore", 1e7, "crore karod"), ("billion", "billion", 1e9, "billion")],
    "heat": [("degree Celsius", "degrees Celsius", 1, "celsius centigrade c"), ("degree Fahrenheit", "degrees Fahrenheit", 1, "fahrenheit f"), ("kelvin", "kelvin", 1, "kelvin")]}.items()}
UNIT = {}
for _kind, _rows in UNITS.items():
    for _one, _many, _size, _said in _rows:
        for _w in _said.split():
            UNIT[_w] = UNIT[_w + "s"] = (_kind, _one, _many, _size)
U = "|".join(sorted(map(re.escape, UNIT), key=len, reverse=True))
U = rf"(?:degrees? )?(?:{U})"
IN = r"(?:in|into|to|as|equals?|is equal to|is|means?|makes?)"
HOW_MANY = r"(?:how many|how much|kitne|kitna|kitni)"
CONVERT = [re.compile(p) for p in (
    rf"{HOW_MANY} (?P<to>{U})(?: (?:are|is))?(?: there)?(?: (?:in|make|makes|equals?|is|are))? (?P<n>{NUM}) ?(?P<u>{U})(?: (?:and )?(?P<n2>{NUM}) ?(?P<u2>{U}))?",
    rf"(?:(?:convert|change|turn|what is|how much is|calculate|tell me) )?(?P<n>{NUM}) ?(?P<u>{U})(?: (?:and )?(?P<n2>{NUM}) ?(?P<u2>{U}))? {IN} (?:{HOW_MANY} )?(?P<to>{U})",
    rf"(?P<n>{NUM}) ?(?P<u>{U}) (?:(?:mein|me|main) )?{HOW_MANY} (?P<to>{U})(?: (?:hote|hota|hoti|hai|hain|honge))*",
)]


def unit(said):
    return UNIT[re.sub(r"^degrees? ", "", said)]


def convert(t):
    for pattern in CONVERT:
        if not (m := pattern.fullmatch(t)):
            continue
        kind, one, many, size = unit(m["u"])
        to_kind, to_one, to_many, to_size = unit(m["to"])
        n = value(m["n"])
        if (many, to_many) == (to_many, many):
            return None
        first = f"{shown(n)} {one if n == 1 else many}"
        if kind != to_kind:
            return f"I cannot turn {many} into {to_many}."
        x = n * size
        if m.groupdict().get("u2"):
            kind2, one2, many2, size2 = unit(m["u2"])
            if kind2 != kind or size2 >= size:
                return None
            x += value(m["n2"]) * size2
            first += f" {shown(value(m['n2']))} {one2 if value(m['n2']) == 1 else many2}"
        if kind == "heat":
            c = {"celsius": n, "fahrenheit": (n - 32) / 1.8, "kelvin": n - 273.15}[one.split()[-1].lower()]
            y = round({"celsius": c, "fahrenheit": c * 1.8 + 32, "kelvin": c + 273.15}[to_one.split()[-1].lower()], 1)
        else:
            y = x / to_size
        tall = ""
        if to_many == "feet" and kind == "length" and 0.3 < x < 3 and size != 0.0254 * 12 and y % 1:  # how tall somebody is
            inches = round(x / 0.0254)
            tall = f", or {inches // 12} feet {inches % 12} inch{'' if inches % 12 == 1 else 'es'}"
        return f"{first} is {shown(y)} {to_one if shown(y) == '1' else to_many}{tall}."
    return None


# ---- Dates ----
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m} | {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m} | {"sept": 9}
M = "|".join(sorted(MONTHS, key=len, reverse=True))
DAYS = [d.lower() for d in calendar.day_name]
# Only feasts with the same date every year. Diwali, Holi and Eid move: those are left to the AI.
FEASTS = {"christmas": (25, 12), "christmas day": (25, 12), "xmas": (25, 12), "christmas eve": (24, 12), "new year": (1, 1), "new years": (1, 1), "the new year": (1, 1), "new years day": (1, 1), "new years eve": (31, 12),
          "independence day": (15, 8), "republic day": (26, 1), "valentines day": (14, 2), "valentine day": (14, 2), "gandhi jayanti": (2, 10), "childrens day": (14, 11), "teachers day": (5, 9), "halloween": (31, 10)}
D = (rf"(?:(?:the )?(?P<d{{0}}>\d{{{{1,2}}}})(?:st|nd|rd|th)?(?: of)? (?P<m{{0}}>{M})(?:,? (?P<y{{0}}>(?:19|20)\d\d))?|(?P<mm{{0}}>{M}) (?:the )?(?P<dd{{0}}>\d{{{{1,2}}}})(?:st|nd|rd|th)?(?:,? (?P<yy{{0}}>(?:19|20)\d\d))?"
     rf"|(?P<f{{0}}>{'|'.join(sorted(FEASTS, key=len, reverse=True))})|(?:(?P<next{{0}}>next|this|coming|on) )*(?P<w{{0}}>{'|'.join(DAYS)})|(?P<r{{0}}>today|tomorrow|yesterday|the day after tomorrow|day after tomorrow))")


def a_date(m, i, today, past=False):
    d = m.groupdict()
    if w := d[f"w{i}"]:
        ahead = (DAYS.index(w) - today.weekday()) % 7 or 7
        return today + datetime.timedelta(ahead)
    if r := d[f"r{i}"]:
        return today + datetime.timedelta({"today": 0, "tomorrow": 1, "yesterday": -1}.get(r, 2))
    if f := d[f"f{i}"]:
        day, month, year = *FEASTS[f], None
    else:
        day, month, year = int(d[f"d{i}"] or d[f"dd{i}"]), MONTHS[d[f"m{i}"] or d[f"mm{i}"]], d[f"y{i}"] or d[f"yy{i}"]
    for y in [int(year)] if year else range(today.year, today.year - 9, -1) if past else range(today.year, today.year + 9):  # 29 February is not in every year
        try:
            x = datetime.date(y, month, day)
        except ValueError:
            continue
        if year or (x <= today if past else x >= today):
            return x
    return None


def long(d):
    return f"{calendar.day_name[d.weekday()]}, {d.day} {calendar.month_name[d.month]} {d.year}"


def days(n):
    return f"{n} day{'' if n == 1 else 's'}"


UNTIL = re.compile(rf"(?:(?:how many (?P<what>days|weeks|sleeps)(?: are)?(?: there)?(?: left| remaining| to go)?|how long(?: is it)?|days(?: left)?) (?:until|till|til|to|before|for)|{HOW_MANY} days? (?:until|till|to)) {D.format(1)}|{D.format(2)} (?:mein|ko|tak) (?:abhi )?(?:kitne|aur kitne) din (?:bache|baaki|baki|hain|hai|rah gaye| )*")
SINCE = re.compile(rf"how many days (?:has it been |have passed |is it |passed )?since {D.format(1)}|how long (?:ago was|has it been since) {D.format(2)}")
BETWEEN = re.compile(rf"how many days(?: are)?(?: there)? (?:between|from) {D.format(1)} (?:and|to|till|until) {D.format(2)}")
WHICH_DAY = re.compile(rf"(?:what|which) day(?: of the week)? (?:is|was|will|falls on|does|will be)(?: it)?(?: on)? {D.format(1)}(?: be| fall on| on)?|what day will {D.format(2)} be|{D.format(3)} (?:ko |ka )?(?:kaunsa|konsa|kaun sa|kon sa|kya) din (?:hai|tha|hoga)")
WHICH_DATE = re.compile(rf"(?:what|which) (?:is the |is |was the |was |will be the )?date (?:is |was |will be |is it )?(?:on )?{D.format(1)}(?: be)?|what (?:is|was) {D.format(2)}s date|kal kaunsa (?P<kal>din) hai")
AFTER = re.compile(rf"(?:what|which) (?:is the |will be the |will the |)?date (?:is it |will it be |is |will be |be )?(?:in|after) (?P<n>{NUM}) (?P<u>days?|weeks?)(?: from(?: now| today)?)?|(?:what|which) (?:is the |will be the |is )?date (?:is it |is |will it be )?(?P<n2>{NUM}) (?P<u2>days?|weeks?) from(?: now| today)?|(?P<n3>{NUM}) (?P<u3>din|hafte) (?:baad|bad) (?:kya|kaunsi|konsi) (?:date|tareekh|tarikh) (?:hai|hogi)")
AGO = re.compile(rf"(?:what|which) (?:was the |is the )?date (?:was it |was )?(?P<n>{NUM}) (?P<u>days?|weeks?) ago")
MONTH_DAYS = re.compile(rf"how many days (?:are (?:there )?in|does|do|is in|in) (?:the month of )?(?P<m>{M})(?: (?P<y>(?:19|20)\d\d))?(?: have)?")


def dates(t):
    today = now().date()
    pick = lambda m, *of: next((i for i in of if any(v and k.endswith(str(i)) and k[:-1] in ("d", "dd", "f", "w", "r") for k, v in m.groupdict().items())), None)
    if m := UNTIL.fullmatch(t):
        d = a_date(m, pick(m, 1, 2), today)
        if not d:
            return "There is no such date."
        n = (d - today).days
        if m["what"] == "weeks" and n >= 7:
            return f"It is {n // 7} week{'' if n // 7 == 1 else 's'}{f' and {days(n % 7)}' if n % 7 else ''} until {long(d)}."
        return f"It is {days(n)} until {long(d)}." if n > 0 else "That is today." if n == 0 else f"That was {days(-n)} ago."
    if m := SINCE.fullmatch(t):
        d = a_date(m, pick(m, 1, 2), today, past=True)
        return f"It has been {days((today - d).days)} since {long(d)}." if d and d <= today else None
    if m := BETWEEN.fullmatch(t):
        a = a_date(m, 1, today)
        b = a_date(m, 2, a or today)
        return f"That is {days(abs((b - a).days))}." if a and b else None
    if m := WHICH_DAY.fullmatch(t):
        i = pick(m, 1, 2, 3)
        d = a_date(m, i, today)
        if not d:
            return "There is no such date."
        if m[f"r{i}"] == "today":
            return None  # quick.ps1 tells that
        if r := m[f"r{i}"]:
            return f"{r[0].upper()}{r[1:]} {'was' if d < today else 'is'} {long(d)}."
        if m[f"w{i}"]:
            return None
        return f"{d.day} {calendar.month_name[d.month]} {d.year} {'was' if d < today else 'is'} a {calendar.day_name[d.weekday()]}."
    if m := WHICH_DATE.fullmatch(t):
        if m["kal"]:
            return f"Tomorrow is {long(today + datetime.timedelta(1))}."
        i = pick(m, 1, 2)
        if m[f"r{i}"] == "today" or m[f"d{i}"] or m[f"dd{i}"]:
            return None
        d = a_date(m, i, today)
        if m[f"w{i}"]:
            return f"{calendar.day_name[d.weekday()]} is {d.day} {calendar.month_name[d.month]} {d.year}."
        said = m[f"r{i}"] or m[f"f{i}"]
        return f"{said[0].upper()}{said[1:]} {'was' if d < today else 'is'} {long(d)}."
    if (m := AFTER.fullmatch(t)) or AGO.fullmatch(t):
        back = not m
        m = m or AGO.fullmatch(t)
        said, u = next((m[a], m[b]) for a, b in (("n", "u"), ("n2", "u2"), ("n3", "u3")) if a in m.groupdict() and m[a])
        n = int(value(said))
        many = n * 7 if u.startswith(("week", "haft")) else n
        if many > 100000:
            return None
        d = today + datetime.timedelta(-many if back else many)
        what = f"{n} week{'' if n == 1 else 's'}" if many != n or u.startswith("week") else days(n)
        return f"{what} ago it was {long(d)}." if back else f"In {what} it is {long(d)}."
    if m := MONTH_DAYS.fullmatch(t):
        month = MONTHS[m["m"]]
        year = int(m["y"]) if m["y"] else today.year + (month < today.month)
        return f"{calendar.month_name[month]} {year} has {calendar.monthrange(year, month)[1]} days."
    if m := re.fullmatch(r"(?:is|was|will) (\d{4}) (?:be )?a leap year", t):
        return f"{m[1]} is {'' if calendar.isleap(int(m[1])) else 'not '}a leap year."
    if re.fullmatch(r"(?:what|which) year (?:is it|is this|are we in|is it now|is going on)|(?:kaunsa|konsa) saal (?:chal raha )?hai", t):
        return f"It is {today.year}."
    if re.fullmatch(r"(?:what|which) month (?:is it|is this|are we in|is it now|is going on)|(?:kaunsa|konsa) mahina (?:chal raha )?hai", t):
        return f"It is {calendar.month_name[today.month]} {today.year}."
    return None


# ---- Spelling, chance, and who Jupiter is ----
SPELL = re.compile(r"(?:(?:how (?:do|would|can) (?:you|i|we) spell|can you spell|spell|what is the spelling (?:of|for)|spelling of|how to spell)(?: the word)? (?P<w>[a-z'\u2019-]+)|how is (?P<w2>[a-z'\u2019-]+) (?:spelled|spelt)|(?:the )?(?P<w3>[a-z'\u2019-]+) (?:ki|ka) spelling(?: (?:kya hai|batao|bata do|bolo))?)")
NOT_WORDS = {"it", "that", "this", "them", "out", "something", "correctly", "a", "words", "check"}
# What Jupiter cannot do, said at once instead of asking the AI
CANNOT = [(re.compile(rf"(?:{p})(?: (?:please|now|karo|kar do))?"), text) for p, text in [
    (r"(?:log|sign) (?:me )?(?:out|off)(?: of (?:windows|the laptop|my laptop|this laptop|the computer))?|(?:log|sign) ?out", "I cannot sign you out of Windows. I can lock the laptop: say, lock the laptop."),
    (r"(?:empty|clear|clean)(?: out)?(?: the| my)? (?:recycle bin|trash|bin)|(?:recycle bin|trash) (?:khaali|khali|empty|saaf)", "I never delete files, also not in the Recycle Bin. Please do that part yourself."),
    (r"(?:(?:turn|switch) (?:on|off) )?(?:the )?(?:night light|night mode|blue light filter)(?: (?:on|off|chalu|band))?", "I cannot switch the night light. I can make the screen darker: say, dim the screen."),
    (r"(?:(?:turn|switch) (?:on|off) )?(?:the )?(?:battery|power|energy) ?saver(?: mode)?(?: (?:on|off|chalu|band))?", "I cannot switch the battery saver. I can make the screen darker, that saves some battery too."),
    (r"(?:(?:turn|switch) (?:on|off) )?(?:the )?(?:flight|airplane|aeroplane) mode(?: (?:on|off|chalu|band))?", "I cannot switch flight mode. I can turn Wi-Fi and Bluetooth off, one after the other."),
    (r"(?:speak|talk|answer|reply)(?: to me)?(?: only)? (?:in|to me in) hindi|hindi (?:mein|me) (?:bolo|baat karo|jawab do|bola karo|baat kar)", "I understand Hindi. But for now I can only speak English aloud."),
    (r"what did i (?:just )?say|(?:maine|mene) (?:abhi )?kya (?:kaha|bola)", "Every sentence I hear is shown in my window, for as long as the window is open."),
]]
RULES = [(what, re.compile(rf"(?:{p})")) for what, p in [
    ("song", r"(?:which|what) (?:song|track|music|tune)(?: (?:is|are))?(?: (?:this|that|it|on|playing|on now|playing now|playing right now|this one|you playing))+|(?:what|which) is (?:this|that|the) (?:song|track|music|tune)(?: called)?|(?:what is|whats) (?:playing|the song|the name of (?:this|the) (?:song|track))(?: (?:now|right now|called|on spotify))?|who (?:sings|sang|is singing|is the singer of|made)(?: (?:this|that|it))(?: (?:song|one|track))?|who is (?:this|the) (?:singer|artist)|(?:name|tell me) (?:this|that|the) song|(?:read(?: out)?|say|tell me|give me) (?:the )?(?:name|title) of (?:this|that|the) (?:song|track)|(?:ye|yeh|yah|abhi) (?:wala )?(?:kaunsa|kaun sa|konsa) (?:gaana|gana|song) (?:hai|chal raha hai|baj raha hai)|(?:ye|yeh|yah) (?:gaana|gana|song) (?:kaunsa|kaun sa|konsa|kiska|kisne gaya) (?:hai|)|(?:kaunsa|kaun sa|konsa) (?:gaana|gana|song) (?:chal|baj) raha hai|(?:ye|yeh|yah) (?:gaana|gana|song) (?:kisne gaya(?: hai)?|kiska hai)"),
    ("app", r"(?:(?:can you )?tell me )?(?:which|what) (?:app|application|program|window)(?: (?:is|am i|are we|do i have))?(?: (?:this|that|it|open|opened|running|in front|using|in|on|right now|right|now|here|currently|(?:on|in) (?:my|the) (?:screen|window|laptop)))+|what is (?:the name of )?(?:this|that|the current) (?:app|application|program)(?: called)?|what is (?:this|the) (?:app|application|program) (?:that |which )?(?:you (?:just )?(?:have )?opened|(?:is |i have )?(?:open|opened|running))(?: (?:right now|now|(?:on|in) (?:my|the) (?:screen|window|laptop)))*|(?:ye |yeh |abhi )*(?:kaun ?sa|kaun ?si|konsa|konsi) (?:app|application|program)(?: (?:khula|khuli|chal|raha|rahi|open|abhi|hua|hui))*(?: hai)?"),
    ("watch start", r"(?:start|begin|run|open and start)(?: the| a| my)? stop ?watch|stop ?watch (?:start|chalu|shuru|on)(?: karo| kar do)?"),
    ("watch stop", r"(?:stop|pause|end|halt)(?: the| my)? stop ?watch|stop ?watch (?:stop|band|bandh|pause|rok|roko)(?: karo| kar do| do)?"),
    ("watch reset", r"(?:reset|clear|restart)(?: the| my)? stop ?watch|stop ?watch reset(?: karo| kar do)?"),
    ("watch left", r"(?:the )?stop ?watch time|how (?:much time|long)(?: is| is it)? on(?: the| my)? stop ?watch|how long has it been(?: now)?|how much time has (?:passed|gone by)|(?:what does|what is on|check|show(?: me)?|read|how long is|what is)(?: the| my)? stop ?watch(?: say| say now| at)?|stop ?watch (?:mein |par |pe )?(?:kitna|kitni)(?: time| der)?(?: hua| hui| hai| ho gaya)*"),
    ("again", r"(?:can you |could you )?(?:say|repeat) (?:that|it|this)(?: again| once more| one more time)?|what did you (?:just )?say|(?:can you )?repeat(?: what you (?:just )?said)|come again|what was that(?: again)?|(?:phir se|dobara|wapas) (?:bolo|batao|bol do)|(?:kya|kya kya) (?:bola|bole|kaha)(?: tumne| aapne)?|say again|pardon|(?:sorry|what|sorry what)(?: did you (?:just )?say)?|(?:one|once) more(?: time)?|ek baar (?:phir|aur)(?: se)? (?:bolo|batao|bol do)|sorry(?: i)? did(?: not|nt) (?:hear|get|catch) (?:you|that)|i did not hear you|i didnt hear you"),
    ("undo level", r"(?:put|set|change|turn|bring) (?:it|that|the (?:volume|brightness|sound)) back (?:to )?(?:(?:what|how|where|the way) it was(?: before| earlier)?)|undo (?:the |that |my )?(?:last )?(?:volume|brightness|sound)(?: change)?|restore (?:the |my )?(?:old |last |previous )?(?:volume|brightness)|(?:wapas |phir se )?(?:pehle jaisa|pehle jitna|pehle wala) (?:karo|kar do)"),
    ("brief", r"(?:hey |hi |hello )?(?:a )?(?:very )?good morning|(?:(?:give|tell|read)(?: me)? )?(?:my |the |a )?(?:daily |morning |day )?(?:briefing|brief)|brief me|(?:what|how) (?:does|is) my day (?:look like|look|like|looking)(?: today)?|what is my day like|start my day|subah ki (?:briefing|khabar) (?:do|batao)|suprabhat|shubh prabhat"),
    ("ask name", r"(?:tell me |say )?(?:what is )?my name(?: again)?|do you (?:know|remember) my name|(?:do you )?(?:know|remember) (?:who i am|what my name is)|(?:mera|mere) naam kya hai|who am i|what do you call me"),
    ("coin", r"(?:(?:flip|toss|throw)(?: a| the)? coin|(?:do )?(?:a )?coin (?:flip|toss)|heads or tails|(?:coin|sikka) (?:uchhalo|uchalo|flip karo|toss karo))(?: for me)?"),
    ("who", r"who (?:are|r) (?:you|u)(?: exactly)?|what is your name|tum kaun ho|aap kaun ho|(?:tumhara|aapka) naam kya hai|introduce yourself|tell me about yourself|what are you"),
    ("help", r"what(?: all| else)? can (?:you do(?: for me)?|i (?:say|ask)(?: to you)?)|(?:tell me |show me )?(?:what(?: all)?|(?:what are )?(?:all )?(?:the )?things)(?: that)? you can do(?: for me)?|help(?: me)?|show (?:me )?(?:the )?(?:commands|help)|tum kya(?: kya)? kar sakt[ei] ho|what are your (?:commands|abilities|features)|how do i use you"),
]]
DICE = re.compile(rf"(?:roll|throw)(?: (?P<n>a|the|one|two|three|2|3|\d))? (?:dice|die|dices)|(?:dice|pasa|paasa) (?:roll|throw|phenko|phek do|phenk do)(?: karo)?")
BETWEEN_NUMBERS = re.compile(rf"(?:(?:pick|choose|give me|say|think of|generate|tell me) )?(?:a |any |one )?(?:random )?number (?:between|from) (?P<a>{NUM}) (?:and|to|till|se) (?P<b>{NUM})|(?P<a2>{NUM}) (?:se|aur) (?P<b2>{NUM}) (?:ke beech|ke bich|tak)(?: mein| me)?(?: se)?(?: (?:koi|ek))*(?: bhi)? (?:number|sankhya)(?: (?:batao|bolo|chuno|do|bata do|socho))?")
CHOOSE = re.compile(r"(?:(?:choose|pick|decide|select)(?: one)?(?: for me)?(?: between| from)? |should i (?:have|eat|drink|wear|choose|take|buy|get|watch|play|do) |help me choose(?: between)? )(?P<a>[^,]+?)(?: and | or |, or )(?P<b>.+)|(?P<a2>\w+) (?:or|ya) (?P<b2>\w+)(?:,? you (?:choose|pick|decide|tell me))?")
NAME = re.compile(r"(?:from now on )?(?:my name is|call me|you can call me|mera naam|remember my name is|remember my name) (?P<n>[^\W\d_]+(?: [^\W\d_]+)??)(?: hai| from now on)?")
# How to speak to the person. It is not their name: that one stays.
CALLED = r"(?P<t>sir|maam|madam|boss|chief|captain|master|bro|bhai|dost|buddy|king|queen)"
TITLE = re.compile(rf"(?:please |always |from now on |you can |you should |just )*(?:call|address) me (?:as )?{CALLED}(?: (?:from now on|always|from now|instead))*|(?:aaj se |ab se |hamesha )*mujhe {CALLED.replace('?P<t>', '?P<t2>')} (?:bolo|bulao|bola karo|bulaya karo|kaho|kaha karo)")
NO_TITLE = re.compile(rf"(?:please )?(?:(?:stop|quit) calling|do not call|dont call|never call) me {CALLED.replace('?P<t>', '?:')}(?: (?:any ?more|again))?|(?:just |please )*(?:call me by|use) my (?:own |real )?name(?: again| only)?|mujhe {CALLED.replace('?P<t>', '?:')} (?:mat|na) (?:bolo|bulao|kaho)")
NOT_NAMES = set("a an the back later again now when if up on at in not on when tomorrow today what kya cab taxi an please by from maybe crazy old once soon jupiter you my your his her".split())
WHO = "I am Jupiter, a voice assistant on this laptop. I open apps, play music and videos, set timers, and do what you teach me."
HELP = ("You can say: open Spotify; play a song or a video; volume 40; set a timer for 10 minutes; remind me at 6 to call home; will it rain today; add milk to my list; "
        "put Brave on the left and Notepad on the right; take a screenshot; how many centimetres in 5 feet. And you can teach me new things. The file HOW TO USE has all of it.")


def told(text):
    return {"action": "show", "kind": "answer", "text": text}


stood_for = {}  # "and in tokyo" was "time in tokyo": the next question goes on from there
last = (0.0, "")  # when the person got the last answer, and to what; helpers.did() fills it in
MORE = re.compile(r"(?:(?:ok |okay |so )?(?:and|what about|how about|and what about|and how about|aur) )(?:(?:in|to|for|on|if it is|with|at|is|when is|by|of) )?(?P<x>.+?)(?: (?:then|mein))?")


def continued(t):
    """ "And in Tokyo?", "what about 30 percent?": the last question again, with this in its place."""
    if g.helpers.clock() - last[0] > 120:
        return None
    if everyday.BIRTH.search(tidy(last[1])[1]) and everyday.dated(t, sys.modules[__name__]) and not everyday.OTHER_USE.search(t):  # another date of birth, or the one it asked for
        d = re.fullmatch(rf"(?:(?:ok|okay|so|and|what about|how about|if|it is|its|i was born|born|on|in|my \w+) )*(?P<x>{D.format(1)}|(?:19|20)\d\d)", t)
        if d or re.match(r"(?:and|what about|how about|ok|so|it is|born)\b", t):
            w = "" if not d else f"i was born in {d['x']} how old am i" if d["x"].isdigit() else f"my birthday is {d['x']}"
            if d:
                stood_for[t] = w
            return w and everyday.answer(w, now(), sys.modules[__name__]) or everyday.TELL_ME
    if not (m := MORE.fullmatch(t)):
        return None
    x, was = re.sub(r"(?<=\w) (?:people|persons|friends|of us|ways|rupees|rs)$", "", m["x"]), tidy(last[1])[1]
    if x != m["x"] and "people" not in was and everyday.money(was) is None:
        return None
    ways = []
    if x in everyday.PLACES or x in everyday.BIG:
        ways = [f"time in {x}"] if everyday.world(was) else []
    elif re.fullmatch(rf"{NUM} ?(?:%|percent|per cent)", x):
        ways = [re.sub(r"[\d.,]+ ?(?:%|percent|per cent)", x, was, count=1)]
    elif re.fullmatch(NUM, x):  # another number: the amount, not the percent
        ways = [was[: k.start()] + x + was[k.end():] for k in reversed(list(re.finditer(rf"\b{NUM}\b(?! ?(?:%|percent|per cent))", was)))]
        ways = ways[::-1] if convert(was) else ways
    elif x in UNIT:
        ways = [re.sub(rf"\b(in|into|to|as) {U}$", lambda k: f"{k[1]} {x}", was), re.sub(rf"\b({HOW_MANY}) {U}\b", lambda k: f"{k[1]} {x}", was)]
    elif re.fullmatch(rf"{NUM} {U}(?: {NUM} {U})?", x):
        ways = [re.sub(rf"\b{NUM} {U}(?: {NUM} {U})?\b", x, was, count=1)]
    elif re.search(r"\b(?:when is|until|till|to|day is|before)\b", was) and re.fullmatch(D.format(1), x) or re.fullmatch(r"\d{1,2}(?: \d\d)? ?(?:am|pm)|midnight|noon", x):
        ways = [re.sub(r"\b(when is|whens|until|till|to|day is|before)\b .+$", lambda k: f"{k[1]} {x}", was)]
    elif everyday.numbers(was) and (k := re.fullmatch(r"(?:the )?(square root|cube|square)", x)) and (n := re.search(r"[\d.,]+", was)):
        ways = [f"{k[1]} of {n[0]}"]
    for w in ways:
        if w != was and (said := convert(w) or dates(w) or everyday.answer(w, now(), sys.modules[__name__])):
            stood_for[t] = w
            return said
    return None


def tidy(text):
    """(the phrase, its words in small letters without marks): what the rules compare."""
    p = g.polite(g.Phrase(text))
    whole = p.original(0, len(p.words)) if p.words else ""
    t = whole.lower().replace("\u00b0", " degrees ").replace("\u2019", "'")
    t = re.sub(r"\b(what|who|how|that|it|name)'s\b", r"\1 is", t).replace("'", "")
    t = re.sub(r"(?<=\d)(?=[a-z])(?!st\b|nd\b|rd\b|th\b)", " ", re.sub(r"[?!;:\"]|\.(?!\d)|,(?!\d)", " ", t))
    t = re.sub(r"\bdegrees +([cf])\b", r"degrees \1", re.sub(r"\s+", " ", t)).strip()
    t = re.sub(r"(?: (?:please|now|jupiter|yaar|bhai))+$", "", t)
    return p, t


def answer(text):
    p, t = tidy(text)
    if not t or len(t) > 160:
        return None
    if said := continued(t):
        return said if isinstance(said, dict) else told(said)
    if said := convert(t) or dates(t):
        return told(said)
    if said := everyday.answer(t, now(), sys.modules[__name__]):
        return said if isinstance(said, dict) else told(said)
    for pattern, text in CANNOT:
        if pattern.fullmatch(t):
            return told(text)
    for what, pattern in RULES:
        if pattern.fullmatch(t):
            if what.startswith("watch"):
                return {"action": "timer", "do": what, "kind": "stopwatch"}
            if what == "coin":
                return told(random.choice(("Heads.", "Tails.")))
            if what == "who":
                return told(WHO)
            if what == "help":
                return told(HELP)
            return {"action": "own", "do": what}
    if (m := SPELL.fullmatch(t)) and (w := re.sub(r"[^a-z]", "", m["w"] or m["w2"] or m["w3"])) and w not in NOT_WORDS and len(w) <= 30:
        return told(", ".join(w.upper()) + ".")
    if m := DICE.fullmatch(t):
        n = {"two": 2, "three": 3}.get(m["n"], int(m["n"]) if (m["n"] or "").isdigit() else 1)
        return told(" and ".join(str(random.randint(1, 6)) for _ in range(max(1, min(6, n)))) + ".")
    if m := BETWEEN_NUMBERS.fullmatch(t):
        a, b = sorted((int(value(m["a"] or m["a2"])), int(value(m["b"] or m["b2"]))))
        return told(f"{random.randint(a, b)}.")
    if m := TITLE.fullmatch(t):
        return {"action": "setting", "what": "title", "value": m["t"] or m["t2"]}
    if NO_TITLE.fullmatch(t):
        return {"action": "setting", "what": "title", "value": "off"}
    if m := NAME.fullmatch(t):
        end = len(p.words) - (3 if t.endswith(" from now on") else t.endswith(" hai"))
        name = p.original(end - len(m["n"].split()), end)
        if not set(m["n"].split()) & NOT_NAMES:
            return {"action": "setting", "what": "name", "value": name[:40]}
    if m := CHOOSE.fullmatch(t):
        a, b = (m["a"], re.sub(r" (?:for|today|tonight|this|in the) ?.*$", "", m["b"])) if m["a"] else (m["a2"], m["b2"])
        if len(a.split()) <= 4 and len(b.split()) <= 4 and not {a, b} & {"yes", "no", "on", "off", "now", "later"}:
            return told(f"I say: {random.choice((a, b))}.")
    return None
