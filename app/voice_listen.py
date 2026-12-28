"""Listens to the microphone and prints one JSON command per line for assistant.ps1.

It answers to one voice (speaker.py), and only when it is called by its name (grammar.NAME). Speech is recognized
on this computer with Whisper. Audio stays in memory: it is never saved or sent. Messages for the person go to
stderr, commands to stdout (see CONTRACT.md)."""

import argparse
import collections
import contextlib
import difflib
import json
import math
import os
import queue
import re
import sys
import time
import wave
import zlib

import numpy as np

import grammar
import library
import message
import speaker

RATE = 16000
QUIET = 0.8  # seconds of silence that end a phrase
MARGIN = 0.4  # seconds of sound kept before and after the speech
NEAR = 10  # decibels: sound this much quieter than the person's own voice comes from farther away and is ignored
FAR = 16  # decibels: in a quiet room the person may be this much softer than when they taught it
ABOVE = 8  # decibels above the sound of the room (a song, a fan) that count as somebody near
HOLD = 0.3  # seconds around loud sound that still count, so soft ends of words are kept
PAUSES = 8  # decibels between a song and its softer moments; more than that is somebody talking
ROOM = 100  # tenths of a second that tell how loud the room is
STEP = RATE // 50  # loudness is measured every 20 ms
GUEST = 6  # seconds before other people get the same answer again
SURELY_OTHER = -0.2  # below this it is clearly somebody else (speaker.py), when they spoke for a second or more
FOLLOW = 8  # seconds after a command in which harmless ones need no name (helpers.follow_up)
CALL = 8  # seconds to go on speaking after the name alone
ANSWER = 30  # seconds after a task in which "yes do it" or "no" needs no name
MULTILINGUAL, ENGLISH_ONLY = "small", "small.en"
# A much larger model that needs an NVIDIA graphics card. Without this folder the small ones are used.
GPU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gpu")

# Commands Whisper should expect. With these, and the name before each, it writes "Jupiter" and "Brave" correctly in
# many accents; without them it often misspells the name. It can also "hear" these in unclear sound, so
# commands that would hurt when made up (yes, no, delete) are left out on purpose, and Listener.sure checks the rest.
EXAMPLES = (
    "open notepad and write hello world", "open Chrome", "open Brave", "open Word", "write good morning", "new line",
    "select all", "save the file", "close calculator", "work out 5 plus 6 in calculator", "stop listening",
)
HINGLISH = ("notepad kholo aur hello world likho", "Brave kholo", "save kar do")
# Names the person uses often, one per line. Next to the voice and the log, so not in OneDrive.
MY_NAMES = os.path.join(os.path.dirname(speaker.MY_VOICE), "my-names.txt")
SETTINGS = os.path.join(os.path.dirname(speaker.MY_VOICE), "settings.json")  # written by helper.ps1
MY_ROUTINES = os.path.join(os.path.dirname(speaker.MY_VOICE), "my-routines.txt")
# Read aloud to learn the person's voice, each after the name.
SENTENCES = (
    "open notepad and write good morning", "close the calculator", "open Brave and search for cats",
    "work out 12 times 7 in calculator", "yes do it", "save the file and stop listening",
)

READY = f"""READY. Call me "{grammar.NAME}" first, every time. For example:
  "{grammar.NAME}, open Brave"      "{grammar.NAME}, close calculator"      "{grammar.NAME}, calculator kholo"
  "{grammar.NAME}, open notepad and write hello world"      "{grammar.NAME}, new line"      "{grammar.NAME}, save the file"
  "{grammar.NAME}, work out 12 times 7 in calculator"       to end: "{grammar.NAME}, stop listening\""""


def say(text):
    print(text, file=sys.stderr, flush=True)


def louder(audio):
    """Bring a quiet microphone up to a normal level, by 40 times at most."""
    peak = float(np.abs(audio).max()) if len(audio) else 0.0
    return audio * min(40.0, 0.7 / peak) if peak > 0 else audio


def loudness(audio):
    """Decibels for every 20 ms: the middle value of the 100 ms around it, so a click or key press does not count."""
    n = len(audio) // STEP
    if not n:
        return np.zeros(0)
    power = (audio[: n * STEP].reshape(n, STEP).astype(np.float64) ** 2).mean(axis=1)
    around = np.lib.stride_tricks.sliding_window_view(np.pad(power, 2, mode="edge"), 5)
    return 10 * np.log10(np.median(around, axis=1) + 1e-12)


def voice_level(audio, spoken=1.0):
    """How loud the speech in this phrase is: the middle of its loudest second, or less when less was spoken."""
    return float(np.median(np.sort(loudness(audio))[-max(5, min(50, int(50 * spoken))) :]))


def nearby(audio, floor):
    """The same sound, silent wherever it is quieter than the floor. A floor of None keeps everything."""
    if floor is None or len(audio) < STEP:
        return audio
    loud, hold = loudness(audio) >= floor, int(HOLD * RATE / STEP)
    keep = np.convolve(loud, np.ones(2 * hold + 1))[hold : hold + len(loud)] > 0.5
    keep = np.repeat(keep, STEP)
    return audio * np.concatenate([keep, np.full(len(audio) - len(keep), keep[-1])])


class Phrase:
    def __init__(self, audio, ended, spoken, waited, began=None, speech=None):
        self.audio = audio
        self.speech = audio if speech is None else speech  # the same without the pauses
        self.began = ended - spoken if began is None else began
        self.ended = ended  # Unix time when the person stopped speaking
        self.spoken = spoken  # seconds of speech in it
        self.waited = waited  # seconds of silence before the phrase was taken as finished
        self.room = 0.0  # how loud the room was, in decibels


def room_level(tenths):
    """How loud the room is. A song goes on without a break; when somebody only talks, the short pauses are quiet."""
    usual, pauses = np.percentile(tenths, (60, 20))
    return float(min(usual, pauses + PAUSES))


def moving_floor(own, room):
    """The quietest sound to listen to right now, from the person's level and what the room sounds like (in decibels).
    Over a song it goes up: otherwise the singer's voice never lets a phrase end. In a quiet room it goes down."""
    return float(np.clip(room + ABOVE, own - FAR, own - 4))


