"""Learns the names and titles the person uses, from what they watched on YouTube (in Brave) and heard in Spotify in the last month.

    python library.py            writes learned.json next to my-names.txt, in %LOCALAPPDATA%\\VoiceAssistant (not in OneDrive)
    python library.py --show     shows what is in it
    python library.py --forget   deletes it

Everything is read on this laptop, in the files Brave and Spotify keep there. They are only read, never changed, and nothing is
sent. From Brave only YouTube's pages are looked at. The list has names and titles: not when or how often something was played."""

import collections
import glob
import json
import os
import re
import sqlite3
import struct
import sys
import time
import urllib.parse

HOME = os.path.join(os.environ.get("LOCALAPPDATA", ""), "VoiceAssistant")
LEARNED = os.path.join(HOME, "learned.json")
BRAVE = os.path.join(os.environ.get("LOCALAPPDATA", ""), r"BraveSoftware\Brave-Browser\User Data")
SPOTIFY = [os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Packages\SpotifyAB.SpotifyMusic_*\LocalState\Spotify\Users\*-user"), os.path.join(os.environ.get("APPDATA", ""), r"Spotify\Users\*-user")]
DAYS = 31


# ---- Spotify: its list of played songs, and the titles from its own storage (LevelDB files, compressed with Snappy) ----
def number(b, i):
    n = shift = 0
    while True:
        x = b[i]
        i += 1
        n |= (x & 127) << shift
        shift += 7
        if x < 128:
            return n, i


def unpacked(b):
    _, i = number(b, 0)
    out = bytearray()
    while i < len(b):
        tag = b[i]
        i += 1
        kind = tag & 3
        if kind == 0:
            size = tag >> 2
            if size >= 60:
                more = size - 59
                size = int.from_bytes(b[i : i + more], "little")
                i += more
            out += b[i : i + size + 1]
            i += size + 1
            continue
        if kind == 1:
            size, back = ((tag >> 2) & 7) + 4, ((tag >> 5) << 8) | b[i]
            i += 1
        else:
            wide = 2 if kind == 2 else 4
            size, back = (tag >> 2) + 1, int.from_bytes(b[i : i + wide], "little")
            i += wide
        at = len(out) - back
        for k in range(size):
            out.append(out[at + k])
    return bytes(out)


def block(d, at, size):
    return unpacked(d[at : at + size]) if d[at + size] == 1 else d[at : at + size]


def entries(b):
    end, i, key = len(b) - 4 - 4 * struct.unpack("<I", b[-4:])[0], 0, b""
    while i < end:
        same, i = number(b, i)
        new, i = number(b, i)
        size, i = number(b, i)
        key = key[:same] + b[i : i + new]
        i += new
        yield key, b[i : i + size]
        i += size


def blocks(d):
    """(last key, place, size) of every block of one table file."""
    foot, i = d[-48:], 0
    for _ in range(2):
        _, i = number(foot, i)
    at, i = number(foot, i)
    size, i = number(foot, i)
    for key, v in entries(block(d, at, size)):
        a, j = number(v, 0)
        n, j = number(v, j)
        yield key[:-8], a, n


def fields(b):
    """The fields of one protobuf message. ValueError or IndexError when it is none."""
    i, out = 0, []
    while i < len(b):
        k, i = number(b, i)
        if k & 7 == 0:
            v, i = number(b, i)
        else:
            n, i = {1: (8, i), 5: (4, i)}.get(k & 7) or (number(b, i) if k & 7 == 2 else (-1, i))
            v = b[i : i + n]
            if n < 0 or len(v) != n or not k >> 3:
                raise ValueError
            i += n
        out.append((k >> 3, v))
    return out


def song(b, depth=0):
    """(title, singers) from a message with a song in it: 1 is its number of 16 bytes, 2 the title, 4 the singers."""
    try:
        parts = fields(b)
    except (ValueError, IndexError):
        return None
    d = collections.defaultdict(list)
    for k, v in parts:
        d[k].append(v)
    if d[1] and isinstance(d[1][0], bytes) and len(d[1][0]) == 16 and d[2] and d[4]:
        try:
            return d[2][0].decode(), [dict(fields(a))[2].decode() for a in d[4]]
        except (ValueError, IndexError, KeyError, AttributeError, TypeError):
            pass
    for _, v in parts:
        if depth < 5 and isinstance(v, bytes) and len(v) > 30 and (found := song(v, depth + 1)):
            return found
    return None


def from_spotify(since):
    """[(title, singers)] of the songs played since then."""
    songs = []
    for home in [x for p in SPOTIFY for x in glob.glob(p)]:
        want = []
        try:
            with open(os.path.join(home, "list_player_play_history"), "rb") as f:
                played = fields(f.read())
        except (OSError, ValueError, IndexError):
            continue
        for _, v in played:
            try:
                e = fields(v)
                when = next(fields(x)[0][1] for k, x in e if k == 4)
            except (ValueError, IndexError, StopIteration, TypeError):
                continue
            if when > since:
                want += [x.split(b":")[-1] for k, x in e if k in (1, 2) and isinstance(x, bytes) and x.startswith(b"spotify:track:")]
        want, got = list(dict.fromkeys(want)), {}
        for path in glob.glob(os.path.join(home, "primary.ldb", "*.ldb")):
            try:
                with open(path, "rb") as f:
                    d = f.read()
                before, first = b"", rb"!xmeta#cache#.{1,3}#\$spotify:track:"
                for last, at, size in blocks(d):
                    # A block can have a song when its number lies between the last keys of this block and of the one before.
                    m, n = re.match(first, last, re.S), re.match(first, before, re.S)
                    low = before[n.end() :] if m and n and m[0] == n[0] else b""
                    if m and any(low < w <= last[m.end() :][:22] or last[m.end() :].startswith(w) or before[len(m[0]) :].startswith(w) for w in want if w not in got):
                        for k, v in entries(block(d, at, size)):
                            i = k.find(b"$spotify:track:")
                            w = k[i + 15 : i + 37]
                            if i >= 0 and w in want and w not in got and (s := song(v)):
                                got[w] = s
                    before = last
            except (OSError, ValueError, IndexError, struct.error):
                continue
        songs += [got[w] for w in want if w in got]
    return songs


# ---- YouTube, in Brave's own history ----
def from_brave(since):
    """Titles of videos, what was searched for, and channels, since then."""
    videos, searches, channels = [], [], []
    for path in glob.glob(os.path.join(BRAVE, "*", "History")):
        try:
            db = sqlite3.connect("file:" + urllib.parse.quote(path.replace("\\", "/")) + "?mode=ro&immutable=1", uri=True)
            rows = db.execute("select url, title from urls where url like 'https://www.youtube.com/%' and last_visit_time > ?", (int((since + 11644473600) * 1e6),)).fetchall()
            db.close()
        except sqlite3.Error:
            continue
        for url, title in rows:
            u = urllib.parse.urlparse(url)
            title = re.sub(r"^\(\d+\) | - YouTube$", "", title or "").strip()
            if u.path in ("/watch",) or u.path.startswith("/shorts/"):
                videos.append(title)
            elif u.path == "/results":
                searches += urllib.parse.parse_qs(u.query).get("search_query", [])
            elif u.path.startswith("/@") and title not in ("", "YouTube"):
                channels.append(title)
    return videos, searches, channels


# ---- What is worth knowing ----
def plain_title(t):
    """ "Some Song - From ..." and "Some Song (feat. X)" as a person says them."""
    t = re.sub(r"\s*[(\[].*?[)\]]", "", t)
    return re.split(r" [-–|] ", t)[0].strip(" -–|")


def rare(word, pieces):
    """Whisper knows common words as one piece. Names and other difficult words come in two or more."""
    return len(word) > 3 and word.isalpha() and pieces(" " + word.lower()) > 1 and pieces(" " + word.capitalize()) > 1


SMALL = set("the a an and or of to in on at for with from by is are was were be how what why who when this that these those his her their your our my it vs not after before last live more most best every all".split())


def like(a, b):
    from difflib import SequenceMatcher

    return SequenceMatcher(None, a.lower(), b.lower(), autojunk=False).ratio()


def learn(pieces, days=DAYS):
    since = time.time() - days * 86400
    songs, (videos, searches, channels) = from_spotify(since), from_brave(since)
    items, seen = [], set()

    def add(name, kind, by=""):
        name = " ".join(re.sub(r"[^\w\s'’.&+$-]", " ", name).split()).strip(" -.+")
        if len(re.sub(r"\W", "", name)) > 2 and len(name) <= 60 and (kind, name.lower()) not in seen:
            seen.add((kind, name.lower()))
            items.append({"name": name, "kind": kind} | ({"by": by} if by else {}))

    for title, singers in songs:
        add(plain_title(title), "song", singers[0])
        for x in singers:
            add(x, "singer")
    for x in channels:
        add(x, "channel")
    # Words of the video titles: names of two words when they come more than once, and single difficult words.
    words = [re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.sub(r"['’]s\b", "", v, flags=re.I)) for v in videos]
    count = collections.Counter(w.lower() for ws in words for w in {w.lower(): w for w in ws}.values())
    pairs = collections.Counter((a.lower(), b.lower()) for ws in words for a, b in zip(ws, ws[1:]))
    for (a, b), n in pairs.items():
        if n > 1 and not {a, b} & SMALL and (rare(a, pieces) or rare(b, pieces)) and min(count[a], count[b]) <= 2 * n and len(a) > 2 and len(b) > 2:
            add(f"{a} {b}".title(), "name")
    # What the person looked for: "kai cenat". Whole when it is short, but not when it is only a known name that was misheard.
    known = [x["name"] for x in items]
    for x in searches:
        ws = re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", x.lower())
        if len(ws) < 3 and any(rare(w, pieces) for w in ws) and not any(y.lower() != " ".join(ws) and like(y, " ".join(ws)) > 0.6 for y in known):
            add(" ".join(ws).title(), "name")
    for w in count:
        # A spelling mistake of a more usual word is left out.
        if rare(w, pieces) and w.isascii() and not any(n > count[w] and like(w, x) > 0.85 for x, n in count.items()):
            add(w.capitalize(), "name")
    return items, {"songs": len(songs), "videos": len(videos), "searches": len(searches), "channels": len(channels)}


