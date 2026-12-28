"""Tells the person's voice from other voices, on this computer.

A small network turns speech into 192 numbers that describe the voice, not the words. Phrases of one person give
numbers that point the same way. my-voice.json keeps the person's numbers. It never holds any sound."""

import json
import os

import numpy as np

RATE = 16000
MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "speaker", "campplus.onnx")
MY_VOICE = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "VoiceAssistant", "my-voice.json")

# How alike (1 is the same) a phrase must be to count as the person, by seconds of speech. A short word says little about
# a voice. Measured with 84 people in a made-up room with echo, a fan and humming.
SECONDS, ALIKE = (0.6, 1.2, 1.8), (0.31, 0.41, 0.47)
DOUBT = 0.08  # this far below the limit it may still be the person, so they are asked to repeat


def _mel(hertz):
    return 1127.0 * np.log(1 + np.asarray(hertz, np.float64) / 700)


def _bands(count=80, size=512):
    """Triangles that sum a spectrum into 80 bands, spaced the way people hear pitch."""
    edges = np.linspace(_mel(20), _mel(RATE / 2), count + 2)
    at = _mel(np.arange(size // 2) * RATE / size)
    left, middle, right = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    return np.maximum(0, np.minimum((at - left) / (middle - left), (right - at) / (right - middle))).T


_BANDS = _bands()
_WINDOW = (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(400) / 399)) ** 0.85


def features(audio):
    """The loudness of 80 bands every 10 ms, the same way as the tool the network was trained with (Kaldi)."""
    x = np.asarray(audio, np.float64) * 32768
    x = np.pad(x, (0, max(0, 400 - len(x))))
    frames = np.lib.stride_tricks.sliding_window_view(x, 400)[::160]
    frames = frames - frames.mean(axis=1, keepdims=True)
    frames = np.concatenate([frames[:, :1] * 0.03, frames[:, 1:] - 0.97 * frames[:, :-1]], axis=1) * _WINDOW
    power = np.abs(np.fft.rfft(frames, 512)[:, :256]) ** 2
    bands = np.log(np.maximum(power @ _BANDS, 1.1920929e-07))
    return (bands - bands.mean(axis=0)).astype(np.float32)


class Voice:
    """The network."""

    def __init__(self, path=MODEL):
        import onnxruntime

        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 4
        options.log_severity_level = 3
        self.session = onnxruntime.InferenceSession(path, options, providers=["CPUExecutionProvider"])

    def describe(self, speech):
        """192 numbers for this speech, with a length of 1."""
        numbers = self.session.run(None, {"x": features(speech)[None]})[0].reshape(-1).astype(np.float64)
        return numbers / np.linalg.norm(numbers)


def limit(seconds):
    return float(np.interp(seconds, SECONDS, ALIKE))


def middle(numbers):
    m = np.mean(numbers, axis=0)
    return m / np.linalg.norm(m)


def own_margins(numbers, seconds):
    """How far each phrase is above the limit when it is compared with the person's other phrases."""
    return [
        float(n @ middle([x for k, x in enumerate(numbers) if k != i])) - limit(s)
        for i, (n, s) in enumerate(zip(numbers, seconds))
    ]


def strictness(own, others=()):
    """How much to move the limit for this person, from the margins of their own phrases and of somebody else's."""
    low = sorted(own)[min(1, len(own) - 1)]  # not the very worst, which can be a slip
    room = low - 0.20  # the person sounds a bit different on another day
    shift = min(room, 0.08) if room > 0 else max(-0.08, min(0.0, low - 0.12))  # a voice that varies needs a lower limit
    if others and max(others) < low - 0.15:  # clearly not the person; if they sound a bit alike, the limit goes up
        shift = max(shift, min(max(others) + 0.05, room))
    return shift


class Person:
    """The one person the assistant listens to."""

    def __init__(self, voice, numbers, shift=0.0, floor=None, loudness=None):
        self.voice, self.numbers, self.shift, self.floor, self.loudness = voice, np.asarray(numbers), shift, floor, loudness

    def margin(self, speech):
        """Above 0: this is the person. Below -DOUBT: somebody else."""
        seconds = len(speech) / RATE
        shift = self.shift if self.shift < 0 else self.shift * np.interp(seconds, (0.9, 1.5), (0, 1))  # short: not stricter
        return float(self.numbers @ self.voice.describe(speech)) - limit(seconds) - float(shift)

    def save(self, microphone, path=MY_VOICE):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        saved = {"microphone": microphone, "floor": round(self.floor, 1), "loudness": round(self.loudness, 1),
                 "shift": round(self.shift, 3), "voice": [round(float(x), 5) for x in self.numbers]}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(saved, f)


def load(voice, microphone, path=MY_VOICE):
    """The saved person, or None when nothing was learned yet with this microphone."""
    try:
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        numbers = np.array(saved["voice"], np.float64)
        if saved["microphone"] != microphone or numbers.shape != (192,) or not 0.9 < np.linalg.norm(numbers) < 1.1:
            return None
        return Person(voice, numbers, float(saved["shift"]), float(saved["floor"]), float(saved["loudness"]))
    except (OSError, ValueError, KeyError, TypeError):
        return None
