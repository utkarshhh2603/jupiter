"""Jupiter's human voice: Kokoro-82M, on this laptop only. Nothing is sent. speak.ps1 starts this and keeps it running, so that the model is loaded once.

    voice-env\\Scripts\\python.exe human_voice.py [--home FOLDER] [--to-file FILE.wav]

In (stdin, one JSON line each): {"say": "It is late.", "voice": "heart", "pace": 1.1, "names": {"Rahul": "राहुल"}, "id": 3}  or  {"stop": true}. Closing stdin ends it.
Out (stdout, one line each): ready, began 3, ended 3, failed 3 WHY. "ended" always comes, also after a stop or a failure.
--to-file: no sound at all, the speech goes into a file (tests, samples)."""
import argparse
import json
import os
import queue
import re
import sys
import threading

HOME = os.path.join(os.environ.get("LOCALAPPDATA", ""), "VoiceAssistant", "human-voice")
MODEL, STYLES = "kokoro-v1.0.onnx", "voices-v1.0.bin"
VOICES = {"heart": ("af_heart", "en-us"), "bella": ("af_bella", "en-us"), "nicole": ("af_nicole", "en-us"), "emma": ("bf_emma", "en-gb"),
          "michael": ("am_michael", "en-us"), "fenrir": ("am_fenrir", "en-us"), "puck": ("am_puck", "en-us"), "george": ("bm_george", "en-gb"),
          "daniel": ("bm_daniel", "en-gb"), "lewis": ("bm_lewis", "en-gb")}

PACE, SLOWEST, FASTEST = 1.1, 0.8, 1.5


def tell(text):
    print(text, flush=True)


def sentences(text, first=60):
    """Whole sentences, short ones together: the voice sounds better with more words, but the first part must come soon."""
    parts = []
    for s in re.split(r"(?<=[.?!])\s+", text.strip()):
        if parts and len(parts[-1]) + len(s) < (first if len(parts) == 1 else 200):
            parts[-1] += " " + s
        elif s:
            parts.append(s)
    return parts


