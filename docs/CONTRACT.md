# How Jupiter works

Windows 11, Windows PowerShell 5.1, Python 3.12. [README.md](../README.md) tells how to install it.

The name "Jupiter" is in grammar.py (`NAME` and `SPELLINGS`) and in the messages to the person. "The engine" in `engine\` is a part of the
open-source program Freefall (see `engine\ABOUT.txt`); its own code and settings keep that name.

    voice_listen.py --(one JSON object per line on stdout)--> assistant.ps1 --> apps.ps1 / quick.ps1 / media.ps1 / helper.ps1 / speak.ps1 / engine.ps1
    engine.ps1 --> the engine's Windows program <--> engine_relay.py <--> the engine's brain --> Google Gemini

`voice_listen.py` handles each phrase in this order: loud enough to be near (`nearby`; `moving_floor` follows the sound of the room, so that a song does not keep a phrase from ending), the person's voice
(`speaker.py`, model in `speaker\`), words (Whisper), the name "Jupiter" first (`grammar.command`), the command.

## Files

In `app\`, if nothing else is said.

| Part | Files |
|---|---|
| Hearing and understanding | `voice_listen.py`, `speaker.py`, `grammar.py`, `library.py`, `well-known.txt` |
| What was meant, when the fixed rules are not sure | `brain.ps1` |
| Apps, windows and players | `apps.json`, `apps.ps1`, `media.ps1` |
| Pages, windows, the laptop and the camera, without the AI | `quick.ps1` |
| Timers, notes, files, weather, routines, what it was taught, settings | `helpers.py`, `helper.ps1` |
| Small answers: units, dates, spelling, the clock, money, numbers | `answers.py`, `everyday.py` |
| Sentences that are corrected halfway | `mended.py` |
| Hindi in its own letters | `hindi.py` |
| Conversation; what stays on the laptop | `talk.py`, `personal.py` |
| Speaking | `speak.ps1`, `human_voice.py` |
| Bigger tasks, with the engine and Gemini | `engine.ps1`, `engine_relay.py`, `set-gemini-key.ps1`, `engine\` |
| The part that joins them | `assistant.ps1` |
| Tests | `tests\`, with the sentences in `tests\sentences\`; `test-all.ps1` runs them all |

## Commands (stdout of voice_listen.py, ASCII-only JSON, one per line)

| action | other fields | example of what is said, after "Jupiter" |
|---|---|---|
| `open` | `app`: an app id from apps.json; sometimes `query`: words to search for, without the AI, or `page` (YouTube: home, shorts, subscriptions, history, later, liked) | "open Chrome", "calculator kholo", "search lofi beats on YouTube" |
| `openwrite` | `app`: an app id with `typing` true (not YouTube, Spotify, WhatsApp: there a place to write comes first), `text` | "open notepad and write hello world" |
| `close` | `app`: an app id from apps.json, `tab` (the tab in front) or `front` (the allowed app in front; in Brave only the tab) | "close calculator", "calculator band karo", "close it" |
| `folder` | `folder`: downloads, documents, desktop, pictures, music, videos | "open my downloads folder" |
| `write` | `text` | "write good morning", "hello likho" |
| `edit` | `edit`: newline, delete_that, delete_word, select_all, copy, cut, paste, undo, redo, save, enter | "delete that", "sab select karo", "send it" |
| `task` | `task`: the request in the person's words, `app`: app id or "" (the app in front), sometimes `query`: what to open the results for first. With `sum` (the keys for Calculator, "23*24") or `last` (the video watched last) it is done without the AI | "calculate 5 plus 6 times 7", "play Believer": anything that no other row covers |
| `task` with app `whatsapp` | from `message.py`: `to` (in English letters), `text` ("" : only open the chat), sometimes `also` (other names to look for: mom, mummy), `call`. Instead of `to` there can be `who`: `self` (the chat marked "(You)", looked for with the setting `name`), `last` (him, her, or nobody was named: the chat opened in the last 5 minutes) or `ask`. Without both nothing is done. A task without an app never goes to WhatsApp | "tell Neha that I am late", "open the chat with Neha" |
| `media` | `do`: a list of play, pause, next, previous, mute, unmute, "volume 50", "volume +10", "seek 3600" (seconds from the beginning), "seek +30", "seek -10", "shuffle on", "shuffle off", "repeat one", "repeat on", "repeat off"; `app` or ""; `task`: the words, for the AI when no player answers | "pause", "volume up", "gaana band karo" |
| `unclear` | `heard` | "close 45": a close without a known app. The person is asked to say it again |
| `screen` | `on`: true or false; `app` or "". `else`: "minimize" for "minimize it": the window, when nothing is in full screen | "full screen", "remove full screen" |
| `page` | `do`: up, down, top, bottom, back, forward, refresh, "next tab", "previous tab", "tab 2", "tab last", "reopen tab", "zoom in", "zoom out", "zoom normal", "skip ad", "subtitles on", "subtitles off", "next short", "previous short", "faster", "slower", "normal speed", "speed 1.5" (YouTube's own keys, only with a video open and no text box in use); `n`: how far (0 a little, 1 as usual, 3 a lot); `app` or ""; `task` | "scroll down a little", "skip the ad" |
| `window` | `do`: minimize, maximize, restore, desktop (all away), undo (all back), left, right (half of the screen), front, other (the window from before); `app` or "" for the one in front | "minimize Brave", "show the desktop" |
| `laptop` | `do`: "brightness 50", "brightness +20", battery, time, date, screenshot, lock, wifi, bluetooth, "wifi off", "bluetooth on"; sleep, shutdown, restart (with `ask`: only after a yes and a countdown of 10 seconds) | "increase the brightness" |
| `timer` | `do`: start (`instead`: takes the place of the one set just before), ask, left, cancel, snooze, not later; `kind`: timer, alarm, reminder, action (with `steps`: done later); `label`; `seconds`, or `h`, `m`, `half` ("either": before or after noon is not known), `day`; `all`; `every` (daily, weekdays, weekends or "Monday,Thursday") or `everySeconds` when it comes again; `again` (cancel only what comes again) | "remind me at 6 to call mom" |
| `note` | `do`: add (`items`), show, remove (`what`), clear, restore, secret (a password: refused) | "add milk to my list" |
| `file` | `do`: latest, find (`name`, `open`); `kind`: "", pdf, document, presentation, sheet, picture, video, song, screenshot, photo, recording (camera), folder | "find the file resume" |
| `weather` | `do`: show, rain, city; `city`; `day`: "", tomorrow or a weekday | "will it rain today" |
| `routine` | `do`: run (`name`, `steps`: a list of commands), show (`names`, `wrong`) | "study mode" |
| `own` | `do`: again, undo level, ask name, brief, song (what plays now) | "good morning" |
| `learn` | `do`: add, alias, taken, step (`name`, `text`), forget (`name`), show, clear, restore, how, unclear, secret | "when I say movie time, open Hotstar" |
| `setting` | `what`: speak, follow, autostart, dot; `value` | "be quiet", "always need your name" |
| `camera` | `do`: photo, record, stop | "take a picture" |
| `pick` | `n`: 1 to 5; `file`: true when a file was named ("the third file"). Within 90 seconds of a list of files it means that list; `task`: the words, for the AI when it does not work | "play the second video" |
| `lyrics` | `app`: "", spotify or brave; `song` and `query`: the words, or "". `off`: true closes them | "open lyrics", "open lyrics of blue" |
| `yes` / `no` | `named`: false when it was said without the name | "yes do it", "haan karo" / "no", "cancel", "mat karo", "stop" |
| `called` | | "Jupiter" alone: the next phrase, within 8 seconds, needs no name |
| `unknown_app` | `heard`: the name | "open Telegram" (assistant explains why not) |
| `stop` | | "stop listening", "band karo sunna" |

| `think` | `said`: the words, `rules`: what the fixed rules made of them (a list of commands, can be empty) | "play something new by them", "who sings this" |

`think` is printed only with `--think` (there is a Gemini key and no `-NoBrain`). `grammar.for_brain` decides: a guess of the rules (`unclear`,
`unknown_app`, an AI task without a `query`, words that point back such as "the same") or a request that no rule knows. With `--think` every
command that is not private has `said`. `PRIVATE` in grammar.py holds back messages, words to write, secrets, and whatever sends, deletes or
pays: these get neither `think` nor `said`. `assistant.ps1` (`Step-Think`) also keeps back what names a blocked app.
`brain.ps1` sends the words and the last requests (at most 8, 15 minutes, only in memory) to Gemini: never sound, window titles, the song that
plays, messages or learned names as such. It answers with steps from a fixed list (`$BrainDo`). `ConvertTo-BrainCommands` checks each one and turns
it into the commands above, or into `show` (a text for the person; `kind`: answer, ask, song, time, cannot, nothing), so every refusal and every
question before sending or deleting still applies. It can never say yes, type or send. The second model is asked when the first takes over
1.5 seconds; after 7 seconds the fixed rules decide. The log has the request, never the answer. While an AI task runs nothing is thought about.
`test_brain.ps1` uses a stand-in for Google; `-Live` asks the real one made-up sentences.

Every line also has `at`: the time the person STOPPED speaking, as a Unix time in seconds (a number).
`assistant.ps1` uses it to drop anything said while it was busy, so old words never run late.

`voice_listen.py` gets app ids and spoken names from `apps.json`, so the two never disagree.
Anything that is not clearly a command prints nothing on stdout.

`open` and `task` can have `new`: `tab` or `window`, only when the person asked for one. Without it a video or a search opens in
the tab that already shows YouTube, the website or search results (`Open-VaInTab`), else in one new tab. Other pages are not replaced.

Several requests in one sentence ("close Spotify and open YouTube") are several lines, in order. In grammar.py the first command
has the others in `then`, which is never printed. An AI task to play something can only be the first (then only `media`, `screen`
and `lyrics` follow) or the last.

`grammar.find_command` tries, in this order: the words without "um", "yaar" and the like, and only the corrected part after "no, I mean"
(`tidy`); the exact forms (`find_exact`); the everyday words, when every single word is listed (`gist`); the AI. "Don't ..." is `no`.
Sentences and what they must do are in `people_*.txt`: `test_people.py` checks the understanding, `test_whole.ps1` the whole way
in "say only" mode. Your own sentences can go in `%LOCALAPPDATA%\VoiceAssistant\test-sentences.txt`, outside this folder.

`open`, `close` and `task` can have `site`: an id from the list `sites` in apps.json (Hotstar, Netflix, Prime Video).
`app` is then the browser. While the engine works, `open`, `close`, `openwrite`, `folder` and `task` end the run and are
done next; `media` is done at once beside it; the same task again is ignored; `write` and `edit` are skipped.
`screen`, `lyrics`, `page`, `window` and `camera` are done right after the run, `laptop` at once beside it.

`my-names.txt` (in `%LOCALAPPDATA%\VoiceAssistant`, one name per line) has names the person uses often. `grammar.correct` puts a name
in where the words sound the same. Never in messages or dictated words. Only the small speech model gets them as a hint.

`learned.json` (same folder, never in this one) has names and titles from the person's last month of YouTube (Brave's history, only
youtube.com) and Spotify (its own files). `library.py` reads those files, never writes to them,
and runs only when the person starts it. `well-known.txt` has famous names. When something is to be played or
searched for, `Listener.meant` compares the closest names with the sound itself (`Recognizer.fit`, about 0.1 s) and puts one in only
when it fits. A learned song asked for by its title alone is searched for on Spotify together with its singer.

Who is heard: only the person whose voice is in `my-voice.json`, and only after the name. Exceptions: "yes do it" and
"no" need no name for 30 seconds after a `task` command and while the engine runs. While it runs (the `--quiet-file`
exists) a clear "stop" from anybody is passed on as `no`. Without answers to other people (setting `guests`) a phrase in another voice is dropped before it is turned into
words. A phrase that is only perhaps the person's voice is never carried out: they are asked to say it again.

With `--why` (added when there is a log) the listener also prints `{"action": "missed", "why": voice|maybe|noise|name|unclear|soft, "seconds", "margin",
"level", "room", "at"}` for a phrase that it heard and did not follow. `Read-Command` writes it to the log and nothing else sees it.

The camera is used only when the person's own words ask for a picture or a recording: the rules in grammar.py must fit the whole
sentence, and `ConvertTo-BrainCommands` looks for such a word in the sentence itself, so a guess of Gemini can never start it.
`quick.ps1` presses buttons by their names (Windows UI Automation) and sends keys only to the window in front, never letters.
`quick_command` in grammar.py is tried before every other rule except "stop" and "close it", and only fits whole sentences.

`helpers.py` has the rules for timers, notes, files, the weather, routines, the laptop, windows and settings; `grammar.command` tries them first.
`talk.py`: conversation. Whole sentences only, so "I am bored, play something" stays a task. The answers never do anything. `{name}` and `{owner}` are filled in by `Get-Named`; the name is only in settings.json. Manner: a calm British butler, short and a little dry; `{name}` at most once, never first; no exclamation marks; serious answers stay plain (`test_manner.py`). `Get-Regret` makes problems polite, aloud only. The brain writes `{name}` too: `Show-Words` fills it in, and the question that goes back to the brain keeps the placeholder. Tasks stay silent, questions before sending or shutting down stay literal.

`hindi.py`: Whisper writes spoken Hindi in Hindi letters; `latin()` writes it the way the rules read it. `command()` looks a second time with that when the first look was not sure. Words to write or to send stay as they were said.
`Listener.which_app`: when no app was clear, or "open Word" was heard, the sound is read a second time with WhatsApp in the hint. For Word it changes only when WhatsApp fits the sound better, and never for "close".

`Listener.in_hindi`: spoken Hindi of which nothing clear was understood is read a second time without the English hint. Never for a yes, for words to write or for WhatsApp; the name must be in the first reading; private in one of the two means that nothing goes out. `nearest_order`: is it still unclear, the sound is compared with the simple orders in `hindi.ORDERS`, and only a clear winner counts.
Setting `strict` (off at first, "Jupiter, strict privacy"): an unclear sentence goes to the AI only when `personal.asks()` finds a question, an order or a topic in it. Else the answer is `KEPT`. Without that setting too, a sentence that is held back and is no question, order or topic is no task for the app in front.
`mended.py`: the first look at a sentence: "for five, no, ten minutes" is ten minutes, "open Brave, no, forget it" does nothing. Words to write or to send stay as they were said.
`personal.py`: what people tell about themselves (numbers, addresses, secrets, money, health, appointments). `personal()` has fixed rules; `stays()` is the last look before the brain, for
statements that nothing understood. Both answer with kind "talk", so `for_brain` passes nothing on and the log has no words. `people_private.txt` with `test_learn.py` checks that. Kind "answer" is private too.
Other people (`Listener.guest`): only a sentence with the name in it gets an answer: `guest` with `do` hi, no or unsure. "no" needs a second of speech and a voice that is clearly different; otherwise it asks. Their words are turned into text on the laptop, but never shown, logged, kept or sent, and never carried out.
`helpers.later`: "pause in 20 minutes". Only what `helpers.harmless` allows (the player, the volume, full screen, windows, brightness, opening an app); `Invoke-Planned` looks once more, because the steps come from a file. Never the AI, writing, sending, closing or power.
A plan waits while the AI works or a question is open, and is left out when it is more than 10 minutes late.
`helpers.private` names what never goes to Gemini: timers, reminders, notes, files, routines, what it was taught and the person's city.
`human_voice.py` (Kokoro-82M) is a program of its own that `speak.ps1` keeps open; its model is in `%LOCALAPPDATA%\VoiceAssistant\human-voice`, not in OneDrive. Without it, or when it fails, the voice of Windows speaks. Every voice in it must be clearly different from the person's (`speaker.py`), or Jupiter could obey itself.
`answers.py` answers small things on this laptop (units, dates, spelling, chance) with a `show` command; `answers.now` is the clock, so tests can set it. `own`: again, undo level, ask name, brief, song (what plays now).
Teaching ("when I say X, do Y") is `helpers.learn`. What is taught must fit the normal rules (`steps_of`), so questions, blocked apps and the yes stay the same; a name that
does something already is refused (`taken`). `Invoke-Learn` writes it into `my-routines.txt`: "X: Y", or "X = Y" for another word (`helpers.meant` puts Y in its place, but never in words to write, to note or to send).

Going on without the name: for 8 seconds after a command `Listener` also takes `helpers.follow_up`, only in a voice that is surely the person's, and only
for what does no harm (player, volume, page, window, open, time, battery, brightness). All other words are dropped: not shown, not logged, not sent.

Jupiter's own voice: `speak.ps1` writes to the `--talk-file` when it speaks, whether an alarm rings, and whether a question of Jupiter is open (then its yes or no needs no name). It gets only answers and problems, never what
the AI saw, messages or dictated words. With `--dot` the listener also prints `{"dot": "ready" | "hearing" | "thinking" | "silent"}`; `Assistant.Listener` keeps
those lines for the dot, and nothing else sees them.

Files: only names are read. `Open-FoundFile` opens what is in `$OPENS` and only shows everything else; nothing is changed, moved, deleted or sent.
Shutting down never forces a program to close (no `/f`, and no time for `/t`, which would imply it). Only one Jupiter runs at a time (a mutex).
"Start with Windows" is one shortcut in the Startup folder: no registry. It is off until the person asks for it.

A `media` command with an `app` changes the sound of that program only (`Set-AppSound`), never the laptop's.

## apps.json

    {"apps": [{"id": "chrome", "title": "Google Chrome", "say": ["chrome", "google chrome", "क्रोम"],
               "launch": {...owner decides...}, "typing": true, "ai": true, "windows": ["chrome.exe"]}],
     "blocked": [{"title": "Telegram", "say": ["telegram"], "why": "private messages", "windows": ["Telegram.exe"]}]}

- `typing`: the assistant may type or press edit keys in this app.
- `ai`: the engine may see and use this app. Default is false. Only for apps opened in a clean
  state that shows no personal data (a browser in guest mode, a blank document, Paint, Calculator), or with `whole`.
- `whole`: the engine may see and use the person's own windows of this app, signed in. Only Brave (with YouTube and WhatsApp
  Web in it), Spotify and WhatsApp. This has risks: see "Before you use it" in README.md.
- `chat`: the app is for messages. Its requests are never logged, and the AI must look again after it opened a chat.
- `closeToo`: "close WhatsApp" closes that other app when this one is not open. "WhatsApp on Brave" means that other app.
- The WhatsApp app shows other programs none of its chats, so the engine never works there. `whatsapp.ps1` does it: it finds the chat, compares the
  name at the top, writes, asks, and sends after a yes. It reads WhatsApp's own window with the text recognition of Windows, on this
  computer and in memory only. Never save, log or send what it reads. Tasks for `whatsappweb` (only when "Web" was said) go to the engine.
- `tips`: at most 5 short lines for the AI about this app, 200 letters each (the engine's own limits). The engine gets them as the user's notes.
- `launch.kind` `page`: a window of the browser `in` that shows only the page `url`. `launch.search`: the link for a `query`.
- `launch.tab`: an ordinary tab of the person's own browser window instead (YouTube). "Close" then presses Ctrl+W, only while that page is in front.
- "Play X on YouTube" is done without the AI: search, then the first link that is a video. "Close" with app `tab` closes the tab in front.
  `launch.title`: how the window's title looks. `launch.own`: with the person's own profile.
- `sites`: websites opened by a fixed link in the browser `in`; `page` is what the window's title must match.
- `closeAny`: "close" may close every window of this app, because nothing can be lost (Calculator, Spotify, Media Player, Settings).
- After a question without an answer from the brain nothing is done: a question is never a task for the app in front (`$QUESTION` in assistant.ps1).
- `blocked`: never opened, typed into or shown to the AI. With `always`, a page of it stops the AI in Brave too (banks,
  payments, password managers).

## PowerShell functions

    apps.ps1:      Get-AppList; Open-App -Id <id> [-Query <words>] [-Reuse] [-New tab|window]; Close-App -Id <id>; Open-Folder -Name <name>; Open-NoteFile
                   -Reuse takes the app's open window instead of a new one, unless there is a query
                   Send-Words -Text <text>; Send-Edit -Name <edit>
                   Test-FrontAllowed   -> $true only if the front window is one the assistant opened, or belongs to
                                          a `whole` app, and its app has typing = true
                   Get-FrontApp        -> the id of that app, or nothing
                   Show-AssistantWindow -Handle <h> -> brings it to the front; $true when it is there
                   Get-AssistantWindows -> Handle, ProcessId, ProcessName (with .exe), Title, AppId, Ai, AiWhy
                                          per opened window. Windows the engine may not see right now are
                                          left out; -All lists them too
                   Open-App and Close-App take -Site <id>, with the browser as -Id
    media.ps1:     Invoke-Media -Do <list> [-Program <pattern>] -> Ok, Message, and Left: what no player did
    engine.ps1:  Test-EngineReady  -> object with Ready and Why (never contains the key)
                   Test-EngineOtherWindows -App <id> -> $true if the app has windows the assistant did not open
                   Invoke-Engine -Task <text> -App <id> [-Heard <scriptblock>]
                                       -> object with Ok, Message (what the AI said at the end) and LogAs (the words
                                          for the log, when Message holds what the AI read). While the engine runs,
                                          Heard is called at least 4 times a second and returns what the person
                                          said: objects with Answer ('yes', 'no', or 'other' for a new request, which ends the run) and At (the time). They answer
                                          the engine's open question; a no without a question stops the run at once
                   Show-EngineNote <title> <text> <seconds> [-Question]
                                       -> the small window in the corner. .Answer is 'yes', 'no' or nothing.
                                          It never takes the keyboard
    engine_relay.py: passes everything between the engine's program and its brain, and only
                   - hands the engine's questions to engine.ps1 and the person's answers back. No answer in 58 seconds is a no
                   - puts the request in here, never on a command line; for a web page only after the page is listed
                   - reports the steps and the AI's words; refuses to type into password boxes
                   - makes the AI take another picture after it opened a chat, before it can write

Each function returns an object with Ok and Message, with a clear message for the person instead of throwing.
Open-App can take up to 15 seconds for a slow app.
Dot-sourcing a file defines functions and does nothing else. Every function that opens, types or
starts the engine takes `-WhatIf`-style dry mode through `$script:AssistantDryRun = $true`: it then
only reports what it would do.

## Rules for changes

1. Privacy first. Blocked apps are never opened, typed into, or in a screenshot sent to a model. The person's own Brave,
   Spotify and WhatsApp are not blocked (see `whole`), but banks, payments and password managers stay so, in Brave too.
2. Never print, log, save to a file, or pass on a command line: API keys, dictated audio, dictated words, passwords.
   One exception: what they tell it to note or to remind them of is kept in `notes.txt` and
   `timers.json` in `%LOCALAPPDATA%\VoiceAssistant`, never in the log and never sent.
   The log (`%LOCALAPPDATA%\VoiceAssistant\log.txt`) has commands and results only, never words to search for or send, or
   what the AI read. A search opens a link, so its words are in the browser's history and on that program's command line.
   `my-voice.json` next to it has the person's voice as 192 numbers. No sound is kept. Of what it heard and did not follow, also from
   other people, the log has only the time, the reason, the length and the loudness; never words, and nothing that describes the voice.
   How alike a voice was is written only when it was close to the person's own.
3. The engine's own safety checks stay on. Never use `--no-confirm`, never edit the engine's code,
   never answer its questions for the person.
4. Ordinary AI tasks start at once. Tasks in a `chat` app, or about sending,
   deleting, buying and the like (`Test-AskFirst`), run only after a yes for that exact task, spoken or clicked in the small
   window; with `-AskFirst` every task. Each question of the engine's own (sending, deleting, paying, signing in) always
   needs a yes. A yes said before the question does not count.
5. No shells, registry, admin tools, exam software or remote control apps in the allowed list.
