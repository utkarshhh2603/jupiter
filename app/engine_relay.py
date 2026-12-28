"""Stands between the engine's Windows program and the engine's brain, both on this computer.

The engine asks before it sends, deletes or pays. Its Windows program has no way to put that question
to the person and always answers "no". This relay hands the question to engine.ps1 and passes on
what the person answers. It never says yes by itself: no answer in time is a no.

It also reports what the AI does and says, so that the person sees the result, and it puts the
request into the conversation here, so that the person's words are never on a command line.
Everything else goes through unchanged, including the proof that the brain is ours. Nothing is saved.

    python engine_relay.py --brain PORT
    input:   {"task": "...", "page": true for a web page, "chat": true for messages} first, then {"answer": ID, "approved": true or false}. It ends when the input closes.
    output:  {"event": "ready" | "ask" | "asked" | "refused" | "say" | "step" | "problem" | "end" | "closed", ...}
"""

import argparse
import asyncio
import json
import logging
import os
import re
import sys
import threading

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed

PAGE = 4  # seconds, at most, until a page is listed. A browser makes that list only when it is asked for the first time,
# so it is not in the first message. Without it the AI guesses from the picture where to click, and hits the wrong line.
WAIT = 58  # seconds for an answer. The brain itself takes no answer after 60 seconds as a no.
LARGEST = 8 << 20  # bytes in one message, the same limit as the brain's
# The engine's Windows program cannot press Ctrl+L and the like in this mode, although the engine's own instructions
# tell the AI to. The brain ends the task then, because it does not know this refusal. "element_no_press" is one
# it does know: it tells the AI that nothing was pressed and to look for a button or place to click instead.
NO_SHORTCUT = "bad_command: shortcuts with modifiers need drive mode"
# After it opened a chat, the AI has to look before it writes: it may be the wrong person, and once it wrote the name
# it wanted to search for into the message box. "stale_target" makes the brain drop the rest of that plan and take a
# new picture. Only for what lies in a list. Buttons such as Send, and steps the person agreed to, are never changed.
LOOK = "stale_target"  # also what the program itself answers when a page has changed since the picture
IN_LISTS = ("row", "cell", "text", "image", "group")


def report(event, **more):
    """One line for engine.ps1, in plain ASCII letters."""
    print(json.dumps({"event": event, **more}), flush=True)


class Screen:
    """The buttons and boxes the engine last listed, to say what a step is about."""

    def __init__(self, elements=()):
        self.all = [e for e in elements if isinstance(e, dict)]

    @staticmethod
    def name(element):
        for key in ("title", "label", "placeholder", "value"):
            if isinstance(element.get(key), str) and element[key].strip():
                return " ".join(element[key].split())[:80]
        return ""

    @staticmethod
    def holds(element, x, y):
        return element["x"] <= x < element["x"] + element["w"] and element["y"] <= y < element["y"] + element["h"]

    def page(self):
        """Whether something on a web page is listed, and not only the window around it."""
        pages = [e for e in self.all if e.get("role") == "document"]
        return any(self.holds(p, e["x"] + e["w"] / 2, e["y"] + e["h"] / 2) for p in pages for e in self.all if e is not p and self.name(e))

    def number(self, n):
        return next((e for e in self.all if e.get("n") == n), {})

    def at(self, x, y):
        """The smallest named thing at this place of the picture. Not the page itself."""
        hit = [e for e in self.all if e.get("role") != "document" and self.name(e) and self.holds(e, x, y)]
        return min(hit, key=lambda e: e["w"] * e["h"], default={})

    def target(self, line):
        """What a command line is about, or {}."""
        if m := re.match(r"(?:press|type|focus) #(\d+)", line):
            return self.number(int(m[1]))
        if m := re.match(r"(?:click|double) (\d+) (\d+)", line):
            return self.at(int(m[1]), int(m[2]))
        return {}

    def words(self, line):
        """A command line in plain words: press #12 -> press "Play"."""
        name = self.name(self.target(line))
        if m := re.match(r"(press|focus) #\d+", line):
            return f'{"press" if m[1] == "press" else "select"} "{name}"' if name else "press a button without a name"
        if m := re.match(r"type #\d+ (.*)", line, re.S):
            return f"type {m[1]}" + (f' in "{name}"' if name else "")
        if m := re.match(r"(click|double) \d+ \d+", line):
            return ("click" if m[1] == "click" else "double-click") + (f' "{name}"' if name else " in the picture")
        return "press Enter" if re.fullmatch(r"press (?:return|enter)", line) else line


# The command line, with a typed text whole (it can hold brackets of its own), and the reasons in brackets after it.
SUMMARY = re.compile(r'(type(?: #\d+)? "(?:[^"\\]|\\.)*"|[^(]+?)\s*(\(.*)?', re.S)
TYPED = re.compile(r'type(?: #\d+)? "(.*)"', re.S)
DONE = re.compile(r'done "(.*)"', re.S)


