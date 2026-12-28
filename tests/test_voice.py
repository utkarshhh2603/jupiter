"""Learns a voice from recordings, with the real Whisper and the real voice check (used by test_together.ps1).

    test_voice.py --lines                                        prints the lines to record
    test_voice.py OUT.json LINE1.wav ... LINE6.wav OTHER.wav     learns; OTHER is somebody else, for the test at the end"""

import json
import os
import sys

import numpy as np

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
import speaker
import voice_listen as v

if sys.argv[1] == "--lines":
    print("\n".join(f"{v.grammar.NAME}, {s}" for s in v.SENTENCES))
    sys.exit()


class Files:
    """The recordings one after the other, then a quiet room."""

    def __init__(self, paths):
        self.chunks = [c for p in paths for c in v.wav_chunks(p)]

    def get(self):
        return self.chunks.pop(0) if self.chunks else np.zeros(1600, np.float32), 0.0

    def empty(self):
        return True


out, *lines, other = sys.argv[1:]
voice = speaker.Voice()
person = v.learn(Files([*lines, other]), v.on_graphics_card() or v.Recognizer(v.MULTILINGUAL), voice, "test", out)


def margins(path):
    seg = v.Segmenter()
    return [round(person.margin(p.speech), 2) for c in v.wav_chunks(path) if (p := seg.feed(c, 0.0))]


mine, theirs = [m for p in lines for m in margins(p)], margins(other)
with open(out, encoding="utf-8") as f:
    kept = sorted(json.load(f))
right = min(mine) > 0 > -speaker.DOUBT > max(theirs) and kept == ["floor", "loudness", "microphone", "shift", "voice"]
print(f"{'ok   ' if right else 'FAIL '} the voice is learned. The person: {mine}, somebody else: {theirs}")
sys.exit(0 if right else 1)