class Segmenter:
    """Cuts the incoming sound into spoken phrases with Whisper's voice detector."""

    def __init__(self, floor=None, own=None):
        from faster_whisper.vad import VadOptions, get_speech_timestamps

        self._find = get_speech_timestamps
        # No padding here, so the end of the speech is exact.
        self._options = VadOptions(threshold=0.4, min_speech_duration_ms=120, min_silence_duration_ms=500, speech_pad_ms=0)
        self.buffer = np.zeros(0, np.float32)
        self.floor = floor  # in decibels; quieter sound is ignored
        self.own = own  # how loud the person is. With it the floor follows the sound of the room
        self.room = collections.deque(maxlen=ROOM)  # how loud every tenth of a second was
        self._new = 0
        self.soft = None  # the last phrase that was too soft
        self.hearing = False  # somebody speaks right now

    def feed(self, chunk, now):
        """Add sound whose last sample was recorded at the Unix time now."""
        self.buffer = np.concatenate([self.buffer, chunk])
        self._new += len(chunk)
        if self.own is not None:
            self.room.append(float(np.median(loudness(chunk))) if len(chunk) >= STEP else -120.0)
            self.floor = moving_floor(self.own, room_level(self.room))
        if self._new < RATE * 0.2:
            return None
        self._new = 0
        found = self._find(louder(nearby(self.buffer, self.floor)), self._options)
        self.hearing = bool(found)
        if not found:
            self.buffer = self.buffer[-RATE:]  # keep the start of a word that is only beginning
            return None
        waited = (len(self.buffer) - found[-1]["end"]) / RATE
        if waited < QUIET and len(self.buffer) < RATE * 20:
            return None
        self.hearing = False
        start = max(0, found[0]["start"] - int(RATE * MARGIN))
        end = found[-1]["end"] + int(RATE * MARGIN)
        speech = np.concatenate([self.buffer[f["start"] : f["end"]] for f in found])
        spoken, began = len(speech) / RATE, now - (len(self.buffer) - found[0]["start"]) / RATE
        phrase = Phrase(self.buffer[start:end], now - waited, spoken, waited, began, speech)
        self.buffer = np.zeros(0, np.float32)
        phrase.room = room_level(self.room) if self.room else 0.0
        # The loudest moments of a person farther away can pass the first check, but not their speech as a whole.
        if self.floor is not None and voice_level(phrase.audio, spoken) < self.floor:
            self.soft = phrase
            return None
        return phrase


def on_graphics_card(language="auto", own=()):
    """A recognizer with the large model on the graphics card, or None when that is not possible here."""
    import ctypes
    import glob

    folder = os.path.join(GPU, "large-v3-turbo")
    if not os.path.isfile(os.path.join(folder, "model.bin")):
        return None
    try:
        for library in ("cublasLt64_12.dll", "cublas64_12.dll"):
            for path in glob.glob(os.path.join(GPU, "libs", "nvidia", "*", "bin", library)):
                ctypes.WinDLL(path)
        return Recognizer(folder, language, device="cuda", own=own)
    except Exception as exc:
        say(f"The graphics card cannot be used ({type(exc).__name__}: {str(exc)[:120]}). Using the smaller speech model.")
        return None


class Recognizer:
    def __init__(self, name, language="auto", device="cpu", own=()):
        from faster_whisper import WhisperModel

        if device == "cuda":
            self.model = WhisperModel(name, device="cuda", compute_type="int8_float16", local_files_only=True)
        else:
            try:
                self.model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True)
            except Exception:
                say("Downloading the speech model once (about 500 MB)...")
                self.model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=6)
        # Whisper normally looks at 30 seconds of sound. For the small models 10 are enough for a command and take half
        # the time. The large model repeats itself with less than 30 ("New line. New line.").
        self.shortest = 3000 if device == "cuda" else 1000
        self.many = self.model.model.is_multilingual
        self.language = language if self.many else "en"
        expected = EXAMPLES + HINGLISH if self.many else EXAMPLES
        # The large model gets no names in the hint: it then "hears" them in other titles too. See Listener.meant.
        self.quick = device == "cuda"
        if own and not self.quick:  # few: Whisper reads at most about 220 pieces of a hint
            expected += ("play " + ", ".join(own[:12]),)
        self.named = " ".join(f"{grammar.NAME}, {x}." for x in expected)
        self.plain = " ".join(f"{x[0].upper()}{x[1:]}." for x in expected)  # for what follows the name alone
        self.listen(np.zeros(RATE, np.float32))  # the first call is slow; take it now
        self.read("")

    def listen(self, audio):
        """Take in one phrase and choose its language, English or Hindi."""
        from faster_whisper.audio import pad_or_trim

        frames = min(3000, max(self.shortest, 100 * math.ceil(len(audio) / RATE + 2)))
        self.sound = self.model.encode(pad_or_trim(self.model.feature_extractor(louder(audio)), frames))
        self.most = 40 + int(15 * len(audio) / RATE)  # word pieces that fit in this much speech
        self.chosen = self.language
        if self.language == "auto":
            chance = dict(self.model.model.detect_language(self.sound)[0])
            # Spoken Hindi and Urdu are nearly the same, so Whisper's "Urdu" counts as Hindi.
            hindi = chance.get("<|hi|>", 0) + chance.get("<|ur|>", 0)
            self.chosen = "hi" if hindi > chance.get("<|en|>", 0) else "en"

    def read(self, hint):
        """(words, how sure from 0 down, chance that nobody spoke) for the phrase from listen()."""
        from faster_whisper.tokenizer import Tokenizer

        t = Tokenizer(self.model.hf_tokenizer, self.many, task="transcribe", language=self.chosen)
        prompt = self.model.get_prompt(t, t.encode(" " + hint) if hint else [], without_timestamps=True)
        result = self.model.model.generate(
            self.sound, [prompt], beam_size=5, max_length=min(448, len(prompt) + self.most),
            return_scores=True, return_no_speech_prob=True,
        )[0]
        ids = result.sequences_ids[0]
        return t.decode(ids).strip(), result.scores[0] * len(ids) / (len(ids) + 1), result.no_speech_prob


    def fit(self, sentences):
        """How well each sentence fits the sound from listen(), without any hint: the higher the better."""
        from faster_whisper.tokenizer import Tokenizer

        t = Tokenizer(self.model.hf_tokenizer, self.many, task="transcribe", language=self.chosen)
        out = []
        for x in sentences:
            fits = self.model.model.align(self.sound, t.sot_sequence, [t.encode(" " + x)], [self.shortest], median_filter_width=7)[0]
            out.append(float(np.log(np.maximum(1e-9, np.array(fits.text_token_probs))).sum()))
        return out