class Speaker:
    """Plays what it is given. For every text a new stream, so that a headset plugged in since then is used."""

    def __init__(self, to_file=""):
        self.to_file, self.sound, self.rate = to_file, [], 24000

    def play(self, parts, stop, began):
        """parts: gives (samples, rate) one after the other. Returns when all is heard, or at once when stop is set."""
        import numpy as np

        if self.to_file:
            for a, self.rate in parts:
                if stop.is_set():
                    return
                began()
                self.sound.append(a)
            return
        import sounddevice as sd

        sd._terminate()  # PortAudio keeps the list of devices from its start
        sd._initialize()
        stream = None
        try:
            for a, rate in parts:
                if stop.is_set():
                    return
                if stream is None:
                    stream = sd.OutputStream(samplerate=rate, channels=1, dtype="float32", latency="low")
                    stream.start()
                    began()
                a = np.asarray(a, dtype=np.float32).reshape(-1, 1)
                for i in range(0, len(a), rate // 20):  # a stop is heard within 50 ms
                    if stop.is_set():
                        return
                    stream.write(a[i : i + rate // 20])
        finally:
            if stream is not None:
                stream.abort() if stop.is_set() else stream.stop()
                stream.close()

    def save(self):
        if self.to_file and self.sound:
            import wave

            import numpy as np

            with wave.open(self.to_file, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(self.rate)
                w.writeframes((np.clip(np.concatenate(self.sound), -1, 1) * 32767).astype("<i2").tobytes())


def load(home):
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    o = ort.SessionOptions()
    o.intra_op_num_threads = min(4, os.cpu_count() or 4)  # as fast as with all of them, and the laptop stays free for other things
    o.log_severity_level = 3
    return Kokoro.from_session(ort.InferenceSession(os.path.join(home, MODEL), o, providers=["CPUExecutionProvider"]), os.path.join(home, STYLES))


def tight(a, rate, pace):
    """The sound without the silence that the model puts around it (up to half a second), and with the short pause that people make."""
    import numpy as np

    loud = np.flatnonzero(np.abs(a) > 0.01 * max(0.01, float(np.abs(a).max()))) if len(a) else []
    if len(loud):
        a = a[max(0, loud[0] - int(rate * 0.03)) : loud[-1] + int(rate * 0.06)]
    return np.concatenate([a, np.zeros(int(rate * 0.25 / pace), a.dtype)])


def as_hindi(model, name):
    """The sounds of a name in Hindi letters, with sounds that the English voices know, and with weight on its first part: they swallow the rest."""
    s = re.sub(r"\(\w+\)", "", model.tokenizer.phonemize(name, "hi")).strip().replace("ʂ", "ʃ")
    s = re.sub(r"r(?=[^aeiouɪʊəʌɛɔæɑːˈˌ]|$)", "ɹ", s)
    words = []
    for w in s.split():
        before = w.split("ˈ")[0]
        words.append("ˈ" + w.replace("ˈ", "ˌ") if "ˈ" in w and re.search(r"[aeiouɪʊəʌɛɔæɑ]", before) else w)
    return " ".join(words)


def sounds(model, part, language, names):
    """The sounds of a sentence, with the person's name as in Hindi, or None: in English "Ut" is said as in "but"."""
    out = model.tokenizer.phonemize(part, language)
    done = False
    for name, hindi in names.items():
        if re.search(rf"\b{re.escape(name)}\b", part):
            english = model.tokenizer.phonemize(name, language).strip()
            proper = as_hindi(model, hindi)
            if not english or not proper or english not in out:
                continue
            out, done = out.replace(english, proper), True
    return out if done else None


def speech(model, text, voice, stop, pace=PACE, names={}):
    """The parts of a text as sound. The next part is made while the last one plays."""
    import numpy as np

    name, language = VOICES[voice]
    ready = queue.Queue(maxsize=2)

    def make():
        try:
            for part in sentences(text):
                if stop.is_set():
                    break
                said = sounds(model, part, language, names)
                a, rate = model.create(said or part, voice=name, speed=pace, lang=language, is_phonemes=bool(said))
                peak = float(np.abs(a).max()) if len(a) else 0
                a = a * (0.6 / peak) if peak > 0.01 else a  # the voices are not equally loud
                ready.put((tight(a, rate, pace), rate))
            ready.put(None)
        except Exception as exc:
            ready.put(exc)

    maker = threading.Thread(target=make, daemon=True)
    maker.start()
    try:
        while (x := ready.get()) is not None:
            if isinstance(x, Exception):
                raise x
            yield x
    finally:
        while maker.is_alive():  # after a stop: let it finish the part it is at
            try:
                ready.get(timeout=0.05)
            except queue.Empty:
                pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=HOME)
    ap.add_argument("--to-file", default="")
    args = ap.parse_args()
    sys.stdin.reconfigure(encoding="utf-8-sig", errors="replace")
    speaker = Speaker(args.to_file)
    try:
        model = load(args.home)
        model.create("I am ready.", voice="af_heart")  # the first time is slow
    except Exception as exc:
        tell(f"failed 0 {type(exc).__name__}: {' '.join(str(exc).split())[:150]}")
        return 1
    tell("ready")
    work = queue.Queue()

    def read():
        last = threading.Event()  # every text has its own stop, so that a stop is never lost and never meant for the next one
        for line in sys.stdin:
            try:
                x = json.loads(line)
            except ValueError:
                continue
            if not args.to_file:
                last.set()  # a new text ends the old one, like a stop
            if isinstance(x, dict) and x.get("say"):
                last = threading.Event()
                work.put((x, last))
        if not args.to_file:
            last.set()
        work.put(None)

    threading.Thread(target=read, daemon=True).start()
    while (item := work.get()) is not None:
        x, stop = item
        n, started = int(x.get("id") or 0), []
        try:
            voice = x.get("voice") if x.get("voice") in VOICES else "heart"
            pace = min(FASTEST, max(SLOWEST, float(x.get("pace") or PACE)))
            speaker.play(speech(model, str(x["say"])[:1500], voice, stop, pace, x["names"] if isinstance(x.get("names"), dict) else {}), stop, lambda: started or (started.append(1), tell(f"began {n}")))
        except Exception as exc:
            tell(f"failed {n} {type(exc).__name__}: {' '.join(str(exc).split())[:150]}")
        tell(f"ended {n}")
    speaker.save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
