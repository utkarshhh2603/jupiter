"""Tests for engine_relay.py. Run with the engine's own Python (it has the websockets package):

    engine\\env\\Scripts\\python.exe test_relay.py

A made-up brain and a made-up Windows program talk through the real relay. Nothing leaves this computer."""

import asyncio
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed, InvalidStatus

from engine_relay import Screen, question

failed = 0


def check(what, ok, more=""):
    global failed
    if not ok:
        failed += 1
        print(f"FAILED: {what} {more}")


SCREEN = Screen([
    {"n": 1, "role": "document", "title": "WhatsApp", "x": 0, "y": 0, "w": 1000, "h": 800},
    {"n": 2, "role": "cell", "title": "Priya  See you\ntomorrow", "x": 0, "y": 100, "w": 300, "h": 60},
    {"n": 3, "role": "field", "label": "Type a message", "x": 310, "y": 740, "w": 600, "h": 40},
    {"n": 4, "role": "button", "title": "Send", "x": 920, "y": 740, "w": 40, "h": 40},
    {"n": 5, "role": "button", "x": 0, "y": 0, "w": 10, "h": 10},
])

# ---- what a step is called ----
for line, words in {
    "press #4": 'press "Send"',
    "press #5": "press a button without a name",
    "press #99": "press a button without a name",
    "focus #3": 'select "Type a message"',
    'type #3 "hello"': 'type "hello" in "Type a message"',
    "click 20 120": 'click "Priya See you tomorrow"',
    "double 20 120 left": 'double-click "Priya See you tomorrow"',
    "click 600 300": "click in the picture",
    "press return": "press Enter",
    "wait 500": "wait 500",
}.items():
    check(line, SCREEN.words(line) == words, SCREEN.words(line))

# ---- how a question is worded ----
for summary, typed, box, words, never in [
    ("press return", "hello how are you", "Type a message", 'press Enter in "Type a message". That can send "hello how are you"', False),
    ("press return", "", "", "press Enter. That can send what is written there", False),
    ('press return (the focused element is field "To Rahul (work)", where Return may send)', "hi", "other", 'press Enter in "To Rahul (work)". That can send "hi"', False),
    ("press return (sends again: a message was already sent in turn 3 of this task)", "hi", "", 'press Enter. That can send "hi". It already sent something in this task', False),
    ('press #4 (button "Send")', "hi", "", 'press "Send". It wrote "hi" before', False),
    ("press #4", "", "", 'press "Send"', False),
    ("click 20 120", "", "", 'press "Priya See you tomorrow"', False),
    ("click 600 300", "", "", "click in the picture", False),
    ('press #9 (button "Pay now") (always asks: payment: button "Pay now")', "", "", 'press "Pay now". This may cost money', False),
    ('press #9 (button "Sign") (always asks: signature: button "Sign")', "", "", 'press "Sign". This signs for you', False),
    ('press #3 (button "Sign in") (always asks: credentials: button "Sign in")', "", "", 'press "Sign in". This is about signing in', False),
    ('type "hello (friend) \\"x\\"" (the focused element is unknown)', "", "", 'type "hello (friend) \\"x\\""', False),
    ('type "wikipedia.org\\n"', "", "Address and search bar", 'type "wikipedia.org\\n" in "Address and search bar"', False),
    ('type #4 "1234" (always asks: credentials: field "Password" is a password field)', "", "", "type into a box for a password or a code", True),
    ('type "1234" (always asks: credentials: field "PIN")', "", "", "type into a box for a password or a code", True),
    ("press ctrl+w", "", "", "press ctrl+w", False),
]:
    got = question(summary, SCREEN, typed, box)
    check(summary, got == (words, never), got)


got = question("press return", SCREEN, "hi", "", "Priya See you tomorrow")
check("who gets it", got == ('press Enter. That can send "hi". It opened "Priya See you tomorrow" before', False), got)
got = question('press #4 (button "Send")', SCREEN, "hi", "Type a message", "Priya See you tomorrow")
check("who gets it, with the button", got == ('press "Send". It wrote "hi" before and opened "Priya See you tomorrow"', False), got)

