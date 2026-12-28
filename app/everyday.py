"""More small answers without the internet: the time in other places, how long until a time, money, age and numbers.
answer(t, now) gets the sentence in small letters, as answers.py cleans it. Every rule fits a whole sentence."""
import datetime
import math
import re
from fractions import Fraction

import grammar as g

# ---- The time elsewhere. Windows knows the summer times: assistant.ps1 asks it with this name of the zone. ----
PLACES = {place: zone for zone, places in {
    "GMT Standard Time": "london england uk britain scotland ireland dublin portugal lisbon manchester birmingham edinburgh",
    "Eastern Standard Time": "new_york new_york_city nyc boston washington washington_dc miami toronto florida atlanta detroit",
    "Central Standard Time": "chicago texas dallas houston austin", "Mountain Standard Time": "denver colorado",
    "Pacific Standard Time": "los_angeles california san_francisco seattle las_vegas vancouver san_diego silicon_valley",
    "Arabian Standard Time": "dubai abu_dhabi uae oman muscat sharjah", "Arab Standard Time": "saudi saudi_arabia riyadh kuwait qatar doha mecca jeddah bahrain",
    "Tokyo Standard Time": "tokyo japan osaka kyoto", "Korea Standard Time": "korea south_korea seoul", "China Standard Time": "china beijing shanghai hong_kong",
    "Singapore Standard Time": "singapore malaysia kuala_lumpur philippines manila bali", "Taipei Standard Time": "taiwan taipei", "SE Asia Standard Time": "thailand bangkok vietnam jakarta hanoi",
    "AUS Eastern Standard Time": "sydney melbourne canberra", "E. Australia Standard Time": "brisbane", "W. Australia Standard Time": "perth", "New Zealand Standard Time": "new_zealand auckland wellington",
    "Romance Standard Time": "france paris spain madrid barcelona belgium brussels denmark copenhagen", "W. Europe Standard Time": "germany berlin munich frankfurt italy rome milan switzerland zurich geneva austria vienna amsterdam netherlands holland sweden stockholm norway oslo",
    "Central European Standard Time": "poland warsaw croatia", "Central Europe Standard Time": "hungary budapest prague serbia belgrade", "FLE Standard Time": "ukraine kyiv kiev finland helsinki", "GTB Standard Time": "greece athens romania bucharest",
    "Russian Standard Time": "moscow", "Turkey Standard Time": "turkey istanbul", "Israel Standard Time": "israel jerusalem tel_aviv", "Iran Standard Time": "iran tehran", "Egypt Standard Time": "egypt cairo",
    "South Africa Standard Time": "south_africa johannesburg cape_town", "E. Africa Standard Time": "kenya nairobi", "W. Central Africa Standard Time": "nigeria lagos",
    "E. South America Standard Time": "sao_paulo rio rio_de_janeiro", "Argentina Standard Time": "argentina buenos_aires", "Central Standard Time (Mexico)": "mexico mexico_city", "Hawaiian Standard Time": "hawaii honolulu",
    "Nepal Standard Time": "nepal kathmandu", "Bangladesh Standard Time": "bangladesh dhaka", "Sri Lanka Standard Time": "sri_lanka colombo", "Pakistan Standard Time": "pakistan karachi lahore islamabad",
    "Afghanistan Standard Time": "afghanistan kabul", "West Asia Standard Time": "maldives", "Myanmar Standard Time": "myanmar", "India Standard Time": "india delhi new_delhi mumbai bangalore bengaluru kolkata chennai hyderabad pune", "UTC": "utc gmt",
}.items() for place in (x.replace("_", " ") for x in places.split())}
BIG = {"usa", "us", "america", "the us", "the usa", "united states", "the united states", "canada", "australia", "russia", "brazil"}  # more than one time
P = "|".join(sorted({*PLACES, *BIG}, key=len, reverse=True))
WORLD = re.compile(rf"(?:(?:what|what is|tell me|show me|give me|check) )?(?:the |current |local )*(?:time|time is it|time it is|is the time|time (?:would|will) it be)(?: right| now| currently)* in (?:the )?(?P<p>{P})(?: right| now| currently| at the moment)*"
                   rf"|(?P<p2>{P}) (?:mein|me|main) (?:abhi )?(?:kya time|kitne baje|kitna baja|time kya|kitna time)(?: (?:hua|hue|ho raha|hai|hain|he))*|(?P<p3>{P}) (?:ka )?time(?: (?:kya hai|batao|bata do))?")


