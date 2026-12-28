"""To whom a WhatsApp message goes and what is in it (message.py), from people_message.txt. Nothing is opened or sent."""
import os
import sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
import grammar
import message

here = SENTENCES
names = grammar.Names.load(os.path.join(APP, "apps.json"))
wrong = n = 0


def check(name, ok, detail=""):
    global wrong, n
    n += 1
    if not ok:
        wrong += 1
        print("FAIL ", name, detail)


for line in open(os.path.join(here, "people_message.txt"), encoding="utf-8"):
    if line.startswith("#"):
        continue
    to, text, said = [x.strip() for x in line.replace(":: ::", "::  ::").split("::", 2)]
    for t in [x.strip() for x in said.split(" | ")]:
        r = message.split(t) or {"to": "-", "text": ""}
        check(t, ((r.get("who") or r["to"]).lower(), r["text"].lower()) == (to.lower(), text.lower()), r)
        if to != "-":  # and through everything that comes before it
            c = grammar.command(f"Jupiter, {t}", names) or {}
            check(f"a WhatsApp request: {t}", c.get("action") == "task" and c.get("app") == "whatsapp", c)
            p = message.parts(c)
            check(f"the same person and words: {t}", p.get("text", "").lower() == text.lower() and p.get("to", "").isascii() and (p.get("who") == to if to in ("self", "last", "ask") else "who" not in p), p)
for step in ({"action": "task", "app": "whatsappweb", "task": "send hi to Rahul"}, {"action": "write", "text": "send hi to Rahul"}, {"action": "task", "app": "spotify", "task": "play hi"}):
    check(f"not for the app: {step}", message.parts(step) == {})
check("mom has other names", message.parts({"action": "task", "app": "whatsapp", "task": "tell mom hi"})["also"][0] == "mummy")
print("all passed" if not wrong else f"{wrong} failed")
sys.exit(bool(wrong))