# ---- the relay itself ----
class Run:
    """One relay with a made-up brain behind it and a made-up Windows program in front."""

    def __init__(self, wait=None, chat=None, page=None):
        self.wait, self.chat, self.page = wait, chat, page

    async def __aenter__(self):
        self.at_brain, self.events = asyncio.Queue(), asyncio.Queue()
        self.brain = None
        connected = asyncio.Event()

        async def brain(ws):
            self.brain = ws
            connected.set()
            try:
                async for m in ws:
                    await self.at_brain.put(m)
            except ConnectionClosed:
                pass

        self.server = await serve(brain, "127.0.0.1", 0, compression=None, max_size=None)
        port = self.server.sockets[0].getsockname()[1]
        here = APP
        code = f"import sys; sys.path.insert(0, {here!r}); sys.argv = ['r']; import asyncio, engine_relay as r; r.WAIT, r.PAGE = {self.wait or 58}, {self.page or 4}; asyncio.run(r.main({port}))"
        self.process = await asyncio.create_subprocess_exec(
            sys.executable, "-B", "-c", code, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, limit=1 << 22)
        self.port = json.loads(await self.process.stdout.readline())["port"]

        async def read():
            async for line in self.process.stdout:
                line.decode("ascii")  # plain letters only: PowerShell reads this
                await self.events.put(json.loads(line))

        self.reader = asyncio.create_task(read())
        self.process.stdin.write(b"\xef\xbb\xbf")  # Windows PowerShell puts this mark first when the console uses UTF-8
        self.tell(task="say \u0928\u092e\u0938\u094d\u0924\u0947 \"now\"", **({} if self.chat is None else {"chat": self.chat}), **({"page": True} if self.page else {}))
        self.client = await connect(f"ws://127.0.0.1:{self.port}/v1/session", compression=None, max_size=None)
        await asyncio.wait_for(connected.wait(), 5)
        return self

    async def __aexit__(self, *a):
        if self.process.returncode is None:
            self.process.stdin.close()
            await asyncio.wait_for(self.process.wait(), 5)
        self.errors = (await self.process.stderr.read()).decode()
        check("the relay ends without an error", self.process.returncode == 0 and not self.errors, (self.process.returncode, self.errors[-400:]))
        self.reader.cancel()
        self.server.close()

    def tell(self, **message):
        self.process.stdin.write(json.dumps(message).encode() + b"\n")

    async def event(self):
        return await asyncio.wait_for(self.events.get(), 5)

    async def quiet(self, queue, seconds=0.4):
        try:
            return await asyncio.wait_for(queue.get(), seconds)
        except TimeoutError:
            return None


def message(kind, **data):
    return json.dumps({"type": kind, "id": "x", "ts": 1.0, "data": data})


async def passes_on():
    async with Run() as r:
        for m in (message("session.create", owner_nonce="abc"), b"\x01picture" * 1000, "not json", message("ax.elements", table="t1", unchanged=True)):
            await r.client.send(m)
            check("client to brain unchanged", await asyncio.wait_for(r.at_brain.get(), 5) == m)
        for m in (message("session.created", owner_proof="def"), b"\x03voice", "[1]", message("computer.label.updated", label="Working")):
            await r.brain.send(m)
            check("brain to client unchanged", await asyncio.wait_for(r.client.recv(), 5) == m)
        check("nothing was reported", r.events.empty())
        # The task goes in here, not on a command line.
        await r.client.send(message("input.text.append", text="placeholder", other=5))
        got = json.loads(await asyncio.wait_for(r.at_brain.get(), 5))
        check("the task is put in", got["data"] == {"text": "say \u0928\u092e\u0938\u094d\u0924\u0947 \"now\"", "other": 5}, got)