APART = re.compile(rf"(?:what is (?:the )?)?(?:time difference|difference in time) (?:between|from) (?:here|india|us|me|(?P<a>{P})) (?:and|to|with) (?P<b>{P})|how (?:far|many hours) (?:ahead|behind) is (?P<b2>{P})")


def world(t):
    if (m := APART.fullmatch(t)) and (not m["a"] or m["a"] == "india") and (m["b"] or m["b2"]) not in BIG:  # from here: the answer tells how far ahead or behind it is
        t = f"time in {m['b'] or m['b2']}"
    if not (m := WORLD.fullmatch(t)):
        return None
    p = m["p"] or m["p2"] or m["p3"]
    if p in BIG:
        return "There is more than one time in that country. Say a city, for example: the time in New York."
    return {"action": "own", "do": "world", "zone": PLACES[p], "place": p.upper() if p in ("uk", "uae", "utc", "gmt", "nyc") else p.title()}


# ---- How long until a time today or tomorrow ----
UNTIL = re.compile(r"(?:how (?:long|much time|many hours|many minutes)|hours|time)(?: (?:is it|is there|is left|are left|left|do i have|remaining|are there))*(?: left)? (?:until|till|til|to|before) (?P<t>.+)|(?P<t2>.+) (?:tak|mein) (?:kitna|aur kitna) (?:time|samay)(?: (?:hai|bacha|baki|baaki))*")


def until(t, now):
    if not (m := UNTIL.fullmatch(t)):
        return None
    said = m["t"] or m["t2"]
    c = " ".join(g.Phrase(said).canon)
    if c in ("midnight", "noon"):
        due, name = now.replace(hour=0 if c == "midnight" else 12, minute=0, second=0, microsecond=0), c
    else:
        w = g.helpers.when(c) or g.helpers.when("at " + c)
        if not w or "seconds" in w or w["day"] not in ("", "today", "tomorrow") or not re.search(r"\d|baje|" + g.helpers.NUM, c):
            return None
        due = now.replace(hour=w["h"] % 24, minute=w["m"], second=0, microsecond=0)
        if w["day"] == "tomorrow":
            due += datetime.timedelta(1)
        elif w["half"] == "either":
            due = min(x for x in (due.replace(hour=w["h"] % 12) + datetime.timedelta(hours=12 * k) for k in range(4)) if x > now)
        name = due.strftime("%I:%M %p").lstrip("0")
    if due <= now:
        due += datetime.timedelta(1)
    minutes = math.ceil((due - now).total_seconds() / 60)
    h, m = divmod(minutes, 60)
    parts = [f"{n} {u}{'' if n == 1 else 's'}" for n, u in ((h, "hour"), (m, "minute")) if n]
    return f"It is {' and '.join(parts)} until {name}."


# ---- Money ----
N = r"(?:\d[\d,]*(?:\.\d+)?)"
CASH = r"(?:(?:rs|rupees|\u20b9|\$) ?)?"
RUPEES = r"(?: (?:rupees|rs|dollars|bucks))?"
PER = r" ?(?:percent|per cent|%)"
AFTER = r"(?:(?:what is|how much is|whats|calculate|give me|tell me|what will be) )?(?:a |an |the )?"
SPLIT = re.compile(rf"(?:please )?(?:(?:split|divide|share) (?:a |the |our )?(?:bill (?:of |for )?)?{CASH}(?P<a>{N}){RUPEES}|{CASH}(?P<a2>{N}){RUPEES} (?:divided|split|shared)) (?:(?:between|among|amongst|by|into|for|in) )?(?P<n>\d+|two|three|four|five|six|seven|eight|nine|ten)(?: (?:people|persons|friends|of us|ways|parts|equal parts|guys))?")
EACH = re.compile(rf"(?:if )?(?:(?:we are|there are) (?P<n>\d+|two|three|four|five|six|seven|eight|nine|ten)(?: people| persons| friends| of us)?(?: and| ,)? (?:the |our )?(?:bill|total) (?:is|was|came to) {CASH}(?P<a>{N}){RUPEES}|(?:the |our )?(?:bill|total) (?:is|was|came to) {CASH}(?P<a2>{N}){RUPEES}(?: and| ,)? (?:we are|there are) (?P<n2>\d+|two|three|four|five|six|seven|eight|nine|ten)(?: people| persons| friends| of us)?) how much (?:is it |is that |does |do we |should )?(?:each|per person|per head|we each pay|each one pay|each person pay|everyone pay)(?: pay)?(?: each)?")
OFF = re.compile(rf"{AFTER}(?:(?P<p>{N}){PER} (?:off|discount)(?: (?:on|of|from))? {CASH}(?P<a>{N}){RUPEES}|{CASH}(?P<a2>{N}){RUPEES} (?:with|after|minus|less|at) (?:a )?(?P<p2>{N}){PER}(?: (?:off|discount))?)")
TAX = re.compile(rf"{AFTER}(?:(?:add )?(?P<p>{N}){PER} (?P<k>gst|gsd|gsp|tax|vat|tip|service charge)(?: (?:on|to|of|for))? {CASH}(?P<a>{N}){RUPEES}|{CASH}(?P<a2>{N}){RUPEES} (?:plus|with|and) (?P<p2>{N}){PER} (?P<k2>gst|gsd|gsp|tax|vat|tip|service charge))")