def question(summary, screen=None, typed="", box="", opened=""):
    """What the engine asks, in plain words, and whether this relay refuses it at once.
    typed: what the AI wrote just before. box: the name of the text box it clicked in.
    opened: what it pressed before that, such as the chat of a person."""
    screen = screen or Screen()
    m = SUMMARY.fullmatch(summary.strip())
    line, why = (m[1], m[2] or "") if m else (summary, "")
    named = re.search(r'"((?:[^"\\]|\\.)+)"', why)
    name = named[1] if named else screen.name(screen.target(line))
    if "credentials" in why and line.startswith("type"):
        return "type into a box for a password or a code", True
    if re.fullmatch(r"(?:press|hold) (?:return|enter|space)", line):
        where = name or box
        ask = f"press {'Space' if 'space' in line else 'Enter'}" + (f' in "{where}"' if where else "")
        ask += ". That can send " + (f'"{typed}"' if typed else "what is written there") + (f'. It opened "{opened}" before' if opened else "")
    elif re.match(r"(?:press|focus) #\d|(?:click|double) \d", line):
        ask = (f'press "{name}"' if name else "click in the picture") + (f'. It wrote "{typed}" before' if typed else "")
        ask += f' and opened "{opened}"' if typed and opened else ""
    elif line.startswith("type"):
        ask = re.sub(r"^type #\d+", "type", line) + (f' in "{name or box}"' if name or box else "")
    else:
        ask = line
    for word, text in (("payment", "This may cost money"), ("signature", "This signs for you"), ("credentials", "This is about signing in"),
                       ("sends again", "It already sent something in this task")):
        if word in why:
            ask += f". {text}"
    return ask, False


