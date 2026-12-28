# Jupiter

A voice assistant for Windows 11 that understands English, Hindi and a mix of both. It answers only to its name and to your voice.

> "Jupiter, YouTube pe Believer chalao" · "Jupiter, close Spotify and open YouTube" · "Jupiter, awaaz badhao"

- **Speech stays on your laptop.** Whisper turns your voice into words there. The sound is never saved or sent.
- **Clear requests work without an AI service:** open and close apps, play videos on YouTube, search on YouTube and Spotify, pause and
  volume (of the laptop or of one app), full screen, lyrics, sums, dictation, another place in a video ("go to 1 hour"), scrolling and tabs,
  windows side by side, brightness, battery, screenshots, timers and reminders, a list, finding files, Wi-Fi, lock and shut down (it asks
  first), your own routines. The weather comes from [Open-Meteo](https://open-meteo.com). Also the camera, only when you ask for a picture or a recording,
  and "record my screen" (without sound, into your Videos folder).
- **Unclear ones are understood too:** "play something new by them", "close both", "who sings this". Then Google Gemini is asked what you
  meant. It can only choose from what Jupiter can already do.
- **WhatsApp messages in the desktop app:** "tell Neha on WhatsApp that I will be late". It finds the chat, writes the words and asks before it
  sends. Without the AI: Windows reads the names in the WhatsApp window, on your laptop.
- **Bigger tasks** ("play Believer on Spotify", "find out how tall the Taj Mahal is") are done by Google Gemini and an engine
  that sees the window and does the clicking. The engine is a part of the open-source program [Freefall](https://github.com/walidboulanouar/freefall).
- **It knows a task from a conversation:** "volume 40" is done without a word, "I am bored" gets an answer. Somebody else who says "Hi Jupiter" is
  greeted, but it takes orders only from your voice.
- **You can teach it by voice:** "when I say movie time, open Hotstar and set the volume to 60". Then "movie time" is enough. That stays on your laptop.
- **It answers aloud,** in the manner of a calm British butler, with a voice of Windows or one of ten human voices that are made on your laptop
  ("change your voice to George").
  Units, dates, spelling and the like it answers by itself, without the internet.
- **It can learn your names:** songs, singers and channels from your own last month of YouTube (in Brave) and Spotify. Only when you
  start that yourself, and the list stays on your laptop.

Everything you can say is in [HOW TO USE.txt](docs/HOW%20TO%20USE.txt). How it works inside is in [CONTRACT.md](docs/CONTRACT.md).

## Before you use it

This is a personal project, made for one laptop. Read this first:

- With a Gemini key, **the words of an unclear request and of up to 8 requests before it go to Google Gemini**, as text: never your voice or
  the screen. Messages, words to write, passwords, and requests to send, delete or pay are held back, by rules that can miss something. To
  turn this off, add `-NoBrain` at the end of the powershell line in `app\Start Jupiter.cmd`.
- For bigger tasks, **pictures and text of the window it works in go to Google Gemini**. For Brave and YouTube that is
  every Brave window you can see, signed in as you. With a free Gemini key, Google says people may read what is sent.
- The AI can make mistakes, and a web page can try to mislead it. It asks before it sends, deletes or pays. Read that question.
- Pages of banks, payment services and password managers stop it, but a list like that is never complete.
- For 8 seconds after a command, simple things such as "pause" need no name. Say "Jupiter, always need your name" to turn that off.
- Your list and reminders are kept as plain text in `%LOCALAPPDATA%\VoiceAssistant`. Do not put passwords there.
- Asking for the weather sends the city to Open-Meteo.
- The voice check is not a lock. A recording of you, or somebody who sounds like you, can get through.

## Install

You need Windows 11, [Python 3.12](https://www.python.org/downloads/release/python-31210/), Brave, and for the bigger tasks also
[Git](https://git-scm.com/download/win) and [Rust](https://rustup.rs). An NVIDIA graphics card is not required, but it understands
Hindi and names much better with one, and learning your names needs it.

```powershell
git clone https://github.com/utkarshhh2603/jupiter.git
cd jupiter
powershell -ExecutionPolicy Bypass -File setup.ps1
powershell -ExecutionPolicy Bypass -File app\set-gemini-key.ps1
```

`setup.ps1` puts everything into the folder `app` (about 3 GB with the large speech model). Add `-NoGpu` to leave out the large model, or
`-NoAI` to leave out the engine; then you need no Gemini key either. `-NoVoice` leaves out the human voices (350 MB, in your app data folder).

Then double-click `Start Jupiter.cmd`. The first time you read six short lines aloud, so that it knows your voice. At the first
bigger task, Jupiter asks once whether pictures may go to Google.

To try it without anything being done: `powershell -ExecutionPolicy Bypass -File app\assistant.ps1 -DryRun`

## What is where

| Folder | What is in it |
|---|---|
| `app` | The program. `setup.ps1` also puts the speech models here |
| `docs` | [Everything you can say](docs/HOW%20TO%20USE.txt), [how it works](docs/CONTRACT.md), [other people's work](docs/THIRD-PARTY.md) |
| `tools` | Double-click these: teach it your voice, your names, your routines, your music |
| `tests` | The tests, and thousands of sentences in `tests/sentences` |

## Tests

`powershell -ExecutionPolicy Bypass -File tests\test-all.ps1`

The tests use typed sentences and computer voices. Real voices and rooms are harder.

## Made with

Jupiter uses other people's work, and setup.ps1 downloads it from its makers. See [THIRD-PARTY.md](docs/THIRD-PARTY.md).
Jupiter is not an official part of Freefall.

## Licence

Jupiter is under the [MIT licence](LICENSE). The programs and models it downloads have their own licences.