def number(said):
    return Fraction(said.replace(",", "")) if said[:1].isdigit() else Fraction(g.COUNTS[said])


def shown(x):
    if abs(x) >= 10 ** 15:
        return f"{float(x):.4g}"
    return str(int(x)) if x == int(x) else f"{float(round(x, 2)):.2f}".rstrip("0").rstrip(".")


def money(t):
    if m := SPLIT.fullmatch(t):
        a, n = number(m["a"] or m["a2"]), number(m["n"])
        return f"Each pays {shown(a / n)}." if 2 <= n <= 1000 else None
    if m := EACH.fullmatch(t):
        a, n = number(m["a"] or m["a2"]), number(m["n"] or m["n2"])
        return f"Each pays {shown(a / n)}." if 2 <= n <= 1000 else None
    if m := OFF.fullmatch(t):
        a, p = number(m["a"] or m["a2"]), number(m["p"] or m["p2"])
        return f"The price is {shown(a * (100 - p) / 100)}. You save {shown(a * p / 100)}." if p <= 100 else None
    if m := TAX.fullmatch(t):
        a, p, k = number(m["a"] or m["a2"]), number(m["p"] or m["p2"]), m["k"] or m["k2"]
        return f"The {'tip' if k == 'tip' else 'charge' if 'charge' in k else 'tax'} is {shown(a * p / 100)}. Together that is {shown(a * (100 + p) / 100)}." if p <= 1000 else None
    return None


# ---- Age. The date of birth is used for the answer only: it is not saved, logged or sent. ----
BIRTH = re.compile(r"\b(?:how old am i|how many days old am i|i was born|(?:my|mera|meri|main) (?:[\w']+ ){0,3}?(?:birthday|birth ?date|date of birth|dob|janamdin|born))\b")
OTHER_USE = re.compile(r"\b(?:song|songs|gaana|video|videos|playlist|party|remind|reminder|alarm|yaad|play|search|google|find|write|type|note|list|message|send|open|cake|gift|wish|wishes|card|photos?)\b")
TELL_ME = "I do not keep dates of birth. Say, for example: my birthday is 3 June 2001."


def dated(t, answers):
    """A day, a month or a year of birth is in these words."""
    return re.search(rf"\b(?:19|20)\d\d\b|\b\d{{1,2}}(?:st|nd|rd|th)?\b|\b(?:{answers.M})\b", t)