class Listener:
    def __init__(self, recognizer, names, spare=None, person=None, running=lambda: False, own=(), learned=(), brain=False, why=False, talk=lambda: (0.0, 0.0, False, False), follow=lambda: False, guests=lambda: False, strict=lambda: False):
        self.library = library.Library(learned, own, library.famous() if learned or own else (), library.usual_words() if learned or own else None)  # names and titles the person uses (library.py)
        self.recognizer = recognizer
        self.why = why  # tell assistant.ps1 what was heard and not done, for the log (never the words)
        self.brain = brain  # whether brain.ps1 is there to ask
        self.names = names
        self.own = own  # names the person uses often
        self.spare = spare  # makes another recognizer, for when the graphics card fails later
        self.person = person  # the only one to listen to (speaker.Person). None: anybody
        self.running = running  # tells whether the engine is using the computer right now
        self.talk = talk  # when Jupiter itself spoke last (began, ended), whether an alarm rings, and whether a question of Jupiter is open
        self.follow = follow  # whether the person wants to go on without the name
        self.followed = -math.inf  # when the last command ended
        self.chatted = None  # the phrase after which Jupiter asked something in a conversation
        self.strict = strict  # whether only questions and orders may go to the AI
        self.guests = guests  # whether other people get an answer
        self.guested = -math.inf, ""  # when, and with what
        self.orders = None  # simple Hindi orders and what they do, once they are needed
        self.called = None  # the phrase that was only the name, until the next one comes
        self.asked = -math.inf  # when a task was heard, which the person then has to agree to
        self.ignored = {}  # what was left out since the last status line, and how often

    def whose(self, phrase, called):
        """Above 0: the person's voice. A little below: perhaps. Below -DOUBT: somebody else."""
        if not self.person:
            return 1.0
        margin = self.person.margin(phrase.speech)
        if called:  # together with the name there is more to compare, but this part must fit too
            together = np.concatenate([called.speech, phrase.speech])
            margin = min(margin + speaker.DOUBT, self.person.margin(together))
        return margin

    def fits(self, better, text):
        """False when the changed sentence clearly does not fit the sound: "Stephen King" is not "Sidemen King"."""
        if not getattr(self.recognizer, "quick", False):
            return True
        old, new = self.recognizer.fit([text, better])
        return new - old > -12

    def meant(self, command, text, called, score):
        """(command, text) with the learned name in it, when something was asked for that only sounds like it."""
        query = library.middle(command.get("query") or "")
        if not self.library.items or not query:
            return command, text
        fit = self.recognizer.fit if getattr(self.recognizer, "quick", False) else None
        if command.get("app") == "spotify" and not self.library.known(query) and (m := re.fullmatch(r"(.+?) (?:ka|ki|ke|\u0915\u093e|\u0915\u0940|\u0915\u0947) (?:(?:gaana|gana|song|\u0917\u093e\u0928\u093e) )?(.+)", query, re.I)):
            # "Ed Sheeran ka Perfect". Only for a singer it knows: "Dil Ka Rishta" is one title.
            singer = m[1] if self.library.known(m[1]) else self.library.better(text, m[1], fit, score)
            better = text.replace(query, f"{self.library.better(text, m[2], fit, score) or m[2]} by {singer}")
            if singer and self.library.known(singer)["kind"] == "singer" and (again := grammar.command(better, self.names, called)) and again["action"] == command["action"]:
                command, text = again, better
                query = library.middle(command.get("query") or "")
        if title := self.library.whole(text, query):
            command = {**command, "query": command["query"].replace(query, title, 1)}
            query = title
        if re.match(r"some .", query, re.I) and not self.library.known(query):  # "some Drake", but not the song "Some Nights"
            query = query[5:]
            command = {**command, "query": query}
        parts = re.split(r" by (?!.* by )", query, flags=re.I)
        for said in [query] + (parts[::-1] if len(parts) == 2 and not self.library.known(query) else []):  # "Step By Step", or "Red by Seedhe Maut": the singer, then the title
            name = self.library.better(text, said, fit, score)
            if name and (said.lower().count(" by ") == name.lower().count(" by ") or len(parts) == 1):
                again = grammar.command(text.replace(said, name), self.names, called)
                if again and again["action"] == command["action"] and name in (again.get("query") or ""):
                    command, text = again, text.replace(said, name)
                    if said == query:
                        break
        if re.match(r"some .", command["query"] or "", re.I) and not self.library.known(command["query"]):
            command = {**command, "query": command["query"][5:]}
        title, by, singer = (command["query"] or "").rpartition(" by ")
        song = self.library.known(title) if by else None
        if song and song.get("by") and len(singer) > 3 and not self.library.known(singer) and self.library.same(singer, song["by"]):
            text = text.replace(singer, song["by"])
            command = grammar.command(text, self.names, called) or command
        known = self.library.known(command["query"])
        if known and known.get("by") and command.get("app") == "spotify":
            # "Time": the one by the singer the person listens to. The AI reads the task, so it has to be in there too.
            task = (command.get("task") or "").replace(command["query"], f"{command['query']} by {known['by']}", 1)
            command = {**command, "query": f"{command['query']} {known['by']}"} | ({"task": task} if task else {})
        return command, text

    def ignore(self, what):
        self.ignored[what] = self.ignored.get(what, 0) + 1

    def missed(self, why, phrase, margin=0.0):
        """For the log: the reason, the length and how loud it was. No words, no sound and nothing about the voice itself."""
        if self.why:
            print(json.dumps({"action": "missed", "why": why, "seconds": round(phrase.spoken, 1), "margin": round(max(-0.3, margin), 2),
                              "level": round(voice_level(phrase.audio, phrase.spoken)), "room": round(phrase.room), "at": round(phrase.ended, 3)}), flush=True)

    def status(self):
        """What was left out since the last time, in words."""
        parts, self.ignored = [f"{n} {what}" for what, n in self.ignored.items()], {}
        return f"  (left out: {', '.join(parts)})" if parts else ""

    def noise(self, text, score, silent, spoken):
        """True when the words were probably made up from sound that is not speech."""
        raw = text.encode()
        repeats = len(raw) / len(zlib.compress(raw)) if raw else 0
        return silent > 0.5 or score < -1.0 or repeats > 2.4 or len(text.split()) > 3 + 6 * spoken

    def sure(self, command, text, score):
        """A second look without the hint, for unclear speech and for every yes. Humming can look like the name."""
        if command["action"] == "yes":
            again, second, _ = self.recognizer.read("")
            return min(score, second) > -0.7 and grammar.agrees(again)
        if score > -0.25 or command["action"] == "no":
            return True
        again, _, _ = self.recognizer.read("")  # it often misspells the name, so that may differ
        return grammar.alike(text, again) or grammar.alike(grammar.without_name(text), again)

    def which_app(self, command, heard, text, score, called):
        """(command, heard, text, score) after a second reading that also knows WhatsApp, when no app was clear, or Word was: the hint has
        "open Word" in it, and "WhatsApp" with a Hindi accent then became "Word". In the hint for everything it made other sentences worse."""
        r = self.recognizer
        if not getattr(r, "quick", False) or not command or command.get("then") or not (
                command["action"] in ("unknown_app", "unclear") or command["action"] == "task" and re.search(r"(?i)\b(?:kholo|khol do)\W*$", text) or command["action"] == "open" and command.get("app") == "word" and not command.get("query")):
            return command, heard, text, score
        words, second, _ = r.read(r.plain + " Open WhatsApp. Close WhatsApp. WhatsApp kholo. Word kholo." if called else " ".join([r.named, *(f"{grammar.NAME}, {x}." for x in ("open WhatsApp", "close WhatsApp", "WhatsApp kholo", "Word kholo"))]))
        words = " ".join(words.split())
        again = grammar.command(words, self.names, called)
        if again and again["action"] in ("open", "close") and (again.get("app") == "whatsapp" or again.get("app") == "word" and command["action"] == "unknown_app") and not again.get("query") and not again.get("then") and second > -0.7:
            if command.get("app") == "word":  # it was clear: only when WhatsApp fits the sound better
                name = "" if called else f"{grammar.NAME}, "
                word, whatsapp = r.fit([f"{name}open Word.", f"{name}open WhatsApp."])
                if whatsapp <= word:
                    return command, heard, text, score
            return again, words, words, second
        return command, heard, text, score

    def in_hindi(self, command, heard, text, score, called, spoken):
        """(command, heard, text, score, private) after a second reading, for spoken Hindi of which the first one made nothing clear.
        The hint is in English, and bends Hindi towards it ("gaana roko" to "goana, rock do"). The name has to be in the first reading."""
        same = command, heard, text, score, False
        r = self.recognizer
        if getattr(r, "chosen", "") != "hi" or not getattr(r, "quick", False) or not (called or grammar.name_end(grammar.Phrase(text))):
            return same
        steps = [command, *command.get("then", [])] if command else []
        if any(s["action"] in ("write", "openwrite", "edit", "yes", "no", "stop", "called", "chat") or str(s.get("app")).startswith("whatsapp") for s in steps):
            return same
        if not grammar.for_brain(command, text, called)[0] and not grammar.vague(command):
            return same  # private: it stays so
        twice = len(re.findall(r"(?i)jupiter|\u091c\u0942\u092a\u093f\u091f\u0930", heard)) > 1 and not any(s.get("query") for s in steps)  # a clear title stays
        if not (grammar.vague(command) or twice or not self.sure(command, heard, score)):
            return same
        words, second, silent = r.read("")
        words = " ".join(words.split())
        if not re.search(r"\w", words) or self.noise(words, second, silent, spoken) or second < -0.7:
            return same
        if not called and not grammar.name_end(grammar.Phrase(words)):  # without a hint it often misspells the name
            first, _, rest = words.partition(" ")
            if not rest or not grammar.like_name(first):
                return same
            words = f"{grammar.NAME}, {rest}"
        again = grammar.command(words, self.names, called)
        if again and not grammar.vague(again) and again["action"] not in ("yes", "no", "stop", "called", "write", "openwrite", "edit") and not str(again.get("app")).startswith("whatsapp"):
            return again, words, words, second, False
        if not grammar.for_brain(again, words, called)[0] and not (again and again["action"] == "timer"):
            return command, heard, text, score, True  # private in one of the two: nothing goes out
        if order := self.nearest_order(text, words, called):
            return grammar.command(order, self.names, called), order, order, 0.0, False
        return command, heard, text, score, bool(again and again["action"] == "timer")

    def nearest_order(self, text, words, called):
        """The simple order that this sound is, or None: "gana rop do" is "gaana rok do". Only when it fits the sound nearly as well as
        what was read, much better than every other order, and is written alike. Measured with 173 Hindi sentences in room noise."""
        key = lambda s: "".join(grammar.Phrase(grammar.helpers.hindi.latin(grammar.without_name(s))).canon)
        if self.orders is None:
            self.orders = {x: (key(x), json.dumps({k: v for k, v in (grammar.command(f"{grammar.NAME}, {x}", self.names) or {}).items() if k not in ("task", "said")}, sort_keys=True)) for x in grammar.helpers.hindi.ORDERS}
        read = [key(text), key(words)]
        like = {x: max(difflib.SequenceMatcher(None, k, r, autojunk=False).ratio() for r in read) for x, (k, _) in self.orders.items()}
        near = sorted(like, key=like.get, reverse=True)[:10]
        if like[near[0]] < 0.55:
            return None
        name = "" if called else f"{grammar.NAME}, "
        first, second, *each = self.recognizer.fit([text, words] + [name + x for x in near])
        fits, best = max(zip(each, near))
        others = [f for f, x in zip(each, near) if self.orders[x][1] != self.orders[best][1]]
        if like[best] < 0.55 or fits - max(first, second) < -16 or fits - max(others, default=-math.inf) < 7:
            return None
        return name + best

    def handle(self, phrase):
        """Print the command in this phrase, if there is one, and return its action."""
        try:
            return self.understand(phrase)
        except RuntimeError as exc:  # for example, a game took the graphics card's memory
            if not self.spare:
                raise
            say(f"The graphics card stopped working for speech ({str(exc)[:120]}). Changing to the smaller speech model...")
            self.recognizer, self.spare = self.spare(), None
            say("Ready again. Please say that once more.")
            return None
        except Exception as exc:  # one strange sentence must never end the listener
            say(f"I could not work with that ({type(exc).__name__}: {str(exc)[:120]}). Please say it another way.")
            return None

    def guest(self, phrase, whose):
        """Somebody else says "Jupiter, ...": a greeting gets one back, a request gets a no. Their words are not shown, kept or sent. True when they were answered."""
        if not self.guests() or phrase.spoken > 8:
            return False
        self.recognizer.listen(phrase.audio)
        text, score, silent = self.recognizer.read(self.recognizer.named)
        text = grammar.name_first(" ".join(text.split()))
        if not re.search(r"\w", text) or self.noise(text, score, silent, phrase.spoken) or not grammar.name_end(grammar.Phrase(text)):
            return False
        command = grammar.command(text, self.names)
        if grammar.helpers.talk.greets(grammar.without_name(text)):
            do = "hi"
        elif command and command["action"] in ("yes", "no", "stop") or not command and grammar.NOT_TASK.match(" ".join(grammar.Phrase(grammar.without_name(text)).canon)):
            return False  # "Jupiter is a planet"
        elif not self.sure({"action": "task"}, text, score):
            return False
        else:  # a short piece of speech says little about whose it is: the person must never be told that they are somebody else
            do = "no" if whose < SURELY_OTHER and phrase.spoken >= 1 else "unsure"
        if do == self.guested[1] and phrase.began - self.guested[0] < GUEST:
            return True  # they had that answer just now
        self.guested = phrase.ended, do
        print(json.dumps({"action": "guest", "do": do, "at": round(phrase.ended, 3)}), flush=True)
        self.missed("voice", phrase, whose)  # when it was the person after all, "check the logs" shows how far off the voice was
        return True

    def understand(self, phrase):
        started = time.perf_counter()
        running = self.running()
        called = self.called if self.called and phrase.began - self.called.ended < CALL else None
        whose = self.whose(phrase, called)
        other = whose < -speaker.DOUBT
        spoke, silent_since, ringing, asking = self.talk()
        if other and not running and phrase.began < silent_since + 0.5 and phrase.ended > spoke:
            return self.ignore("from my own voice")
        if other and not running:
            if self.guest(phrase, whose):
                return None
            self.missed("voice", phrase, whose)
            return self.ignore("from other voices")
        self.recognizer.listen(phrase.audio)
        text, score, silent = self.recognizer.read(self.recognizer.plain if called else self.recognizer.named)
        heard = " ".join(text.split())
        text = grammar.without_own_name_as_singer(heard)
        if not other:
            text = grammar.name_first(text)
        if not re.search(r"\w", text) or self.noise(text, score, silent, phrase.spoken):
            self.missed("noise", phrase)
            return self.ignore("without clear words")
        private = False
        if other:  # while the engine uses the computer, anybody may stop it, and nothing else
            command = {"action": "no"} if grammar.anyone_stops(text) else None
        else:
            command = grammar.command(text, self.names, bool(called))
            try:
                command, heard, text, score = self.which_app(command, heard, text, score, bool(called))
                command, heard, text, score, private = self.in_hindi(command, heard, text, score, bool(called), phrase.spoken)
            except RuntimeError:  # the graphics card failed: the first reading still counts
                pass
            # Never in a message or in dictated words: those stay as they were heard.
            if command and command["action"] in ("task", "open", "unknown_app", "unclear", "lyrics", "pick") and not command.get("app", "").startswith("whatsapp"):
                try:
                    if (better := grammar.correct(text, self.own)) != text and self.fits(better, text) and (again := grammar.command(better, self.names, bool(called))):
                        text, command = better, again
                    command, text = self.meant(command, text, bool(called), score)
                except RuntimeError:  # the graphics card failed at the second listening: what was understood still counts
                    pass
        if whose < 0 and not command:
            self.missed("voice", phrase, whose)
            return self.ignore("from other voices")
        self.called = None
        answering = running or ringing or asking or phrase.began - self.asked < ANSWER
        if command and command.get("named") is False and not answering:
            command = None  # a yes or no in ordinary talk
        going_on = False
        if not command and not called and not running and whose >= 0 and phrase.began - self.followed < FOLLOW and self.follow():
            command = grammar.helpers.follow_up(text, self.names)
            going_on = bool(command)
        said, unsure = grammar.for_brain(command, text, bool(called), self.library.known) if self.brain and not running and not going_on else ("", False)
        if private:
            said, unsure = "", False
        chatted = called and called is self.chatted and not grammar.name_end(grammar.Phrase(text))
        if chatted and command and command.get("text") in grammar.helpers.personal.OURS:  # perhaps said to somebody in the room: no "got it"
            command, said, unsure = None, "", False
        if chatted and unsure:  # an answer to its own question, without the name: only what is clear, and nothing of it goes out
            command, said = None, ""
        elif chatted:
            said = ""
        if self.brain and not said and command and command["action"] == "task" and not command.get("app") and not command.get("then") and grammar.vague(command) and not grammar.helpers.personal.asks(grammar.helpers.hindi.latin(grammar.without_name(text))):
            command = dict(grammar.helpers.personal.KEPT)  # "bank balance is 200 rupees": kept from the AI, so it is no task for the app in front either
        if said and unsure and self.strict() and not grammar.helpers.personal.asks(grammar.helpers.hindi.latin(said)):
            command, said = dict(grammar.helpers.personal.KEPT), ""
        if said and unsure:
            command = {"action": "think", "said": said, "rules": [command, *command.pop("then", [])] if command else []}
        if not command:
            if tip := grammar.tip(text, self.names):
                say(f'Heard: "{text}"\n  {tip}')
            elif called:
                say(f'Heard: "{text}"  (I do not know that command)')
            elif answering and grammar.almost_yes(text):
                say(f'Heard: "{text}"  To agree, say "yes do it". To refuse, say "no".')
            else:
                self.ignore("without my name")
                self.missed("name", phrase)
            return None
        if whose < 0 and command["action"] not in ("no", "called"):
            self.missed("maybe", phrase, whose)
            self.called = called  # perhaps it was somebody else: the person who called may still go on
            again = f'say "{grammar.NAME}, yes do it"' if command["action"] == "yes" else "say it again"
            say(f'Heard: "{text}"  I am not sure that was your voice. Please {again}.')
            return None
        if not self.sure(command, heard, score):
            self.missed("unclear", phrase)
            if command["action"] == "called":  # more likely a hum or a cough than the name
                return self.ignore("without clear words")
            say(f'Heard: "{text}"?  Not clear enough, please say it again.')
            return None
        say(f'Heard: "{text}"  ({phrase.waited + time.perf_counter() - started:.1f}s after you stopped)')
        if whose < 0 and command["action"] == "called" and command.get("text") and self.guests():  # perhaps somebody else: not the person's own hello
            self.called = phrase
            print(json.dumps({"action": "guest", "do": "hi", "at": round(phrase.ended, 3)}), flush=True)
            return "guest"
        if command["action"] == "called" or command.get("kind") == "talk" and command["text"].endswith("?"):  # it asked something: the answer needs no name
            self.called = phrase
            self.chatted = phrase if command["action"] == "show" else None
        elif command["action"] in ("task", "think") or command.get("ask") or command["action"] == "routine":  # a question comes, and its yes needs no name
            self.asked = phrase.ended
        elif command["action"] in ("yes", "no"):
            self.asked = -math.inf
        if command["action"] not in ("called", "yes", "no", "write", "openwrite"):  # after dictated words the next ones are not commands
            self.followed = phrase.ended
        steps = [command, *command.get("then", [])]
        grammar.helpers.did(grammar.without_name(text).strip(" ,.!?"), [{k: v for k, v in s.items() if k != "then"} for s in steps], time.time())
        for step in [command, *command.pop("then", [])]:  # "close Spotify and open YouTube": one line each, in this order
            print(json.dumps({**step, **message.parts(step), **({"said": said} if said else {}), "at": round(phrase.ended, 3)}), flush=True)
        return command["action"]


