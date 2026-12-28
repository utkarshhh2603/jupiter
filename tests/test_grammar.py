"""Checks grammar.py against the real apps.json. Run: voice-env\\Scripts\\python.exe test_grammar.py"""

import os
import sys

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
SENTENCES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sentences")
sys.path.insert(0, APP)
import grammar

NAMES = grammar.Names.load(os.path.join(APP, "apps.json"))


def app(i): return {"action": "open", "app": i}
def folder(n): return {"action": "folder", "folder": n}
def write(t): return {"action": "write", "text": t}
def note(t): return {"action": "openwrite", "app": "notepad", "text": t}
def edit(n): return {"action": "edit", "edit": n}
def task(t, a="", q=""): return {"action": "task", "task": t, "app": a} | ({"query": q} if q else {})
def total(t, keys): return {**task(t, "calculator"), "sum": keys}
def results(a, q): return {"action": "open", "app": a, "query": q}
def media(*do, a="", t=None): return {"action": "media", "do": list(do), "app": a, "task": t}
def on(d, site): return {**d, "app": "brave", "site": site}
def full(on, a=""): return {"action": "screen", "on": on, "app": a}
def page(do, t, n=1, a=""): return {"action": "page", "do": do, "n": n, "app": a, "task": t}
def window(do, a=""): return {"action": "window", "do": do, "app": a}
def laptop(do): return {"action": "laptop", "do": do}
def camera(do): return {"action": "camera", "do": do}
def lyrics(song="", q="", a=""): return {"action": "lyrics", "app": a, "song": song, "query": q}
def shut(a): return {"action": "close", "app": a}
def sound(what, t, a=""): return {"action": "media", "do": [what], "app": a, "task": t}
def pick(n, t): return {"action": "pick", "n": n, "task": t}
def unclear(t): return {"action": "unclear", "heard": t}
def unknown(n): return {"action": "unknown_app", "heard": n}


YES, NO, STOP = {"action": "yes"}, {"action": "no"}, {"action": "stop"}

# Each row: the expected command, then ways Whisper may write it.
COMMANDS = [
    (app("notepad"), "Open notepad.", "open note pad", "Open the Notepad, please.", "launch notepad", "Notepad kholo", "notepad khol do.",
     "note pad kholo", "Notepad kolo.", "notepad open karo", "Notepad ko open kar do", "नोटपैड खोलो", "नोट पैड खोलो।", "नोटपैड खोल दो",
     "नोटपेड खोलो", "ओपन नोटपैड", "नोटपैड ओपन करो", "kholo notepad", "zara notepad kholo", "Can you open notepad?", "notepad kholdo"),
    (app("calculator"), "Open calculator", "Start the calculator.", "Calculator khol do", "calculator kholiye", "Calculator call do.",
     "कैलकुलेटर खोलो", "कैल्कुलेटर खोल दो", "कैलक्युलेटर खोलो", "calculator chalu karo", "open calculater", "kalkulator khol do."),
    (app("chrome"), "Open Chrome.", "Open Google Chrome", "open google", "Chrome kholo.", "Google Chrome kholo", "Open crome", "क्रोम खोलो",
     "गूगल क्रोम खोलो।", "क्रॉम खोलो", "chrome start karo", "Chrome chalao", "Hey, open Chrome browser."),
    (app("paint"), "Open paint", "Open MS Paint.", "पेंट खोलो", "पैंट खोलो", "पेन्ट खोल दो", "paint kholo na"),
    (app("vscode"), "Open VS Code", "Open Visual Studio Code.", "vs code kholo"),
    (app("word"), "Open Word", "launch Microsoft Word", "word kholo", "वर्ड खोलो", "open the word app"),
    (app("explorer"), "Open my computer", "open file explorer", "फाइल एक्सप्लोरर खोलो"),
    (app("spotify"), "Open Spotify.", "Spotify kholo", "स्पॉटिफाई खोलो", "Open spotifi"),
    (app("clock"), "start timer", "घड़ी खोलो"),
    (folder("downloads"), "Open my downloads folder", "open downloads", "open the download folder", "downloads folder kholo", "mera downloads folder kholo",
     "डाउनलोड्स फोल्डर खोलो", "मेरा डाउनलोड फ़ोल्डर खोल दो", "downloads open karo"),
    (folder("documents"), "Open documents", "documents folder khol do", "डॉक्यूमेंट्स खोलो"),
    (folder("desktop"), "open my desktop", "डेस्कटॉप खोलो"),
    (folder("pictures"), "open pictures", "open my pictures folder", "पिक्चर्स फोल्डर खोलो"),
    (folder("music"), "open music folder", "music folder kholo", "म्यूज़िक फोल्डर खोलो"),
    (folder("videos"), "open my videos", "वीडियो फोल्डर खोलो"),
    (note("hello world"), "Open notepad and write hello world.", "Open Notepad. Write hello world.", "open notepad and right hello world",
     "open notepad and then type hello world", "Notepad kholo aur hello world likho.", "Notepad kholo or hello world likho", "notepad khol ke hello world likh do",
     "notepad kholo aur likho hello world", "notepad mein hello world likho", "open notepad aur hello world likho", "notepad kholo and write hello world"),
    (note("हेलो वर्ल्ड"), "नोटपैड खोलो और हेलो वर्ल्ड लिखो", "नोटपैड खोलो और हेलो वर्ल्ड लिखो।", "नोटपैड खोल कर हेलो वर्ल्ड लिख दो", "नोटपैड में हेलो वर्ल्ड लिखो"),
    ({"action": "openwrite", "app": "word", "text": "hello"}, "Open Word and write hello.", "word kholo aur hello likho", "word mein hello likho", "वर्ड खोलो और hello लिखो"),
    (write("good morning"), "Write good morning.", "type good morning", "write down good morning", "Okay, write good morning", "Right good morning.", "please right good morning"),
    (write("Good morning"), "Good morning likho.", "Good morning likh do", "Good morning type karo", "likho Good morning"),
    (write("hello world"), "hello world likho", "hello world liko", "hello world लिखो"),
    (write("हेलो वर्ल्ड"), "हेलो वर्ल्ड लिखो", "हेलो वर्ल्ड लिख दो।", "लिखो हेलो वर्ल्ड", "राइट हेलो वर्ल्ड", "हेलो वर्ल्ड टाइप करो"),
    (write("My name is Rahul, and I live in Delhi"), "Write My name is Rahul, and I live in Delhi."),
    (write("mera naam Rahul hai"), "mera naam Rahul hai likho", "write mera naam Rahul hai"),
    (write("How are you?"), "Write: How are you?"),
    (edit("newline"), "New line.", "newline", "next line", "nayi line", "Nai line.", "nayi line pe jao", "agli line", "नई लाइन", "नयी लाइन।", "न्यू लाइन"),
    (edit("delete_that"), "Delete that.", "delete it", "remove that", "scratch that", "wo hata do", "Woh hata do.", "ise hata do", "usko mita do",
     "delete karo", "wo delete kar do", "वो हटा दो", "वह हटा दो।", "इसे हटाओ", "डिलीट करो", "डिलीट दैट"),
    (edit("delete_word"), "Delete the last word.", "delete last word", "delete word", "last word hata do", "aakhri shabd hatao", "आखिरी शब्द हटा दो", "लास्ट वर्ड डिलीट करो"),
    (edit("select_all"), "Select all.", "select everything", "Sab select karo.", "Sub select karo.", "sab kuch select karo", "select all karo", "subselect karo",
     "सब सेलेक्ट करो", "सब सिलेक्ट कर दो", "सेलेक्ट ऑल"),
    (edit("copy"), "Copy that.", "copy", "copy karo", "ise copy kar do", "कॉपी करो", "कॉपी कर दो"),
    (edit("cut"), "Cut that", "cut karo", "कट करो"),
    (edit("paste"), "Paste.", "paste it", "paste here", "paste kar do", "yahan paste karo", "पेस्ट करो"),
    (edit("undo"), "Undo.", "undo that", "Un do.", "undo karo", "अनडू करो"),
    (edit("redo"), "Redo.", "redo that", "redo kar do", "रीडू करो"),
    (edit("save"), "Save.", "Save the file.", "save it", "save this file", "Save kar do.", "file save karo", "ise save karo", "सेव कर दो", "फाइल सेव करो", "save kardo"),
    (STOP, "Stop listening.", "stop", "please stop listening", "band karo sunna", "Band karo suna.", "Band karosuna.", "sunna band karo", "sunna band kar do", "सुनना बंद करो",
     "बंद करो सुनना", "सुनना बन्द कर दो।", "स्टॉप लिसनिंग"),
    (YES, "Yes.", "Yes, do it.", "yes do it", "Yes please.", "yes, go ahead", "haan karo", "Haan, kar do.", "haan ji karo", "han karo", "हाँ करो", "हां कर दो।", "यस"),
    (NO, "No.", "no, no", "Cancel.", "cancel it", "Don't do it.", "Don\u2019t.", "nahi", "Nahin.", "mat karo", "Matt karo.", "Matkaro.", "nahi, mat karo", "rehne do", "ruko",
     "नहीं", "मत करो", "नहीं मत करो।", "रहने दो", "कैंसल"),
    ({"action": "close", "app": "calculator"}, "Close calculator.", "Close the calculator.", "please close the calculator app", "exit calculator", "quit calculator",
     "calculator band karo", "Calculator band kar do.", "calculator bant kero", "calculator close karo", "calculator ko band karo", "कैलकुलेटर बंद करो", "calculator بند کرو."),
    ({"action": "close", "app": "brave"}, "Close Brave.", "close Brave browser", "Brave band karo"),
    ({"action": "close", "app": "paint"}, "Close Paint.", "Paint band kar do"),
    ({"action": "close", "app": "whatsapp"}, "Close WhatsApp.", "WhatsApp band karo"),
    ({"action": "close", "app": "youtube"}, "Close YouTube.", "YouTube band kar do"),
    (app("whatsapp"), "Open WhatsApp.", "open whats app", "Whatsapp kholo", "व्हाट्सएप खोलो", "Open Whatsap", "launch WhatsApp"),
    (app("whatsappweb"), "Open WhatsApp Web.", "whatsapp web kholo"),
    (app("youtube"), "Open YouTube.", "open you tube", "YouTube kholo", "यूट्यूब खोलो", "YouTube chalao"),
    (edit("enter"), "Press enter.", "hit the enter key", "enter dabao", "एंटर दबाओ", "Send it.", "send", "ise bhej do", "भेज दो", "send karo"),
    (unknown("Telegram"), "Open Telegram.", "Telegram kholo"),
    (unknown("Command Prompt"), "open cmd", "open command prompt"),
    (unknown("Mail"), "open my email", "open Gmail", "जीमेल खोलो"),
    (unknown("Photoshop"), "Open Photoshop.", "open the Photoshop app", "Photoshop kholo"),
    (unknown("CRO"), "Open CRO."),
]