def famous(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "well-known.txt")):
    """The names in well-known.txt: "[kind]", then lines of names with commas between them."""
    out, kind = [], "name"
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("["):
                    kind = line.strip().strip("[]")
                elif not line.startswith("#") and kind == "sounds like":
                    for x in line.split(","):
                        name, _, heard = x.partition(" = ")
                        out.append({"name": name.strip(), "kind": kind, "heard": heard.strip(" *\n"), "only": "*" in heard})
                elif not line.startswith("#"):
                    out += [{"name": x.strip(), "kind": kind} for x in line.split(",") if x.strip()]
    except (OSError, ValueError):  # missing, or not text any more: then without the famous names
        return []
    return [x for x in out if x["name"]]


def load(path=LEARNED):
    try:
        with open(path, encoding="utf-8") as f:
            return [x for x in json.load(f)["names"] if isinstance(x.get("name"), str)]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


# ---- Using it ----
TAIL = re.compile(r"(?:['’]s)?(?: (?:most )?(?:latest|newest|recent|new) (?:video|videos|vlog|episode|song|songs)| videos?| songs?)$", re.I)
LEAD = re.compile(r"^(?:the |some |any |a )?(?:songs?|music|videos?|gaan[ae]|something|anything|tracks?|lyrics) (?:by|of|from|for|to) ", re.I)