def setting(name, default, path=SETTINGS):
    """What the person changed by voice (helper.ps1)."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f).get(name, default)
    except (OSError, ValueError, AttributeError):
        return default


class Dot:
    """Tells assistant.ps1 what the small dot on the screen shows: ready, hearing, thinking or silent. Only changes are told."""

    def __init__(self, on):
        self.on, self.last = on, None

    def show(self, what):
        if self.on and what != self.last:
            self.last = what
            print(json.dumps({"dot": what}), flush=True)


def talk_times(path):
    """What speak.ps1 wrote: when Jupiter began and ended speaking (still speaking: no end), whether an alarm rings, and whether a question is open."""
    try:
        with open(path, encoding="ascii") as f:
            began, ended, ringing, asking = f.read().split()
        began, ended = float(began), float(ended)
        return began, ended if ended >= began else math.inf, ringing == "1", asking == "1"
    except (OSError, ValueError, TypeError):
        return 0.0, 0.0, False, False


def wav_chunks(path):
    with wave.open(path) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        data = data.reshape(-1, w.getnchannels()).mean(axis=1)
        n = int(len(data) * RATE / w.getframerate())
        data = np.interp(np.linspace(0, len(data) - 1, n), np.arange(len(data)), data).astype(np.float32)
    data = np.concatenate([data, np.zeros(int(RATE * 1.5), np.float32)])
    return [data[i : i + 1600] for i in range(0, len(data), 1600)]


def pick_mic(sd, wanted):
    """The microphone's number, or None for the Windows default. Windows renumbers microphones when a
    headset is plugged in or out, so without a usable number the laptop's own one is found by name."""
    devices = list(sd.query_devices())
    if wanted is not None:
        if 0 <= wanted < len(devices) and devices[wanted]["max_input_channels"]:
            return wanted
        say(f"Number {wanted} is not a microphone now, so another one is used.")
    for i, d in enumerate(devices):
        if d["max_input_channels"] and d["hostapi"] == sd.default.hostapi and "Microphone Array" in d["name"]:
            return i
    return None