# With the name. Everything above is also tested with "Jupiter, " before it.
NAMED = [
    (task("draw a circle in Paint", "paint"), "Jupiter, draw a circle in Paint.", "Jupyter, draw a circle in Paint", "jupiter draw a circle in Paint",
     "Hey Jupiter, draw a circle in Paint", "जुपिटर draw a circle in Paint"),
    (total("find the square root of 144 in the calculator", "144@"), "Jupyter. Find the square root of 144 in the calculator.".replace("Find", "find")),
    (task("paint mein ek circle banao", "paint"), "Jupiter, paint mein ek circle banao."),
    (task("पेंट में एक सर्कल बनाओ", "paint"), "जुपिटर, पेंट में एक सर्कल बनाओ।", "जूपिटर पेंट में एक सर्कल बनाओ", "ज्यूपिटर पेंट में एक सर्कल बनाओ", "जुपीटर पेंट में एक सर्कल बनाओ"),
    (task("open chrome and search the weather in Delhi", "chrome"), "Jupiter open chrome and search the weather in Delhi"),
    (task("write a word in Paint", "paint"), "Jupiter, write a word in Paint"),
    (task("make the last word bold"), "Jupiter, make the last word bold"),
    (note("good morning"), "Jupiter, write good morning in Notepad", "Jupiter, type good morning into my notepad please", "Jupiter, notepad mein good morning likho"),
    (task("write a poem about rain in Word", "word"), "Jupiter, write a poem about rain in Word"),
    (total("calculate 8 times 8 in calculator", "8*8"), "Jupiter, calculate 8 times 8 in calculator.", "Jupiter, can you please calculate 8 times 8 in calculator"),
    (task("open Brave and search", "brave"), "Jupiter, open Brave and search"),

    # Playing: Spotify, or YouTube when it is named or a video is meant. The AI starts with the results open.
    (task("play Believer on Spotify", "spotify", "Believer"), "Jupiter, play Believer on Spotify.", "Jupiter, can you please play Believer on Spotify"),
    (task("play Believer", "spotify", "Believer"), "Jupiter, play Believer.", "Jupiter play Believer"),
    (task("play the song Tum Hi Ho by Arijit Singh", "spotify", "Tum Hi Ho by Arijit Singh"), "Jupiter, play the song Tum Hi Ho by Arijit Singh."),
    (task("play a song by Arijit Singh on YouTube", "youtube", "Arijit Singh"), "Jupiter, play a song by Arijit Singh on YouTube"),
    (task("open YouTube and play lofi beats", "youtube", "lofi beats"), "Jupiter, open YouTube and play lofi beats."),
    (task("open YouTube play Believer", "youtube", "Believer"), "Jupiter, open YouTube play Believer"),
    (task("go to YouTube and play the video of Believer", "youtube", "Believer"), "Jupiter, go to YouTube and play the video of Believer"),
    (task("play funny cat videos", "youtube", "funny cat videos"), "Jupiter, play funny cat videos"),
    (task("YouTube, play Believer", "youtube", "Believer"), "Jupiter, YouTube, play Believer"),
    (task("Spotify pe Kesariya chalao", "spotify", "Kesariya"), "Jupiter, Spotify pe Kesariya chalao."),
    (task("Kesariya Spotify pe bajao", "spotify", "Kesariya"), "Jupiter, Kesariya Spotify pe bajao"),
    (task("YouTube kholo aur Kesariya lagao", "youtube", "Kesariya"), "Jupiter, YouTube kholo aur Kesariya lagao"),
    (task("Kesariya sunao", "spotify", "Kesariya"), "Jupiter, Kesariya sunao"),
    (task("यूट्यूब पर केसरिया चलाओ", "youtube", "केसरिया"), "जुपिटर, यूट्यूब पर केसरिया चलाओ।"),
    (task("स्पॉटिफाई पे केसरिया गाना बजाओ", "spotify", "केसरिया"), "जुपिटर स्पॉटिफाई पे केसरिया गाना बजाओ"),
    (task("play Simon and Garfunkel", "spotify", "Simon and Garfunkel"), "Jupiter, play Simon and Garfunkel"),
    ({**task("play Believer", "spotify", "Believer"), "then": [media("volume -10", t="turn the volume down")]}, "Jupiter, play Believer and then turn the volume down"),
    # Nothing to look for: the page that is open stays.
    (task("play some music", "spotify"), "Jupiter, play some music"), (task("gaana bajao", "spotify"), "Jupiter, gaana bajao"),
    (pick(1, "play the first video"), "Jupiter, play the first video"),
    (None, "pause", "next", "mute", "volume up", "gaana band karo"), (sound("play", "play it again"), "Jupiter, play it again"),
    (pick(2, "play the second one on YouTube"), "Jupiter, play the second one on YouTube"),
    (app("solitaire"), "Jupiter, play solitaire"),
    (task("play Believer in Brave", "youtube", "Believer"), "Jupiter, play Believer in Brave"),

    # Searching: opens the results without the AI, unless there is more to do.
    (results("youtube", "lofi beats"), "Jupiter, search lofi beats on YouTube.", "Jupiter, search for lofi beats on YouTube", "Jupiter, open YouTube and search for lofi beats",
     "Jupiter, YouTube pe lofi beats search karo", "Jupiter, find lofi beats on YouTube"),
    (results("spotify", "Arijit Singh"), "Jupiter, search Arijit Singh on Spotify", "Jupiter, Spotify mein Arijit Singh search karo", "Jupiter, Spotify pe Arijit Singh dhundo"),
    (results("brave", "cats"), "Jupiter, open Brave and search for cats", "Jupiter, search cats in Brave", "Jupiter, search for cats", "Jupiter, look up cats", "Jupiter, cats search karo"),
    (results("brave", "salt and pepper"), "Jupiter, search for salt and pepper"),
    (results("brave", "मौसम"), "जुपिटर, मौसम सर्च करो"),
    (task("search for the weather in Delhi and tell me if it rains", "brave", "the weather in Delhi"), "Jupiter, search for the weather in Delhi and tell me if it rains"),
    ({**results("youtube", "lofi"), "then": [pick(1, "play the first one")]}, "Jupiter, search lofi on YouTube and play the first one"),
    (task("find out how tall the Taj Mahal is", "brave", "how tall the Taj Mahal is"), "Jupiter, find out how tall the Taj Mahal is."),
    (task("open Brave and find the cheapest phone", "brave", "the cheapest phone"), "Jupiter, open Brave and find the cheapest phone"),
    (task("search my mails in Chrome", "chrome"), "Jupiter, search my mails in Chrome"),
    (task("find my keys"), "Jupiter, find my keys"),
    (results("youtube", "lofi beats"), "Jupiter, search YouTube for lofi beats", "Jupiter, look for lofi beats on YouTube"),
    (results("brave", "amazon.in"), "Jupiter, open amazon.in", "Jupiter, please go to amazon.in", "Jupiter, amazon.in kholo"), (results("brave", "Flipkart"), "Jupiter, open the Flipkart website"),
    (task("open Wikipedia and find out how tall the Taj Mahal is", "brave", "Wikipedia how tall the Taj Mahal is"), "Jupiter, open Wikipedia and find out how tall the Taj Mahal is"),
    (task("go to Amazon and search for headphones", "brave", "Amazon headphones"), "Jupiter, go to Amazon and search for headphones"),
    (task("open Wikipedia and read the first page", "brave"), "Jupiter, open Wikipedia and read the first page"),
    (app("youtube"), "Jupiter, open YouTube in Brave", "Jupiter, open youtube.com", "Jupiter, open youtube.com in Brave"),
    (task("open YouTube in Chrome", "chrome"), "Jupiter, open YouTube in Chrome"),
    (task("play Believer on YouTube", "youtube", "Believer"), "Jupiter, play Believer on YouTube in Brave"),

    # The player and the volume: at once, without the AI. media() leaves the task open, so any wording fits.
    (media("pause"), "Jupiter, pause", "Jupiter. pause", "Jupiter, pause the song", "Jupiter, stop the music", "Jupiter, pause the video", "Jupiter, pause it", "Jupiter, gaana band karo",
     "Jupiter, gaana roko", "Jupiter, pause karo", "Jupiter, pause particular", "जुपिटर, गाना बंद करो"),
    (media("play"), "Jupiter, play", "Jupiter, resume", "Jupiter, continue the match", "Jupiter, resume the song", "Jupiter, continue playing", "Jupiter, gaana chalu karo"),
    (media("next"), "Jupiter, next", "Jupiter, next song", "Jupiter, play the next song", "Jupiter, skip this song", "Jupiter, agla gaana lagao", "Jupiter, next gaana bajao"),
    (media("previous"), "Jupiter, previous", "Jupiter, previous song", "Jupiter, pichla gaana chalao"),
    (media("mute"), "Jupiter, mute", "Jupiter, mute it", "Jupiter, mute the video", "Jupiter, turn off the sound", "Jupiter, awaaz band karo"),
    (media("unmute"), "Jupiter, unmute", "Jupiter, unmute it", "Jupiter, turn the sound on"),
    (media("mute", a="brave"), "Jupiter, mute Hotstar", "Jupiter, mute hot start", "Jupiter, mute hot star."), (media("unmute", a="brave"), "Jupiter, unmute hot star"),
    (media("pause", a="spotify"), "Jupiter, pause Spotify", "Jupiter, pause the song on Spotify", "Jupiter, Spotify pe gaana roko"),
    (media("pause", a="youtube"), "Jupiter, pause the video on YouTube", "Jupiter, pause YouTube"),
    (media("volume +10"), "Jupiter, volume up", "Jupiter, increase the volume", "Jupiter, turn up the volume", "Jupiter, turn the volume up", "Jupiter, louder", "Jupiter, make it louder",
     "Jupiter, volume badhao", "Jupiter, awaaz badha do", "Jupiter, volume increase karo", "जुपिटर, आवाज़ बढ़ाओ"),
    (media("volume -10"), "Jupiter, volume down", "Jupiter, lower the volume", "Jupiter, turn down the volume a bit", "Jupiter, volume kam karo", "Jupiter, awaaz dheemi karo", "जुपिटर, आवाज कम करो"),
    (media("volume 50"), "Jupiter, volume 50", "Jupiter, set the volume to 50%", "Jupiter, set volume to fifty percent", "Jupiter, volume 50 karo", "Jupiter, volume ko 50 karo"),
    (media("volume 100"), "Jupiter, full volume", "Jupiter, volume full karo", "Jupiter, set the volume to maximum", "Jupiter, volume 400"), (media("volume +20"), "Jupiter, increase the volume by 20"),
    (media("play", "volume +10"), "Jupiter, continue the match and raise its volume."), (media("pause", "mute"), "Jupiter, pause it and then mute"),
    (task("mute Rahul on WhatsApp", "whatsapp"), "Jupiter, mute Rahul on WhatsApp"), (task("mute the microphone"), "Jupiter, mute the microphone"),
    (task("continue reading the page"), "Jupiter, continue reading the page"),

    # Websites with films and matches: in Brave.
    (on(app("brave"), "hotstar"), "Jupiter, open Hotstar", "Jupiter, open hot star.", "Jupiter, Hotstar kholo", "जुपिटर, हॉटस्टार खोलो", "Jupiter, open Hotstar in Brave"),
    (on(task("play the Arsenal vs Leeds live match on Hotstar", "brave", "the Arsenal vs Leeds live match"), "hotstar"), "Jupiter, play the Arsenal vs Leeds live match on Hotstar."),
    (on(task("watch that match on Hotstar Livestream", "brave"), "hotstar"), "Jupiter, I want to watch that match on Hotstar Livestream"),
    (on(task("open Hotstar and play the match", "brave"), "hotstar"), "Jupiter, open Hotstar and play the match"),
    (on(task("Hotstar pe match lagao", "brave"), "hotstar"), "Jupiter, Hotstar pe match lagao"),
    (on(task("play Dark on Netflix", "brave", "Dark"), "netflix"), "Jupiter, play Dark on Netflix"), (on(results("brave", "Dark"), "netflix"), "Jupiter, search Dark on Netflix"),
    (on(task("play Panchayat on Prime Video", "brave", "Panchayat"), "primevideo"), "Jupiter, play Panchayat on Prime Video"),
    (on({"action": "close", "app": "brave"}, "hotstar"), "Jupiter, close Hotstar", "Jupiter, Hotstar band karo"),
    (task("play the Liverpool versus Hull match", "youtube", "the Liverpool versus Hull match"), "Jupiter, play the Liverpool versus Hull match"),
    (task("play the match"), "Jupiter, play the match"),

    # Lyrics and profiles are looked up, and an unclear "close" is asked again.
    (lyrics(), "Jupiter, open lyrics", "Jupiter, open the lyrics.", "Jupiter, show me the lyrics", "Jupiter, lyrics", "Jupiter, lyrics dikhao", "Jupiter, open lyrics of this song", "Jupiter, open the lyrics of the current song",
     "Jupiter, is gaane ke lyrics dikhao", "Jupiter, open this song's lyrics".replace("song's", "song"), "जुपिटर, लिरिक्स दिखाओ"),
    (lyrics(a="spotify"), "Jupiter, open lyrics on Spotify", "Jupiter, Spotify pe lyrics dikhao"), (lyrics(a="brave"), "Jupiter, open the lyrics in Brave", "Jupiter, open lyrics on Google"),
    (lyrics("blue", "lyrics of blue"), "Jupiter, open lyrics of blue", "Jupiter, show me lyrics of blue", "Jupiter, lyrics of blue"), (lyrics("Kesariya", "Kesariya ke lyrics"), "Jupiter, Kesariya ke lyrics dikhao"),
    (lyrics("Believer", "Believer lyrics"), "Jupiter, open Believer lyrics", "Jupiter, Believer lyrics"), (lyrics("blue", "lyrics of blue", "spotify"), "Jupiter, open lyrics of blue on Spotify"),
    (results("brave", "lyrics of blue"), "Jupiter, open lyrics of blue in Brave", "Jupiter, open lyrics of blue on Google", "Jupiter, open lyrics of blue on the internet"),
    (results("youtube", "lyrics of blue"), "Jupiter, open lyrics of blue on YouTube"), (task("open lyrics of blue and read them", "brave"), "Jupiter, open lyrics of blue and read them"),
    (task("open lyrics of blue in Chrome", "chrome"), "Jupiter, open lyrics of blue in Chrome"),
    (results("brave", "Seedhe Maut's profile"), "Jupiter, open Seedhe Maut's profile"), (task("open Seedhe Maut's profile on Spotify", "spotify", "Seedhe Maut's profile"), "Jupiter, open Seedhe Maut's profile on Spotify"),

    # Full screen
    (full(True), "Jupiter, full screen", "Jupiter, fullscreen.", "Jupiter, make it full screen", "Jupiter, go full screen", "Jupiter, open full screen", "Jupiter, make the video full screen", "Jupiter, open it in full screen",
     "Jupiter, put it on full screen", "Jupiter, full screen the video", "Jupiter, full screen karo", "Jupiter, fullscreen kar do", "Jupiter, video full screen karo", "Jupiter, turn on full screen", "Jupiter, enter full screen mode",
     "Jupiter, play it in full screen", "जुपिटर, फुल स्क्रीन करो"),
    (full(False), "Jupiter, exit full screen", "Jupiter, remove full screen", "Jupiter, remove fullscreen.", "Jupiter, close full screen", "Jupiter, turn off full screen", "Jupiter, full screen off", "Jupiter, full screen hatao",
     "Jupiter, fullscreen band karo", "Jupiter, get out of full screen", "Jupiter, exit from full screen", "Jupiter, stop full screen", "Jupiter, cancel full screen", "Jupiter, normal screen", "Jupiter, leave the full screen mode",
     "Jupiter, remove the full screen", "Jupiter, full screen se hatao", "जुपिटर, फुल स्क्रीन हटाओ"),
    (full(True, "youtube"), "Jupiter, make YouTube full screen", "Jupiter, full screen on YouTube"), (full(False, "spotify"), "Jupiter, exit full screen in Spotify"),
    (full(True, "brave"), "Jupiter, make Hotstar full screen"), (lyrics("blue", "the lyrics of blue?"), "Jupiter, what are the lyrics of blue?"),
    (None, "full screen", "remove full screen", "exit full screen", "open lyrics"),
    # Misheard names of apps, and other ways to say it
    (shut("spotify"), "Jupiter, close 45", "Jupiter, close 45.", "Jupiter, close forty five", "Jupiter, close Spitifi."), (shut("whatsapp"), "Jupiter, close Word, sir", "Jupiter, close Word stamp"),
    (shut("whatsappweb"), "Jupiter, shut WhatsApp on Brave", "Jupiter, close WhatsApp in Brave", "Jupiter, close the WhatsApp that you opened in Brave", "Jupiter, close Word stamp in Brave", "Jupiter, close the WhatsApp tab",
     "Jupiter, Brave mein WhatsApp band karo", "Jupiter, close WhatsApp from Brave"),
    (shut("youtube"), "Jupiter, close YouTube on Brave", "Jupiter, close the YouTube tab", "Jupiter, close the YouTube tab in Brave"), (shut("tab"), "Jupiter, close this tab", "Jupiter, close the tab", "Jupiter, close the current tab in Brave", "Jupiter, tab band karo"),
    ({"action": "close", "app": "brave", "site": "hotstar"}, "Jupiter, close Hotstar on Brave"), (unclear("close the blue thing on Brave"), "Jupiter, close the blue thing on Brave"),
    (shut("word"), "Jupiter, close Word"), (shut("brave"), "Jupiter, close Brave"),
    ({"action": "open", "app": "brave"}, "Jupiter, open the current Brave screen"),
    (sound("volume +10", "increase the voice"), "Jupiter, increase the voice"), (sound("volume 90", "make the voice 90"), "Jupiter, make the voice 90"),
    (sound("volume 60", "make the videos voice to 60"), "Jupiter, make the videos voice to 60"), (sound("volume 60", "make the videos volume 60%"), "Jupiter, make the videos volume 60%"),
    (sound("volume +10", "raise the laptop's volume"), "Jupiter, raise the laptop's volume"), (sound("volume 45", "volume 45"), "Jupiter, volume 45"),
    (sound("volume -10", "laptop ki awaaz kam karo"), "Jupiter, laptop ki awaaz kam karo"),
    (sound("play", "play the paused video"), "Jupiter, play the paused video"), (sound("play", "play this video"), "Jupiter, play this video"), (sound("play", "play the current clip on screen"), "Jupiter, play the current clip on screen"),
    (pick(3, "play the third video over here"), "Jupiter, play the third video over here"), (pick(2, "play the second video"), "Jupiter, play the second video"), (pick(2, "open the second video"), "Jupiter, I meant open the second video"),
    (pick(1, "open the first result on YouTube"), "Jupiter, open the first result on YouTube"), (pick(2, "dusra video chalao"), "Jupiter, dusra video chalao"), (pick(3, "click on the third one"), "Jupiter, click on the third one"),
    (unclear("close the door"), "Jupiter, close the door"),
    ({"action": "close", "app": "spotify"}, "Jupiter, close spot if I", "Jupiter, close Spotifi"),
    (task("close the popup in Brave", "brave"), "Jupiter, close the popup in Brave"),

    # Quick things, all the fields (people_quick.txt has the many ways to say them)
    (sound("seek 7200", "go to 2 hours in the video"), "Jupiter, go to 2 hours in the video"), (sound("seek -10", "go back 10 seconds on YouTube", "youtube"), "Jupiter, go back 10 seconds on YouTube."),
    (sound("shuffle on", "turn on shuffle in Spotify", "spotify"), "Jupiter, turn on shuffle in Spotify"),
    (page("down", "scroll down"), "Jupiter, scroll down.", "Okay Jupiter, can you scroll down"), (page("down", "scroll down a little", 0), "Jupiter, scroll down a little"),
    (page("skip ad", "close the ad on YouTube", a="youtube"), "Jupiter, close the ad on YouTube"), (page("tab last", "go to the last tab"), "Jupiter, go to the last tab"),
    ({**app("youtube"), "page": "shorts"}, "Jupiter, open YouTube Shorts", "Jupiter, YouTube Shorts."), (window("minimize", "brave"), "Jupiter, minimize Brave"), (window("minimize", "brave"), "Jupiter, minimize Hotstar"),
    (window("desktop"), "Jupiter, show the desktop"), ({**full(False), "else": "minimize"}, "Jupiter, minimize it"), (laptop("brightness +20"), "Jupiter, increase the brightness"), (laptop("brightness 50"), "Jupiter, set the brightness to 50%."),
    (camera("photo"), "Jupiter, take a picture"), (camera("record"), "Jupiter, start recording"), (camera("stop"), "Jupiter, stop recording"), ({**lyrics(), "off": True}, "Jupiter, close the lyrics"),
    (sound("pause", "pause") | {"then": [laptop("time")]}, "Jupiter, pause and tell me the time"),
    (None, "take a picture", "start recording", "scroll down", "I will start recording", "Jupiter is taking a picture"),

    # Without the AI: plain sums, "make it 10%" and the video watched last
    (total("run 64 into 35", "64*35"), "Jupiter, run 64 into 35"), (total("what is 23 times 24?", "23*24"), "Jupiter, what is 23 times 24?"),
    (total("open calculator and calculate 8x8", "8*8"), "Jupiter, open calculator and calculate 8x8."), (total("What's 1,200 divided by 4.5?", "1200/4.5"), "Jupiter, What's 1,200 divided by 4.5?"),
    (total("twenty three into twenty four", "23*24"), "Jupiter, twenty three into twenty four"), (total("calculate two hundred and five plus one thousand twenty", "205+1020"), "Jupiter, calculate two hundred and five plus one thousand twenty"),
    (total("23 guna 24 karo", "23*24"), "Jupiter, 23 guna 24 karo"), (total("कैलकुलेटर में 23 गुणा 24 करो", "23*24"), "Jupiter, कैलकुलेटर में 23 गुणा 24 करो"), (total("add 5 and 6", "5+6"), "Jupiter, add 5 and 6"),
    (total("calculate 5 plus 6 minus 3", "5+6-3"), "Jupiter, can you please calculate 5 plus 6 minus 3"), (total("do square root of 49", "49@"), "Jupiter, do square root of 49"),
    (total("work out 15 percent of 200", "15*200/100"), "Jupiter, work out 15 percent of 200"), (total("calculate 24/7", "24/7"), "Jupiter, calculate 24/7"),
    (task("calculate 5 plus 6 times 3", "calculator"), "Jupiter, calculate 5 plus 6 times 3"), (task("what is 9-11"), "Jupiter, what is 9-11"), (task("tell Rahul 5 plus 5 is 10", "whatsapp"), "Jupiter, tell Rahul 5 plus 5 is 10"),
    (results("brave", "5 times 5"), "Jupiter, search for 5 times 5"), ({**sound("volume 10", "make it 10%"), "level": 10}, "Jupiter, make it 10%"), ({**sound("volume 30", "set it to 30 percent"), "level": 30}, "Jupiter, set it to 30 percent."),
    ({**sound("volume 20", "ise 20% karo"), "level": 20}, "Jupiter, ise 20% karo"), (task("make it 50"), "Jupiter, make it 50"),
    *[({"action": "task", "task": x, "app": "youtube", "last": True}, f"Jupiter, {x}") for x in ("play the most recent video I was watching", "open the last video I watched", "play the video I was watching",
      "continue watching my last video", "play my last watched video", "jo video main dekh raha tha wo chalao")],
    (sound("previous", "play the previous video"), "Jupiter, play the previous video"),

    # A second tab only when it is asked for
    ({**task("play Believer on YouTube", "youtube", "Believer"), "new": "tab"}, "Jupiter, play Believer on YouTube in a new tab", "Jupiter, play Believer in a new tab", "Jupiter, open a new tab and play Believer on YouTube"),
    ({**task("Believer chalao YouTube pe", "youtube", "Believer"), "new": "tab"}, "Jupiter, naye tab mein Believer chalao YouTube pe"), ({**app("youtube"), "new": "tab"}, "Jupiter, open YouTube in a new tab.", "जुपिटर, नए टैब में यूट्यूब खोलो"),
    ({**app("brave"), "new": "tab"}, "Jupiter, open a new tab", "Jupiter, new tab", "Jupiter, naya tab kholo"), ({**app("brave"), "new": "window"}, "Jupiter, open Brave in a new window", "Jupiter, open a new Brave window", "Jupiter, open a new browser window"),
    ({**results("youtube", "cats"), "new": "tab"}, "Jupiter, search for cats on YouTube in a new tab"), ({**results("brave", "cheap phones"), "new": "tab"}, "Jupiter, search for cheap phones in a new tab"),
    (on({**app("brave"), "new": "tab"}, "hotstar"), "Jupiter, open Hotstar in a new tab"), (task("play Believer on Spotify", "spotify", "Believer"), "Jupiter, play Believer on Spotify in a new tab"),
    (task("tell Rahul to open it in a new tab", "whatsapp"), "Jupiter, tell Rahul to open it in a new tab"), ({"action": "write", "text": "open in a new tab"}, "Jupiter, write open in a new tab"),

    # Messages: WhatsApp, also when somebody or something else is named in them.
    (task("send hi to Rahul on WhatsApp", "whatsapp"), "Jupiter, send hi to Rahul on WhatsApp."),
    (task("tell Neha on WhatsApp that I will be late", "whatsapp"), "Jupiter, tell Neha on WhatsApp that I will be late"),
    (task("WhatsApp Rahul that I am outside", "whatsapp"), "Jupiter, WhatsApp Rahul that I am outside"),
    (task("message Rahul I am outside", "whatsapp"), "Jupiter, message Rahul I am outside"),
    (task("send a message to Rahul saying hi", "whatsapp"), "Jupiter, send a message to Rahul saying hi"),
    (task("tell Rahul I am late", "whatsapp"), "Jupiter, tell Rahul I am late"),
    (task("ask Priya if she is coming", "whatsapp"), "Jupiter, ask Priya if she is coming"),
    (task("write hi to Rahul on WhatsApp", "whatsapp"), "Jupiter, write hi to Rahul on WhatsApp"),
    (task("write on WhatsApp to Rahul that I am late", "whatsapp"), "Jupiter, write on WhatsApp to Rahul that I am late"),
    (task("open WhatsApp and send hi to Rahul", "whatsapp"), "Jupiter, open WhatsApp and send hi to Rahul"),
    (task("open WhatsApp and write hi to Rahul", "whatsapp"), "Jupiter, open WhatsApp and write hi to Rahul"),
    (task("Rahul ko WhatsApp pe hi bhejo", "whatsapp"), "Jupiter, Rahul ko WhatsApp pe hi bhejo"),
    (task("WhatsApp mein Rahul ko hi likho", "whatsapp"), "Jupiter, WhatsApp mein Rahul ko hi likho"),
    (task("Rahul ko bolo ki main late hoon WhatsApp par", "whatsapp"), "Jupiter, Rahul ko bolo ki main late hoon WhatsApp par"),
    (task("Rahul ko hi bhejo", "whatsapp"), "Jupiter, Rahul ko hi bhejo"),
    (task("tell Rahul on WhatsApp that I sent it on Paytm", "whatsapp"), "Jupiter, tell Rahul on WhatsApp that I sent it on Paytm"),
    (task("tell Rahul on WhatsApp that I work in Excel and like Telegrams", "whatsapp"), "Jupiter, tell Rahul on WhatsApp that I work in Excel and like Telegrams"),
    (task("send the YouTube link to Rahul on WhatsApp", "whatsapp"), "Jupiter, send the YouTube link to Rahul on WhatsApp"),
    (task("read the last message from Rahul on WhatsApp", "whatsapp"), "Jupiter, read the last message from Rahul on WhatsApp"),
    (task("send the money on Paytm to Rahul"), "Jupiter, send the money on Paytm to Rahul"),
    (task("send hi to Rahul on Telegram"), "Jupiter, send hi to Rahul on Telegram", "Jupiter, send hi to Rahul on Telegramm"),
    (task("open Spotify and write hello", "spotify"), "Jupiter, open Spotify and write hello"),
    ({"action": "openwrite", "app": "brave", "text": "youtube.com"}, "Jupiter, open Brave and type youtube.com"),
    (task("open Paytm in Brave", "brave"), "Jupiter, open Paytm in Brave"),
    (task("read my Gmail in Brave", "brave"), "Jupiter, read my Gmail in Brave"),
    (task("copy the table from Excel into Word", "word"), "Jupiter, copy the table from Excel into Word"),
    ({**app("paint"), "then": [app("word")]}, "Jupiter, open Paint and open Word"),
    (task("send hello on Whatsap and draw it in Paint", "whatsapp"), "Jupiter, send hello on Whatsap and draw it in Paint"),
    (task("व्हाट्सएप पर हेलो भेजो", "whatsapp"), "जुपिटर व्हाट्सएप पर हेलो भेजो"),
    (app("brave"), "Jupiter, open Brave.", "Jupiter. Open brave.", "Jupyter open Brave browser", "Jupiter, Jupiter, open Brave!", "Okay Jupiter, can you open Brave?", "जूपिटर, ओपन ब्रेव"),
    ({"action": "called"}, "Jupiter", "Jupiter.", "Jupyter!", "Hey Jupiter", "जुपिटर", "जुपितर।", "Hello Jupiter", "Jupiter, suno"),
    ({"action": "called", "text": "*"}, "Jupiter, are you there?", "Jupiter, can you hear me?", "Jupiter, how are you?", "Jupiter, hi"),
    ({"action": "show", "kind": "talk", "text": "*"}, "Jupiter, tell me a joke", "Jupiter, thank you.", "Jupiter, thanks", "Jupiter, good job"),
    (NO, "Jupiter, stop.", "Jupiter ruko", "Jupiter, no"), (STOP, "Jupiter, stop listening", "Hey Jupiter, stop listening please"), (YES, "Jupiter, yes, do it.", "Jupiter, haan karo"),
    (None, "Jupiter is scary", "Jupyter was fun", "Jupiter, close the window", "Jupiter, open the door", "Jupiter Ascending is not a good film", "Jupiter blah", "Jupiter, is it alive", "Thanks, Jupiter", "Jupyter from the plane"),
]