HINDI = re.compile(r"[\u0900-\u097F]")


LETTERS = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ", "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h l".split()))
VOWELS = dict(zip("अआइईउऊऋएऐओऔऑऍ", "a a i i u u ri e ai o au o e".split()))
SIGNS = dict(zip("ािीुूृेैोौॉॅ", "a i i u u ri e ai o au o e".split()))


def roman(text):
    """Hindi letters as people write them with English ones: "कल" is "kal"."""
    out = []
    for word in re.sub("[\u093C\u200c\u200d]", "", text.lower().replace("\u095c", "र").replace("\u095d", "ढ").replace("ंह", "ंघ")).split():
        w = ""
        for i, c in enumerate(word):
            after = word[i + 1 : i + 2]
            if c in LETTERS:
                # The silent "a" after a letter is spoken, but not at the end of a word.
                w += LETTERS[c] + ("a" if after and (after in LETTERS or after in "ंँ") or len(word) == 1 else "")
            else:
                w += VOWELS.get(c) or SIGNS.get(c) or ("n" if c in "ंँ" else "" if "\u0900" <= c <= "\u097f" else c)
        out.append(w)
    return " ".join(out)


def loose(key):
    """One spelling for the many ways to write Hindi with English letters: "achhe" and "acche", "Chaudhvin" and "chodhvi"."""
    for a, b in (("aa", "a"), ("ee", "i"), ("oo", "u"), ("ou", "au"), ("chh", "ch"), ("ph", "f"), ("bh", "b"), ("dh", "d"), ("gh", "g"), ("jh", "j"), ("kh", "k"), ("th", "t"), ("sh", "s"), ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks"),
                 ("ck", "k"), ("ai", "e"), ("ay", "e"), ("ey", "e"), ("ae", "e"), ("au", "o"), ("y", "i")):
        key = key.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", key)