class Microphone:
    """The sound of one microphone, piece by piece. When it stops (unplugged, or the laptop slept) it is opened again:
    the same one, or else the laptop's own."""

    def __init__(self, sd, number, wait=4.0, pause=3.0):
        self.sd, self.wait, self.pause = sd, wait, pause
        self.chunks, self.stream, self.delay, self.gaps = queue.Queue(), None, 0.0, 0
        self.name = sd.query_devices(number, "input")["name"]
        self.open(number)

    def open(self, number):
        def on_audio(data, frames, when, status):
            self.chunks.put((data[:, 0].copy(), time.time() - self.delay))

        self.stream = self.sd.InputStream(samplerate=RATE, channels=1, dtype="float32", blocksize=1600, device=number, callback=on_audio)
        self.delay = min(0.5, max(0.0, float(self.stream.latency)))  # sound reaches this program a little late
        self.stream.start()

    def close(self):
        try:
            self.stream.close()
        except Exception:
            pass  # it is gone already

    def get(self):
        """The next piece of sound and its time. Waits as long as it takes."""
        tried = 0
        while True:
            try:
                piece = self.chunks.get(timeout=self.wait)
                if tried:
                    say("The microphone works again.")
                return piece
            except queue.Empty:
                pass
            tried += 1
            self.gaps += 1
            if tried == 1:
                say("The microphone stopped. Was it unplugged, or did the laptop sleep? I keep trying to open it again...")
            self.close()
            try:
                self.sd._terminate()  # Windows' list of microphones is read only once otherwise
                self.sd._initialize()
                same = [i for i, d in enumerate(self.sd.query_devices()) if d["max_input_channels"] and d["name"] == self.name and d["hostapi"] == self.sd.default.hostapi]
                self.open(same[0] if same else pick_mic(self.sd, None))
            except Exception:
                time.sleep(self.pause)