class Relay:
    def __init__(self, brain_port):
        self.brain_port = brain_port
        self.task = None
        self.page = False  # the task is about a web page
        self.held = None  # the message with the task, until the page is listed
        self.chat = False  # the task is about messages
        self.asked = set()  # steps the person was asked about
        self.look = None  # the step that opened a chat just now
        self.seen = ""  # the chat it was made to look at
        self.open = {}  # questions that wait for an answer: id -> the timer that ends the wait
        self.screen = Screen()  # the newest list
        self.lists = {}  # the last ones by name. "press #21" is about the list the AI was shown; in the newest one 21 can be something else
        self.typed = ""  # what the AI wrote since it last clicked or pressed Enter
        self.box = ""  # the text box it clicked in last
        self.opened = ""  # the last other thing it clicked or pressed, such as a chat
        self.done = ""  # what the AI said it did
        self.up = None  # the connection to the brain
        self.used = False
        self.ended = asyncio.Event()

    # ---- the person's side ----
    def told(self, line):
        try:
            message = json.loads(line)
        except ValueError:
            return
        if isinstance(message.get("task"), str):
            self.task = message["task"]
            self.page, self.chat = message.get("page") is True, message.get("chat") is True
        elif isinstance(message.get("answer"), str):
            asyncio.ensure_future(self.reply(message["answer"], message.get("approved") is True))

    async def reply(self, key, approved):
        timer = self.open.pop(key, None)
        if timer is None or self.up is None:
            return  # already over, or never asked
        timer.cancel()
        report("asked", id=key, approved=approved)
        await self.up.send(json.dumps({"type": "confirm.reply", "id": "relay_" + key, "ts": 0.0, "data": {"confirm_id": key, "approved": approved}}))

    async def release(self, late=False):
        """Gives the brain the task, once it knows what is on the page."""
        if self.held is not None and (late or self.screen.page()):
            held, self.held = self.held, None
            try:
                await self.up.send(held)
            except ConnectionClosed:
                pass

    def ask(self, data):
        key = str(data.get("confirm_id"))
        self.asked.add(data.get("cmd_id"))
        words, never = question(str(data.get("summary", "")), self.screen, self.typed, self.box, self.opened)
        self.open[key] = asyncio.get_running_loop().call_later(WAIT, lambda: asyncio.ensure_future(self.reply(key, False)))
        if never:
            report("refused", what=words)
            asyncio.ensure_future(self.reply(key, False))
        else:
            report("ask", id=key, what=words[:700], seconds=WAIT)

    def step(self, line, cmd_id=None, screen=None):
        """Keeps what was typed and where, for the next question. screen: the list this line was made from."""
        screen = screen or self.screen
        if m := DONE.fullmatch(line):
            self.done = re.sub(r"\\(.)", lambda x: " " if x[1] in "nrt" else x[1], m[1])
            return
        if not re.match(r"(?:task|note)\b|wait 0$", line):  # bookkeeping
            report("step", what=screen.words(line)[:300])
        target = screen.target(line)
        if m := TYPED.fullmatch(line):
            self.typed = (self.typed + m[1])[-300:]
            self.box = screen.name(target) or self.box
        elif not re.match(r"wait|move|scroll|inspect|note|say|task|done", line):
            self.typed = ""
            if target:
                name = screen.name(target)
                if self.chat and target.get("role") in IN_LISTS and name != self.seen and cmd_id not in self.asked:
                    self.look, self.seen = cmd_id, name
                field = target.get("role") in ("field", "combobox")
                self.box = name if field else ""
                self.opened = self.opened if field else name
            elif re.match(r"click|double|press #|focus", line):
                self.box = self.opened = ""  # something without a name

    # ---- the two directions ----
    def from_client(self, text):
        event = json.loads(text)
        kind, data = event.get("type"), event.get("data")
        if kind == "input.text.append" and self.task is not None:
            data["text"] = self.task
            if not self.page:
                return json.dumps(event)
            self.held = json.dumps(event)
            asyncio.get_running_loop().call_later(PAGE, lambda: asyncio.ensure_future(self.release(True)))
            return None
        if kind == "ax.elements" and isinstance(data.get("elements"), list):  # missing when nothing changed
            self.screen = self.lists[str(data.get("table"))] = Screen(data["elements"])
            if len(self.lists) > 8:  # The engine's program keeps as many
                del self.lists[next(iter(self.lists))]
        elif kind == "computer.command.results":
            changed = False
            for r in data.get("results", []):
                if isinstance(r, dict) and r.get("ok") is True and self.look is not None and r.get("cmd_id") == self.look:
                    r["ok"], r["error"], self.look, changed = False, LOOK, None, True
                elif isinstance(r, dict) and r.get("ok") is not True:
                    error = str(r.get("error") or "it did not work")
                    if error != LOOK:  # no problem: the AI looks again
                        report("problem", what=error[:300])
                    if error.startswith(NO_SHORTCUT):
                        r["error"], changed = "element_no_press: " + NO_SHORTCUT, True
            if changed:
                return json.dumps(event)
        return text

    def from_brain(self, text):
        """The message for the Windows program, or None when it is not for it."""
        event = json.loads(text)
        kind, data = event.get("type"), event.get("data")
        if kind == "confirm.request":
            self.ask(data)
            return None
        if kind == "say":
            report("say", text=str(data.get("text", ""))[:600])
        elif kind == "computer.commands":
            for c in data.get("cmds", []):
                element = c.get("element")
                self.step(str(c.get("line", "")), c.get("cmd_id"), self.lists.get(str(element.get("table"))) if isinstance(element, dict) else None)
        elif kind == "error":
            report("problem", code=str(data.get("code", "")), what=str(data.get("message", ""))[:400])
        elif kind == "task.updated" and data.get("state") in ("done", "stopped"):
            note, done = str((data.get("notes") or [""])[-1]), data["state"] == "done"
            if done and self.done and (not note or note.startswith("verified complete by ")):
                note = self.done  # The engine's check ended the task before it took over the AI's own words
            report("end", done=done, note=note[:600])
        return text

    async def pump(self, source, target, change):
        async for message in source:
            if isinstance(message, str):
                try:
                    message = change(message)
                except (ValueError, TypeError, KeyError, AttributeError):
                    pass  # not a message this relay knows: it goes through as it is
            if message is not None:
                await target.send(message)
            await self.release()

    async def connection(self, client):
        if self.used or client.request.path != "/v1/session":  # one run, one program
            await client.close(1008, "this relay serves one connection")
            return
        self.used = True
        try:
            async with connect(f"ws://127.0.0.1:{self.brain_port}/v1/session", max_size=LARGEST, compression=None, ping_interval=None, proxy=None) as up:
                self.up = up
                ways = [asyncio.create_task(self.pump(client, up, self.from_client)), asyncio.create_task(self.pump(up, client, self.from_brain))]
                await asyncio.wait(ways, return_when=asyncio.FIRST_COMPLETED)
                for t in ways:
                    t.cancel()
                await asyncio.gather(*ways, return_exceptions=True)
                await client.close(up.close_code or 1000, (up.close_reason or "")[:100])
        except (OSError, ConnectionClosed):
            pass
        finally:
            for timer in self.open.values():
                timer.cancel()
            self.open.clear()
            self.held = None
            report("closed")
            self.ended.set()


async def main(brain_port):
    logging.getLogger("websockets").setLevel(logging.CRITICAL)  # The engine's program first tries whether the port is open
    relay = Relay(brain_port)
    loop = asyncio.get_running_loop()

    def read_input():
        for line in sys.stdin.buffer:
            loop.call_soon_threadsafe(relay.told, line.decode("utf-8-sig", "replace"))
        loop.call_soon_threadsafe(relay.ended.set)

    async with serve(relay.connection, "127.0.0.1", 0, max_size=LARGEST, compression=None, origins=[None], ping_interval=None) as server:
        threading.Thread(target=read_input, daemon=True).start()
        report("ready", port=server.sockets[0].getsockname()[1])
        await relay.ended.wait()
        await asyncio.sleep(0.2)  # the last messages still go out
        os._exit(0)  # the thread above still waits for input: Python could not end by itself


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--brain", type=int, required=True)
    asyncio.run(main(ap.parse_args().brain))