def age(t, today, answers):
    d = answers.D.format(1)
    born = rf"(?:(?:i was|my \w+(?: \w+)? was) born (?:on )?|my (?:\w+s )?(?:birthday|date of birth|birth date) is (?:on )?|(?:mera |meri )(?:birthday|janamdin) ){d}(?: ko)?(?: hai)?"
    m = re.fullmatch(rf"{born}(?:(?: so| then)? how (?P<q>old|many days old) am i(?: now)?|(?: and| so| then)? how many days(?: are)?(?: left| until my birthday| until then| to go)?)?", t) or re.fullmatch(rf"how (?P<q>old|many days old) am i (?:if|when|because|since) {born}", t)
    if m:
        if not (m["y1"] or m["yy1"]):  # "my birthday is 5 May"
            b = answers.a_date(m, 1, today)
            return "There is no such date." if not b else "Happy birthday!" if b == today else f"That is in {answers.days((b - today).days)}, on a {answers.calendar.day_name[b.weekday()]}."
        b = answers.a_date(m, 1, today)
        if not b or b > today:
            return "There is no such date." if not b else "That day is still to come."
        if m["q"] == "many days old":
            return f"That is {(today - b).days} days."
        def on(year):
            try:
                return b.replace(year=year)
            except ValueError:  # born on 29 February
                return datetime.date(year, 3, 1)
        years = today.year - b.year - (on(today.year) > today)
        left = (on(b.year + years + 1) - today).days
        you = not re.search(r"\bmy (?!birth|date|dob)\w+", t)  # or "my sister's birthday"
        if on(today.year) == today:
            return f"Happy birthday! You are {years} today." if you else f"That is today! They turn {years}."
        return f"You are {years} years old. You turn {years + 1} in {answers.days(left)}." if you else f"They are {years} years old, and turn {years + 1} in {answers.days(left)}."
    if m := re.fullmatch(r"i was born in ((?:19|20)\d\d)(?: so| then)? how old am i|how old am i if i was born in ((?:19|20)\d\d)", t):
        n = today.year - int(m[1] or m[2])
        return f"You turn {n} this year. Before the birthday it is {n - 1}." if n > 0 else None
    if m := re.fullmatch(r"how old (?:is|are|would|will) (?:someone|somebody|a person|people|a man|a woman|anyone) (?:who (?:is|was) )?born in (?P<y>(?:19|20)\d\d)(?: be)?(?: now| today)?", t):
        n = today.year - int(m["y"])
        return f"That is {n} years, or {n - 1} before the birthday." if n > 0 else None
    if re.fullmatch(r"(?:(?:do you know|tell mein|guess) )?(?:how old am i|how many days old am i|(?:when is |whens )?my (?:birthday|birth date|date of birth)|what is my age|meri umar kya hai|mera (?:birthday|janamdin)(?: kab hai)?)(?: now| today)?", t):
        return TELL_ME
    m = re.fullmatch(d, t)
    if m and (m["y1"] or m["yy1"]) and int(m["y1"] or m["yy1"]) < today.year:  # only "3 June 2001": most likely a date of birth
        return TELL_ME
    if BIRTH.search(t) and dated(t, answers) and not OTHER_USE.search(t):  # a date of birth does not go to the AI
        return "I did not get that date. Say, for example: my birthday is 3 June 2001."
    return None


# ---- Numbers ----
ROMAN = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))
ASK = r"(?:(?:what is|whats|tell me|calculate|find) )?(?:the )?"