# Ordinary talk in the room, half-heard commands, and yes or no inside a sentence.
TALK = """
Yeah I was thinking about dinner tonight.|Yeah, I was thinking|I opened the window because it was hot.|He told me to write good code.
No way, that is really funny.|The file was saved yesterday by my brother.|Yes, but we should ask mom first.|She said no to the job offer.
I need to stop eating so much sugar.|Let us open a new restaurant someday.|It was a Jupiter from the cliff.|The new line of phones is out now.
You should delete that photo he sent you.|Thank you for watching.|Thank you.|you|Bye.|Okay.|I will copy the homework from you tomorrow.
Yeah.|Yep|Ok|Sure.|haan|Haan haan.|हाँ|हां जी|Haan, main aa raha hoon.|haan bol|हाँ बोलो|Yes?|Yes, I know.|yes yes tell me|Yes do it tomorrow when he comes|yeah do it
Right, so what do we do now?|Right, good morning.|Right now I am busy.|Right so what do we do|Right. Good morning.|right hand|Right to education|Right I am coming|That's right good morning|write|Write.|write it down|likho|Type of weather|open|Open up.|open it|Open the door.
Open your mouth|open the window please|Darwaza kholo.|Darweza kholo.|दरवाजा खोलो|khidki khol do|खिड़की खोल दो|wo kholo|ise kholo|bottle open karo|Start the car.|start working now
Start over|launch party is on Friday|Open source is great for students|The app store is open|Notepad|chrome|calculator|Paint the wall|word of the day|Chrome is slow today
tum apna homework likho|तुम अपना होमवर्क लिखो|usne kaha ki likho|kuch likho|ye likho|kya likho|Jupyter is scary|Jupiter from the plane
Jupiter was fun|free for all|I love Jupiter, draw|he cut it|cut|hata do|हटा दो|band karo|बंद करो|TV band karo|pankha band kar do|gana band karo|save water|Save the planet
close the door|Close the window please|close your eyes|close it|Close call.|Close to Chrome|Close the deal|close the point|darwaza band karo|dukaan band karo|I closed calculator
exit the building|quit smoking|quit your job|The shop is close to my house|calculator is closed|Open Brave and search for cats|calculate 8 times 8 in calculator
Saved it.|select a shirt|sab log aa gaye|nayi gaadi|new line of work|copy cat|paste the poster on the wall|undo the damage he did|no problem|No, I think so|nahi yaar
nahi pata mujhe|mat jao|mat karo aisa|cancel the meeting with Rahul|stop it|Stop talking.|don't worry|do it|go ahead|He said yes do it|I said open notepad yesterday
kal chrome kholo mat|chrome ka naam kya hai|bas karo|kaam karo|chalo chalte hain|Open notepad and|open clock and write hello|play cricket with us|play Believer on Spotify|send it to Rahul|search for cats on YouTube|Rahul ko message bhejo|gaana bajao|chrome mein hello likha hai|subah ho gayi
क्या कर रहे हो|मैं घर जा रहा हूँ|खाना खा लो|चलो चलते हैं|...|।|!!|  |♪♪|[Music]|(applause)
"""


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    wrong = total = 0
    for expected, *phrases in COMMANDS:
        for said in phrases:
            total += 1
            alone = {"yes": {**YES, "named": False}, "no": {**NO, "named": False}, "stop": {**NO, "named": False}}.get(expected["action"])
            named = NO if expected == STOP and grammar.HALT.fullmatch(" ".join(grammar.Phrase(said).canon)) else expected
            for how, got, want in (
                ("after the name", grammar.parse(said, NAMES), expected),
                ("with the name", grammar.command(f"Jupiter, {said}", NAMES), named),
                ("right after being called", grammar.command(said, NAMES, called=True), named),
                ("without the name", grammar.command(said, NAMES), alone),
            ):
                if got != want:
                    wrong += 1
                    print(f"WRONG {how}: {said!r}\n   got      {got}\n   expected {want}")
    for expected, *phrases in NAMED:
        for said in phrases:
            total += 1
            got = grammar.command(said, NAMES)
            if got and got["action"] == "media" and expected and expected.get("task", "") is None:
                got = {**got, "task": None}
            if got and expected and expected.get("text") == "*" and got.get("text"):
                got = {**got, "text": "*"}  # one of several answers
            if got != expected:
                wrong += 1
                print(f"WRONG {said!r}\n   got      {got}\n   expected {expected}")
    talk = [t for line in TALK.strip("\n").splitlines() for t in line.split("|")]
    for said in talk:
        for got in (grammar.parse(said, NAMES), grammar.command(said, NAMES)):
            if got is not None:
                wrong += 1
                print(f"FALSE TRIGGER {said!r}\n   got      {got}")
    # Every spoken name of every app opens that app, and every blocked name is refused, in all three styles.
    names = 0
    for kind in ("apps", "blocked"):
        for entry in RAW[kind]:
            for name in entry["say"]:
                for said in (f"Open {name}.", f"{name} kholo", f"{name} खोल दो"):
                    names += 1
                    want = app(entry["id"]) if kind == "apps" else unknown(entry["title"])
                    for got in (grammar.parse(said, NAMES), grammar.command(f"Jupiter, {said}", NAMES)):
                        if got != want:
                            wrong += 1
                            print(f"WRONG {said!r}\n   got      {got}\n   expected {want}")
    for said, part in TIPS:
        if part not in grammar.tip(said, NAMES) or (not part and grammar.tip(said, NAMES)):
            wrong += 1
            print(f"WRONG tip for {said!r}: {grammar.tip(said, NAMES)!r}")
    for check, rows in ((grammar.agrees, YESES), (grammar.anyone_stops, STOPS)):
        for said, want in rows:
            if check(said) != want:
                wrong += 1
                print(f"WRONG {check.__name__}({said!r}) should be {want}")
    for a, b, same in ALIKE:
        if grammar.alike(a, b) != same:
            wrong += 1
            print(f"WRONG alike({a!r}, {b!r}) should be {same}")
    for said, want in OWN:
        total += 1
        if (got := grammar.correct(said, ["Seedhe Maut", "Sidemen", "Tanmay Bhatt", "Arijit Singh"])) != want:
            wrong += 1
            print(f"WRONG correct({said!r})\n   got      {got!r}\n   expected {want!r}")
    print(f"{total} commands, {len(talk)} phrases of ordinary talk, {names} app names, {len(ALIKE)} sound checks: {wrong} wrong")
    return wrong


