"""Every ready answer of talk.py and personal.py, as it is really said: with "sir", with a name, and with neither. Nothing is said aloud."""
import json
import os
import re
import subprocess
import sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
import personal
import talk

HERE = os.path.dirname(os.path.abspath(talk.__file__))  # the folder of assistant.ps1, wherever this test is
bad = 0


def check(name, ok, more=""):
    global bad
    print(f"{'ok   ' if ok else 'FAIL '} {name}{'' if ok else f': {more}'}")
    bad += not ok


SERIOUS = {"help", "loss", "sad", "worried", "give up", "angry", "fight"}
answers = [(w, a) for w, _, x in talk.RULES for a in x if a != "{favourite}"] + [("favourite", a) for a in talk.FAVOURITE.values()] + [("personal", a) for a in personal.OURS]
answers = [(w, a.replace("{hello}", talk.hello(20))) for w, a in answers]
check("the name at most once, and never first", all(a.count("{name}") <= 1 and not re.search(r"(?:^|[.?!] )\{name\}", a) for _, a in answers), [a for _, a in answers if a.count("{name}") > 1 or re.search(r"(?:^|[.?!] )\{name\}", a)])
check("calm: no exclamation marks", not any("!" in a for _, a in answers), [a for _, a in answers if "!" in a])
check("his jokes are counted right", "fourteen" in str(answers) and len(talk.JOKES) == 14, len(talk.JOKES))
# After his question the person can answer without the name (voice_listen.py), so these must end with one.
open_ended = [a for w, a in answers if w in ("bored", "doing", "chat", "insult") and not re.search(r"\?$|happened today\.$", a)]
check("he waits for an answer where one is coming", not open_ended, open_ended)
check("greetings of the day", [talk.hello(h) for h in (3, 4, 11, 12, 16, 17, 23)] == ["Good evening", "Good morning", "Good morning", "Good afternoon", "Good afternoon", "Good evening", "Good evening"])
said = [talk.talk("hello")["text"] for _ in range(30)]
check("not always the same hello", len(set(said)) >= 3 and all(a != b for a, b in zip(said, said[1:])) and "{hello}" not in "".join(said), said)
script = r"""
$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = [Text.Encoding]::UTF8
. .\assistant.ps1 -LoadOnly -DryRun *> $null
$texts = [IO.File]::ReadAllText($env:MANNER, [Text.Encoding]::UTF8) | ConvertFrom-Json
$out = foreach ($who in @('Sam', 'sir'), @('Sam', ''), @('', '')) {
    $script:who = $who; function Get-Setting($Name, $Default) { switch ($Name) { 'name' { $script:who[0] } 'title' { $script:who[1] } default { $Default } } }
    , @($texts | ForEach-Object { $n = Get-Named $_; [string[]]@($n, (Get-SpokenText $n 600)) })
}
[Console]::Out.Write((ConvertTo-Json @($out) -Compress -Depth 4))
"""
import tempfile

with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, "texts.json")
    with open(f, "w", encoding="utf-8") as h:
        json.dump([a for _, a in answers], h)
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], capture_output=True, cwd=HERE, env={**os.environ, "MANNER": f}, stdin=subprocess.DEVNULL)
try:
    three = json.loads(r.stdout.decode("utf-8", "replace"))
except ValueError:
    three = []
    check("Windows PowerShell gave the texts", False, (r.stdout + r.stderr).decode("utf-8", "replace")[:600])
for who, flat in zip(("with sir", "with a name", "with neither"), three):
    flat = flat["value"] if isinstance(flat, dict) else flat
    pairs = [x["value"] if isinstance(x, dict) else x for x in flat]
    pairs = pairs if pairs and isinstance(pairs[0], list) else list(zip(pairs[::2], pairs[1::2]))
    wrong = [(shown, spoken) for shown, spoken in pairs if "{" in shown or re.search(r"^\W|,\s*[.?!]|\s,|,,|(?:^|[.?!] )sir\b", shown) or not spoken or len(spoken) < len(shown.replace('"', "")) - 2]
    check(f"{len(pairs)} answers are said whole, {who}", len(pairs) == len(answers) and not wrong, wrong[:6])
print("all passed" if not bad else f"{bad} failed")
sys.exit(bad > 0)