def roman(n):
    out = ""
    for v, r in ROMAN:
        out, n = out + r * (n // v), n % v
    return out


def numbers(t):
    whole = lambda x: x.denominator == 1
    if (m := re.fullmatch(rf"{ASK}(?:square root|root|sqrt)(?: of)? ({N})", t)):
        n = number(m[1])
        r = math.sqrt(n)
        return f"The square root of {shown(n)} is {'' if r == int(r) or round(r, 2) ** 2 == n else 'about '}{shown(Fraction(r).limit_denominator(10 ** 9))}."
    if m := re.fullmatch(rf"{ASK}(?:({N}) (squared|cubed)|(square|cube) of ({N}))", t):
        n, k = number(m[1] or m[4]), 2 if (m[2] or m[3]).startswith("square") else 3
        return f"{shown(n)} {'squared' if k == 2 else 'cubed'} is {shown(n ** k)}."
    if m := re.fullmatch(rf"{ASK}({N}) (?:raised )?to (?:the )?(?:power (?:of )?)?({N})", t):
        if "power" not in t and "raised" not in t:
            return None
        n, k = number(m[1]), number(m[2])
        return f"{shown(n)} to the power of {shown(k)} is {shown(n ** int(k))}." if whole(k) and k <= 200 and n <= 10 ** 6 else None
    if m := re.fullmatch(rf"{ASK}(?:factorial (?:of )?(\d{{1,3}})|(\d{{1,3}}) factorial)", t):
        n = int(m[1] or m[2])
        return f"{n} factorial is {shown(Fraction(math.factorial(n)))}." if n <= 170 else "That number is too big for me."
    if m := re.fullmatch(rf"{ASK}cube root(?: of)? ({N})", t):
        n = number(m[1])
        r = round(float(n) ** (1 / 3), 6)
        return f"The cube root of {shown(n)} is {'' if Fraction(r) ** 3 == n else 'about '}{shown(Fraction(r).limit_denominator(10 ** 6))}."
    if m := re.fullmatch(r"is (\d{1,9}) (?:a )?prime(?: number)?(?: or not)?", t):
        n = int(m[1])
        d = next((d for d in range(2, math.isqrt(n) + 1) if n % d == 0), 0)
        return f"{n} is a prime number." if n > 1 and not d else f"{n} is not a prime number.{f' It is {d} times {n // d}.' if d else ''}"
    if m := re.fullmatch(r"is (\d+) (?:an? )?(?:even or odd|odd or even|(?:even|odd)(?: number)?)", t):
        return f"{m[1]} is {'odd' if int(m[1]) % 2 else 'even'}."
    if m := re.fullmatch(r"(?:what is |write |convert )?(?:the )?(?:(?:roman (?:numeral|numerals|number) (?:for|of) )(\d{1,4})|(\d{1,4}) (?:in|to|into) roman(?: numerals?| numbers?)?)", t):
        n = int(m[1] or m[2])
        return f"{n} in Roman numerals is {roman(n)}." if 0 < n < 4000 else "Roman numerals go from 1 to 3999."
    if m := re.fullmatch(r"what (?:is|number is|does) (?:the )?(?:roman numeral )?([mdclxvi]{2,})(?: mean| in numbers| as a number| stand for)?", t):
        r = m[1].upper()
        n = next((n for n in range(1, 4000) if roman(n) == r), 0) if r not in ("MI", "DI", "MIX", "MD", "CD", "DC", "MM", "CC", "MC", "DM", "LI") else 0  # those have other meanings
        return f"{r} is {n}." if n else None
    if m := re.fullmatch(rf"{ASK}(average|mean|sum|total)(?: of)? ({N}(?:(?: and | |, ?){N})+)|(add up|add together) ({N}(?:(?: and | |, ?){N}){{2,}})", t):
        x = [number(n) for n in re.findall(N, (m[2] or m[4]).replace(", ", " "))]
        mean = m[1] in ("average", "mean")
        them = ", ".join(shown(n) for n in x[:-1]) + f" and {shown(x[-1])}"  # said again, so that a wrongly heard number is noticed
        return f"The {'average' if mean else 'sum'} of {them} is {shown(sum(x) / len(x) if mean else sum(x))}."
    if m := re.fullmatch(rf"(?:which|what)(?: one| number)? is (?P<k>bigger|larger|greater|more|smaller|less) ({N}(?:/\d+)?) or ({N}(?:/\d+)?)", t):
        pair = [Fraction(x.replace(",", "")) if not x.endswith("/0") else None for x in (m[2], m[3])]
        if None in pair:
            return None
        if pair[0] == pair[1]:
            return "They are the same."
        small = m["k"] in ("smaller", "less")
        return f"{m[2] if (pair[0] < pair[1]) == small else m[3]} is {'smaller' if small else 'bigger'}."
    if m := re.fullmatch(rf"round(?: off)? ({N})(?: to (?P<n>\d|one|two|three|zero|the nearest whole number|the nearest integer)(?: decimals?| decimal places?| places?| digits?)?)?", t):
        k = m["n"] or "0"
        k = int(k) if k.isdigit() else {"one": 1, "two": 2, "three": 3}.get(k, 0)
        x = number(m[1])
        n = math.floor(x * 10 ** k + Fraction(1, 2))  # half goes up, as in school
        return f"{n}" if not k else f"{n // 10 ** k}.{n % 10 ** k:0{k}}"
    return None


def calendar_words(t, today, answers):
    if re.fullmatch(r"(?:what|which) week(?: number)?(?: of the year)?(?: is it| is this| are we in)?(?: now)?", t):
        y, w, _ = today.isocalendar()
        return f"It is week {w} of {y}."
    if re.fullmatch(r"is (?:it|this|this year|the current year) a leap year(?: this year)?", t):
        return f"{today.year} is {'' if answers.calendar.isleap(today.year) else 'not '}a leap year."
    if m := re.fullmatch(rf"(?:when is|whens) (?:the )?(?:next )?(?P<f>{'|'.join(sorted(answers.FEASTS, key=len, reverse=True))})(?: this year| next)?", t):
        day, month = answers.FEASTS[m["f"]]
        d = datetime.date(today.year, month, day)
        d = d if d >= today else d.replace(year=today.year + 1)
        return f"{answers.long(d)}, in {answers.days((d - today).days)}." if d > today else "That is today!"
    return None


def answer(t, now, answers):
    """The text to say, a command, or None."""
    today = now.date()
    return world(t) or until(t, now) or money(t) or age(t, today, answers) or numbers(t) or calendar_words(t, today, answers)