async def questions():
    async with Run() as r:
        await r.client.send(message("ax.elements", table="t1", elements=SCREEN.all))
        await r.at_brain.get()
        await r.brain.send(message("computer.commands", cmds=[{"cmd_id": "c0", "line": "press #2"}]))
        check("press", await r.event() == {"event": "step", "what": 'press "Priya See you tomorrow"'})
        await r.client.recv()
        await r.brain.send(message("computer.commands", cmds=[{"cmd_id": "c1", "line": "click 400 750"}, {"cmd_id": "c2", "line": 'type "hi Priya"'}]))
        check("click", await r.event() == {"event": "step", "what": 'click "Type a message"'})
        check("type", await r.event() == {"event": "step", "what": 'type "hi Priya"'})
        check("the commands reach the program", json.loads(await r.client.recv())["type"] == "computer.commands")
        for answer in (True, False):
            await r.brain.send(message("confirm.request", confirm_id=f"q{answer}", cmd_id="c3", summary="press return", countdown_s=60))
            e = await r.event()
            check("the question names the box and the text", e["event"] == "ask" and e["what"] == 'press Enter in "Type a message". That can send "hi Priya". It opened "Priya See you tomorrow" before', e)
            check("no answer without the person", await r.quiet(r.at_brain) is None)
            r.tell(answer="something else", approved=True)
            check("an answer to another question changes nothing", await r.quiet(r.at_brain) is None)
            r.tell(answer=e["id"], approved=answer)
            got = json.loads(await asyncio.wait_for(r.at_brain.get(), 5))
            check("the answer is passed on", got["type"] == "confirm.reply" and got["data"] == {"confirm_id": f"q{answer}", "approved": answer}, got)
            check("and reported", (await r.event())["approved"] is answer)
            r.tell(answer=e["id"], approved=True)
            check("only once", await r.quiet(r.at_brain) is None)
        for bad in ("yes", 1, None, "true"):
            await r.brain.send(message("confirm.request", confirm_id="q3", cmd_id="c3", summary="press return"))
            await r.event()
            r.tell(answer="q3", approved=bad)
            check(f"{bad!r} is not a yes", json.loads(await r.at_brain.get())["data"]["approved"] is False)
            await r.event()
        await r.brain.send(message("confirm.request", confirm_id="q4", cmd_id="c4", summary='type #3 "1234" (always asks: credentials: field "Password" is a password field)'))
        check("a password is refused", (await r.event())["event"] == "refused")
        check("at once", json.loads(await asyncio.wait_for(r.at_brain.get(), 5))["data"] == {"confirm_id": "q4", "approved": False})
        check("the program never sees a question", await r.quiet_client() is None)


async def quiet_client(self):
    try:
        return await asyncio.wait_for(self.client.recv(), 0.4)
    except TimeoutError:
        return None


Run.quiet_client = quiet_client


async def names():
    """ "press #2" is about the list the AI was shown, and not about the newest one, where 2 is somebody else."""
    async with Run() as r:
        other = [{**e, "title": "Rahul"} if e["n"] == 2 else e for e in SCREEN.all]
        await r.client.send(message("ax.elements", table="t1", elements=SCREEN.all))
        await r.client.send(message("ax.elements", table="t2", elements=other))
        for _ in range(2):
            await r.at_brain.get()

        async def press(table):
            await r.brain.send(message("computer.commands", cmds=[{"cmd_id": "c1", "line": "press #2", "element": {"table": table, "n": 2}}]))
            return (await r.event())["what"]

        check("the newest list", (got := await press("t2")) == 'press "Rahul"', got)
        check("the list before", (got := await press("t1")) == 'press "Priya See you tomorrow"', got)
        await r.brain.send(message("confirm.request", confirm_id="q", cmd_id="c2", summary="press return"))
        check("the question names the right chat", 'It opened "Priya See you tomorrow" before' in (got := (await r.event())["what"]), got)
        for i in range(8):
            await r.client.send(message("ax.elements", table=f"n{i}", elements=other))
            await r.at_brain.get()
        check("a list that is gone: the newest one", (got := await press("t1")) == 'press "Rahul"', got)
        await r.brain.send(message("computer.commands", cmds=[{"cmd_id": "c3", "line": "task done 15"}, {"cmd_id": "c4", "line": 'note "x"'}, {"cmd_id": "c4", "line": "wait 0"}, {"cmd_id": "c5", "line": "wait 100"}]))
        check("the AI's own notes are not steps", (got := await r.event()) == {"event": "step", "what": "wait 100"}, got)
        await r.client.send(message("computer.command.results", results=[{"cmd_id": "c1", "ok": False, "error": "stale_target"}, {"cmd_id": "c5", "ok": False, "error": "off_target_window"}]))
        check("looking again is no problem", (got := await r.event()) == {"event": "problem", "what": "off_target_window"}, got)
        got = json.loads(await r.at_brain.get())["data"]["results"]
        check("the brain is told all the same", [x["error"] for x in got] == ["stale_target", "off_target_window"], got)