TIPS = [
    ("Open Brave.", 'Say my name first: "Jupiter, Open Brave".'), ("3-4, open Brave.", "Jupiter, open Brave"), ("Threefold close calculator", "Jupiter, close calculator"),
    ("Open Brave and search for cats.", "Jupiter, Open Brave and search for cats"), ("Calculate 8 times 8 in calculator.", "Jupiter, Calculate 8 times 8 in calculator"),
    ("write good morning", "Jupiter, write good morning"), ("Stop listening.", "Jupiter, stop listening"), ("Jupiter, close the app", "Which app?"), ("play Believer on Spotify", "Jupiter, play Believer on Spotify"), ("play cricket with us", ""), ("Jupiter blah", "no command I know"),
    ("Find my keys.", ""), ("Open your mouth and say ah", ""), ("Close the door.", ""), ("I was thinking about dinner", ""), ("stop", ""), ("no", ""), ("yes", ""), ("okay", ""),
]
# Names from the list of names.
OWN = [
    ("Jupiter, play nanchaku by see them out", "Jupiter, play nanchaku by Seedhe Maut"), ("Jupiter, open, see the mods page", "Jupiter, open, Seedhe Maut page"),
    ("Jupiter, play sideman's latest video.", "Jupiter, play Sidemen's latest video."), ("Jupiter, play Tanmay Buds videos on Brave", "Jupiter, play Tanmay Bhatt videos on Brave"),
    ("Jupiter, play Mark Rober's recent video on YouTube", "Jupiter, play Mark Rober's recent video on YouTube"), ("जुपिटर, सीधे मौत का गाना चलाओ", "जुपिटर, Seedhe Maut का गाना चलाओ"),
] + [(x, x) for x in ("Jupiter, play Student of the Year", "Jupiter, play Believer on Spotify", "Jupiter, search for cinema tickets", "Jupiter, play the song Tum Hi Ho", "Jupiter, open Brave and find the cheapest phone",
                      "Jupiter, set the volume to 50", "Jupiter, play Simon and Garfunkel", "Jupiter, find a side table", "Jupiter, search for cheap phones", "Jupiter, work out 12 times 7 in calculator")]