def floor_for(voice, others):
    """The quietest sound to listen to, given the person's own level and the usual level of the room."""
    return max(voice - NEAR, min(others + 3, voice - 6))


def why_silent(soft, floor, own, name=grammar.NAME):
    """The status line when nothing was understood for a while, or None for the usual one."""
    if own is not None and floor is not None and floor >= own - 4:
        return f'Waiting for "{name}"...  The sound in the room is almost as loud as you. Turn the music down, or speak louder.'
    if soft:
        return f'Waiting for "{name}"...  I heard something quieter than you. If that was you, speak up or come closer.'
    return None


def next_phrase(chunks, seg, remind=None):
    """Wait for the next phrase. After every 15 silent seconds the person is told what to do."""
    waited = 0.0
    while True:
        chunk, now = chunks.get()
        if phrase := seg.feed(chunk, now):
            return phrase
        waited += len(chunk) / RATE
        if remind and waited > 15:
            say(remind)
            waited = 0.0


def learn(chunks, recognizer, voice, device, path=speaker.MY_VOICE):
    """Learn the person's voice, and how loud they are from their seat. Only numbers are saved, no sound."""
    name = grammar.NAME
    say(
        "\nTEACH ME YOUR VOICE (about 1 minute). After this I answer only to you.\n"
        "Sit where you normally sit. Ask others to be quiet for a moment.\n"
        "Read each line aloud in your normal voice, then wait for the next one.\n"
    )
    seg, heard, todo, misses, repeats = Segmenter(), [], list(SENTENCES), 0, 0
    while todo:
        line = f"{name}, {todo[0]}"
        say(f'  {len(heard) + 1} of {len(heard) + len(todo)}:   "{line}"')
        phrase = next_phrase(chunks, seg, f'     I hear nothing yet. Please read:   "{line}"')
        recognizer.listen(phrase.audio)
        text = recognizer.read(recognizer.named)[0]
        if not grammar.alike(line, text) and not grammar.alike(line, recognizer.read("")[0]):
            misses += 1
            if misses > 12:
                sys.exit("I could not understand the lines, so I did not learn your voice. Try again in a quieter moment.")
            say(f'     I heard "{text}". Please read the line again.')
            continue
        heard.append(phrase)
        todo.pop(0)
        if not todo:
            numbers = [voice.describe(p.speech) for p in heard]
            own = speaker.own_margins(numbers, [p.spoken for p in heard])
            worst = int(np.argmin(own))
            if own[worst] < 0 and repeats < 3:  # a cough, or somebody else who talked at the same time
                repeats += 1
                say("     One of these sounded different from the rest. Once more, please.")
                heard.pop(worst)
                todo.append(SENTENCES[(repeats * 2) % len(SENTENCES)])
    loud = sorted(voice_level(p.audio, p.spoken) for p in heard)[1]
    say(
        "\n  Now a test of 10 seconds. YOU stay quiet.\n"
        f'  If somebody is with you, ask them to say:   "{name}, open Brave"\n  If you are alone, just wait.'
    )
    time.sleep(0.7)  # let the last word fade
    while not chunks.empty():
        chunks.get()
    seg, others, sound = Segmenter(), [], []
    while len(sound) < 100 or (len(sound) < 140 and len(seg.buffer) > RATE):  # 0.1 seconds each
        sound.append(chunks.get())
        if phrase := seg.feed(*sound[-1]):
            others.append(phrase)
    person = speaker.Person(voice, speaker.middle(numbers))
    margins = [person.margin(p.speech) for p in others if p.spoken >= 0.7]
    person.shift = speaker.strictness(own, margins)
    person.loudness = loud
    person.floor = floor_for(loud, float(np.median(loudness(np.concatenate([c for c, _ in sound])))))
    person.save(device, path)
    if sorted(own)[1] < 0.05:
        say('  It was hard to hear you clearly, so I may miss you at times. A quieter moment works better ("Teach it my voice").')
    if not margins:
        say("  Nobody else spoke, so there was nothing to compare. That is fine.")
    elif max(margins) < person.shift:
        say("  I heard somebody else, and I can tell your voices apart.")
    else:
        say("  That sounded like you. If it was somebody else, I may sometimes mix you up.")
    say(f'  Done. From now on I answer only to your voice, and only after "{name}".\n')
    return person


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--language", choices=("auto", "en", "hi"), default="auto", help="en: English only, a little better in noise")
    ap.add_argument("--model", help="another Whisper model in faster-whisper format, on the processor")
    ap.add_argument("--no-gpu", action="store_true", help="use the smaller model on the processor")
    ap.add_argument("--apps", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "apps.json"))
    ap.add_argument("--names", help="the file with names you use often (tests; without it: my-names.txt)")
    ap.add_argument("--learned", help="the file with learned names (tests; without it: learned.json)")
    ap.add_argument("--mic", type=int)
    ap.add_argument("--list-mics", action="store_true")
    ap.add_argument("--wav", nargs="*", help="read these files instead of the microphone (tests)")
    ap.add_argument("--gain", type=float, default=1.0, help="tests: change the volume of --wav")
    ap.add_argument("--noise", type=float, default=0.0, help="tests: add noise to --wav")
    ap.add_argument("--learn", action="store_true", help="learn the person's voice again")
    ap.add_argument("--any-voice", action="store_true", help="listen to everybody, also from far away")
    ap.add_argument("--strict", action="store_true", help="tests: strict privacy in --wav")
    ap.add_argument("--guests", action="store_true", help="tests: answer other people in --wav too")
    ap.add_argument("--my-voice", help="tests: listen in --wav only to the voice in this file")
    ap.add_argument("--floor", type=float, help="tests: ignore sound in --wav below this many decibels")
    ap.add_argument("--think", action="store_true", help="pass on what the rules do not understand, for brain.ps1")
    ap.add_argument("--why", action="store_true", help="also tell what was heard and not done, for the log")
    ap.add_argument("--quiet-file", help="while this file exists the engine is working: anybody may say stop, and no status lines")
    ap.add_argument("--talk-file", help="tells when Jupiter itself speaks, and whether an alarm rings (speak.ps1)")
    ap.add_argument("--dot", action="store_true", help="also tell what the dot on the screen shows (assistant.ps1)")
    args = ap.parse_args()
    sys.stderr.reconfigure(errors="backslashreplace")  # an old console code page cannot show Hindi letters

    own = grammar.load_own(args.names or ("" if args.wav is not None else MY_NAMES))
    learned = library.load(args.learned or ("" if args.wav is not None else library.LEARNED))

    if args.wav is None:
        grammar.helpers.routines.path = MY_ROUTINES

    def small():
        return Recognizer(args.model or (ENGLISH_ONLY if args.language == "en" else MULTILINGUAL), args.language, own=own)

    def new_listener():
        large = None if args.model or args.no_gpu else on_graphics_card(args.language, own)
        running = lambda: bool(args.quiet_file) and os.path.exists(args.quiet_file)
        return Listener(large or small(), names, small if large else None, running=running, own=own, learned=learned, brain=args.think, why=args.why, talk=lambda: talk_times(args.talk_file), follow=lambda: args.wav is None and setting("follow", True) is not False,
                        guests=lambda: args.guests or args.wav is None and setting("guests", True) is not False,
                        strict=lambda: args.strict or args.wav is None and setting("strict", False) is True)

    if args.list_mics:
        import sounddevice as sd

        default = sd.default.device[0]
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] and d["hostapi"] == sd.default.hostapi:
                say(f"{'*' if i == default else ' '} {i}: {d['name']}")
        return

    try:
        names = grammar.Names.load(args.apps)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        sys.exit(f"Could not read the list of apps ({args.apps}): {type(exc).__name__}: {exc}")

    if args.wav is not None:
        listener, rng, now = new_listener(), np.random.default_rng(0), time.time()
        if args.my_voice:
            listener.person = speaker.load(speaker.Voice(), "test", args.my_voice) or sys.exit("That voice file cannot be used.")
        for path in args.wav:
            say(f"-- {os.path.basename(path)}")
            seg = Segmenter(args.floor)
            for chunk in wav_chunks(path):
                now += len(chunk) / RATE
                noisy = chunk * args.gain + rng.normal(0, args.noise, len(chunk)).astype(np.float32)
                if (phrase := seg.feed(noisy, now)) is not None and listener.handle(phrase) == "stop":
                    break
        return

    import sounddevice as sd

    try:
        args.mic = pick_mic(sd, args.mic)
        device = sd.query_devices(args.mic, "input")
    except Exception:
        sys.exit("No microphone found. Check Settings > System > Sound > Input.")
    if not args.any_voice:
        try:
            voice = speaker.Voice()
        except Exception as exc:
            sys.exit(
                f"I cannot check whose voice I hear ({type(exc).__name__}: {str(exc)[:120]}).\n"
                "To use me without that check, start assistant.ps1 with -AnyVoice."
            )
    say(f"Microphone: {device['name']}\nLoading the speech model...")
    listener, seg = new_listener(), Segmenter()
    try:
        chunks = Microphone(sd, args.mic)
    except Exception as exc:
        sys.exit(f"Could not open the microphone: {exc}\nCheck Settings > Privacy & security > Microphone.")
    with contextlib.closing(chunks):
        if not args.any_voice:
            person = None if args.learn else speaker.load(voice, device["name"])
            listener.person = person or learn(chunks, listener.recognizer, voice, device["name"])
            seg.own = listener.person.loudness
        say(READY)
        if grammar.helpers.routines.load(names) and grammar.helpers.routines.wrong:
            say("In your routines I do not understand:\n  " + "\n  ".join(grammar.helpers.routines.wrong[:10]))
        dot, silent = Dot(args.dot), False
        peak, since, soft, gaps = 0.0, time.monotonic(), False, chunks.gaps
        while True:
            chunk, now = chunks.get()
            if gaps != chunks.gaps:  # what was said before the gap does not belong to what comes now
                gaps, seg.buffer = chunks.gaps, np.zeros(0, np.float32)
            peak = max(peak, float(np.abs(chunk).max()))
            phrase = seg.feed(chunk, now)
            silent = silent and peak == 0
            dot.show("silent" if silent else "thinking" if phrase is not None else "hearing" if seg.hearing else "ready")
            if seg.soft:
                if seg.soft.spoken > 0.6:
                    soft = True
                    listener.missed("soft", seg.soft)
                seg.soft = None
            if phrase is not None:
                before = sum(listener.ignored.values())
                if listener.handle(phrase) == "stop":
                    return
                if sum(listener.ignored.values()) == before:  # the person got an answer on the screen
                    peak, since, soft = 0.0, time.monotonic(), False
            if time.monotonic() - since > 8:
                if args.quiet_file and os.path.exists(args.quiet_file):
                    pass
                elif peak == 0:
                    silent = True
                    say("The microphone sends only silence. It is muted, or Windows blocks it for desktop apps.")
                elif peak < 0.003:
                    say(f"Listening, but the microphone is very quiet (level {peak:.4f}). Turn its volume up.")
                elif told := why_silent(soft, seg.floor, seg.own):
                    say(told + listener.status())
                else:
                    say(f'Waiting for "{grammar.NAME}"...{listener.status()}')
                peak, since, soft = 0.0, time.monotonic(), False


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