async def no_answer():
    async with Run(wait=1) as r:
        await r.brain.send(message("confirm.request", confirm_id="q1", cmd_id="c1", summary="press return"))
        await r.event()
        got = json.loads(await asyncio.wait_for(r.at_brain.get(), 5))
        check("no answer in time is a no", got["data"] == {"confirm_id": "q1", "approved": False}, got)


async def results():
    async with Run() as r:
        await r.client.send(message("computer.command.results", results=[{"cmd_id": "c1", "ok": False, "error": "bad_command: shortcuts with modifiers need drive mode on Windows"}]))
        got = json.loads(await r.at_brain.get())
        check("a refused shortcut lets the AI go on", got["data"]["results"][0]["error"].startswith("element_no_press: "), got)
        check("and is reported", (await r.event())["event"] == "problem")
        other = message("computer.command.results", results=[{"cmd_id": "c1", "ok": False, "error": "off_target_window"}, {"cmd_id": "c2", "ok": True}])
        await r.client.send(other)
        check("other refusals go through as they are", await r.at_brain.get() == other)
        check("reported", await r.event() == {"event": "problem", "what": "off_target_window"})
        await r.brain.send(message("say", text="\u0915\u094d\u092f\u093e?"))
        check("what it says", await r.event() == {"event": "say", "text": "\u0915\u094d\u092f\u093e?"})
        await r.brain.send(message("error", code="max_turns", message="Stopped after 10 turns"))
        check("an error", await r.event() == {"event": "problem", "code": "max_turns", "what": "Stopped after 10 turns"})
        await r.brain.send(message("task.updated", task_id="1", title="t", state="active", notes=["n"], origin="user"))
        await r.brain.send(message("task.updated", task_id="1", title="t", state="done", notes=["first", "8 x 8 = 64"], origin="user"))
        check("the result", await r.event() == {"event": "end", "done": True, "note": "8 x 8 = 64"})
        await r.brain.send(message("computer.commands", cmds=[{"cmd_id": "c9", "line": 'done "It says \\"8 x 8\\" is\\n64."'}]))
        for state, note, want in (("done", "", 'It says "8 x 8" is 64.'), ("done", "verified complete by step_done (p=0.97) without another planner turn", 'It says "8 x 8" is 64.'),
                                  ("done", "other", "other"), ("stopped", "could not verify", "could not verify")):
            await r.brain.send(message("task.updated", task_id="1", title="t", state=state, notes=[note] if note else [], origin="user"))
            got = await r.event()
            check(f"the AI's own words, state {state}, note {note[:20]!r}", got == {"event": "end", "done": state == "done", "note": want}, got)
        await r.brain.close(1000, "bye")
        check("the end", await r.event() == {"event": "closed"})
        await asyncio.wait_for(r.process.wait(), 5)