YESES = [("Threefold, yes, do it.", True), ("Yes do it", True), ("Jupiter, haan karo", True), ("yes do it?", False), ("yes but not now", False), ("Do it", False)]
STOPS = [("Stop!", True), ("Stop, stop it!", True), ("Jupiter, stop.", True), ("ruko", True), ("no", False), ("please don't stop", False), ("open Brave", False)]

# Whisper with and without the hint. The False rows are commands it made up from noise or unclear speech.
ALIKE = [
    ("save the file", "also offered to help", False), ("calculator, band karo", "कैलकुलेटर बन करो", True), ("open Brave", "All waters that on earth", False),
    ("Band karo suna.", "Vankaro Suna", True), ("Open Chrome.", "OpenCrow", True), ("Nayi line.", "Nei line.", True), ("Undo.", "Un do", True),
    ("Notepad kholo.", "नोट पद कोलो", True), ("Save kar do.", "सेव कार्दु", True), ("Write good morning.", "Right, good morning.", True),
    ("Notepad kholo.", "And I was thinking about you tonight.", False), ("Chrome kholo.", "I don't even know how to stand for the stupid stuff.", False),
    ("Save karo. Save karo.", "Yeah, that's good news, but we're gonna have to wait.", False), ("Notepad kholo.", "I do.", False), ("Notepad.", "you", False),
]

if __name__ == "__main__":
    import json

    with open(os.path.join(APP, "apps.json"), encoding="utf-8-sig") as f:
        RAW = json.load(f)
    sys.exit(1 if main() else 0)