class Library:
    """The learned names. `better` finds the one that was meant, when Whisper wrote something that only sounds like it."""

    def __init__(self, items, own=(), more=(), usual=None):
        import grammar

        self.grammar, self.items, self.heard, self.usual = grammar, [], {}, usual
        seen = set()
        items = list(items)
        for x in [{"name": n, "kind": "own"} for n in own] + items + [{"name": x["by"], "kind": "singer"} for x in items if x.get("by")] + [x for x in more if "heard" not in x]:
            key = self.key(x["name"])
            # "Tanmay Bhat" is not wanted when the person wrote "Tanmay Bhatt" in my-names.txt.
            if len(key) > 2 and key not in seen and not any(o["kind"] == "own" and like(o["key"], key) > 0.9 for o in self.items):
                seen.add(key)
                self.items.append({**x, "key": key, "sound": grammar.sounds(key), "loose": loose(key), "bones": bones(x["name"])})

        mine = {self.key(x["name"]) for x in [{"name": n} for n in own] + items + [{"name": x["by"]} for x in items if x.get("by")]}
        for x in more:
            if "heard" in x:
                self.heard.setdefault(self.key(x["heard"]), (x["name"], x["only"], not x["only"] or self.key(x["name"]) in mine))

    def key(self, text):
        if re.search("[a-z]", text, re.I):
            text = text.replace("\u0928", "n")  # some titles write one Hindi letter for the look of it
        return "".join(self.grammar.Phrase(text).folded)

    def known(self, text):
        key = self.key(text)
        return next((x for x in self.items if x["key"] == key), None)

    def near(self, text, most=12):
        """[(likeness from 0 to 1, item)] of the names that look and sound most like it."""
        from difflib import SequenceMatcher

        hindi = bool(HINDI.search(text))
        key = self.key(roman(text) if hindi else text)
        sound, spelled, out = self.grammar.sounds(key), loose(key), []
        for x in self.items:
            heard = SequenceMatcher(None, sound, x["sound"], autojunk=False).ratio()
            written = SequenceMatcher(None, spelled, x["loose"], autojunk=False) if hindi else SequenceMatcher(None, key, x["key"], autojunk=False)
            out.append(((heard + written.ratio()) / 2, x))
        return sorted(out, key=lambda x: -x[0])[:most]

    def somebody(self, sentence, said):
        """True where a singer or a channel must be meant: "songs by Akin", "Chunky's latest video"."""
        who = re.escape(said)
        return re.search(rf"\b(?:by|songs? of|music of) {who}(?!\w)|\b{who}(?:'s)? (?:songs?|music|k[ei] gaan(?:e|ye)|ka gaana|के गाने|का गाना)\b|\b{who}'s (?:latest|newest|new|recent|last) ", sentence, re.I) is not None

    def ordinary(self, said):
        """True for one usual English word, such as "photography": it is not the song "Photograph"."""
        return bool(self.usual) and re.fullmatch("[a-z]{4,}", said.lower()) is not None and self.usual(said.lower())

    def better(self, sentence, said, fit, sure=0.0):
        """The learned name to put in for `said`, or None. `fit(sentences)` tells how well each one fits the sound (logarithms),
        `sure` how sure Whisper was, from 0 down. It is sure of ordinary titles (above -0.22), but not of Hindi ones it does not know.
        Measured with 266 spoken names and 206 other titles: see test_library.py."""
        if len(self.key(said)) < 2 or self.known(said) or sentence.count(said) != 1:
            return None
        name, plain, listens = self.heard.get(self.key(said), (None, False, False))  # "the weekend" is The Weeknd
        # An ordinary word ("freedom", "David") only where a singer is meant: "something by freedom", "David songs".
        if name and listens and (not plain or self.somebody(sentence, said)):
            return name
        if plain:
            return None  # "videos of gorillas" are not by Gorillaz
        if self.ordinary(said) and not self.somebody(sentence, said):
            return None
        words = set(self.grammar.Phrase(said).folded)
        near = self.near(said)
        frame = bones(said)
        if len(frame) >= 3 and (alike := [x for x in self.items if x["bones"] == frame]):
            # Five are enough: of 370,000 random pairs of words 0.06% have the consonants of a name, and single usual words such as
            # "banking" are out already. With fewer the sound decides: "Mehdi Hassan" is also "meditation".
            if len(frame) >= 5 and len({x["key"] for x in alike}) == 1:
                return alike[0]["name"]
            hint = 0.72
            near = sorted([(max(s, hint), x) if x["bones"] == frame else (s, x) for s, x in near] + [(hint, x) for x in alike if all(x is not y for _, y in near)], key=lambda p: -p[0])
        near = [(s, x) for s, x in near if s >= 0.6 and not words < set(self.grammar.Phrase(x["name"]).folded)]  # "Perfect" is not "Perfect Day"
        # Nor is "sunflower oil" the song "Sunflower": no word may get lost.
        near = [(s, x) for s, x in near if (len(words) <= len(x["name"].split()) or len(x["key"]) >= 0.75 * len(self.key(roman(said)))) and not (set(self.grammar.Phrase(x["name"]).folded) < words and len(x["name"].split()) < len(said.split()))]
        if HINDI.search(said):  # written with other letters, so only how it is spelled can tell
            lead = near[0][0] - near[1][0] if len(near) > 1 else 1
            return near[0][1]["name"] if near and (near[0][0] >= 0.94 or len(near[0][1]["loose"]) > 6 and (near[0][0] >= 0.88 or near[0][0] >= 0.8 and lead >= 0.065)) else None
        if not near or not fit:
            return None
        (s, x), lead = near[0], near[0][0] - (near[1][0] if len(near) > 1 else 0.6)
        if s >= 0.92 and lead >= 0.15 or sure < -0.22 and s >= 0.74 and lead >= 0.05 and len(x["key"]) >= 7:
            return x["name"]
        base, *each = fit([sentence] + [sentence.replace(said, x["name"]) for _, x in near])
        gain, name = max((f - base + 4 * (s - 0.6) * len(x["key"]), x["name"]) for f, (s, x) in zip(each, near))
        # A name that the person wrote down is more likely.
        return name if gain >= (-12 if self.known(name)["kind"] == "own" else -3) else None

    def whole(self, sentence, said):
        """The known title around `said` in the sentence, when a small word of it was left out: "Moon" in "play Moon Song"."""
        words = [w.strip(".,!?\"") for w in sentence.split()]
        part = said.split()
        at = next((i for i in range(len(words) - len(part) + 1) if [w.lower() for w in words[i : i + len(part)]] == [w.lower() for w in part]), None)
        if at is None and part:  # the last word was cut inside: "KR$" of "KR$NA"
            at = next((i for i in range(len(words) - len(part) + 1) if " ".join(words[i : i + len(part)]).lower().startswith(said.lower())), None)
        if at is None or not part:
            return None
        for more in ((0, 2), (0, 1), (1, 1), (1, 0), (0, 0)):
            a, b = at - more[0], at + len(part) + more[1]
            if a > 0 and b <= len(words) and (x := self.known(" ".join(words[a:b]))) and x["key"] != self.key(said):
                return " ".join(words[a:b])
        return None

    def same(self, a, b):
        """True when these two could be the same name, said once and written twice."""
        return next((s for s, x in self.near(a, len(self.items)) if x["key"] == self.key(b)), 0) >= 0.6