async def pages():
    """On a web page the brain gets the task only once it knows what is on it."""
    window = [{"n": 1, "role": "button", "title": "Close", "x": 960, "y": 0, "w": 40, "h": 30}]
    empty = window + [{"n": 2, "role": "document", "title": "WhatsApp", "x": 0, "y": 40, "w": 1000, "h": 760}]
    async with Run(page=30) as r:
        await r.client.send(message("ax.elements", table="t1", elements=window))
        check("the window is listed", json.loads(await r.at_brain.get())["type"] == "ax.elements")
        await r.client.send(message("input.text.append", text="placeholder"))
        check("the task waits", await r.quiet(r.at_brain) is None)
        for table, more in (("t2", {"unchanged": True}), ("t3", {"elements": empty}), ("t4", {"elements": SCREEN.all})):
            await r.client.send(message("ax.elements", table=table, **more))
            check(f"{table} goes on", json.loads(await asyncio.wait_for(r.at_brain.get(), 5))["data"]["table"] == table)
            if table != "t4":
                check(f"the task still waits after {table}", await r.quiet(r.at_brain) is None)
        got = json.loads(await asyncio.wait_for(r.at_brain.get(), 5))
        check("the task comes right after the page", got["type"] == "input.text.append" and got["data"]["text"].startswith("say "), got)
        await r.client.send(message("ax.elements", table="t5", elements=SCREEN.all))
        check("and only once", json.loads(await r.at_brain.get())["data"]["table"] == "t5" and await r.quiet(r.at_brain) is None)
    async with Run(page=30) as r:
        await r.client.send(message("ax.elements", table="t1", elements=SCREEN.all))
        await r.at_brain.get()
        await r.client.send(message("input.text.append", text="placeholder"))
        check("no wait when the page is known", json.loads(await asyncio.wait_for(r.at_brain.get(), 1))["type"] == "input.text.append")
    async with Run(page=1) as r:
        await r.client.send(message("input.text.append", text="placeholder"))
        check("not yet", await r.quiet(r.at_brain) is None)
        check("never longer than the limit", json.loads(await asyncio.wait_for(r.at_brain.get(), 2))["type"] == "input.text.append")
    async with Run(page=1) as r:
        await r.client.send(message("input.text.append", text="placeholder"))
        await r.client.close()  # ends while the task still waits: no error, see __aexit__


async def looks():
    """In messages: after it opened a chat the AI has to look before it writes. Buttons and agreed steps are never changed."""
    for chat in (True, False):
        async with Run(chat=chat) as r:
            other = [{**e, "title": "Rahul"} if e["n"] == 2 else e for e in SCREEN.all]

            async def result(line, cmd_id, elements=SCREEN.all, asked=False):
                await r.client.send(message("ax.elements", table="t1", elements=elements))
                await r.at_brain.get()
                if asked:
                    await r.brain.send(message("confirm.request", confirm_id="q", cmd_id=cmd_id, summary=line))
                    r.tell(answer=(await r.event())["id"], approved=True)
                    await r.at_brain.get()
                    await r.event()
                await r.brain.send(message("computer.commands", cmds=[{"cmd_id": cmd_id, "line": line}]))
                await r.event()
                await r.client.recv()
                await r.client.send(message("computer.command.results", results=[{"cmd_id": cmd_id, "ok": True, "at": 5.0}]))
                return json.loads(await r.at_brain.get())["data"]["results"][0]

            fine = lambda c: {"cmd_id": c, "ok": True, "at": 5.0}
            look = lambda c: {"cmd_id": c, "ok": False, "at": 5.0, "error": "stale_target"} if chat else fine(c)
            check(f"a chat was opened, messages {chat}", (got := await result("press #2", "c1")) == look("c1"), got)
            check("the same chat again", (got := await result("press #2", "c2")) == fine("c2"), got)
            for i, line in enumerate(("click 400 750", 'type "hi"', "press return", "press #4", "press #5", "click 5 5", "wait 500")):
                check(f"never changed: {line}", (got := await result(line, f"d{i}")) == fine(f"d{i}"), got)
            check("another chat, by its place", (got := await result("click 20 120", "c3", other)) == look("c3"), got)
            check("a step the person agreed to", (got := await result("press #2", "c4", asked=True)) == fine("c4"), got)
            check("nothing was called a problem", r.events.empty())


async def strangers():
    async with Run() as r:
        for options, what in (({}, "a second connection"), ({"origin": "http://evil.example"}, "a web page")):
            try:
                ws = await connect(f"ws://127.0.0.1:{r.port}/v1/session", compression=None, **options)
                await asyncio.wait_for(ws.recv(), 3)
                check(f"{what} is refused", False)
            except (ConnectionClosed, InvalidStatus):
                pass
        await r.client.send("still here")
        check("the first connection goes on", await asyncio.wait_for(r.at_brain.get(), 5) == "still here")


async def main():
    await asyncio.gather(passes_on(), questions(), names(), no_answer(), results(), pages(), looks(), strangers())


asyncio.run(asyncio.wait_for(main(), 60))
print("test_relay: all passed" if not failed else f"test_relay: {failed} FAILED")
sys.exit(1 if failed else 0)