def bones(text):
    """The consonants as they sound, without vowels and spaces: "Mon Mary John" and "Maan Meri Jaan" are both m n m r j n."""
    t = re.sub(r"[^a-z]", "", text.lower())
    for a, b in ((r"tio", "so"), (r"ch", "C"), (r"sh", "s"), (r"([kgpbtdj])h", r"\1"), (r"x", "ks"), (r"q", "k"), (r"z", "s"), (r"w", "v"), (r"c(?=[eiy])", "s"), (r"c", "k"), (r"g(?=e(?!t))", "j"), (r"[aeiouyh]", ""), (r"d", "t"), (r"(.)\1+", r"\1")):
        t = re.sub(a, b, t)
    return t


def usual_words(path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "gpu", "large-v3-turbo", "tokenizer.json")):
    """Tells whether a word is a usual one: then the speech model has it as one piece."""
    try:
        import tokenizers

        t = tokenizers.Tokenizer.from_file(path)
        return lambda word: t.token_to_id("\u0120" + word) is not None
    except Exception:  # without the large model there is no second listening either
        return None


def middle(query):
    """The name in what was asked for: "songs by X", "X's latest video"."""
    return TAIL.sub("", LEAD.sub("", query)).strip()


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--forget" in sys.argv:
        if os.path.exists(LEARNED):
            os.remove(LEARNED)
        print("Forgotten.")
        return
    if "--show" not in sys.argv:
        import tokenizers

        here = os.path.dirname(os.path.abspath(__file__))
        t = tokenizers.Tokenizer.from_file(os.path.join(here, "gpu", "large-v3-turbo", "tokenizer.json"))
        names, count = learn(lambda w: len(t.encode(w, add_special_tokens=False).ids))
        if not names:
            print("Nothing was found: no YouTube in Brave and no Spotify in the last month. The old list stays.")
            return
        # Nothing from one of the two (not installed, or its files have changed): what was learned from it before stays.
        for source, empty, kinds in (("Spotify", not count["songs"], ("song", "singer")), ("YouTube in Brave", not (count["videos"] or count["searches"] or count["channels"]), ("channel", "name"))):
            if empty and (kept := [x for x in load(LEARNED) if x.get("kind") in kinds]):
                names += kept
                print(f"Nothing new from {source}, so the {len(kept)} names from before stay.")
        os.makedirs(HOME, exist_ok=True)
        with open(LEARNED + ".new", "w", encoding="utf-8") as f:
            json.dump({"names": names}, f, ensure_ascii=False, indent=0)
        os.replace(LEARNED + ".new", LEARNED)  # in one step, so that there is never half a list
        print("Looked at " + ", ".join(f"{n} {k}" for k, n in count.items()) + f" of the last {DAYS} days. Nothing left this laptop.")
    known = load()
    for kind in ("song", "singer", "channel", "name"):
        print(f"\n{kind}s: " + ", ".join(x["name"] for x in known if x["kind"] == kind))


if __name__ == "__main__":
    main()
