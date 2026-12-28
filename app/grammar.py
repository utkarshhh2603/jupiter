"""Turns recognized words into one command for assistant.ps1 (see CONTRACT.md).

command(text, names) returns a dict such as {"action": "open", "app": "chrome"}, or None. The phrase must start
with the assistant's name. parse(text, names) does the same for the words after the name.
English, Hindi and Hinglish work, in Latin or Devanagari letters. A command must start the
phrase, or end it with a Hindi verb ("notepad kholo"). Anything unclear is None: a missed
command is said again, but a wrong one acts on the computer."""

import difflib
import json
import re
import unicodedata

NAME = "Jupiter"  # what the assistant is called. Other spellings of it are in SPELLINGS.
LONGEST = 500  # letters; a phrase is cut after 20 seconds anyway
TOKEN = re.compile(r"[\w\u0900-\u0963\u0966-\u097f\u200c\u200d'\u2019]+")


def fold(word):
    """One spelling for the many ways Whisper writes the same word."""
    w = unicodedata.normalize("NFD", word.lower())
    w = re.sub("[\u093c\u200c\u200d'\u2019]", "", w)
    w = re.sub("[\u0928\u092e\u0923\u0919\u091e]\u094d(?=[\u0915-\u0939])", "\u0902", w)  # half n or m: a dot
    return w.translate(FOLD)


# Long and short vowels, ai/e, au/o, chandrabindu and dot count as the same; the half-letter mark is dropped.
FOLD = {ord(a): b for a, b in zip("ीूैौॉॅँईऊऐऔऑ", "िुेोोेंइउएओओ")} | {ord("्"): None}

# The word used in the patterns below, then other spellings of it.
SPELLINGS = """
open: ओपन ओपेन
start: स्टार्ट
launch: लॉन्च लांच
close: क्लोज
write: राइट राईट रायट
type: टाइप
down: डाउन
new: न्यू
line: लाइन लाईन
next: नेक्स्ट नेक्स
skip: स्किप
kholna: खोलना
yaar: यार
bhai: भाई
latest: लेटेस्ट लेटस्ट
sabse: सबसे
iske: इसके इसका
mujhe: muje mujhko मुझे मुझको
das: दस
bees: बीस
tees: तीस
chalis: chaalis chalees चालीस
pachas: pachaas पचास
saath: साठ
sattar: सत्तर
assi: अस्सी
nabbe: नब्बे
sau: सौ
aadha: adha आधा
change: चेंज
song: सॉन्ग सांग सॉंग
music: म्यूजिक म्यूज़िक
sound: साउंड साऊंड
tab: टैब टेब
page: पेज
wala: वाला
wali: वाली
pehla: पहला पहले पहली
dusra: दूसरा दूसरे दूसरी
teesra: तीसरा तीसरे तीसरी
chautha: चौथा चौथे चौथी
bas: बस
iss: इस
hai: है हैं
ho: हो
ka: का
ki: की कि
aa: आ
raha: रहा
rahi: रही
bahar: baahar बाहर
aao: आओ
dekhna: देखना
dekhni: देखनी
dekho: देखो
chahiye: chaiye चाहिए चाहिये
google: गूगल गुगल
browser: ब्राउजर ब्राउज़र
last: लास्ट
word: वर्ड
delete: डिलीट डिलिट
select: सेलेक्ट सिलेक्ट सलेक्ट
all: ऑल आल
save: सेव sev
copy: कॉपी कापी
cut: कट
paste: पेस्ट
undo: अनडू अंडू
redo: रीडू
that: दैट
it: इट
file: फाइल फाईल
folder: फोल्डर
app: ऐप एप
please: plz pls प्लीज
stop: स्टॉप स्टाप
listening: लिसनिंग
yes: यस येस
no: नो
cancel: कैंसल कैंसिल
my: माय माई
and: एंड
jupiter: jupitar jupitor jupyter jupeter jupter jubiter joopiter jupiters जुपिटर जूपिटर ज्यूपिटर जुपीटर जुपितर जुपिटार ज्युपिटर जुपटर
kholo: کھولو kolo kholiye kholie khulo खोलो खोलिए खोलिये खोलें कोलो
khol: کھول kol खोल
khol do: kholdo खोलदो
likho: لکھو liko lekho likhiye likhie लिखो लिखिए लिखिये लिको
likh: لکھ लिख
likh do: likhdo लिखदो
do: de दे دو दो डू dijiye dijie दीजिए दीजिये
karo: کرو kro karro kero kerro kijiye kijie करो करिए करिये कीजिए कीजिये
kar: کر कर
kar do: kardo करदो
karo sunna: karosuna karosunna
band karo: bandkaro
mat karo: matkaro mattkaro
haan karo: haankaro
nayi line: nayiline
ke: के
aur: اور or our और
phir: fir फिर
ko: کو को
wo: woh voh vo वो वह
ye: yeh yah ये यह
ise: isse isko इसे इसको
use: usse usko उसे उसको
hatao: hatado हटाओ हटाइए
hata: हटा
mitao: मिटाओ
mita: मिटा
sab: sub saab sabko सब सबको
sab select: subselect
kuch: kuchh कुछ
pura: poora poori puri पूरा पूरी पूरे
nayi: nai naii nayee naya नयी नई नया
agli: agla agle अगली अगला अगले
aakhri: akhri aakhiri akhiri आखिरी आखरी
pichla: pichle pichli पिछला पिछले पिछली
shabd: शब्द
ek: एक
mera: meri mere मेरा मेरी मेरे
yahan: यहां यहाँ
band: بند bandh bant bund बंद
sunna: suna sunnaa सुनना सुना
suno: सुनो
mat: مت matt मत
nahi: نہیں nahin nahii नहीं नही
rehne: rahne रहने
ruko: रुको
ruk: रुक
jao: जाओ
haan: ہاں haa han ha हां हाँ हा
ji: जी
shuru: शुरू
chalu: chaloo chaaloo चालू
chalao: chalana चलाना चलाओ
chala: चला
mein: mai main me में मैं
par: pe पर पे
se: से
na: ना
zara: jara ज़रा
acha: achha accha अच्छा
abhi: अभी
play: प्ले
search: सर्च
send: सेंड
message: msg मैसेज मेसेज
enter: एंटर इंटर
bhejo: bhejiye bhejie bhejna भेजो भेजिए भेजिये
bhej: भेज
bhej do: bhejdo भेजदो
bajao: bajaao bajaiye बजाओ बजाइए
baja: बजा
lagao: lagaao lagau lagav lagaiye लगाओ लगाइए
laga: लगा
sunao: sunaao sunaiye सुनाओ सुनाइए
dhundo: dhoondo dhundho dhoondho khojo ढूंढो ढूंढ़ो खोजो
dhund: dhoond dhundh ढूंढ
gaana: gana goana gaanye gaanay gaane gane गाना गाने गानें
video: वीडियो विडियो
batao: bataiye बताओ बताइए
bata: बता
bolo: boliye बोलो
bol: बोल
dabao: दबाओ
daba: दबा
pause: paws पॉज पॉज़
mute: म्यूट
unmute: अनम्यूट
volume: volum वॉल्यूम वोल्यूम वाल्यूम
awaaz: awaz aawaz aawaaz avaaz आवाज आवाज़
badhao: badhaao badao barhao badhaiye badhana बढ़ाना बढाना बढ़ाओ बढाओ
badha: barha बढ़ा बढा
kam: कम
zyada: jyada ziyada ज्यादा ज़्यादा
ghatao: ghata घटाओ
tez: tej तेज तेज़
dheemi: dheema dhimi dhima dheere dheerae धीमी धीमा धीरे
roko: rokho rocko रोको
rok: रोक
dikhao: dikhaao dikhaiye दिखाओ दिखाइए
dikha: दिखा
thoda: thodi thodasa थोड़ा थोडा थोड़ी
bahut: bohot bahot बहुत
bada: badi bade badaa bara बड़ा बडा बड़ी बडी बड़े
chota: chhota chotaa choti chhoti chote छोटा छोटी छोटे
wapas: vapas waapas वापस
dobara: dubara दोबारा
badlo: badal buddlo budlo बदलो बदल
chhodo: chodo choro छोड़ो
fullscreen: full-screen फुलस्क्रीन
full: फुल
screen: स्क्रीन
lyrics: lyric लिरिक्स
scroll: स्क्रॉल स्क्रोल
neeche: neechey niche nichey नीचे निचे
upar: uper oopar ऊपर उपर
aage: aagey aagay आगे
peeche: piche pichhe peechhe पीछे
ghante: ghanta ghantey घंटा घंटे घण्टा घण्टे
minute: minat minit मिनट मिनिट
second: sekand सेकंड सेकेंड सेकण्ड सेकन्ड
teen: तीन
paanch: panch पांच पाँच
khicho: kheecho khincho kheencho khichho खींचो खीचो
khich: kheech khinch kheench खींच खीच
lo: लो
le: ले
photo: फोटो
picture: पिक्चर
screenshot: स्क्रीनशॉट
brightness: rightness britness brighness ब्राइटनेस ब्राईटनेस
battery: बैटरी
time: टाइम
recording: रिकॉर्डिंग रिकार्डिंग
refresh: रिफ्रेश
minimize: minimise मिनिमाइज
maximize: maximise मैक्सिमाइज
forward: फॉरवर्ड
kitna: कितना
kitni: कितनी
kitne: कितने
baje: bajay बजे
kya: क्या
"""
CANON = {}
for _line in SPELLINGS.strip().splitlines():
    _word, _others = _line.split(": ")
    for _other in [_word] * (" " not in _word) + _others.split():
        CANON.setdefault(fold(_other), _word)

FOLDERS = {}
for _name, _said in {
    "downloads": "download downloads डाउनलोड डाउनलोड्स",
    "documents": "document documents डॉक्यूमेंट डॉक्यूमेंट्स डाक्यूमेंट",
    "desktop": "desktop डेस्कटॉप डेस्कटाप",
    "pictures": "picture pictures पिक्चर पिक्चर्स",
    "music": "music म्यूजिक म्यूज़िक",
    "videos": "video videos वीडियो वीडियोज विडियो",
}.items():
    for _word in _said.split():
        FOLDERS[fold(_word)] = _name

# "Open the door" and "darwaza kholo" are said to people, not to a computer.
NOT_APPS = {fold(w) for w in """
    up you your yours his her him their them it that this these those there here us me one to for from with of in on at
    when where who what why how if is are was be not and but so because very door doors window windows gate mouth
    eyes eye hand hands box bottle book books bag lid tap fridge car fire question discussion shop lights light
    fan tv ac curtain curtains lock packet cupboard drawer
    darwaza darwaja darvaza khidki khirki muh munh aankh aankhen ankhen botal dabba kitab almari taala tala nal
    wo woh ye yeh ise isko use usko mujhe tum aap tu kya kyon
    दरवाजा खिड़की गेट मुंह मुँह आंख आंखें आँखें बोतल डब्बा किताब बैग अलमारी ताला नल पैकेट दुकान लाइट पंखा कार फ्रिज
    वो वह ये यह इसे इसको उसे उसको मुझे तुम आप तू क्या क्यों
""".split()}
# "Tum homework likho" is an instruction for a person, not dictation.
NOT_DICTATED = {fold(w) for w in """
    tum tu aap usko unko use usne unhone isko ise mujhe kisne kya kyon kyun kyu kaun kaise agar jab jo
    तुम तू आप उसको उनको उसे उसने उन्होंने इसको इसे मुझे किसने क्या क्यों कौन कैसे अगर जब जो
""".split()}

LEAD = re.compile(r"^(?:(?:hey|hi|ok|okay|please|now|so|um|uh|zara|acha|abhi|can you|could you|will you|would you|and|i (?:meant|mean)(?: to)?) )+")
END = r"(?: (?:please|na|now|abhi))*"
THAT = r"(?:that|it|this)"
OBJECT = r"(?:(?:wo|ye|ise|use) )"
KARO = r"(?:karo|kar do)"
AND = r"(?:(?:and|aur|phir|then) )*"
TEXT = r"(?P<text>.+)"
LIKHO = rf"(?:likho|likh do|(?:type|write) {KARO})"
OPEN = r"(?:open|launch|start)(?: up)?"
KHOLO = rf"(?:kholo|khol do|kholna|khol dena|open {KARO})"
CLOSE = r"(?:close|quit|exit|get rid of)"
CHALU = rf"(?:(?:start|launch|chalu) {KARO}|chalao|chala do|(?:call|cal|kal) do)"  # only after a known app


def rule(pattern):
    return re.compile(rf"(?:{pattern}){END}")


STOP = rule(rf"(?:stop|quit|exit)(?: listening)?|(?:sunna|listening) band {KARO}|band {KARO} sunna|mat suno|suno mat")
NO = rule(
    rf"no(?: no)*|no thanks|never ?mind|(?:no )?(?:dont|do not)(?: do (?:it|that))?|(?:no )?cancel(?: {THAT}| {KARO})?"
    rf"|nahi(?: nahi)*|(?:nahi )?mat karo|nahi karo|rehne do|ruko|ruk jao"
)
# Agreement lets an AI use the computer, so the whole phrase must be one of these. Not "yeah", "ok" or a
# lone "haan": people say those all the time, also on the phone.
YES = re.compile(
    rf"yes(?: please)?(?: (?:do it|go ahead|start|start it))?(?: please)?|haan (?:ji )?(?:{KARO}|shuru {KARO})"
)
ALMOST_YES = re.compile(r"(?:haan|yeah|yep|ok|okay|sure|ji|do it|go ahead)(?: (?:haan|ji|sure|okay|do it|yes))*")

EDITS = [
    ("newline", rule(rf"(?:(?:new|next|nayi|agli) line|newline)(?: (?:par|pe))?(?: jao| {KARO})?|(?:go to|start|move to|make|add) (?:the |a )?(?:next|new|nayi) line")),
    ("enter", rule(  # it also sends a message that was dictated into a chat
        rf"(?:press|hit) (?:the )?enter(?: key| button)?|enter (?:dabao|daba do|press {KARO}|{KARO})"
        rf"|send(?: {THAT}| the message)?|{OBJECT}?(?:bhejo|bhej do|send {KARO})")),
    ("delete_word", rule(
        rf"delete (?:the |that |this )?(?:last |previous )?word"
        rf"|{OBJECT}?(?:last |aakhri |pichla |ek )(?:word|shabd) (?:hatao|hata do|mitao|mita do|delete {KARO})"
        rf"|(?:word|shabd) delete {KARO}")),
    ("delete_that", rule(rf"(?:delete|erase|remove|scratch) {THAT}|{OBJECT}?delete {KARO}|{OBJECT}(?:hatao|hata do|mitao|mita do)")),
    ("select_all", rule(rf"select (?:all|everything)(?: {KARO})?|(?:sab|pura)(?: kuch)? select {KARO}|select sab {KARO}")),
    ("copy", rule(rf"copy(?: {THAT})?|{OBJECT}?copy {KARO}")),
    ("cut", rule(rf"cut {THAT}|{OBJECT}?cut {KARO}")),
    ("paste", rule(rf"paste(?: {THAT}| here)?|(?:yahan )?{OBJECT}?paste {KARO}")),
    ("undo", rule(rf"(?:undo|un do)(?: {THAT}| {KARO}| (?:the )?last (?:thing|change|step|one))?")),
    ("redo", rule(rf"(?:redo|re do)(?: {THAT}| {KARO})?")),
    ("save", rule(rf"save(?: {THAT})?|save (?:the |this |my |a )?(?:file|document)|{OBJECT}?(?:file )?(?:ko )?save {KARO}")),
]

BEFORE_NAME = {"namaste", "hey", "hi", "hello", "ok", "okay", "oh", "and", "so", "now", "please", "suno", "acha"}
# "me" is written "mein" here, because it is also Hindi for "in".
HELLO = re.compile(r"hello|hi|hey|listen|suno|wake up|how are you|(?:are )?you (?:there|here|awake|ready|listening)|can you hear mein")
NOT_TASK = re.compile(r"(?:is|was|from|of|are|has|planet|moons?|saturn|mars|venus|can|could|would|will|happens|means|se|hai|tha|ka|ki|thanks|thank you|shukriya|good (?:job|work|night|bye))\b")
# "Jupiter Ascending is a bad film": something is told, and nothing is asked for.
STATEMENT = re.compile(r"(?!(?:what|who|where|when|why|how|which|kya|kaun|kab|kahan|kaise|this|that|it|there)\b)\w+ (?:is|was|were|are|has|had) .+")
# Only after the name: people say "stop it" and "bas karo" to each other all the time.
HALT = rule(rf"(?:and |just )?stop|wait(?: wait| a (?:second|minute|moment))?|hold on|(?:no )+stop|bas bas|stop(?: (?:{THAT}|now|right now|working|doing {THAT}))?|(?:leave|forget)(?: about)? {THAT}|chhodo|chhod do|bas(?: karo)?|abort(?: {THAT})?|(?:i said |abhi )?(?:stop|ruko|ruk do|ruk ja)(?: everything| zara)?|abhi nahi|(?:ye )?sab band {KARO}|band {KARO} (?:ye )?sab|(?:dont|do not) do (?:anything|any thing)|never ?mind (?:leave|forget) {THAT}|{NO.pattern}")
ANYONE_STOPS = rule(r"(?:jupiter )?(?:stop|ruko|ruk jao)(?: (?:stop|it|now|ruko))*")

# Text to type, with the words that come before and after it.
OPEN_WRITE = [
    re.compile(rf"{OPEN} (?P<name>.+?) {AND}(?:(?:write|right|type)(?: down)?|{LIKHO}) {TEXT}"),
    re.compile(rf"{OPEN} (?P<name>.+?) (?:and|aur|phir|then) {AND}{TEXT} {LIKHO}"),
    re.compile(rf"(?P<name>.+?) (?:{KHOLO}|khol (?:kar|ke)) {AND}(?:{LIKHO}|write|type) {TEXT}"),
    re.compile(rf"(?P<name>.+?) (?:{KHOLO}|khol (?:kar|ke)) {AND}{TEXT} {LIKHO}"),
    re.compile(rf"(?P<name>.+?) mein {TEXT} {LIKHO}"),
]
WRITE_FIRST = re.compile(rf"{LIKHO} {TEXT}|(?:write|type)(?: down)? (?!of\b)(?P<text2>.+)")
NOT_TEXT = re.compile(rf"{THAT}(?: down)?", re.I)  # "write it down"
# Whisper often writes "right" for "write". "Right, so ..." and "right now" are ordinary talk.
WRITE_AS_RIGHT = re.compile(rf"right(?: down)? {TEXT}")
AFTER_RIGHT = set("""
    now so and but then there here after before away behind beside next side hand click to of in on at up for from with
    i we you he she they it that this these those because if when what where who why how ok okay yeah yes no well let lets
    is was are not or aur
""".split())
WRITE_LAST = re.compile(rf"{TEXT} {LIKHO}{END}")
OPEN_FIRST = re.compile(rf"(?P<verb>{KHOLO}|{OPEN}) (?P<name>.+)")
CLOSE_FIRST = re.compile(rf"{CLOSE} (?P<name>.+)")
CLOSE_LAST = re.compile(rf"(?P<name>.+?)(?: ko)? (?:{CLOSE}|band) {KARO}{END}")
OPEN_LAST = re.compile(rf"(?P<name>.+?)(?: ko)? (?:(?P<verb>{KHOLO})|{CHALU}){END}")

FILLER = {"the", "a", "an", "my", "new", "current", "mera", "please", "now", "abhi", "na", "zara", "ko"}
AFTER_NAME = {"app", "application", "program", "folder", "website", "site", "com", "screen", "window"}


class Phrase:
    """The heard words, and the same words in the spelling the patterns use."""

    def __init__(self, text):
        self.text = text
        self.words = [(m.start(), m.end()) for m in TOKEN.finditer(text)]
        self.folded = [fold(text[a:b]) for a, b in self.words]
        self.canon = [CANON.get(f, f) for f in self.folded]
        if any(" " in c for c in self.canon):  # "kardo" is two words, "kar do": count them as two everywhere
            split = [(w, f, c.split()) for w, f, c in zip(self.words, self.folded, self.canon)]
            self.words = [(a if not k else b, b) for (a, b), _, c in split for k in range(len(c))]
            self.folded = [x if len(c) > 1 else f for _, f, c in split for x in c]
            self.canon = [x for _, _, c in split for x in c]
        self._starts, at = [], 0
        for c in self.canon:
            self._starts.append(at)
            at += len(c) + 1

    def span(self, m, group):
        """Which words a matched group covers."""
        a, b = m.span(group)
        inside = [i for i, s in enumerate(self._starts) if a <= s < b]
        return (inside[0], inside[-1] + 1) if inside else (0, 0)

    def original(self, i, j):
        """Words i to j exactly as recognized, without the full stop Whisper adds at the end."""
        if i >= j:
            return ""
        end = self.words[j][0] if j < len(self.words) else len(self.text)
        return self.text[self.words[i][0] : end].strip(" .,;:।\"'")


def near(a, b):
    """How many letters differ, or None when the names are too different or too short to be sure."""
    allowed = 0 if min(len(a), len(b)) < 5 else 1 if min(len(a), len(b)) < 9 else 2
    if not allowed or a[0].replace("k", "c") != b[0].replace("k", "c") or abs(len(a) - len(b)) > allowed:
        return None
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1] if row[-1] <= allowed else None


class Names:
    """The spoken names in apps.json. Entries are dicts; blocked ones have no "id"."""

    def __init__(self, data):
        self.by_name, self.nearest = {}, {}
        self.by_id = {a["id"]: a for a in data.get("apps", [])}
        # A website works like a page in the browser, until command() turns it into the browser and the site.
        sites = [{**s, "whole": True, "ai": True, "launch": {"kind": "page", "in": s["in"], "search": s["url"]}} for s in data.get("sites", [])]
        self.sites = {s["id"]: s["in"] for s in sites}
        for entry in data.get("blocked", []) + data.get("apps", []) + sites:
            for said in entry["say"] + [entry["title"]]:
                key = "".join(fold(w) for w in TOKEN.findall(said))
                if key and self.by_name.setdefault(key, entry) is not entry:
                    # The same name twice: a blocked app wins, and two allowed apps are never guessed between.
                    if "id" in self.by_name[key]:
                        self.by_name[key] = {"title": said}

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8-sig") as f:
            return cls(json.load(f))

    def exact(self, folded):
        return self.by_name.get("".join(folded))

    def find(self, folded, shortest=5):
        """The app with this name or one that is nearly the same. None when two apps are equally near."""
        if entry := self.exact(folded):
            return entry
        said = "".join(folded)
        if len(said) < shortest:
            return None
        if said not in self.nearest:  # the same words are looked up many times for one sentence
            found = [(d, e) for key, e in self.by_name.items() if (d := near(said, key)) is not None]
            best = min((d for d, _ in found), default=None)
            entries = [e for d, e in found if d == best]
            if len(self.nearest) > 5000:
                self.nearest.clear()
            self.nearest[said] = entries[0] if entries and all(e is entries[0] for e in entries) else None
        return self.nearest[said]


def heard_as(folded, names):
    """The app that was misheard: known ones, and names with the same sounds and nearly the same letters ("spatifa"). Only after "open" or "close"."""
    said = "".join(folded)
    if entry := names.by_id.get(CLOSE_HEARD.get(said)):
        return entry
    if not hasattr(names, "by_sound"):
        names.by_sound = {}
        for key, entry in names.by_name.items():
            names.by_sound.setdefault(sounds(key), []).append((key, entry))
    if len(sounds(said)) < 4 or not said.isascii() or any(w in NOT_APPS or w in ("page", "website", "tab") for w in folded):
        return None  # "this page" sounds like "this PC"
    from difflib import SequenceMatcher

    found = [e for key, e in names.by_sound.get(sounds(said), []) if "id" in e and SequenceMatcher(None, said, key, autojunk=False).ratio() >= 0.6]
    return found[0] if found and all(e is found[0] for e in found) else None


def trim(p, i, j):
    """Drop "my", "the", "app" and similar words around a name."""
    while i < j and p.canon[i] in FILLER:
        i += 1
    while j - i > 1 and (p.canon[j - 1] in FILLER or p.canon[j - 1] in AFTER_NAME):
        j -= 1
    return i, j


def find_name(p, names, i, j):
    a, b = trim(p, i, j)
    return names.exact(p.folded[i:j]) or names.find(p.folded[a:b])


def open_command(p, names, i, j, known_only):
    a, b = trim(p, i, j)
    if a >= b:
        return None
    entry = names.exact(p.folded[i:j]) or names.exact(p.folded[a:b]) or names.by_id.get(OPEN_HEARD.get("".join(p.folded[a:b])))
    if not entry and b - a == 1 and (folder := FOLDERS.get(p.folded[a])) and not known_only:
        return {"action": "folder", "folder": folder}
    entry = entry or names.find(p.folded[a:b])
    if entry:
        return {"action": "open", "app": entry["id"]} if "id" in entry else {"action": "unknown_app", "heard": entry["title"]}
    if p.folded[b - 1] == "chat" and b - a > 1 and p.folded[b - 2].endswith("s"):
        return None  # "Rahul's chat": in WhatsApp
    if known_only or b - a > 3 or any(w in ("and", "aur", "phir", "then") for w in p.canon[a:b]) or any(w in NOT_APPS or any(near(w, x) for x in NOT_APPS) for w in p.folded[a:b]):
        return None
    return {"action": "unknown_app", "heard": p.original(a, b)}


def close_command(p, names, i, j):
    """Only a name from the list, said clearly: "close the door" and "TV band karo" are said to people."""
    a, b = trim(p, i, j)
    entry = names.exact(p.folded[i:j]) or names.find(p.folded[a:b], shortest=8)
    if not entry:
        return None
    return {"action": "close", "app": entry["id"]} if "id" in entry else {"action": "unknown_app", "heard": entry["title"]}


BEFORE_APP = {"use", "in", "on", "using", "with", "into", "open", "launch", "start", "inside"}
AFTER_APP = {"mein", "par", "khol", "kholo"}
ARTICLES = {"the", "a", "an", "this", "that", "my", "last", "first", "each", "every", "one", "ek"}


def needs_a_place(entry):
    """WhatsApp, Spotify and YouTube: words only make sense in the right chat or box, so the AI writes them there."""
    return entry.get("whole") and entry["launch"]["kind"] != "browser"


def mentions(p, names, i, j):
    """Every app that words i to j name: its first word, the word after it, its entry, and whether the name was exact."""
    k = i
    while k < j:
        sizes = range(1, min(4, j - k) + 1)
        exact = next((n for n in reversed(sizes) if names.exact(p.folded[k : k + n])), 0)
        for n in [exact] if exact else sizes:
            if entry := names.find(p.folded[k : k + n], shortest=6):
                yield k, k + n, entry, bool(exact)
                k += n - 1
                break
        k += 1


# To somebody: "send hi to Priya", "Priya ko hi bhejo". In LETTER no app is named, so it must be clearer: "tell me" is not one.
MESSAGE = re.compile(rf"(?:send|text|message|reply|tell|ask) .+|.+ ko .*(?:bhejo|bhej do|message|bolo|bol do|batao|bata do)\b.*")
LETTER = re.compile(rf"(?:send|text|message) .+ .+|inform (?!mein |us )[^ ]+(?: [^ ]+)? that .+|reply (?:to )?(?!(?:to|this|that|it|the|my|his|her|all|with|mein|in|on) )[^ ]+ .+|(?!(?:mein|mujhe|isko|usko|ye|wo) ).+ ko (?:likho|likh do) .+|(?:open|show|show mein|read) (?!(?:my|the|this|that|a|new|your|group|last) )[^ ]+(?: [^ ]+)?s chat|(?:open|show|show mein|go to|read) (?:the |my )?(?:whatsapp )?(?:chat|chats|conversation) (?:with|of) (?!gemini|chatgpt|claude|the ai).+|(?:tell|ask) (?!mein |us ).+ .+|.+ ko (?:.+ )?(?:bhejo|bhej do|message {KARO})\b.*|(?!(?:mein|mujhe) ).+ ko (?:bolo|bol do|batao|bata do) .+|(?:drop|shoot) .*(?:message|text) to .+|(?:drop|shoot|give|leave) (?!mein |us |it |the |a |this |that )[^ ]+(?: [^ ]+)? (?:a )(?:message|text|line)(?: .+)?|reply to (?!the |this |that )[^ ]+ .+|ping (?!pong |the )[^ ]+ (?:that|saying|ki) .+|let (?!mein |us |it |the |this |that )[^ ]+ know .+|(?!(?:mein|mujhe) ).+ ko likho ki .+")
MUSIC = {"song", "songs", "gaana", "music", "playlist", "album"}
VIDEO = {"video", "videos"}
WATCH = {"match", "matches", "highlights", "livestream", "trailer", "episode"}  # nobody plays these on Spotify
SITE = re.compile(rf"(?:{OPEN}|go to|visit) .+")  # "open Wikipedia and find out ...": not an app, so a website


_N = r"(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|hundred)"
SUM = re.compile(rf"\b(?:(?:square|cube) root of {_N}|{_N} (?:percent of|times|x|into|plus|minus|multiplied by|divided by|multiply by|divide by) {_N})\b")


def task_command(p, names, i, j):
    """The task in the person's words, and the one app it names."""
    named, blocked = [], []  # named: (entry, is it clearly the place to work in?)
    for k, end, entry, exact in mentions(p, names, i, j):
        if "id" not in entry:
            blocked.append((k, end, entry, exact))
            continue
        before = p.canon[k - 1] if k > i else ""
        if before in ARTICLES and k - 1 > i:
            before = p.canon[k - 2] if p.canon[k - 2] in BEFORE_APP else before
        after = p.canon[end] if end < j else ""
        if before in BEFORE_APP or after in AFTER_APP:
            named.append((entry, True))
        elif before not in ARTICLES or entry.get("whole"):
            named.append((entry, False))
    words = " ".join(p.canon[i:j])
    places = {e["id"]: e for e, sure in named if sure} or {e["id"]: e for e, _ in named if e.get("ai")}
    if MESSAGE.fullmatch(words) and (chats := {e["id"]: e for e, _ in named if e.get("chat")}):
        places = chats  # "tell Priya on WhatsApp that I work in Excel"
    if not named and not blocked:
        usual = "whatsapp" if LETTER.fullmatch(words) else "calculator" if SUM.search(words) else "spotify" if MUSIC & set(p.canon[i:j]) else "youtube" if VIDEO & set(p.canon[i:j]) else "brave" if SITE.fullmatch(words) else ""
        places = {e["id"]: e for e in names.by_name.values() if usual and e.get("id") == usual}
    if len(places) > 1 and (browsers := {k: e for k, e in places.items() if e["launch"]["kind"] == "browser"}) and all(e["launch"]["kind"] in ("browser", "page") for e in places.values()):
        places = browsers  # "open YouTube in Chrome"
    app = next(iter(places)) if len(places) == 1 else ""
    whole = bool(app) and bool(places[app].get("whole"))
    task = p.original(i, j)
    for a, b, entry, exact in reversed(blocked):
        # Nearly the name of a blocked app: write its real name, so it is refused. A message or a song title stays as it was said.
        if not exact and (not whole or entry.get("always") and not needs_a_place(places[app])):
            tail = p.original(b, j) if b < j else ""
            task = " ".join(filter(None, [p.original(i, a) if a > i else "", entry["title"], tail]))
    return {"action": "task", "task": task[:LONGEST], "app": app}


BAJAO = rf"(?:chalao|(?:chala|laga|baja) na|chala do|bajao|baja do|lagao|laga do|sunao|sunna do|play {KARO})"
PLAY = re.compile(rf"(?:play(?: mein(?! and ))?|put on|start playing|(?:search|find)(?: for)? and play|(?:i feel like )?listen(?:ing)? to|hear|watch|throw on|queue up) (?P<a>.+?){END}|(?:mujhe )?(?P<b>.+?)(?: ko)? (?:{BAJAO}|(?:sunna|dekhna|dekhni) hai){END}")
PLAY_THERE = re.compile(rf"(?:open|start|see|put|run) (?P<a>.+?){END}|(?P<b>.+?) {KHOLO}{END}")  # "open Believer on YouTube": only with the place
PUT_ON = re.compile(rf"put (?!(?:the |my )?(?:lyrics|sound|volume|video|captions|subtitles|full ?screen)\b)(?P<a>.+?) on(?P<b>(?!))?{END}")  # "put Believer on"
SHOW_THERE = re.compile(rf"(?:show(?: mein)?|get mein) (?P<a>.+?){END}|(?P<b>.+?) dikhao{END}")  # the results
# "show me videos of X", "find songs by X", "X ke gaane dikhao": the results, on YouTube or Spotify.
WORKS_OF = re.compile(rf"(?:(?:show|find|get|give|see|look up|look for|search|search for|put|bring up)(?: mein)? )?(?:(?:some|a|the|all|more|new|best|few|good|nice|any|please) )*(?P<what>videos?|songs?|gaana|music) (?:of|by|about|from|on(?! (?:youtube|spotify|brave|netflix|hotstar)\b)) (?P<a>.+?)(?P<b>(?!))?(?: dikhao)?{END}")
PICTURES_OF = re.compile(rf"(?:show|get|see)(?: mein)? (?P<a>(?:(?:some|the|a|new) )*(?:pictures?|photos?|images?|wallpapers?) of (?!(?:mein|my|us|our|the (?:page|screen))\b).+?)(?P<b>(?!))?{END}")
PLAY_BY = re.compile(r"(?:(?:something|anything|some|kuch) (?:by|from|of|about)) (?=.)")  # "play something by Adele"
PLAY_KE = re.compile(r"(?<=.) (?:ke|ki|ka) (?:videos?|songs?|gaana)$")
WORKS_KE = re.compile(rf"(?P<b>.+?) (?:ke|ki|ka) (?:(?:saare|kuch|naye) )?(?P<what>videos?|songs?|gaana)(?: ko)? dikhao(?P<a>(?!))?{END}")
SEARCH = re.compile(rf"(?:search|look up)(?: for| mein)? (?P<a>.+?){END}|(?P<b>.+?)(?: ko)? search {KARO}{END}")
FIND = re.compile(rf"(?:find(?: out| mein)?|look for) (?P<a>.+?){END}|(?P<b>.+?)(?: ko)? (?:dhundo|dhund do|find {KARO}){END}")
# "open Wikipedia and find out how tall ...": the AI starts at the results for "Wikipedia how tall ..."
SITE_FIND = re.compile(rf"(?:{OPEN}|go to|visit) (?P<site>.+?) (?:and|aur) (?:(?:then|also) )*(?:find(?: out)?|look (?:up|for)|search(?: for)?) (?P<a>.+?){END}")
# "... and tell me the first one": more than a search, so the AI goes on from the results.
MORE = re.compile(
    r" (?:and|aur|phir|then) (?:(?:then|also|please|mujhe) )*(?:tell|say|open|play|pause|find|show|read|click|press|choose|pick|give|send|write|copy|save|check|"
    r"compare|explain|summarize|summarise|translate|like|subscribe|add|turn|make|go|list|count|chalao|kholo|batao|bata do|dikhao|likho|padho|bhejo)\b")
# "play a song by Arijit": the first words are no part of what to look for. "play some music" has nothing to look for.
KIND = re.compile(r"(?:(?:the|a|an|some|my|any|koi|ek) )?(?:(?:official|music|full|lyrical|original) )*(?:song|songs|gaana|music|track|album|playlist|videos|video(?! games?\b))(?: (?:called|named|of|by|from|about))* (?=.)")
NOTHING_NAMED = MUSIC | VIDEO | ARTICLES | {
    "some", "any", "me", "mein", "something", "kuch", "koi", "good", "nice", "next", "previous", "again", "liked", "favourite", "favorite", "it", "track", "random", "bhi", "else",
    "acha", "agli", "pichla", "mera", "wo", "ye", "from", "beginning", "here", "second", "third", "these", "those", "of", "in", "on", "and",
}


NEWEST = {"latest", "newest", "recent", "new", "nayi", "last"}
LATEST_BY = re.compile(r"(?:the )?(?:most )?(?P<new>latest|newest|recent|new) (?P<what>video|vlog|episode|upload)s? (?:of|by|from) (?P<who>.+)", re.I)
LATEST_KA = re.compile(r"(?P<who>.+?) (?:ka|ki|ke|का|की|के) (?:sabse |सबसे )?(?:latest|newest|recent|new|naya|nayi|nai|नया|नयी|नई|लेटेस्ट|न्यू) (?:video|vlog|episode|वीडियो|विडियो|व्लॉग)", re.I)
NET = r"(?:google|the internet|internet|the web|the net|online)"
# "google cheap phones", "search cheap phones on Google": in the person's own browser.
ONLINE_SEARCH = [re.compile(x) for x in (
    rf"google (?:search )?(?:for )?(?!.* (?:{KHOLO}|{BAJAO})$)(?!(?:karo|kar|kholo|khol|chrome|open|par|mein|band|close|and|aur|start|launch|chalao|map|maps|drive|docs|sheets|photos|play|pay)\b)(?P<q>.+?)(?: search {KARO})?{END}",
    rf"(?:search|look up|look|find|check)(?: for)? (?P<q>.+?) (?:on |in |from |using )?{NET}{END}",
    rf"(?:search|check|look)(?: on| in)? {NET} (?:for )?(?P<q>.+?){END}",
    rf"(?:do|make|run) (?:a |an )?(?:(?:google|web|internet|online|quick) )?search (?:for|on|about) (?P<q>.+?){END}",
    rf"google {KARO} (?P<q>.+?){END}",
    rf"(?:google|internet|net) (?:par|mein|se) (?P<q>.+?)(?: ko)? (?:search {KARO}|dhundo|dhund do|dekho){END}",
    rf"(?P<q>.+?)(?: ko)? google (?:(?:par|mein) (?:search {KARO}|dhundo|dhund do)|{KARO}){END}",
)]


def online_search(p, names, i, j):
    said = " ".join(p.canon[i:j])
    m = next((m for r in ONLINE_SEARCH if (m := r.fullmatch(said))), None)
    if not m or MORE.search(said):
        return None
    a, b = said[: m.start("q")].count(" ") + i, said[: m.end("q")].count(" ") + i + 1
    if any(e.get("whole") for _, _, e, _ in mentions(p, names, i, a)):
        return None
    return {"action": "open", "app": "brave", "query": p.original(a, b)[:200].rstrip("?!. ")}


GO = r"(?:go(?: back)? to|switch(?: back)? to|see|get|show(?: mein)?|bring up|pull up|take mein to|get mein|visit|open up|open|launch|start)"
GO_FIRST = re.compile(rf"{GO} (?P<name>.+?){END}")
GO_LAST = re.compile(rf"(?:mujhe )?(?P<name>.+?) (?:(?:par|mein) (?:jao|chalo)|dikhao|kholna hai|kholni hai|{KHOLO}){END}")
SHUT_FIRST = re.compile(rf"(?:close down|close|quit|exit|shut down|shut|kill|leave|turn off|switch off|get out of|end|stop(?=.* and close))(?: all of)? (?P<name>.+?)(?: and close {THAT})?{END}")
SHUT_LAST = re.compile(rf"(?P<name>.+?)(?: ko)? (?:hatao|hata do|{CLOSE} {KARO}|band {KARO}){END}")


def go_command(p, names, i, j):
    """ "go to YouTube", "Spotify pe jao", "open WhatsApp in the browser", "shut down Spotify": the name and nothing else."""
    said = " ".join(p.canon[i:j])
    for do, first, last in (("close", SHUT_FIRST, SHUT_LAST), ("open", GO_FIRST, GO_LAST)):
        if not (m := first.fullmatch(said) or last.fullmatch(said)):
            continue
        a, b = trim(p, said[: m.start("name")].count(" ") + i, said[: m.end("name")].count(" ") + i + 1)
        entry = names.exact(p.folded[a:b]) or names.find(p.folded[a:b], shortest=6) or (heard_as(p.folded[a:b], names) if b - a <= 3 else None)
        if entry and "id" in entry:
            return {"action": do, "app": entry["id"]}
        if entry and do == "open":
            return {"action": "unknown_app", "heard": entry["title"]}
        if do == "open" and b - a in (1, 2) and p.canon[b - 1] not in VIDEO | MUSIC and (folder := FOLDERS.get(p.folded[b - 1])) and (b - a == 1 or p.canon[a] == "folder"):
            return {"action": "folder", "folder": folder}
        here = list(mentions(p, names, a, b))
        browser = next((x for x in here if x[2].get("whole") and x[2]["launch"]["kind"] == "browser"), None)
        page = next((x for x in here if x[2].get("whole") and x[2]["launch"]["kind"] != "browser"), None)
        if do == "open" and browser and page and len(here) == 2:  # "open WhatsApp on Brave"
            left = {p.canon[k] for k in range(a, b) if not any(x <= k < y for x, y, _, _ in here)}
            if left <= {*BEFORE_APP, *ARTICLES, "mein", "par", "from"}:
                return {"action": "open", "app": page[2].get("closeToo", page[2]["id"])}
    return None


# Songs whose last word is not said to hurry.
NOW_TITLE = re.compile(r"(?:the song )?(?:dont (?:stop mein|start)|right|better|i think were alone|need you|where are you|how soon is|what about|if you could see mein|i can see clearly) now")


# "find the send button": something in the program in front, so not to be searched for on the internet.
ON_SCREEN = set("button link file files tab option setting settings folder page chat message here box icon menu window mouse cursor email mail contact document screen it this that wo ye usko isko mein keys".split())


def media_command(p, names, i, j):
    """ "play X on YouTube" is for the AI, with the results already open. "search X on YouTube" only opens them, without the AI."""
    found, c = [], p.canon
    for a, b, entry, _ in mentions(p, names, i, j):
        first, k = a, a - 1
        if k > i and c[k] in ARTICLES:
            k -= 1
        if k >= i and (c[k] in BEFORE_APP or c[k] == "from"):
            a = k
        elif k > i and c[k - 1 : k + 1] == ["go", "to"]:
            a = k - 1
        after = re.match(rf"(?:(?:par|mein|se|kholo|khol (?:do|ke|kar)|open {KARO})\b ?)?", " ".join(c[b:j]))
        b += len(after[0].split())
        while a == i and b < j and c[b] in ("and", "aur", "phir", "then"):  # "open YouTube and play": nothing before it
            b += 1
        if "id" in entry and (a < first or after[0] or first == i and entry.get("whole") or first > i and c[first - 1] == "search" and c[b : b + 1] == ["for"]):
            found.append((entry, a, b))
    page = next((e for e, _, _ in found if e["launch"]["kind"] == "page"), None)
    if page and (browser := next(((a, b) for e, a, b in found if e["id"] == page["launch"]["in"]), None)):
        # YouTube always opens in Brave, so "in Brave" says nothing new.
        a, b = browser
        rest = " ".join(filter(None, [p.original(i, a) if a > i else "", p.original(b, j) if b < j else ""]))
        q = Phrase(rest)
        done = parse(rest, names)
        return done if done and "app" in done else media_command(q, names, 0, len(q.words)) or task_command(q, names, 0, len(q.words))
    if len({e["id"] for e, _, _ in found}) > 1:
        return None
    entry, a, b = found[0] if found else (None, j, j)
    rest = Phrase(" ".join(filter(None, [p.original(i, a) if a > i else "", p.original(b, j) if b < j else ""])))
    said = " ".join(rest.canon)
    kind, m = next(((k, m) for k, r in (("play", PLAY), ("play", PUT_ON), ("search", SEARCH), ("find", FIND)) if (m := r.fullmatch(said))), (None, None))
    if not m and entry and entry["id"] in ("youtube", "spotify"):
        kind, m = next(((k, m) for k, r in (("play", PLAY_THERE), ("search", SHOW_THERE)) if (m := r.fullmatch(said)) and not MORE.search(said)), (None, None))
    if not m and not entry and re.fullmatch(rf"(?:open|show(?: mein)?) (?:.+ (?:latest|newest|recent|new) (?:video|vlog|episode)|the (?:latest|newest|recent|new) (?:video|vlog|episode) (?:of|by|from) .+){END}", said) and (m := PLAY_THERE.fullmatch(re.sub("^show(?: mein)?", "open", said))):
        kind, entry = "play", names.by_id["youtube"]  # "open Tanmay Bhatt's latest video"
    if not m and not entry and rest.canon[-1:] and rest.canon[-1] in VIDEO and (m := SHOW_THERE.fullmatch(said)) and len(rest.canon) > 3:
        kind, entry = "search", names.by_id["youtube"]  # "show me funny cat videos"
    if (not m or not entry and m["a"] and WORKS_OF.fullmatch(said)) and not MORE.search(said) and (works := WORKS_OF.fullmatch(said) or WORKS_KE.fullmatch(said)) and (not entry or entry["id"] in ("youtube", "spotify")):
        if kind != "play":
            kind, m, entry = "search", works, entry or names.by_id["youtube" if works["what"].startswith("video") else "spotify"]
    if not m and not entry and (m := PICTURES_OF.fullmatch(said)):
        kind = "search"
    if not found and (site := SITE_FIND.fullmatch(said)):
        words = [rest.original(*rest.span(site, g)) for g in ("site", "a")]
        return {"action": "task", "task": p.original(i, j)[:LONGEST], "app": "brave", "query": " ".join(words)[:200]}
    if not m:
        return None
    x, y = rest.span(m, "a" if m["a"] else "b")
    if kind == "play" and rest.canon[y : y + 1] == ["now"] and (found and b == j or NOW_TITLE.fullmatch(" ".join(rest.canon[x : y + 1]))):
        y = len(rest.canon) if set(rest.canon[y:]) == {"now"} else y + 1  # "play Don't Stop Me Now (on Spotify)"
    if said.startswith("show ") and kind == "play":
        x, y = 1 + (rest.canon[1] == "mein"), len(rest.canon)
    if kind == "play" and not entry and (game := names.exact(rest.folded[x:y])):
        return {"action": "open", "app": game["id"]} if "id" in game else None  # "play solitaire"
    if not entry:
        usual = "brave" if kind == "search" or said.startswith("find out ") or kind == "find" and not ON_SCREEN & set(rest.canon) else "" if kind == "find" else "youtube" if (VIDEO | WATCH) & set(rest.canon) or re.match("watch |.* dekhn[ai] hai", said) else "spotify"
        entry = next((e for e in names.by_name.values() if usual and e.get("id") == usual), None)
    if kind == "play" and entry and entry["id"] == names.by_id["youtube"]["launch"]["in"] and not set(rest.canon[x:y]) <= NOTHING_NAMED | WATCH:
        entry = names.by_id["youtube"]  # "play X on Brave"
    if not entry or not entry["launch"].get("search") or kind == "play" and entry["launch"]["kind"] == "browser":
        return None
    more = MORE.search(said, m.start("a" if m["a"] else "b"))
    if more:
        y = min(y, said[: more.start()].count(" ") + 1)
    in_app = y - x > 2 and rest.canon[x : x + 2] == ["app", "mein"]  # "YouTube app mein Believer chalao"
    x += 2 * in_app
    if by := PLAY_BY.match(" ".join(rest.canon[x:y])) if kind in ("play", "search") and rest.canon[x + 1 : y] and not set(rest.canon[x:y]) <= NOTHING_NAMED else None:
        x += by[0].count(" ")
    if kind == "play" and (ke := PLAY_KE.search(" ".join(rest.canon[x:y]))):
        y -= ke[0].count(" ")
    if skip := KIND.match(" ".join(rest.canon[x:y])):
        x += skip[0].count(" ")
    if kind == "play" and y - x > 1 and rest.canon[y - 1] in ("song", "gaana", "video") and not NEWEST & set(rest.canon[x:y]) and not set(rest.canon[x : y - 1]) <= NOTHING_NAMED:
        y -= 1  # "play Believer song"
        y -= y - x > 1 and rest.canon[y - 1] in ("music", "official")
        y -= y - x > 1 and rest.canon[y - 1] in ("ka", "ki", "ke", "wala", "wali")
        x += y - x > 1 and rest.canon[x] == "the" and rest.canon[y] == "video"
    if x and y > x and not in_app and rest.canon[x - 1] == "mein" and rest.folded[x - 1] in ("main", "mai", "mein") and not (x > 1 and rest.canon[x - 2] in ("youtube", "spotify", "brave")):
        x -= 1  # "play Main Hoon Na": not the "me" of "play me a song"
    if rest.canon[y : y + 1] == ["na"] and rest.canon[y - 1] in ("hoon", "hu", "hun", "kaho"):
        y += 1
    nothing = NOTHING_NAMED | WATCH if kind != "search" or not found else MUSIC | VIDEO | ARTICLES | {"some", "any", "something", "kuch", "koi", "it", "this", "that", "mein", "wo", "ye", "for", "again", "else", "good", "nice"}
    query = "" if set(rest.canon[x:y]) <= nothing else rest.original(x, y)[:200]  # "search Next Episode on Spotify" is a title
    if by := LATEST_KA.fullmatch(query):  # "Tanmay Bhatt ka naya video"
        query = f"{by['who']}'s latest video"
    if by := LATEST_BY.fullmatch(query):  # "the latest video of Tanmay Bhatt"
        query = f"{by['who']}'s {by['new'].lower()} {by['what'].lower()}"
    if not more and (kind == "search" or kind == "find" and (entry["launch"]["kind"] != "browser" or not found and not said.startswith("find out "))) and query:
        return {"action": "open", "app": entry["id"], "query": query}
    if kind == "play" and not query and not found and not (MUSIC | VIDEO) & set(rest.canon):
        entry = {"id": ""}  # "play it again": in the app that is open
    return {"action": "task", "task": p.original(i, j)[:LONGEST], "app": entry["id"]} | ({"query": query} if query else {})


NUMBERS = {w: n for n, words in {
    0: "zero", 5: "five", 10: "ten das", 15: "fifteen", 20: "twenty bees", 25: "twentyfive", 30: "thirty tees", 40: "forty fourty chalis", 50: "fifty half pachas aadha",
    60: "sixty saath", 70: "seventy sattar", 75: "seventyfive", 80: "eighty assi", 90: "ninety nabbe", 100: "hundred full max maximum sau",
}.items() for w in words.split()}
NUMBER = rf"(?P<n>\d{{1,3}}|{'|'.join(NUMBERS)})(?: (?:percent|per cent|pratishat))?"
MY = r"(?:(?:the|this|that|its|my|current) )*"
THING = rf"{MY}(?:song|songs|gaana|music|track|video|videos|match|movie|film|show|episode|player|playback|stream|livestream|podcast|game)"
IT = rf"(?:{THING}|{THAT})"
OWNED = r"(?:(?:video|laptop|computer|system|song|movie|match|speaker|tv)s?|gaana|music|pc)"
OWNER = rf"(?:{OWNED}(?: (?:ka|ki|ke))? )?"
SOUND = rf"{MY}{OWNER}{MY}(?:volume|sound|awaaz|voice)(?: (?:of|for|on|from) {MY}{OWNED})?(?: ko)?"  # "raise the laptop's volume", "make the voice 90"
BIT = r"(?: (?:a )?(?:bit|little|little bit|lot|more|thoda|aur))*"
SOME = r"(?:(?:thoda|zara|aur|a bit|a little|a little bit) )*"
LOUD = rf"(?:{SOUND}|{IT})"  # "turn it up", "turn the music down"
TOO = r"(?:too|very|so|really|bahut|kaafi|way too|zyada)"
STATE = rf"(?:(?:{SOUND}|{IT})(?: is)?|its|thats)"
# "pause particular": the words after pause and mute were misheard. Both do no harm, so they count with any two words after them.
ANY = r"(?: (?!and\b|aur\b|tab|mic|microphone|notifications?|chat|group)[^ ]+){0,2}"
# "play this video", "play the paused video": the one that is there. "shot" is how "Short" is heard.
ON_PAGE = r"(?: (?:over )?(?:here|there)| (?:on|in|from) (?:(?:the|this|my) )*(?:screen|page|list|results?))*"
POINTED = rf"(?:(?:the|my) )*(?:this|that|same|current|paused|pause)(?: (?:current|paused|same))* (?:song|gaana|video|shot|shorts?|clip|movie|match|episode){ON_PAGE}"
ISE = rf"(?:{THING}(?: ko)?|ise|wo|ye)"
PLAYER_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("volume {}", rf"(?:(?:set|put|turn|change|make|keep|bring|take|increase|raise|decrease|reduce|lower)(?: up| down)? )?{SOUND}(?: up| down)?(?: (?:to|at|on|par|ko)(?: the)?)? {NUMBER}(?: (?:par|tak))?(?: {KARO})?"),
    ("volume {}", rf"(?:(?:set|put|turn|make|bring) {IT} (?:to |at |on )?)?{NUMBER} {SOUND}(?: {KARO})?"),
    ("volume {}", rf"(?:turn|bring|take) {IT} (?:up|down) to {NUMBER}"),
    ("volume +{}", rf"(?:increase|raise|turn up) {SOUND} by {NUMBER}"),
    ("volume -{}", rf"(?:decrease|reduce|lower|turn down) {SOUND} by {NUMBER}"),
    ("volume +10", rf"(?:increase|raise|boost|(?:turn|pump|crank|bring|push|speak|bump) up) {LOUD}{BIT}|(?:turn|crank|bring|push|pump) {LOUD}{BIT} up{BIT}|make {LOUD}{BIT} (?:louder|higher|loud)|{STATE} {TOO} (?:low|quiet|soft|kam)(?: hai)?"
                   rf"|(?:give mein )?more {SOUND}|{SOME}(?:ise )?tez {KARO}|i (?:cant|cannot|can not|can (?:barely|hardly)) hear(?: {IT}| anything)?|{SOUND} (?:nahi aa (?:rahi|raha)|{BIT[:-1]}? ?kam)(?: hai)?|{SOME}{SOUND}{BIT} (?:badhao|badha do|(?:increase|tez|zyada) {KARO})|(?:turn |put )?{SOUND}{BIT} (?:up|high|higher)(?: {KARO})?|(?:make {THAT} |a bit |a little )*louder"
                   rf"|{SOUND}{BIT} (?:badhao|badha do|(?:increase|tez|zyada|upar) {KARO})"),
    ("volume -10", rf"{TOO} loud(?: hai)?|(?:decrease|reduce|lower|drop|(?:turn|bring) down) {LOUD}{BIT}|(?:turn|bring) {LOUD}{BIT} down{BIT}|make {LOUD}{BIT} (?:quieter|softer|lower)|{STATE} {TOO} (?:loud|high|tez|zyada)(?: hai)?"
                   rf"|{SOUND} (?:zyada|tez) hai|{SOME}{SOUND}{BIT} (?:kam|decrease|dheemi) {KARO}|(?:turn |put )?{SOUND}{BIT} (?:down|low|lower)(?: {KARO})?|(?:make {THAT} |a bit |a little )*(?:quieter|softer)"
                   rf"|{SOUND}{BIT} (?:kam|decrease|dheemi|neeche) {KARO}"),
    ("unmute", rf"(?:unmute|un mute)(?: {KARO}|{ANY})|hear {SOUND}(?: again| back)?|(?:turn|put|switch)(?: back)? on {SOUND}|(?:turn |put |switch )?{SOUND}(?: back)? on|{SOUND}(?: (?:wapas|phir se))? chalu {KARO}|{ISE} unmute {KARO}"),
    ("mute", rf"silence|(?:{ISE}|{MY}{OWNED}(?: ko)?) mute {KARO}|mute(?: {KARO}|{ANY})|(?:turn|switch) off {SOUND}|(?:turn |switch )?{SOUND} off|{SOUND} band {KARO}"),
    ("next", rf"(?:(?:go|skip|move) to|play|give mein) (?:the )?next(?: (?:song|gaana|track|video|episode|one))?|change {MY}(?:song|gaana|track|video|music)|{MY}(?:song|gaana|video) (?:change {KARO}|badlo|badlo do)|next wala (?:song|gaana|video)|(?:dusra|agli) (?:song|gaana)(?: {BAJAO})?|agli(?: wala)? {BAJAO}|(?:play |give mein )?(?:another|a different|some other) (?:song|gaana|track|video|one)|(?:{THING} is \w+ )?skip (?:{IT}|(?:this|that|the) one)|(?:next|skip)(?: {IT})?|(?:play |skip to )?{MY}(?:next|agli) (?:song|gaana|track|video|episode|one)(?: {BAJAO})?"),
    ("previous", rf"(?:one|ek) (?:song|gaana|track|video) (?:back|pichla|before)|play (?:the )?(?:song|video|track|one) before(?: (?:this|that))?(?: one)?|(?:wapas )?{MY}pichla (?:song|gaana|video) {BAJAO}|{MY}pichla wala(?: (?:song|gaana|video))?(?: {BAJAO})?|(?:play )?(?:the )?last (?:song|track)(?: again)?|go back (?:one|a) (?:song|track|video)|go(?: back)? to (?:the )?previous (?:song|track|video|one)|previous|(?:play |go back to )?{MY}(?:previous|pichla) (?:song|gaana|track|video|episode|one)(?: {BAJAO})?"),
    ("pause", rf"(?:hold|freeze) {IT}|pause(?: {IT}| {KARO}|{ANY})|stop (?:playing(?: {IT})?|{THING})|(?:turn|switch|shut) (?:off {THING}|{THING} off)|{ISE} (?:roko|rok do|(?:band|pause|stop) {KARO})"),
    ("play", rf"play(?: {KARO})?|play {POINTED}|play {THAT}(?: back)?|(?:continue|resume|play)(?: playing)? (?:from )?where .+|(?:keep|carry on|go on|continue) (?:playing|watching|listening)|play (?:the|this|that|my) (?:video|song|track|movie|episode) again|(?:ise|wo|ye) {BAJAO}|play (?:the|my) (?:video|song|movie|episode)|un pause|start playing(?: {IT})?(?: again)|start {IT} again|(?:{THING} |ise |wo )?(?:wapas|phir se|dobara) (?:{BAJAO}|(?:start|chalu) {KARO})|video {BAJAO}|(?:resume|continue|unpause)(?: playing)?(?: {IT})?(?: {KARO})?|{THING} (?:resume|chalu) {KARO}"),
]]


def player_command(p, names, i, j):
    """ "pause", "next song", "volume 50", "continue the match and turn it up": done at once, without the AI."""
    here = [(a, b, e) for a, b, e, _ in mentions(p, names, i, j)]
    if len(here) > 1 or here and ("id" not in here[0][2] or here[0][2].get("chat") or not here[0][2].get("whole") and here[0][2]["launch"]["kind"] != "browser"):
        return None  # "play solitaire" is a game
    app, words = "", p.canon[i:j]
    if here:  # "pause the video on YouTube", "mute Hotstar"
        a, b, entry = here[0]
        app = entry["id"]
        while a > i + 1 and p.canon[a - 1] in {*BEFORE_APP, *ARTICLES, "of", "from"} - {"start", "open", "launch"}:
            a -= 1
        while b < j and p.canon[b] in {"par", "mein", "ko", "ka", "ki", "se"}:
            b += 1
        words = p.canon[i:a] + p.canon[b:j]
    do, said = [], " ".join(words)
    alone = any(r.fullmatch(said) for _, r in PLAYER_RULES)  # "volume aur kam karo": here "aur" means more
    for part in [said] if alone else re.split(r" (?:and|aur|then|phir)(?: (?:and|aur|then|phir|also))* ", said):
        for what, pattern in PLAYER_RULES:
            if m := pattern.fullmatch(part):
                n = m.groupdict().get("n")
                do.append(what.format(min(100, int(n) if n.isdigit() else NUMBERS[n])) if n else what)
                break
        else:
            return None
    return {"action": "media", "do": do, "app": app, "task": p.original(i, j)[:LONGEST]}


ORDER = {w: n for n, words in {1: "first pehla pehli pehle 1st", 2: "second dusra dusri dusre doosra doosri 2nd", 3: "third teesra teesri tisra 3rd",
                               4: "fourth chautha chauthi 4th", 5: "fifth panchva paanchva 5th"}.items() for w in words.split()}
COUNT = {"one": 1, "1": 1, "two": 2, "2": 2, "three": 3, "3": 3, "four": 4, "4": 4, "five": 5, "5": 5}
ORDER = {**ORDER, "top": 1, "topmost": 1, "top most": 1, "uppermost": 1}
NTH = rf"(?P<n>{'|'.join(ORDER)}) (?:(?:wala|wali) )?(?:video|result|one|link|shorts?|shot)(?: from the top)?"
PICK = [re.compile(x) for x in (rf"sabse (?P<n>pehla|pehli|pehle|upar) (?:wala |wali )?(?:video )?(?:{BAJAO}|{KHOLO}){END}", rf"(?:the )?(?P<n>{'|'.join(ORDER)}) (?:video|one|result){ON_PAGE}{END}", rf"(?P<n>{'|'.join(ORDER)}) (?:(?:wala|wali)(?: video)?|video) (?:{BAJAO}|{KHOLO}){END}", rf"number (?P<n>{'|'.join(COUNT)})(?: (?:video|wala|wali))? (?:{BAJAO}|{KHOLO}){END}",
                                rf"(?:play|open|click|click on|select|start) (?:(?:the )?(?:video|result) (?:(?:number|no) )?|(?:number|no) )(?P<n>{'|'.join(COUNT)}){ON_PAGE}{END}",
                                rf"play the video (?:at|on) (?P<n>the top){END}",
                                rf"(?:play|start|watch|open|click|click on|select|choose|pick) (?:(?:the|that|this) )?(?:very )?{NTH}{ON_PAGE}{END}",
                                rf"(?:the )?{NTH}(?: (?:ko|pe|par))? (?:{BAJAO}|{KHOLO}|click {KARO}){END}")]


def pick_command(p, names, i, j):
    """ "play the second video": the second one of the YouTube page in front, without the AI. Elsewhere the AI does it."""
    if not (found := without_app(p, names, i, j)) or found[1] and found[1].get("id") not in ("youtube", "brave"):
        return None
    if not (m := next((m for r in PICK if (m := r.fullmatch(" ".join(found[0].canon)))), None)):
        return None
    return {"action": "pick", "n": {**COUNT, **ORDER, "the top": 1, "upar": 1}[m["n"]], "task": p.original(i, j)[:LONGEST]}


FULL = r"full ?screen(?: mode| view)?"
FULL_ON = re.compile(
    rf"make {IT} (?:big|bigger|large|larger){END}|{SOME}(?:{IT} )?(?:ko )?bada {KARO}{END}|(?:maximi[sz]e|enlarge|expand) {IT}{END}|full size{END}|{IT} in {FULL}{END}|(?:pura|bada) screen {KARO}{END}|{MY}screen (?:full|bada|pura) {KARO}{END}|{FULL} mein {BAJAO}{END}|(?:(?:(?:go|make|open|put|turn|switch|enter|play|show|watch|view|maximize|do|set)(?: on)?(?: {IT}| the)?(?: on)? )?(?:(?:in|on|to|into) )?(?:the |a )?{FULL}(?: on)?(?: {KARO}|kholo|chalao)?"
    rf"|{FULL} (?:{IT}|kholo|khol do|chalao|chalu {KARO}|mein {KARO}|(?:pe|par) {KARO})|{THING} (?:ko )?{FULL} {KARO})(?: (?:please|mode))?{END}")
FULL_OFF = re.compile(
    rf"make {IT} (?:small|smaller|normal)(?: size| again)?{END}|(?:{IT} )?(?:ko )?chota {KARO}{END}|(?:minimi[sz]e|shrink) {IT}{END}|(?:go )?back to (?:the )?normal(?: screen| size)?{END}|(?:take {IT}|get mein) out of {FULL}{END}|make {MY}screen (?:normal|small|smaller)(?: again)?{END}|(?:exit|leave|close|remove|quit|end|stop|cancel|disable|undo|minimize|(?:turn|switch) off|(?:get|come|go) (?:out of|back from)|no|not)(?: {IT}| from| out of| the)* {FULL}(?: {IT})?{END}"
    rf"|{FULL} (?:off|(?:se )?(?:hatao|hata do|bahar aao|bahar {KARO})|(?:band|exit|close|remove|off|cancel|khatam) {KARO}){END}|(?:make {IT} )?(?:back to )?(?:the )?(?:normal|small) (?:screen|size){END}"
    rf"|(?:turn|switch) (?:the )?{FULL} off{END}")


def without_app(p, names, i, j):
    """The phrase without the one app it names ("... on YouTube"), and that app. None when it names more than one."""
    here = [(a, b, e) for a, b, e, _ in mentions(p, names, i, j)]
    if len(here) > 1 or here and "id" not in here[0][2]:
        return None
    if not here:
        return Phrase(p.original(i, j)), None, ""
    a, b, entry = here[0]
    said = " ".join(p.folded[a:b])
    while a > i and p.canon[a - 1] in {*BEFORE_APP, *ARTICLES, "of", "from"} - {"start", "open", "launch"}:
        a -= 1
    while b < j and p.canon[b] in {"par", "mein", "ko", "ka", "ki", "se"}:
        b += 1
    return Phrase(" ".join(filter(None, [p.original(i, a) if a > i else "", p.original(b, j) if b < j else ""]))), entry, said


def screen_command(p, names, i, j):
    """ "full screen", "exit full screen", "make YouTube full screen": done at once, without the AI."""
    if not (found := without_app(p, names, i, j)):
        return None
    rest, entry, _ = found
    said = " ".join(rest.canon)
    off = bool(FULL_OFF.fullmatch(said))
    if not off and not FULL_ON.fullmatch(said) or entry and (not entry.get("whole") or entry.get("chat")):
        return None
    done = {"action": "screen", "on": not off, "app": entry["id"] if entry else ""}
    return {**done, "else": "minimize"} if re.fullmatch(rf"minimi[sz]e {THAT}{END}", said) else done  # "minimize it", when nothing is in full screen


SHOW = rf"(?:{OPEN}|show(?: mein)?|find(?: mein)?|get(?: mein)?|see|display|read|what (?:are|is)|i want(?: to see)?|give mein|bring up|pull up|turn on|search(?: for)?|look up)"
DIKHAO = rf"(?:dikhao|dikha do|kholo|khol do|chalao|dhundo|dhund do|(?:open|search|show) {KARO})"
LYRICS = [re.compile(x) for x in (
    rf"(?:{SHOW} )?(?P<q>(?:(?:the|its|a) )*lyrics(?: (?:of|for|to|from) (?P<song>.+?))?)(?: (?:ko )?{DIKHAO})?{END}",
    rf"(?:{SHOW} )?(?P<q>(?!(?:play|send|write|copy|translate|sing|read|who|what|tell|say|type|like|love|print|save|{SHOW}) )(?P<song>.+?)(?: (?:ke|ka|ki))? lyrics)(?: (?:ko )?{DIKHAO})?{END}",
)]
THIS_SONG = re.compile(rf"(?:{THING}|{THAT}|(?:is|iss|ye|wo) (?:song|gaana)|iske|iski|mujhe|zara|mujhe iske|(?:the )?(?:song|gaana|music)? ?(?:that is )?(?:playing|current|currently playing)(?: (?:song|gaana|now|right now))?)")
SONG_WORDS = re.compile(rf"(?:{SHOW} )?the words (?:of|to|for) (?:{THIS_SONG.pattern}){END}")
ONLINE = re.compile(r" (?:on|in|from) (?:the )?(?:internet|web|net|browser)$| online$")


def lyrics_command(p, names, i, j):
    """ "open lyrics": in Spotify when a song plays there, which assistant.ps1 finds out. With another place named: there."""
    if SONG_WORDS.fullmatch(" ".join(p.canon[i:j])):
        return {"action": "lyrics", "app": "", "song": "", "query": ""}
    if "lyrics" not in p.canon[i:j] or not (found := without_app(p, names, i, j)):
        return None
    rest, entry, said_app = found
    said = " ".join(rest.canon)
    if MORE.search(said) or entry and not entry.get("whole") and said_app != "google" or entry and entry.get("chat"):
        return None
    where = "" if not entry else "brave" if said_app == "google" else entry["id"]
    if online := ONLINE.search(said):
        said, where = said[: online.start()], "brave"
    if not (m := next((m for r in LYRICS if (m := r.fullmatch(said))), None)):
        return None
    x, y = rest.span(m, "song") if m["song"] and not THIS_SONG.fullmatch(m["song"]) else (0, 0)
    if skip := re.match(r"(?:the )?(?:song|gaana) (?=.)", " ".join(rest.canon[x:y])):
        x += skip[0].count(" ")
    if y - x > 1 and rest.canon[y - 1] in ("song", "gaana"):
        y -= 1
    song = rest.original(x, y).rstrip("?! ")
    query = rest.original(*rest.span(m, "q")) if song else ""
    if where and where != "spotify" and song:
        return {"action": "open", "app": where, "query": query[:200]}
    return {"action": "lyrics", "app": "brave" if where not in ("", "spotify") else where, "song": song[:200], "query": query[:200]}


# "open Seedhe Maut's profile": looked up in Brave, without the AI.
LOOK_UP = re.compile(rf"(?:{OPEN}|show(?: mein)?|find) (?P<a>(?!(?:my|mera|his|her|their|this|that|the) )[^ ]+(?: [^ ]+)* profile){END}")


def look_up(p, names, i, j):
    said = " ".join(p.canon[i:j])
    m = LOOK_UP.fullmatch(said)
    if not m or MORE.search(said) or any(True for _ in mentions(p, names, i, j)):
        return None
    a, b = said[: m.start("a")].count(" ") + i, said[: m.end("a")].count(" ") + i + 1
    return {"action": "open", "app": "brave", "query": p.original(a, b)[:200].rstrip("?!. ")}


# What an AI can close inside an app. Any other "close ..." that names no app was misheard.
INSIDE = re.compile(r"\b(?:tabs?|popups?|pop|ads?|advertisement|dialog|menu|page|panel|sidebar|chat|video|banner|notifications?|message|comments?|window|file|document|box|results?)\b")


# How Whisper wrote "Spotify" and "WhatsApp" after "close". Only there: "volume 45" is a number.
SHUTS = r"(?:close|quit|exit|shut down|shut|kill|leave|remove|get rid of)"
# Not "close the window": people say that to each other, and "Jennifer" can be heard as "Jupiter".
CLOSE_THIS = re.compile(rf"(?:close|quit|exit) (?:{THAT}|this window|(?:this|that|the|current|the current) (?:app|application|program)){END}|(?:(?:ise|ye|wo|is|iss) (?:(?:app|application|program) )?(?:ko )?)(?:band|close) {KARO}{END}")
SHUTS_FIRST = re.compile(rf"{SHUTS} (?P<name>.+?){END}")
CLOSE_HEARD = {"45": "spotify", "fortyfive": "spotify", "spitifi": "spotify", "spitify": "spotify", "wordstamp": "whatsapp", "wordsir": "whatsapp", "wordsapp": "whatsapp", "whatsup": "whatsapp", "wordsup": "whatsapp", "wordsab": "whatsapp", "wordsap": "whatsapp", "wordsign": "whatsapp", "wordshap": "whatsapp", "wordshop": "whatsapp", "whatsap": "whatsapp", "whatsat": "whatsapp", "whatsout": "whatsapp", "whatsanapp": "whatsapp", "world": "word", "vatsapp": "whatsapp", "vatsap": "whatsapp", "spottyfy": "spotify", "spotfy": "spotify", "crow": "chrome", "voxetreader": "foxit", "solidhere": "solitaire", "youtwo": "youtube", "you2": "youtube"}
# "WhatsApp kholo" with a Hindi accent, as Whisper wrote it: "watch shape kholo", "vaat safe kholo", "hot save kholo". Nothing else may be in the order.
LIKE_WHATSAPP = re.compile(r"(?i)((?:^|jupiter)\W*(?:and |please )?)(?:wh?|vh?|bh|h)[aeo]\w{0,3}\W{0,2}s(?:ave|afe|hape|haap|ab|ap)( (?:kholo|khol do|open karo|open kar do|chalu karo)\W*)$")
# "What app should I use" is a question about apps. "What app" alone is how "WhatsApp" is often written.
WHAT_APP = re.compile(r"(?i)((?:^|jupiter)\W*(?:and |so |but |tell me )?)what (apps?|applications?) (?=(?:should|shall|is|are|was|were|do|does|did|can|could|would|will|to|has|have|had|am|you|i|we|works?|lets?|helps?|makes?|for)\b)")
# "Open Word, save" is how Whisper writes a Hindi "WhatsApp". Not after "close": there Word may have something to save.
OPEN_HEARD = {**CLOSE_HEARD, "wordsave": "whatsapp", "heartsave": "whatsapp", "whats": "whatsapp", "whatsan": "whatsapp", "vats": "whatsapp"}
TAB = re.compile(rf"(?:(?:the|this|that|current|my|open|is|iss|ye|wo) )*(?:tab|page|website|webpage)(?: ko)?")


def close_inside(p, names, i, j):
    """ "shut WhatsApp on Brave", "close the YouTube tab", "close this tab": closes that one tab. Never a job for the AI."""
    said = " ".join(p.canon[i:j])
    if CLOSE_THIS.fullmatch(said):
        return {"action": "close", "app": "front"}
    m = SHUTS_FIRST.fullmatch(said) or CLOSE_LAST.fullmatch(said)
    if not m or re.search(r" (?:and|aur|then|phir) ", said):
        return None
    if said.startswith("remove") and not re.search(r"\btab\b", said):
        return None
    a, b = said[: m.start("name")].count(" ") + i, said[: m.end("name")].count(" ") + i + 1
    here = list(mentions(p, names, a, b))
    browser = next(((x, y) for x, y, e, _ in here if e.get("whole") and e["launch"]["kind"] == "browser"), None)
    x, y = browser or (b, b)
    while x > a and p.canon[x - 1] in {*BEFORE_APP, *ARTICLES, "from", "of"}:
        x -= 1
    while y < b and p.canon[y] in {"mein", "par", "se", "ka", "ki", "ke", "wala"}:
        y += 1
    left = [k for k in range(a, b) if not x <= k < y]
    words = " ".join(p.canon[k] for k in left)
    if TAB.fullmatch(words):
        return {"action": "close", "app": "tab"}
    s, t = trim(p, left[0], left[-1] + 1) if left and left[-1] - left[0] == len(left) - 1 else (0, 0)
    by_id = {e["id"]: e for e in names.by_name.values() if "id" in e}
    entry = by_id.get(CLOSE_HEARD.get("".join(p.folded[s:t])))
    if not entry:
        others = {e["title"]: e for k, _, e, _ in here if k in left}
        extra = re.sub(r"\b(?:tabs?|page|window)\b", "", words)
        if INSIDE.search(extra) or len(left) > 7 or len(others) != 1:
            return {"action": "unclear", "heard": p.original(i, j)[:80]} if browser and left and not others and not INSIDE.search(extra) else None
        entry = next(iter(others.values()))
    if "id" not in entry:
        return {"action": "unknown_app", "heard": entry["title"]}
    tab = browser or re.search(r"\b(?:tab|page)\b", words)
    return {"action": "close", "app": entry["closeToo"] if tab and entry.get("closeToo") else entry["id"]}


def unclear_close(p, names, i, j):
    """ "close 45" was meant to be "close Spotify": ask again, and do not let the AI guess."""
    said = " ".join(p.canon[i:j])
    m = CLOSE_FIRST.fullmatch(said) or CLOSE_LAST.fullmatch(said)
    if not m or INSIDE.search(said) or re.search(r" (?:and|aur|then|phir) ", said):
        return None
    a = said[: m.start("name")].count(" ") + i
    b = said[: m.end("name")].count(" ") + i + 1
    a, b = trim(p, a, b)
    if entry := names.find(p.folded[a:b], shortest=6):  # after the name a less exact one is enough: "close spot if I"
        return {"action": "close", "app": entry["id"]} if "id" in entry else {"action": "unknown_app", "heard": entry["title"]}
    if any(True for _ in mentions(p, names, i, j)):
        return None
    return {"action": "unclear", "heard": p.original(i, j)[:80]}


def name_end(p):
    """How many words there are up to the end of the name, or 0 when the phrase does not start with it."""
    i = end = 0
    while i < len(p.canon) and p.canon[i] in BEFORE_NAME:
        i += 1
    while p.canon[i : i + 1] == ["jupiter"] or p.canon[i : i + 2] in (["ju", "peter"], ["ju", "piter"]):
        i = end = i + (1 if p.canon[i] == "jupiter" else 2)
    return end


def without_name(text):
    p = Phrase(text)
    return p.original(name_end(p), len(p.words))


PLACE = re.compile(rf".+ (?:in|into|on|inside|using) (?P<name>.+?){END}")


def write_in_app(p, names):
    """ "write hello in Notepad" is typed there. In an app the AI may use, the AI does it: it can also think of the text."""
    chat = [(a, b) for a, b, entry, _ in mentions(p, names, 0, len(p.words)) if entry.get("chat")]
    if chat and chat[0][0] == 2 and p.canon[1] in BEFORE_APP:  # "write on WhatsApp to Priya that ..."
        return task_command(p, names, 0, len(p.words))
    m = PLACE.fullmatch(" ".join(p.canon))
    if not m:
        return None
    i, j = p.span(m, "name")
    a, b = trim(p, i, j)
    entry = names.exact(p.folded[a:b])
    if not entry:
        return None
    first = parse(p.original(0, i - 1), names)
    if entry.get("typing") and not entry.get("ai") and first and first["action"] == "write":
        return {"action": "openwrite", "app": entry["id"], "text": first["text"]}
    return task_command(p, names, 0, len(p.words))


# Sums, done without the AI: typed into Calculator. "23 into 24" means times in India.
UNITS = {w: n for n, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: n * 10 for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
FIGURE = r"\d[\d,]*(?:\.\d+)?"
SPELLED = rf"(?:(?:{'|'.join([*TENS, *reversed(UNITS), 'hundred', 'thousand'])})\b(?:[\s-]+(?:and\s+(?=\w+))?(?=(?:{'|'.join([*TENS, *UNITS, 'hundred', 'thousand'])})\b))?)+"
SUM_SIGNS = [("*", r"times|into|multiplied (?:by|with)|multiply(?: by)?|guna|gunaa|x|\u00d7|\*|गुणा|गुना|इंटू|इनटू"), ("+", r"plus|\+|प्लस|जोड़"), ("-", r"minus|-|\u2013|\u2212|माइनस|घटा"), ("/", r"divided by|divide by|/|\u00f7|डिवाइडेड बाय|भाग")]
SIGN = "|".join(rf"(?:{words})" for _, words in SUM_SIGNS)
IN_CALCULATOR = r"(?:in|on|with|using) (?:the |my )?calculator"
PLAIN_SUM = re.compile(
    rf"(?:(?:open|start) (?:the |my )?calculator (?:and |then )*|{IN_CALCULATOR},? |calculator (?:mein|me|par|pe) |कैलकुलेटर (?:में|पर|पे) )?"
    rf"(?P<lead>(?:calculate|compute|solve|work out|find out|find|run|do|to|what is|what's|whats|how much is|tell me)\s+)?(?:the answer (?:of|to) )?"
    rf"(?P<sum>(?:{FIGURE}|{SPELLED})(?:\s*(?:{SIGN})\s*(?:{FIGURE}|{SPELLED})){{1,5}})(?: equals?| is equal to)?"
    rf"(?P<tail> {IN_CALCULATOR}| calculator (?:mein|me|par|pe)| कैलकुलेटर (?:में|पर|पे))?(?: (?:karo|kar do|karke batao|kitna (?:hota )?(?:hai|hoga)|करो|कर दो|कितना (?:होता )?है|please))*", re.I)
SUM_PART = re.compile(rf"(?P<n>{FIGURE}|{SPELLED})|" + "|".join(rf"(?P<s{i}>{words})" for i, (_, words) in enumerate(SUM_SIGNS)), re.I)
MULTIPLY = re.compile(rf"(?P<how>multiply|divide|add)\s+(?P<a>{FIGURE}|{SPELLED})\s*(?P<by>by|with|and|to|plus)\s+(?P<b>{FIGURE}|{SPELLED})(?: {IN_CALCULATOR})?", re.I)

# "square root of 81" is 49@ in Calculator, "15 percent of 200" is 15*200/100.
OTHER_SUM = re.compile(
    rf"(?:(?:open|start) (?:the |my )?calculator (?:and |then )*|calculator (?:mein|me|par|pe) )?(?:(?:calculate|compute|solve|work out|find out|find|run|do|to|what is|what's|whats|how much is|tell me)\s+)?(?:the |a )?"
    rf"(?:(?P<root>square root|squareroot|root)(?: of)?|(?P<square>square) of|(?P<p>{FIGURE}|{SPELLED})\s*(?:%|percent|per cent) of) (?P<n>{FIGURE}|{SPELLED})"
    rf"(?: {IN_CALCULATOR}| calculator (?:mein|me|par|pe))?(?: (?:karo|kar do|kitna (?:hota )?(?:hai|hoga)|please))*", re.I)


def figure(said):
    """ "1,200" is 1200, "twenty three" is 23, "two hundred and five" is 205."""
    if said[0].isdigit():
        return said.replace(",", "").strip()
    total = part = 0
    for w in re.findall(r"[a-z]+", said.lower()):
        if w == "thousand":
            total, part = total + (part or 1) * 1000, 0
        elif w == "hundred":
            part = (part or 1) * 100
        else:
            part += UNITS.get(w, TENS.get(w, 0))
    return str(total + part)


def a_sum(said):
    """The keys for Calculator, such as "23*24", or None when this is not one plain sum."""
    said = re.sub(r"\s+", " ", said).strip(" .?!=\u0964")
    if (m := MULTIPLY.fullmatch(said)) and m["by"].lower() in {"multiply": ("by", "with"), "divide": ("by",), "add": ("and", "to", "with", "plus")}[m["how"].lower()]:
        return figure(m["a"]) + {"multiply": "*", "divide": "/", "add": "+"}[m["how"].lower()] + figure(m["b"])
    if m := OTHER_SUM.fullmatch(said):
        n = figure(m["n"])
        return f"{n}@" if m["root"] else f"{n}*{n}" if m["square"] else f"{figure(m['p'])}*{n}/100"
    m = PLAIN_SUM.fullmatch(said)
    if not m:
        return None
    if not (re.match(r"calc|comp|solve|work|how", m["lead"] or "", re.I) or "calculator" in said.lower()) and re.search(r"\d[-/\u2013]\d", m["sum"]):
        return None  # "24/7" and "9-11" alone are names or dates
    keys = "".join(figure(x["n"]) if x["n"] else next(sign for i, (sign, _) in enumerate(SUM_SIGNS) if x[f"s{i}"]) for x in SUM_PART.finditer(m["sum"]))
    # Plus together with times: Calculator would do them in the order they are typed. That is for the AI.
    return None if set(keys) & set("+-") and set(keys) & set("*/") or len(keys) > 60 else keys


# "play the most recent video I was watching": the first one of the YouTube history.
VERB_LAST = r"(?:play|open|continue|resume|start|put on|show(?: mein)?|watch|go back to)"
WATCHED = re.compile(
    rf"{VERB_LAST} (?:the |my )?(?:(?:most )?(?:recent|last|latest)(?:ly)? |previous )?video (?:that |which )?i (?:was |had |have )?(?:just |last |recently |been )?(?:watching|watched|seeing|saw)(?: (?:last|before|earlier|recently|again|last time))*"
    rf"(?: (?:on|in|par) youtube)?{END}"
    rf"|(?:continue|resume) (?:watching )?(?:the |my )(?:last|previous|most recent) video(?: (?:on|par) youtube)?{END}"
    rf"|{VERB_LAST} (?:the |my )?(?:last|most recently|recently) watched video(?: (?:on|par) youtube)?{END}"
    rf"|(?:jo )?video (?:jo )?(?:mein|main) dekh (?:raha|rahi) (?:tha|thi)(?: (?:wo|wahi|use))?(?: (?:phir se|wapas))? (?:chalao|chala do|lagao|laga do|{KHOLO}){END}")


# "make it 10%", said after "volume 100" or "brightness 100" (assistant.ps1 knows which). Only with "percent" or "back": "make it 20" can be about the size of letters.
PERCENT = re.compile(rf"(?:(?:make|set|put|turn|keep|bring|change) {THAT} (?:(?:up |down )?to |at |on )?|(?:ise|isko|ye|isse) )(?P<n>\d{{1,3}}|{'|'.join(NUMBERS)}) ?(?:%|percent|per cent|pratishat)(?: (?:par|pe|tak))?(?: {KARO}| kar do)?|(?:make|set|put|turn|bring|change) (?:it|that|this) back (?:to )?(?P<back>\d{{1,3}})(?: ?(?:%|percent))?", re.I)


def at_once(text, names):
    """What a rule of its own does without the AI: a plain sum, and the video watched last."""
    said = polite(Phrase(without_name(tidy(text, names))))
    whole = said.original(0, len(said.words))
    if m := PERCENT.fullmatch(whole.strip(" .!")):
        n = (m["n"] or m["back"]).lower()  # "back 200" is "back to 100"
        n = min(100, int(n) if n.isdigit() else NUMBERS[n])
        return {"action": "media", "do": [f"volume {n}"], "app": "", "task": whole[:LONGEST], "level": n, **({"back": True} if m["back"] else {})}
    if "calculator" in names.by_id and (keys := a_sum(whole)):
        return {"action": "task", "task": whole[:LONGEST], "app": "calculator", "sum": keys}
    if "youtube" in names.by_id and WATCHED.fullmatch(" ".join(said.canon)):
        return {"action": "task", "task": whole[:LONGEST], "app": "youtube", "last": True}
    return None


# "in a new tab": only then a second tab or window opens. Otherwise the one that is open is used again.
NEW_TAB = re.compile(r",?\s*\b(?:(?:in|on|into|as) (?:an? |the )?(?:brand )?(?:new|another|separate|different) (?P<a>tab|window)|(?:ek |kisi )?(?:naye|nayi|naya|nai|new|dusre|dusri|alag) (?P<b>tab|window) (?:mein|me|main|par|pe))\b|(?:एक )?(?:नए|नये|नई|नयी|दूसरे|दूसरी|अलग) (?P<c>टैब|विंडो) (?:में|पर)", re.I)
ONLY_NEW_TAB = re.compile(rf"(?:(?:{OPEN}|make|create|give mein) )?(?:a |an |ek )?(?:new|another|naya|nayi|naye) (?:brave |browser )?(?P<what>tab|window)(?: (?:in|on|par|mein) (?:the |my )?(?:brave|browser))?(?: (?:{KHOLO}|{KARO}))?{END}|(?:brave|browser) (?:mein|par) (?:ek )?(?:naya|nayi|new) (?P<what2>tab|window) {KHOLO}{END}")


FIRST_NEW_TAB = re.compile(r"\b(?:open|make|create) (?:a |an |another |the )?(?:new |another )?(?:brave |browser )?(?P<what>tab|window)(?: in (?:the )?(?:brave|browser))?,? (?:and|then|and then|aur) (?=(?:play|search|open|find|show|look)\b)", re.I)


def in_new_tab(text, names, called):
    """The command of "play X on YouTube in a new tab", or None when no new tab was asked for."""
    said = polite(Phrase(without_name(text)))
    whole = " ".join(said.canon)
    if OWN_WORDS.match(whole) or quick_command(said, names):  # "tell Neha to open it in a new tab", "dusre tab par jao"
        return None
    if "brave" in names.by_id and (m := ONLY_NEW_TAB.fullmatch(whole)):
        return {"action": "open", "app": "brave", "new": m["what"] or m["what2"]}
    if m := FIRST_NEW_TAB.search(text):  # "open a new tab and play Believer"
        text = text[: m.start()] + text[m.end() :].rstrip(" .!?") + " in a new " + m["what"].lower()
    m = NEW_TAB.search(text)
    if not m:
        return None
    rest = NEW_TAB.sub(" ", text, count=1)
    done = command(rest, names, called)
    if done and done["action"] == "task" and done.get("app") == "spotify" and "spotify" not in said.folded:  # a tab is in Brave
        done = command(rest.rstrip(" .!?") + " on YouTube", names, called)
    if not done or done["action"] not in ("open", "task") or done.get("app") not in ("youtube", "brave"):
        return done  # such as "play Believer on Spotify in a new tab"
    return {**done, "new": "window" if (m["a"] or m["b"] or m["c"]).lower() in ("window", "विंडो") else "tab"}


# How something is, and what the person wants then: "there is no sound" does not ask for silence. Whole sentences only.
THINK = r"(?:(?:i think|i guess|it seems|looks like|it looks like|why is|hey|oh|oh no|but) )?"
STATES = [(re.compile(rf"{THINK}(?:{p})(?: (?:now|again|here|for some reason))?"), to) for p, to in [
    (r"(?:the |my )?(?:sound|volume|audio) (?:is |has )?(?:off|gone|muted|on mute|stopped)|(?:why )?(?:there is|is there) no (?:sound|audio|volume)|(?:it|this|the video|the song|the laptop|my laptop|everything) is (?:muted|on mute|silent)|no (?:sound|audio) is coming|awaaz band hai", "unmute"),
    (r"(?:the |my |this )?(?:video|song|music|movie|episode|show) (?:is|got|has been) (?:paused|stopped)|it (?:is|got) paused|(?:the |my )?(?:video|song|music|movie) (?:has )?stopped(?: playing)?", "play"),
    (r"(?:the |my )?(?:screen|display|laptop) is (?:dark|dim|too dark|very dark|so dark|too dim)|(?:the |my )?brightness is (?:low|too low|very low)", "increase the brightness"),
    (r"(?:the |my )?(?:screen|display) is (?:bright|too bright|very bright|so bright)|(?:the |my )?brightness is (?:high|too high|very high)", "decrease the brightness"),
    (r"(?:itna|itni|itne) (?:tez|zor se|loud) mat (?:bajao|karo|chalao)|shor (?:kam|band) (?:karo|kar do)|awaaz (?:thodi |zara )?(?:halki|dheemi|dheere) (?:karo|kar do)|(?:gaana|gaane|music|song|ise|video) (?:thoda |zara )?(?:dheere|dheemi awaaz mein|halke) (?:bajao|baja do)|(?:gaana|gaane|music|song) (?:thoda |zara )?dheere (?:chalao|chala do)", "turn the volume down"),
    (r"(?:kuch |mujhe )?sunai nahi (?:de raha|de rahi|deta|aa raha)(?: hai)?|(?:thoda |zara )?aur tez(?: karo| kar do)?", "turn the volume up"),
    (r"(?:aur )?(?:thoda |thodi )?(?:tez|zyada) (?:karo|kar do|karna|kar dena|karna zara) (?:awaaz|awaz|volume|sound)", "volume up"),
    (r"(?:awaaz|awaz|volume|sound) (?:ko )?(?:thoda |thodi )?(?:aur )?(?:tez|zyada) (?:karo|kar do|karna|kar dena|karna zara)", "volume up"),
    (r"(?:aur )?(?:thoda |thodi )?(?:kam|dheema|dheemi) (?:karo|kar do|karna|kar dena|karna zara) (?:awaaz|awaz|volume|sound)", "volume down"),
    (r"(?:awaaz|awaz|volume|sound) (?:ko )?(?:thoda |thodi )?(?:aur )?(?:kam|dheema|dheemi) (?:karo|kar do|karna|kar dena|karna zara)", "volume down"),
    (r"(?:awaaz|awaz|sound) (?:ko )?(?:bilkul|poori|puri) (?:band|khatam) (?:karo|kar do|karna|kar dena|karna zara)", "mute"),
    (r"(?:ye|yeh|is|iss) (?:gaana|gana|gaane|song) (?:ko )?(?:hatao|hata do|band karo|badlo|badal do) (?:aur )?(?:agla|dusra|doosra|next)(?: wala)? (?:lagao|laga do|chalao|chala do|bajao|baja do)", "next song"),
    (r"(?:sab|saari|sari|saare|sare|sabhi) windows? (?:ko )?(?:chh?ot[aie]|neeche) (?:karo|kar do)", "minimize all windows"),
    (r"(?:i )?(?:cant|cannot|can not) hear (?:a thing|anything|a word|it)(?: at all)?(?: (?:louder|turn it up|volume up))?(?: please)?", "turn the volume up"),
    (r"(?:its|it is|thats|that is) (?:blasting|deafening|way too loud|so loud)(?: (?:lower it|turn it down|bring it down))?(?: please)?", "turn the volume down"),
    (r"(?:hold|stop|pause) (?:the )?(?:music|song|video) (?:for )?(?:a|one|just a) (?:sec|second|minute|moment|bit)", "pause"),
    (r"(?:hows|how is|whats up with|what about) (?:my|the) (?:timer|countdown)(?: (?:doing|going|coming along))?", "how much time is left on the timer"),
    (r"(?:meri |shopping )?list (?:ko )?(?:poori |puri )?(?:khaali|khali|saaf|clear|empty) (?:karo|kar do|kardo)", "clear my list"),
    (r"(?:whats|what is) (?:it )?today", "what is the date"),
    (r"(?:hows|how is) (?:it|it looking|it looking like|the sky|things)(?: looking)? outside(?: today| now)?", "how is the weather"),
    (r"(?:screen|display)(?: ki| ka)? ?(?:light|roshni|chamak)? ?(?:ko )?(?:thodi |thoda |zara )?(?:aur )?(?:bright|tez|zyada|badha|badhao) ?(?:karo|kar do|do)?", "increase the brightness"),
    (r"(?:screen|display)(?: ki| ka)? ?(?:light|roshni|chamak)? ?(?:ko )?(?:thodi |thoda |zara )?(?:aur )?(?:dim|kam|halki|dheemi|dark) (?:karo|kar do)", "decrease the brightness"),
    (r"(?:ab |koi )?(?:doosra|dusra|agla|aur koi|koi aur|koi doosra|koi dusra)(?: wala)? (?:gaana|gana|song|track) (?:laga|chala|baja|play kar|kar)(?: do|do|o)(?: na)?", "next song"),
    (r"(?:pichla|pichhla|pehle wala|purana wala)(?: wala)? (?:gaana|gana|song|track) (?:laga|chala|baja|play kar)(?: do|do|o)(?: na)?", "previous song"),
    (r"(?:awaaz|awaz|volume|sound) (?:ko )?(?:thoda|thodi|zara)(?: sa| si)? (?:aur )?(?:badha|badhao|badha do|tez karo|upar karo)", "turn the volume up"),
    (r"(?:awaaz|awaz|volume|sound) (?:ko )?(?:thoda|thodi|zara)(?: sa| si)? (?:aur )?(?:ghata|ghatao|ghata do|kam karo|neeche karo)", "turn the volume down"),
    (r"(?:quieten|quiet|calm|tone|soften) (?:down )?(?:the )?(?:music|sound|song|volume|video)(?: down)?(?: a (?:bit|little))?", "turn the volume down"),
    (r"(?:bilkul |ekdum )?(?:chup|shaant|silent) (?:karo|kar do)(?: (?:laptop|isko|ise|computer)(?: ko)?)?|(?:laptop|isko|ise|computer) ?(?:ko )?(?:bilkul |ekdum )?(?:chup|shaant|silent) (?:karo|kar do)", "mute"),
    (r"(?:awaaz|awaz|sound) (?:ko )?(?:wapas|phir se|dobara) (?:lao|la do|chalu karo|on karo|kholo)|(?:wapas|phir se) (?:awaaz|awaz|sound) (?:lao|chalu karo|on karo)", "unmute"),
    (r"(?:ruk jao|ruko|ruk ja|tham jao) (?:zara|thoda|ek minute|ek second|abhi)", "ruko"),
    (r"(?:hold on|hang on|wait) (?:a |one |just a )?(?:sec|second|minute|moment)? ?(?:with|on) the (?:music|song|video)", "pause"),
    (r"timer (?:ko )?(?:rehne do|rehne de|jaane do|chhodo|chhod do|mat chalao)", "cancel the timer"),
    (r"(?:laptop|computer|pc|battery) (?:mein |me |ka |ki )?(?:kitna|kitni) (?:charge|charging|battery|bachi|bacha)(?: (?:hai|bacha hai|bachi hai|hua hai|baaki hai))?", "how much battery is left"),
    (r"(?:how|what) will (?:the weather be(?: like)? tomorrow|tomorrows weather be(?: like)?)", "weather tomorrow"),
    (r"(?:take|grab|get|click) (?:a |me a )?(?:snap|shot|picture|photo|capture) of (?:the|my|this) (?:screen|display)", "take a screenshot"),
    (r"(?:get|put|bring) (?:me |the laptop |this )?(?:back )?on(?:to)? (?:the )?wi ?-?fi(?: again)?", "turn on wifi"),
    (r"(?:kill|cut|drop) (?:the )?bluetooth", "turn off bluetooth"), (r"(?:kill|cut|drop) (?:the )?wi ?-?fi", "turn off wifi"),
    (r"(?:roshni|light|brightness) (?:thodi |thoda |zara )?(?:badhao|badha do|tez karo|zyada karo)(?: (?:screen|laptop|display) (?:ki|ka))?", "increase the brightness"),
    (r"(?:roshni|light|brightness) (?:thodi |thoda |zara )?(?:ghatao|ghata do|kam karo|dheemi karo)(?: (?:screen|laptop|display) (?:ki|ka))?", "decrease the brightness"),
    (r"(?:the |this )?(?:screen|display|brightness|light) is (?:blinding|killing|burning|hurting) (?:me|my eyes)", "decrease the brightness"),
    (r"(?:sab|sab kuch|saare window|saari window|sabko) (?:hata ke|hatake|hatakar|chhota karke|minimize karke|band karke) desktop (?:dikhao|dikha do|pe jao)", "show me the desktop"),
    (r"(?:abhi )?samay kya (?:hai|hua hai|ho raha hai)|ghadi mein kya (?:time|samay|baj raha|baja)(?: hai)?", "what time is it"),
    (r"kal (?:bahut )?(?:garmi|thand|sardi|dhoop) (?:hogi|rahegi|padegi)(?: kya)?|kya kal (?:garmi|thand|sardi|dhoop) (?:hogi|rahegi)", "weather tomorrow"),
    (r"aaj (?:bahut )?(?:garmi|thand|sardi|dhoop) (?:hogi|rahegi|padegi)(?: kya)?|kya aaj (?:garmi|thand|sardi|dhoop) (?:hogi|rahegi)", "weather today"),
    (r"(?:nahi )?kuch nahi(?: chahiye)?", "never mind"),
    (r"(?:meri |mera )?list padh(?: ke|kar) (?:sunao|suna do|batao)|kya (?:kya )?(?:kharidna|lena|lana) hai", "show my list"),
    (r"(?:have you |you )?got the time|(?:do|would) you have the time", "what time is it"),
    (r"(?:thodi der|ek minute|do minute|zara) (?:ke liye )?(?:roko|rok do|ruko)", "pause"),
    (r"(?:ye|yeh|yah) (?:wala |waala |gaana )?nahi (?:agla|dusra|next)(?: (?:wala|gaana|chalao|lagao))?", "next song"),
    (r"(?:peeche|pehle) wala (?:gaana|song)(?: (?:chalao|lagao|bajao))?", "previous song"),
    (r"(?:thoda |zara )?aur zor se(?: (?:bajao|chalao|karo))?", "turn the volume up"),
    (r"chup kar(?:o|ao|a do) (?:laptop|computer|ise|isko)(?: ko)?|(?:laptop|computer|ise|isko) (?:ko )?chup kar(?:o|ao|a do)", "mute"),
    (r"screen ki (?:light|roshni) (?:thodi )?(?:badhao|badha do|tez karo|zyada karo)", "turn the brightness up"),
    (r"(?:bahar|aaj|aaj bahar) (?:bahut )?(?:garmi|thand|sardi|dhoop) hai(?: kya)?|kya (?:bahar|aaj) (?:garmi|thand|sardi|dhoop) hai", "weather today"),
    (r"(?:gaana|gaane|song|video) (?:ko )?(?:phir se|wapas) (?:shuru|chalu) (?:karo|kar do)|(?:phir se|wapas) (?:gaana|song|video) (?:shuru|chalu) (?:karo|kar do)", "play"),
    (r"(?:hang|hold) on (?:and )?pause(?: it| this| that)?", "pause"),
    (r"(?:jump|skip|move) (?:on )?to the next (?:track|song|one)", "next song"),
    (r"(?:its|it is|this is|that is|thats) (?:hurting|killing) my ears|my ears hurt|(?:its|it is) (?:too much )?for my ears", "turn the volume down"),
    (r"(?:a (?:bit|little) )?louder than (?:that|this)", "turn the volume up"),
    (r"(?:kill|cut) the (?:sound|audio|volume)|(?:shush|hush|silence) (?:the |my )?(?:laptop|computer|sound)", "mute"),
    (r"(?:the |this |my )?(?:screen|display|light) (?:hurts?|is hurting|burns?|is burning) my eyes|dim (?:it|this|the (?:screen|display|light))(?: (?:a )?(?:little|bit|little bit))?|(?:lower|reduce) the (?:screen|display) (?:light|brightness)|make the (?:screen|display) (?:darker|dimmer)", "turn the brightness down"),
    (r"i can(?:t| ?not)? (?:barely |hardly |not )?see the (?:screen|display)|make the (?:screen|display) (?:lighter|brighter)", "turn the brightness up"),
    (r"(?:do|should) i (?:need|have) to (?:plug in|charge)(?: (?:it|the laptop|my laptop|the charger))?|should i (?:plug in|charge)(?: (?:it|the laptop|my laptop|the charger))?|(?:whats|what is) (?:my|the) battery at", "how much battery is left"),
    (r"i (?:need|want|have) to know (?:what )?(?:the )?time(?: it is)?|can i know the time", "what time is it"),
]]
IS_SO = re.compile(rf"{THINK}(?:the |my )?(?:camera|webcam) is (?:on|open|off)(?: now)?")


FROZEN = re.compile(rf"{THINK}(?:the |my )?(?P<app>.+?) (?:is |has |got |just |keeps )*(?:frozen|froze|stuck|hung|hanging|crashed|crashing|not responding|hang (?:ho gaya|ho gayi|ho raha|kar raha|kar gaya)(?: hai)?)(?: (?:now|again))?")


def frozen(text, names):
    """ "Brave is frozen": what to say then. Closing it on a guess could lose something."""
    p = Phrase(without_name(text))
    if (m := FROZEN.fullmatch(" ".join(p.folded))) and (e := names.exact(m["app"].split())) and "title" in e:
        return {"action": "show", "kind": "talk", "text": f"Wait a few seconds first. If it stays like that, say: close {e['title']}, and then: open {e['title']}. If it does not close, press Control, Shift and Escape, choose it there, and click End task."}
    return None


# Other ways to say something, with a part of the sentence kept.
SAID_SO = [(re.compile(rf"(?i)\W*(?:please )?(?:{a})\W*"), b) for a, b in [
    (r"(\d+|\w+) (minute|minutes|second|seconds|hour|hours|ghante|ghanta) (?:ka |ki )?timer,? (?:start|on|chalu)", r"set a timer for \1 \2"),
    (r"((?:(?:aaj|kal|roz) )?(?:(?:subah|shaam|raat|dopahar) )?[\w: ]+? baje|(?:subah|shaam|raat|dopahar) (?!ka\b|ke\b)[\w: ]+?) (?:ka|ke liye) alarm", r"\1 ka alarm lagao"),
    (r"(?:can you |please )?(?:cancel|abort) (?:everything|it all|all of (?:it|that))", "stop everything"),
    (r"(?:now )?paste (?:it|that|this)(?: (?:here|there|in here))?|(?:yahan|idhar) paste (?:karo|kar do)", "paste"),
    (r"(?:loop|repeat|baar baar) (?:karo |chalao )?(?:isko|ise|ye gaana|yeh gaana)(?: (?:karo|pe|chalao|par))*|(?:isko|ise|ye gaana|yeh gaana) (?:loop|repeat|baar baar)(?: (?:karo|pe|par|chalao|lagao|kar do|mein))*", "repeat this song"),
    (r"(?:band|off|shut ?down) (?:karo|kar do) (?:laptop|computer|pc)(?: ko)?", "shut down the laptop"),
    (r"(?:tum |aap )?(?:kya kya|aur kya) (?:kar sakte|kar sakti|karte|kar) (?:ho|hai|hain)?|(?:tum |aap )kya kar sakte (?:ho|hain)", "what can you do"),
    (r"(?:speak|talk) (?:a (?:bit|little) )?(?:louder|up)|zor se bolo|thoda zor se bolo", "turn the volume up"), (r"(?:speak|talk) (?:a (?:bit|little) )?(?:softer|quieter|more quietly|softly)|dheere bolo", "turn the volume down"),
    (r"(.+ (?:baje|baad)) (?:mujhe )?(?:bolna|bol dena|batana|bata dena) ki (.+)", r"\1 yaad dilana ki \2"),
    (r"(?:meri |mere )?(?:shopping )?list (?:mein|me) (?:likho|likh do|add karo|daalo|jodo) (?!ki\b)(.+)", r"add \1 to my list"),
    (r"(?:nudge|poke|ping) me (.+)", r"remind me \1"),
    (r"tell me (at \d[\d:]*(?: ?[ap]\.?m\.?)?|in (?:\d+|\w+) (?:minutes?|hours?)|tomorrow(?: at \d[\d:]*(?: ?[ap]\.?m\.?)?)?) to (.+)", r"remind me \1 to \2"),
    (r"(?:we(?:'re| are)|i(?:'m| am)) (?:out of|running out of|low on|nearly out of) ([\w ]+?),? (?:so )?(?:add|put) (?:it|that|some|them) (?:on|to|in) (?:the|my) (?:shopping )?list", r"add \1 to my list"),
    (r"get (\w+) (?:running|going|started|up and running)", r"open \1"),
    (r"(?:ek|one|a|naya|nayi) (notepad|calculator|brave|spotify|youtube) (?:khol\w*|open|chalu|kholo)(?: (?:do|karo|kar do|na))?", r"open \1"),
    (r"(downloads?|documents?|pictures|photos|videos|music|desktop) wala folder (?:khol\w*|open|dikha\w*)(?: (?:do|karo|kar do|na))?", r"open my \1 folder"),
    (r"(?:i'?m|i am) (?:leaving|going(?: out)?|off|done(?: here| for today)?|stepping out),? (?:so |please |now )?(lock (?:the|my|this) (?:laptop|computer|pc))", r"\1"),
    (r"(?:it'?s|it is) (?:too|so|very) (?:dark|dim)(?: here| in here)?,? (?:so |please )?(?:brighten|light up|make) (?:the |my )?(?:screen|display|it)(?: up| brighter)?", "increase the brightness"),
    (r"(?:it'?s|it is) (?:too|so|very) bright(?: here| in here)?,? (?:so |please )?(?:dim|darken|make) (?:the |my )?(?:screen|display|it)(?: down| darker)?", "decrease the brightness"),
    (r"(\d[\d,.]*) ?(?:ka|का) (\d+) ?(?:percent|per cent|%|pratishat)(?: kitna)?(?: (?:hota|hoga|hai|hua))*", r"what is \2 percent of \1"),
    (r"(?:what is |what's |whats )?half of (\d[\d,.]*)|(\d[\d,.]*) (?:ka|का) aadha(?: kitna)?(?: (?:hota|hoga|hai))*", r"what is 50 percent of \1\2"),
    (r"(?:if (?:i|we) )?(?:split|divide|share) (\d[\d,.]*)(?: rupees| dollars)? (\w+) ways(?:,? how much(?: is it| does)?(?: for)? each(?: get| pay| one)?)?", r"split \1 between \2 people"),
    (r"(\d[\d,.]*)(?: rupees| rupaye| rs)? (?:ko )?(\w+) (?:logon|log|doston|dost) (?:mein|me) (?:baanto|baant do|bato|baat do|divide karo|split karo)", r"split \1 between \2 people"),
    (r"born (?:on |in )(.+?),? how old am i(?: now)?", r"I was born on \1, how old am I"),
    (r"what have you (?:got )?planned|what(?:'s| is) (?:lined up|coming up later)", "what is planned"),
    (r"(?:scrap|drop|call off|forget about) the plans?", "cancel the plan"),
    (r"forget what i (?:taught|told) you about (.+)", r"forget \1"),
    (r"(?:which|what) voices have you got", "what voices do you have"),
    (r"(?:apni )?(?:awaaz|awaz|voice) (?:badlo|badal do|change karo)(?: apni)?|apni (?:awaaz|awaz|voice) (?:badlo|badal do|change karo)", "change your voice"),
    (r"(?:mera|meri|mere) ([\w ]+?) (?:kahan|kidhar|kaha) (?:hai|hain|rakha hai|rakhi hai|rakhe hain|khada hai|khadi hai)", r"where is my \1"),
    (r"(?:mera|meri|mere) ([\w ]+?) (?:kaunsa|kaunsi|kaun sa|kaun si) (?:hai|tha|thi)|which (?:one )?is my (\w+(?: \w+)?)", r"what is my \1\2"),
    (r"where did i park(?: (?:my|the) (?:car|bike|scooter))?", "where did I keep my parking"),
    (r"(?:make|set|put) it (?:to |at |for )?(.+?) instead", r"make it \1"),
    (r"(?:no,? )?not (\d[\d:]*(?: ?[ap]m)?),? (?:but )?(\d[\d:]*(?: ?[ap]m)?)", r"no, make it \2"),
    (r"i (?:said|meant|wanted) (\w+(?: \w+)?),? (?:and )?not (?:\w+(?: \w+)?)", r"no, I meant \1"),
]]


def state(text):
    for pattern, to in SAID_SO:
        if m := pattern.fullmatch(without_name(text)):
            return f"{NAME}, {m.expand(to)}"
    t = re.sub(r"\s+", " ", re.sub(r"[^\w ]+", " ", without_name(text).lower().replace("\u2019", "").replace("'", ""))).strip()
    if m := re.fullmatch(r"(?i)\W*(?:please )?(?:get|take|clear) (?P<x>[\w ]+?) (?:off|out of|away from) (?:my|the) (?:screen|sight|desktop)\W*", without_name(text)):
        return f"{NAME}, close {m['x']}"  # "get Spotify off my screen"
    if m := re.fullmatch(r"(?is)\W*(?:please )?write (?:to )?(?P<who>\w+(?: \w+)?) on whats ?app\b[\s,:]*(?:that |saying )?(?P<x>.+)", without_name(text)):
        return f"{NAME}, send a WhatsApp message to {m['who']} saying {m['x']}"  # not words to type into the open window
    if m := re.fullmatch(r"(?i)\W*(?:please )?fire up (?P<x>[\w ]+?)\W*", without_name(text)):
        return f"{NAME}, open {m['x']}"
    if m := re.fullmatch(r"(?i)\W*i (?:just )?(?:need|want|have|would like) to know ((?:the|what|how|when|who|where|if) .+)", without_name(text)):
        t, text = re.sub(r"(?i)^(?:i (?:just )?(?:need|want|have|would like) to know )", "", t), f"{NAME}, tell me {m[1]}"
        return f"{NAME}, what time is it" if re.fullmatch(r"(?:what )?(?:the )?time(?: it is)?", t) else text
    return next((f"{NAME}, {to}" for pattern, to in STATES if pattern.fullmatch(t)), None) if t not in ("sound off", "volume off", "audio off") else None


HEARD_HINDI = re.compile(r"(?i)\b(?:karo|kar|karu|karau|kardo|kharo|kholo|khol|khar|do|dho|go|though|color|lag\w*|chal\w*|baj\w*|hat\w*|h?at?h?ao|dikh\w*|dith\w*|dick how|su[nl]\w*|ro[jck]\w*|rook do|b[ae]ra?h\w*|badh\w*|padh\w*|padado|badado|mito)\W*$")


LAST_NAME = re.compile(r"(?i)(?<=\w)(?P<comma>\s*,)?\s+jupiter[\s.!?]*$")
_FOR = rf"(?: for (?P<n>\d+|{'|'.join(NUMBERS)}|a|an|half an?) (?P<unit>second|seconds|minute|minutes|hour|hours))?"
_THE = r"(?:(?:a|the|my|this|to|of|video|laptop|laptops|computer|computers|whole|full|entire) )*"
RECORD_SCREEN = re.compile(rf"(?:(?:dont|do not|never) )?(?:(?:start|begin|do|make|take|stop|end) )?{_THE}(?:screen ?record(?:ing)?|record(?:ing)? (?:what is |whats |everything )?(?:on )?{_THE}screen)(?: (?:of|my|the|this|whole|full|entire|laptop|computer|screen|now|karo|kar do|chalu karo|start karo|band karo|mat|mat karo))*{_FOR}{END}")
NOT_THE_LAPTOP = re.compile(r"(?i)(?<=\w)\s*,?\s*(?:and )?not (?:the |my )?(?:whole |entire )?(?:system|laptop|computer|pc)(?:'?s)?(?: (?:volume|sound))?[\s.!?]*$")
SHARE_SCREEN = re.compile(rf"(?:(?:start|begin|do|stop) )?(?:(?:a|the|my) )*(?:screen ?shar(?:e|ing)|share(?: (?:my|the|this|laptop|laptops))* screen)(?: (?:of|my|the|laptop|now|karo|kar do))*{END}")
NO_SHARING = "I cannot share your screen. In a video call, the button for that is in the call itself."
NO_HABITS = "I cannot keep that as a rule yet. Please say it together with the request each time."
HABIT_RULE = re.compile(r"(?:(?:from now on|every time|in future),? (?:always )?|always )(?:go with|go to|use|choose|pick|select|take|open|play|start|keep)\b.+")
WAS_TAKEN = rf"(?:(?:that |which )?(?:you|i|we) (?:just |have just |last )?(?:clicked|took|taken|captured|shot|have taken)(?: just now)?|(?:with|from|of|in|on|by) (?:the |my )?camera(?: roll)?)"
LAST_PHOTO = re.compile(rf"(?:open|show(?: mein)?|pull up|bring up|see|view|get)(?: (?:the|my|that|{'|'.join(sorted(NEWEST))}))* (?:photo|picture|pic|selfie|image)(?: {WAS_TAKEN})+(?: (?:on|with|from|in) (?:the |my )?camera)?{END}")
LAST_VIDEO = re.compile(rf"(?:play|open|show(?: mein)?|pull up|bring up|see|view|get|watch)(?: (?:the|my|that|{'|'.join(sorted(NEWEST))}))* (?:video|recording|clip)(?: (?:(?:that |which )?(?:you|i|we) (?:have |just |last )*(?:recorded|made|shot|captured|filmed|took|taken)(?: just now)?|{WAS_TAKEN}))+(?: (?:on|with|from|in) (?:the |my )?camera)?{END}")
TAKE_VIDEO = re.compile(rf"(?:start|begin) (?:taking|recording|shooting|making|capturing) (?:(?:a|the|my) )?video(?: of (?:mein|us|myself))?{END}")
ANOTHER_ONE = re.compile(r"(?i)^there(?:'s| is| are) (?:still )?(?:another|one more|a second|also an?|an?other) (.+?)(?: (?:application|app|tab|window|page))?(?: (?:is |still )?(?:open|running))?(?:,| and| so)*(?: please)? close (?:that|it|this|them)(?: one)?(?: as well| too| also)?[\s.!?]*$")
ALL_OF_THEM = re.compile(r"\b(?:close|shut|band) (?:all|every|both)\b|\b(?:sab|saare|sare) .+ band\b")


def as_said(text, names):
    """What was said in ways that the rules did not know (the log of 28 December), or None."""
    said = without_name(text)
    c = " ".join(polite(Phrase(said)).canon)
    if m := RECORD_SCREEN.fullmatch(c):
        if NEVER & set(c.split()):
            return {"action": "no"}
        if re.match(r"(?:stop|end)\b|.* band ", c):
            return {"action": "laptop", "do": "stop recording screen"}
        n = m["n"] and {"a": 1, "an": 1, "half a": 0.5, "half an": 0.5}.get(m["n"], NUMBERS.get(m["n"])) or m["n"] and float(m["n"])
        return {"action": "laptop", "do": f"record screen {n * {'s': 1 / 60, 'm': 1, 'h': 60}[m['unit'][0]]:.3g}" if n else "record screen"}
    if SHARE_SCREEN.fullmatch(c):
        return {"action": "show", "kind": "cannot", "text": NO_SHARING}
    if HABIT_RULE.fullmatch(c):
        return {"action": "show", "kind": "cannot", "text": NO_HABITS}
    if TAKE_VIDEO.fullmatch(c):
        return {"action": "camera", "do": "record"}
    if LAST_PHOTO.fullmatch(c):
        return {"action": "file", "do": "latest", "kind": "photo"}
    if LAST_VIDEO.fullmatch(c):
        return {"action": "file", "do": "latest", "kind": "recording"}
    if (one := message.split(said)) and one.get("who"):
        return {"action": "task", "task": re.sub(r"(?i)\s*,\s*jupiter[\s.!?]*$", "", said), "app": "whatsapp"}
    return None


def command(text, names, called=False):
    """What to do with this phrase, also with the name at the end of it: "open Spotify, Jupiter"."""
    if not (called or name_end(Phrase(text))):
        return by_mistakes(text, names, called)
    if re.search(r"(?i)\b(?:mute|unmute|volume|sound)\b", text):  # "mute Spotify, not the laptop"
        text = NOT_THE_LAPTOP.sub("", text)
    if m := ANOTHER_ONE.match(without_name(text)):  # "there is another Hotstar tab open, close that as well"
        other = by_mistakes(f"{NAME}, close {m[1]}", names, True)
        if other and other["action"] == "close":
            return other
    if done := as_said(text, names):
        return done
    done = by_mistakes(text, names, called)
    if (m := LAST_NAME.search(without_name(text))) and (not done or done["action"] in ("unknown_app", "unclear", "task") and (m["comma"] or done["action"] != "task")):
        again = command(f"{NAME}, {without_name(text)[: m.start()]}", names, True)
        done = again if again and not vague(again) else done
    if done and done["action"] == "close" and done.get("site") and ALL_OF_THEM.search(" ".join(Phrase(without_name(text)).canon)):
        done = {**done, "all": True}
    return done


def by_mistakes(text, names, called=False):
    """What is no certain order is tried again with the usual mistakes of Hindi in a noisy room put right."""
    done = by_letters(text, names, called)
    if not (called or name_end(Phrase(text))) or not (vague(done) or done["action"] == "task" and done.get("app") != "whatsapp" and not done.get("sum") or done["action"] == "show" and done.get("kind") == "talk"):
        return done
    said = without_name(text)
    mended = helpers.hindi.heard(said)
    if len(mended.split()) > 9 or not HEARD_HINDI.search(helpers.hindi.latin(said)) or mended.lower() == said.lower().strip(" .?!"):
        return done
    again = one_look(f"{NAME}, {mended}", names, True)
    return again if again and not again.get("then") and (again["action"] in ("media", "screen") or again["action"] in ("open", "close") and not again.get("query") and (vague(done) or re.fullmatch(r"(?i)[\w-]+(?: [\w-]+)?(?: ko)? (?:open|band) karo", mended)) or again["action"] == "timer" and again.get("do") in ("start", "cancel", "left") and again.get("kind") != "action"
                       or again["action"] == "laptop" and not re.match(r"sleep|shutdown|restart", again["do"]) or again["action"] == "window" or again["action"] == "note" and again.get("do") in ("add", "show")
                       or again["action"] == "show" and again.get("kind") == "talk" and "chutkula" in mended) else done


def by_letters(text, names, called=False):
    """Hindi letters are read a second time in Latin ones (hindi.py), when the first look was not sure."""
    done = one_look(text, names, called)
    if not (called or name_end(Phrase(text))) or not helpers.hindi.HINDI.search(text):
        return done
    if done and done["action"] == "write" and re.match(r"(?i)\W*(?!likh|type|write)(?:[\w ]{1,40} )?list mein ", latin := helpers.hindi.latin(without_name(text))) and (item := one_look(f"{NAME}, {latin}", names, True)) and item["action"] == "note":
        return item  # "list mein doodh likh do" is for the list, not words to type
    if done and done["action"] in ("write", "openwrite", "edit") or done and done.get("app") == "whatsapp" and done["action"] == "task":
        return done  # the words of the person, as they were said
    again = one_look(f"{NAME}, {helpers.hindi.latin(without_name(text))}", names, True)
    if not again or again["action"] in ("write", "openwrite", "edit"):
        return done
    if again["action"] == "setting" and again["what"] == "name":  # written in Latin letters, and said as in Hindi
        letters = [w for w in re.findall(r"[\u0900-\u097f]+", text) if helpers.hindi.latin(w).strip().lower() in again["value"].lower().split()]
        return {**again, "value": f"{again['value'].title()}/{' '.join(letters)}"} if letters else again
    if again.get("app") == "whatsapp" and again["action"] == "task":
        return {**again, "task": without_name(text)}
    if vague(done) and helpers.private(again):
        return again  # "remind ..." without a time asks for it, and nothing goes to the AI
    return again if not vague(again) and (vague(done) or again["action"] in ("timer", "note") or again["action"] == "media" and done["action"] == "task") else done


def vague(done):
    """True when nothing certain was understood."""
    return not done or done["action"] in ("unclear", "unknown_app") or done["action"] == "timer" and done.get("do") == "ask" or done["action"] == "task" and unsure(done, lambda words: False)


def like_name(word):
    """The name as it is misspelled when nothing hints at it."""
    return difflib.SequenceMatcher(None, re.sub(r"\W", "", helpers.hindi.latin(word).lower()), "jupiter").ratio() >= 0.7


def one_look(text, names, called=False):
    """What to do with this phrase, or None. It must start with the name, or come right after it (called).
    "then" holds what comes after it: "close Spotify and open YouTube"."""
    if called or name_end(Phrase(text)):
        said = without_name(text)
        meant = helpers.mended.mended(said, lambda words: helpers.helper_command(words, names) or at_once(f"{NAME}, {words}", names) or (one := find_once(f"{NAME}, {words}", names, True)) and one["action"] in AT_ONCE and one)
        if said and not meant:
            return {"action": "no"}  # "open Brave, no, forget it"
        if meant != said:
            text = f"{NAME}, {meant}"
        if not OWN_WORDS.match(" ".join(polite(Phrase(without_name(text))).canon)):  # "band kar dena ab" is "band karo"
            text = re.sub(r"(?i)(\b(?:karo|do|dena|lagao|chalao|bajao|kholo)) ab(?=\W*$)", r"\1", text)
            text = WHAT_APP.sub(r"\1which \2 ", text)
            text = re.sub(r"(?i)((?:^|jupiter)\W*(?:(?:please|can you) )?(?:open|start|launch) )what app(?=\W*$|\W+please\W*$)|((?:^|jupiter)\W*)what app(?= (?:kholo|khol do|open karo)\W*$)", r"\1\2WhatsApp", text)
            text = LIKE_WHATSAPP.sub(lambda m: f"{m[1]}WhatsApp{m[2]}", text)
            text = re.sub(r"(?i)\b((?:next|previous|agla|pichla) (?:song|gaana|gana|track),?) (?:kholo|khalo)\b", r"\1 chalao", text)  # "chalao", heard in noise
            text = re.sub(r"(?i)\b(kar|baja|chala|laga|khol|hata|rok|badha|ghata|bada|dikha|suna|daal|dal|nikal|bata|roka|chhod|badal|likh|jod) dena(?=\W*$)", r"\1 do", text)
            if not re.search(r"(?i)\b(?:kaise|kab|kyun?|kya|kahan|mujhe|humein|chahiye|yaad)\b|\bto\b", text):  # "band karna" said as an order
                text = re.sub(r"(?i)\b(band|chalu|lock|open|close|kam|zyada|tez|start|stop|mute) karna(?=\W*$)", r"\1 karo", text)
                text = re.sub(r"(?i)\b(screen ?shot) lena(?=\W*$)", r"\1 lo", text)
        text = state(text) or text
        if IS_SO.fullmatch(" ".join(Phrase(without_name(text)).folded)):
            return None  # "the camera is on" does not open it
        if tip := frozen(text, names):
            return tip
    if (called or name_end(Phrase(text))) and (new := helpers.meant(text, names)) != text:  # the person taught it other words for something
        done = understood(new, names, called)
        kept = not done or (understood(text, names, called) or done)["action"] == "learn" or any(s["action"] in ("write", "openwrite", "edit", "learn", "note", "timer") or str(s.get("app")).startswith("whatsapp") for s in [done, *done.get("then", [])])
        if not kept:  # words to write, to note or to send stay as they were said
            return done
    done = understood(text, names, called)
    if done and done["action"] == "timer" and done.get("do") == "ask" and re.match(rf"(?i)\W*(?:mere |meri )?{helpers.personal.HINDI_FAMILY} k[aei] ", without_name(text)) and (told := helpers.personal.stays(without_name(text), True)):
        return told  # "chacha ka alarm bajta rehta hai"
    if done and done["action"] == "no" and re.match(r"(?i)\W*(?:mere|hamare|humare) (?:paas|pas) |\W*(?:mera|meri|mere|hamara|hamari) .*\bnah?in? (?:aa?y[aie]|hu[aie]|hui|mil[ai]|mili)\b|\W*mujhe .*\bnah?in? (?:a?ata|a?ati|a?ate|mil[a]*ta|mil[a]*ti|mila|mili|pata|lagta|lagti)\b", x := helpers.hindi.latin(without_name(text))):
        return helpers.personal.stays(x, True)  # "mere paas paise nahi hai" refuses nothing
    if done and done["action"] == "task" and done.get("app") in ("spotify", "youtube") and (told := helpers.personal.just_told(helpers.hindi.latin(without_name(text)))):
        return told  # not a search for "dadi ko thand"
    if done and done.get("app") == "whatsapp" and done["action"] == "task":
        if re.search(r"(?i)\bne\b.*\b(?:diya|liya|kiya|bheja|bola|kaha|likha)(?: (?:hai|tha|\w+ (?:pe|par|mein)))?\W*$", without_name(text)):
            return helpers.personal.stays(without_name(text), True)  # "Neha ne block kar diya WhatsApp pe": told, no task
        return done
    if (called or name_end(Phrase(text))) and (not done or done["action"] in ("unclear", "unknown_app") or done["action"] == "task" and unsure(done, lambda words: False)):
        return helpers.misheard(without_name(text), names) or helpers.personal.stays(without_name(text), done.get("app") != "whatsapp" if done else for_brain(None, text, called)[1]) or done
    return done


def name_first(text):
    """ "How are you, Jupiter?" as "Jupiter, how are you?". Only for conversation: "I like Jupiter" is not said to it."""
    p = Phrase(text)
    if name_end(p) == len(p.words) and p.canon and p.canon[0] in ("hi", "hello", "namaste"):
        return f"{NAME}, {p.canon[0]}"  # "Hi Jupiter": hello back. "Hey Jupiter" only calls it.
    if len(p.words) > 1 and not name_end(p) and p.canon[-1] == "jupiter":
        rest = p.original(0, len(p.words) - 1).strip(" ,")
        if helpers.talk.talk(rest) or helpers.talk.greets(rest):
            return f"{NAME}, {rest}"
    return text


def understood(text, names, called):
    if m := re.match(r"(?i)(?P<name>\W*(?:(?:hey|ok|okay) )?jupiter\b\W*)?(?:thanks|thank you|great|perfect|awesome)[,.!]+ (?:now |and )?(?=\w+ \w)", text):  # "thanks, now open Spotify"
        text = (m["name"] or "") + text[m.end():]
    if called or name_end(Phrase(text)):
        if done := helpers.helper_command(without_name(text), names):  # timers, reminders, settings
            return {"action": "no"} if done["action"] in ("timer", "note", "laptop") and done.get("do") not in ("cancel", "remove", "clear") and dont_help(text) else done
        if quick := at_once(text, names):
            return quick
    if (called or name_end(Phrase(text))) and (new := in_new_tab(text, names, called)):
        return new
    done = find_command(text, names, called)
    if (called or name_end(Phrase(text))) and (steps := several(text, names, done)):
        done, more = steps[0], [on_site(x, names) for x in steps[1:]]
        return {**on_site(done, names), "then": more}
    return on_site(done, names)


def on_site(done, names):
    if done and (browser := names.sites.get(done.get("app"))):
        done = {**done, "app": browser} | ({} if done["action"] in ("media", "screen", "page", "window") else {"site": done["app"]})
    return done


AT_ONCE = ("open", "close", "media", "screen", "lyrics", "pick", "folder", "page", "window", "laptop", "camera", "timer", "setting", "note", "file", "weather", "show", "own")


def several(text, names, whole):
    """The steps of "pause and go full screen", when every part is a clear request by itself. Otherwise None."""
    if whole and whole["action"] in ("no", "stop", "yes", "write", "openwrite", "edit", "called"):
        return None
    p = polite(Phrase(without_name(text)))
    if OWN_WORDS.match(" ".join(p.canon)) or whole and whole.get("app", "").startswith("whatsapp") and whole["action"] == "task":
        return None
    cuts, a = [], 0
    for i, w in enumerate(p.canon):
        if w in ("and", "aur", "then", "phir") and i >= a:
            if i > a:
                cuts.append((a, i))
            a = i + 1
        elif w in ("in", "at", "with", "on") and i > a and p.canon[i + 1 : i + 2] == ["volume"] and i + 3 == len(p.words) and re.fullmatch(r"\d{1,3}", p.canon[i + 2]):  # "open Spotify at volume 40"
            cuts.append((a, i))
            a = i + 1
    cuts.append((a, len(p.words)))
    if not 2 <= len(cuts) <= 4 or a >= len(p.words):
        return None
    steps = []
    for a, b in cuts:
        part = p.original(a, b)
        entry = names.exact(p.folded[a:b])  # "close YouTube and Spotify"
        if steps and entry and "id" in entry and steps[-1]["action"] in ("open", "close") and not steps[-1].get("query"):
            x = {"action": steps[-1]["action"], "app": entry["id"]}
        else:
            x = helpers.helper_command(part, names) or find_command(part, names, True)
        if not x or x["action"] not in AT_ONCE + ("task",):
            return None
        if x["action"] == "open" and x.get("query") and steps:
            return None  # "open YouTube and search for ...": one request
        if x["action"] == "task":
            # The AI only plays something here. First: then only the player, the screen and the lyrics may follow. Last: not right after "open".
            if not x.get("query") or steps and (b != len(p.words) or steps[-1]["action"] == "open"):
                return None
        elif steps and steps[0]["action"] == "task" and (x["action"] not in ("media", "screen", "lyrics", "window", "laptop") or b - a < 2):
            return None  # "play Stop and Pause" is a title
        steps.append(x)
    if whole and whole["action"] == "media" and not any(x["action"] in ("open", "close") for x in steps):
        return None  # "pause and mute" is one already. "Open Spotify and set the volume to 60" is not.
    return steps


WISH = re.compile(r"(?:(?:please|can you|could you|will you|would you|i (?:want|need)(?: you)? to|i would like to|i wanna|i want(?= the)|let mein|lets|let us|kindly|just|wait|hold on|no(?! (?:full|sound|audio|volume|screen))|nahi|ok|okay) )+(?=.)")
THANKS = re.compile(r"(?: (?:for mein|please|now|thanks|thank you|yaar|bhai))+$")
OWN_WORDS = re.compile(rf"(?:write|type|likho|likh|right|send|text|message|tell|reply|ask)\b|.*\b(?:and|aur|then|phir) (?:write|type)\b|.* (?:likho|likh do|bhejo|bhej do|bolo|bol do)$")


def polite(p):
    """The request without "can you", "I want to" and "for me". Words to write or to send stay as they were said."""
    c = " ".join(p.canon)
    a = m[0].count(" ") if (m := WISH.match(c)) else 0
    if OWN_WORDS.match(c[len(m[0]) :] if m else c):
        return p
    b = len(p.canon) - (t[0].count(" ") if (t := THANKS.search(c)) else 0)
    if p.canon[b : b + 1] == ["now"] and (m := re.search(r"\bplay (?:the song )?(.+)", " ".join(p.canon[: b + 1]))) and NOW_TITLE.fullmatch(m[1]):
        b += 1  # "play Don't Stop Me Now"
    return Phrase(p.original(a, b)) if (a or b < len(p.canon)) and a < b else p


# ---- The gist: a sentence in none of the forms above, where every single word is an everyday one that is listed here.
# One other word, such as a title or a name, and it is left to the AI.
IDEAS = {w: idea for idea, words in {
    "": "i you we want need would like to the a an it its this that these is are be should me mein my your on in at of for with from please now just can could let lets go going get take put make "
        "have give set turn bring and then so again ko ka ki ke hai ho se karo kar do na zara wo ye ise iss par wala wali jo jao and ok okay hey bit little thoda some one ones back there here "
        "ahead said am im mode level percent second moment while bhi thing all something kind way right really too very bahut much song songs gaana video videos music movie track clip player playing "
        "watching listening laptop computer tv speaker speakers where left stopped completely window its thats aa raha rahi rakho rakh rakhna ek minute minutes second seconds forward wapas phir dobara chahiye",
    "sound": "volume sound awaaz voice audio", "up": "up louder loudly increase raise badhao badha higher tez zyada more loud", "down": "down quieter lower reduce decrease kam ghatao softer dheemi less tone quiet low drop",
    "mute": "mute silent silence muted cut", "unmute": "unmute unmuted", "pause": "pause hold halt roko rok freeze paused", "stop": "stop", "play": "play resume continue chalao chala start chalu unpause bajao un",
    "next": "next skip agli else another different change badlo", "prev": "previous pichla last before", "full": "full fullscreen", "screen": "screen", "big": "big bigger bada large larger fill whole entire pura maximize expand enlarge",
    "small": "small smaller chota normal shrink minimize regular", "no": "no not dont nahi mat off exit out remove hatao hata without never", "lyrics": "lyrics", "close": "close shut band quit kill done finished end",
    "open": "open kholo khol launch show see switch nikalo dikhao move bring", "tab": "tab page website", "number": "number", "tap": "tap click press select choose pick try", "on": "",
}.items() for w in words.split()}


def gist(p, names):
    here = list(mentions(p, names, 0, len(p.words)))
    if len({e["title"] for _, _, e, _ in here}) > 1 or any("id" not in e or not ok for _, _, e, ok in here):
        return None
    app = here[0][2] if here else None
    c = [w for k, w in enumerate(p.canon) if not any(a <= k < b for a, b, _, _ in here)]
    while "un" in c[:-1] and c[c.index("un") + 1] == "pause":
        c[c.index("un") : c.index("un") + 2] = ["unpause"]
    screen, count = "screen" in c or "fullscreen" in c, "number" in c or {"volume", "sound", "awaaz", "voice"} & set(c)
    numbers = [w for w in c if w.isdigit() or w in NUMBERS and not (screen and w == "full") or w in COUNT and count and w not in ("one",) or w == "one" and "number" in c]
    order = [w for w in c if w in ORDER and not (w == "second" and "a" in c)]
    words = [w for w in c if w not in numbers and w not in order]
    if len(c) > 12 or not c and not app or any(w not in IDEAS for w in words):
        return None
    has = {IDEAS[w] for w in words} - {""}
    said, off = " ".join(p.canon), "no" in has
    where = app["id"] if app and app.get("whole") and not app.get("chat") else ""
    player = lambda what: {"action": "media", "do": [what], "app": where, "task": p.original(0, len(p.words))[:LONGEST]}
    never = {"dont", "mat", "never", "without"} & set(words) or "do not" in said or "nahi" in words and not (screen or numbers)
    if never and not (screen or re.search(r"dont like (?:this|the) (?:song|gaana|video|one)", said)):
        return None  # "don't close Spotify"
    if app and not where and has - {"open", "close"}:
        return None
    if "lyrics" in has:
        return None if off or "close" in has else {"action": "lyrics", "app": where if where in ("spotify", "brave") else "", "song": "", "query": ""}
    if "tab" in has:
        return {"action": "close", "app": "tab"} if has <= {"tab", "close", "no"} and has != {"tab"} else None
    if "screen" in has or "full" in has:
        if not (has & {"full", "big", "small", "down"}):
            return None
        return {"action": "screen", "on": not (off or has & {"small", "down", "close", "stop"}), "app": where} if not has & {"sound", "next", "prev"} else None
    if has in ({"big"}, {"small"}) and not app and not numbers and not order:
        return {"action": "screen", "on": "big" in has, "app": ""}  # "ise bada karo"
    loud = "sound" in has or {"louder", "quieter", "louder", "softer", "loud", "quiet", "tone"} & set(words)
    if has == {"stop", "sound"}:
        return player("pause")
    if app and where and has == {"up"} and "get" in words + ["get"] * ("bring" in words):
        return {"action": "open", "app": app["id"]}
    if loud or has & {"mute", "unmute"} or has and has <= {"up", "down"}:
        if numbers and len(numbers) == 1 and not order and not has & {"mute", "pause", "next", "prev"}:
            n = numbers[0]
            return player(f"volume {min(100, int(n) if n.isdigit() else NUMBERS.get(n, COUNT.get(n)))}")
        if "mute" in has or "sound" in has and off and not has & {"up", "down"}:
            return player("unmute" if "mute" in has and off else "mute")
        if "unmute" in has or "sound" in has and has <= {"sound", "open", "play"} and {"back", "on"} & set(words):
            return player("unmute")
        if "less" in words and {"loud", "quiet"} & set(words):
            return player("volume -10" if "loud" in words else "volume +10")
        if (do := re.search(r"(?:^| )(\w+) (?:karo|kar do)$", said)) and IDEAS.get(do[1]) in ("up", "down") and len(has & {"up", "down"}) == 2:
            return player("volume +10" if IDEAS[do[1]] == "up" else "volume -10")  # "sound bahut kam hai zyada karo"
        too = {"loud", "tez", "zyada", "high"} & set(words) and {"too", "very", "bahut", "really", "hai", "is", "its"} & set(words) and "make" not in words or off and "up" in has
        if too:
            return player("volume -10")
        if {"low", "quiet", "kam"} & set(words) and {"too", "very", "bahut", "really", "is", "its", "hai"} & set(words) and "make" not in words or off and "down" in has:
            return player("volume +10")
        if ("up" in has) != ("down" in has):
            return player("volume +10" if "up" in has else "volume -10")
        return None
    if order and not numbers and not has & {"prev", "up", "down", "close"}:
        return {"action": "pick", "n": ORDER[order[-1]], "task": p.original(0, len(p.words))[:LONGEST]}
    if "number" in has and len(numbers) == 1 and (numbers[0] in COUNT):
        return {"action": "pick", "n": COUNT[numbers[0]], "task": p.original(0, len(p.words))[:LONGEST]}
    if numbers or order:
        return None
    if app and has <= {"open", "close", "no", "stop"} and not {"song", "gaana", "music"} & set(words):
        if "close" in has or off and ({"hatao", "hata", "remove", "off", "exit"} & set(words) or {"get", "out"} <= set(words)):
            return {"action": "close", "app": app["id"]}
        return None if off or "stop" in has else {"action": "open", "app": app["id"]}
    if off:  # "I don't like this song"; not "don't play this"
        return player("next") if re.search(r"dont like (?:this|the) (?:song|gaana|video|one)", said) else player("next") if has == {"no", "next"} else None
    if has & {"next", "prev"}:
        return player("next" if "next" in has else "previous") if not {"next", "prev"} <= has and has <= {"next", "prev", "play", "open", "tap"} and not {"a", "to"} <= set(words) else None
    if has == {"pause"} or has == {"stop"} and {"song", "gaana", "video", "music", "audio", "movie", "playing"} & set(words) or has == {"stop", "sound"}:
        return player("pause")
    if has == {"play"} and set(words) <= {"gaana", "song", "songs", "music", "play", "bajao", "chalao", "chala", "karo", "do"}:
        return None  # "gaana bajao": any song will do, also when none is there to go on with
    if has == {"play"} and not {"a", "some", "music", "one", "all", "something"} & set(words):
        return player("play")
    if has == {"stop"}:
        return {"action": "no"}
    return None


# In Word, "a letter to my teacher" is something to make up, and not the words to type.
COMPOSE = re.compile(r"(?:me )?(?:a|an|ek|the|some) (?:\w+ )?(?:letter|story|poem|essay|paragraph|email|application|report|summary|article|speech|list)\b", re.I)


DONT = re.compile(r"(?:dont|(?:do|de) (?:not|nahi)|never)(?! (?:worry|forget|let mein forget|like|want|need|mind|stop believ))\b .+")
DONT_HINDI = re.compile(r".+ (?:mat|nahi) (?:\w+|band karo|band kar do|chalu karo|open karo|close karo)|.+ (?:mat|nahi) (?:karo|kar do|karna|(?:khol|chala|laga|baja|hata) (?:do|dena)|\w+n[ai] hai)")


NEVER = {"dont", "mat", "never", "not"}
# "Alarm mat lagana", "don't set an alarm". With "ki" the "don't" is what to be reminded of: "yaad dilana ki dawai nahi leni hai".
DONT_HELP = re.compile(r"(?!.*\bki .*\b(?:mat|nahi)\b).+ (?:mat|nahi) (?:(?:set |add )?(?:karo|karna|kar do|kar dena)|laga\w*(?: do| dena)?|jaga\w*(?: do| dena)?|utha\w*(?: do| dena)?|dila\w*(?: do| dena)?|daal\w*(?: do| dena)?|likh\w*(?: do| dena)?|jod\w*(?: do| dena)?)"
                       r"|(?:dont|(?:do|de) not|never) (?:set|start|make|create|put|remind|wake|add|note|write down)\b.*")


def dont_help(text):
    return bool(DONT_HELP.fullmatch(" ".join(polite(Phrase(without_name(text))).canon)))


# "Believer mat chalao" is no song called "Believer mat". With "nahi" only "nahi chalana": "Tu Nahi Toh Main Nahi chalao" is a song.
DONT_PLAY = re.compile(rf".+ (?:mat (?:{BAJAO}|\w+)|nahi (?:chalana|bajana|lagana|sunna|sunana))(?: hai)?")


MISHEARD = [(re.compile(r"\bscroll (?:round|town|dawn)\b", re.I), "scroll down"), (re.compile(r"(?<=\w)[, ]+close to jupiter(?=[.!?]*$)", re.I), " band karo"),  # spoken Hindi
            (re.compile(r"\bsp[aeiou]t+[aeiou]?f+(?:[aeiou]|ie|ai)(?=\b|'s)", re.I), "Spotify"), (re.compile(r"\bhave (?=(?:the )?volume\b)", re.I), "half "),
            (re.compile(r"\bplaytime(?= on\b|[.!?]*$)", re.I), "play time"),
            (re.compile(r"\b(on|in|open|close|quit|exit|up|bring|with|start|launch|want to watch) (?:U2|you two|you too|you tube)\b", re.I), r"\1 YouTube"),
            (re.compile(r"(?<=\w) (?:ka|ki|ke|key|kay|khol) (video|gaana|song) likho(?=[.!?]*$)", re.I), r" ka \1 lagao")]  # nobody writes a video


# How people really talk: "um", "yaar", "bhai", "go ahead and", "would you mind closing".
UMS = {"um", "umm", "uh", "uhh", "uhm", "er", "erm", "hmm", "hm", "ah"}
BEFORE_IT = re.compile(r"(?:(?:yaar|bhai|arre|arey|are yaar|oye|(?:a|up)(?= (?:play|open|close|pause|google|search|skip|mute) )|hey|listen(?! to)|actually|okay|ok|so|well|suno|please|maybe|like|now|just|and|yeah|yep|haan|alright|ugh|quickly|do (?:me|mein) a favou?r(?: and)?|i cant hear (?:it|you|this|the \w+)|i think|i cant hear anything|its too (?:loud|quiet|low)|"
                       r"(?:i think )?you can(?: now)?|(?:can|could|would|will) you(?: please| maybe| just)*(?: mind)?|go ahead and|i (?:want|need|would like) you to) )+(?=.)")
AFTER_IT = re.compile(r"(?: (?:yaar|bhai|real quick|really quick|quickly|(?<!play )(?<!song )right now|immediately|a notch|will you|would you|i hate (?:it|this|this one|this song)|i dont like (?:it|this|this one|this song)|(?<=karo )na|(?<=do )na|(?<=kar )na|(?<=badhao )na|(?<=chalao )na|(?<=lagao )na))+$")
DOING = {"opening": "open", "closing": "close", "pausing": "pause", "playing": "play", "muting": "mute", "stopping": "stop", "skipping": "skip", "turning": "turn", "making": "make", "putting": "put", "searching": "search", "showing": "show"}
INSTEAD = re.compile(r" (?:(?:no|nahi|sorry|wait|i mean|i meant|actually|oh) )+|(?<=\d) (?:weight|number) (?=\d+$)")  # "wait" and "no" as they are heard between two numbers


def joined(p, words):
    """The words at these places as they were said, with what stands between neighbours ("amazon.in")."""
    out, run = [], []
    for w in [*words, None]:
        if run and w != run[-1] + 1 if isinstance(w, int) else run:  # the row of neighbours ends here
            out.append(p.original(run[0], run[-1] + 1))
            run = []
        if isinstance(w, int):
            run.append(w)
        elif w:
            out.append(w)
    return " ".join(x for x in out if x)


def tidy(text, names):
    """The request without the words around it, and after "no, I mean ..." only the corrected one. Text to write or to send stays as it was said."""
    p = Phrase(without_name(text))
    if HELLO.fullmatch(" ".join(p.canon)):
        return text
    already = find_once(text, names, True)
    if already and already["action"] == "yes":  # "haan karo", "yeah do it"
        return text
    # "um" anywhere, and the "na" of "YouTube pe na ...".
    keep = [i for i in range(len(p.words)) if p.canon[i] not in UMS and not (p.canon[i] == "na" and i and p.canon[i - 1] in ("par", "mein", "ko"))]
    if not keep:
        return text
    c = " ".join(p.canon[i] for i in keep)
    a = m[0].count(" ") if (m := BEFORE_IT.match(c)) else 0
    if OWN_WORDS.match(" ".join(p.canon[i] for i in keep[a:])):
        return f"{NAME}, " + p.original(keep[a], len(p.words)) if keep[a] else text
    c = " ".join(p.canon[i] for i in keep[a:])
    b = len(keep) - (t[0].count(" ") if (t := AFTER_IT.search(c)) else 0)
    if a >= b:
        a, b = 0, len(keep)
    words = keep[a:b]  # the places of the words that stay, or a word that takes the place of another
    canon = [p.canon[i] for i in keep[a:b]]
    if a and canon[0] in DOING and "mind" in p.canon:
        words[0] = canon[0] = DOING[canon[0]]
    for i in range(len(canon) - 1, 0, -1):  # "volume to around 20"
        if canon[i].isdigit() and canon[i - 1] in ("around", "about", "like"):
            del canon[i - 1], words[i - 1]
    line = " ".join(canon)
    cuts = [x for x in INSTEAD.finditer(line) if line[: x.start()].count(" ")]
    if cuts:
        x = cuts[-1]
        i, j = line[: x.start()].count(" ") + 1, line[: x.end()].count(" ")
        first, second = joined(p, words[:i]), joined(p, words[j:])
        before = find_once(first, names, True)
        if before and before["action"] in AT_ONCE:
            after = find_once(second, names, True)
            entry = names.exact(Phrase(second).folded)
            if before["action"] in ("open", "close") and entry and "id" in entry:  # "open YouTube, I mean Spotify"
                words = words[:1] + words[j:] if canon[0] in ("open", "close", "launch", "start", "quit") else words[j:]
            elif before["action"] == "media" and canon[i - 1].isdigit() and before["do"][0].startswith("volume ") and canon[-1].isdigit() and j == len(canon) - 1:  # "volume 50, no, 30"
                words = ["volume", words[-1]]
            elif after and after["action"] in AT_ONCE + ("task",) and (after["action"] != "task" or after.get("query")):
                words = words[j:]
    if len(words) == len(p.words):
        return text
    return f"{NAME}, " + joined(p, words)


# Hindi endings that were heard as one strange word: "kaganasunao" is "ka gaana sunao", "gone all ago" is "gaana lagao".
# The consonants stay the same, so they are compared without vowels and spaces: k-g-n-s-n.
ENDINGS = [(re.compile(f"(?:{sound})$"), words) for sound, words in (
    ("kn[vf]?dt[cksj]l", "ka naya video chalao"), ("k[vf]dts?tkl?", "ke videos dikhao"), ("k[vf]dts?[cksj]l", "ke videos chalao"),
    ("kgn[cskj]l", "ke gaane chalao"), ("kgnsn", "ka gaana sunao"), ("kgntkl?", "ke gaane dikhao"), ("kngn[cskj]l", "ka naya gaana chalao"), ("kgnlg", "ka gaana lagao"), ("kgnbj", "ka gaana bajao"),
    ("gnlg", "gaana lagao"), ("gn[cskj]l", "gaana chalao"), ("gnsn", "gaana sunao"), ("gnbj", "gaana bajao"))]
# Short ones only with the vowels at their end.
SHORT_ENDINGS = [(re.compile(r"(?<=[a-z0-9]) kh?[ao]l[aeo]+ (?:do|though|dough)\b[.!?]*$", re.I), " chala do"), (re.compile(r"(?<=[a-z0-9]) (?:o ?)?l[aei]*g[aeiy]+o?\b[.!?]*$", re.I), " lagao"), (re.compile(r"(?<=[a-z0-9]) ?\b(?:ch|k|kh|c|g|j)[aeiu]+ll?[aeio]*[dt][aeo]+\b[.!?]*$", re.I), " chala do"), (re.compile(r"(?<=[a-z0-9]) ?\bb[aeu]+d?[gj][aeiy]*(?:o|a)\b[.!?]*$", re.I), " bajao"),
                 (re.compile(r"(?<=[a-z0-9]) ?\bch[aiu]l[aeiy]+o?\b[.!?]*$", re.I), " chalao"), (re.compile(r"(?<=[a-z0-9]) ?\b(?:d[aeiu]c?k[aeiy]+o|takao|dicayo)\b[.!?]*$", re.I), " dikhao")]
PAY = re.compile(r"^(youtube|spotify|brave)[, ]+(?:(?:pay|pe|pae|par|pehe)\b[, ]*)?(?=.)", re.I)
AFTER_SITE = re.compile(r" (?:((?:to |the |de |di )(?:k[aeiy]+l?[aeo]*|kholo)|di[ck]+[aeiy]*o|decao)|(?:kh?[ao]l[aeiou]+|ch[aiu]l[aeiouy]+l?e?|c[aeiou]l[aeiouy]+))[.!?]*$", re.I)
KAGANA = re.compile(r" kh?[aeiou]*[ -]?g[aeiou]+n[aeiou]+$", re.I)
ENGLISH_FIRST = set("play open close search find show pause stop resume mute unmute turn set put go make look get give read watch start launch exit quit scroll click press type write send tell what who when where why how is are can do i we the next previous skip volume increase decrease listen want lyrics add delete remove move".split())


def skeleton(text):
    """[(consonant, where its letters begin)]: "Kagana" is k g n."""
    out = []
    for m in re.finditer(r"ch|sh|kh|gh|ph|th|dh|bh|jh|[bcdfgjklmnpqrstvxz]", text.lower()):
        x = {"ch": "c", "sh": "s", "kh": "k", "gh": "g", "ph": "f", "th": "t", "dh": "t", "bh": "b", "jh": "j", "d": "t", "c": "k", "q": "k", "z": "s"}.get(m[0], m[0])
        if x == "t" and m[0] == "d" and text.lower()[max(0, m.start() - 4) : m.start()].endswith("vi"):
            x = "dt"  # the "video" in an ending
        if not (out and out[-1][0] == x and text[m.start() - 1].lower() == m[0][0]):
            out.append((x, m.start()))
    return out


def hindi_ending(text):
    """The same request with its Hindi ending written properly, or None."""
    said = without_name(text)
    p = Phrase(said)
    if len(p.words) < 2 or p.canon[0] in ENGLISH_FIRST or OWN_WORDS.match(" ".join(p.canon)):
        return None
    front = PAY.match(said)
    site, said = (front[1] + " pe ", said[front.end() :]) if front else ("", said)
    bones = skeleton(said)
    sounds = "".join(x for x, _ in bones)
    for pattern, words in ENDINGS:
        if m := pattern.search(sounds):
            size, n = 0, 0
            while size < m.start():
                size, n = size + len(bones[n][0]), n + 1
            name = said[: bones[n][1]].strip(" ,.")
            if len(re.sub("[^a-z0-9]", "", name.lower())) >= 2:
                return f"{NAME}, {site}{name} {words}"
    for pattern, words in SHORT_ENDINGS:
        if pattern.search(said):
            name = pattern.sub("", said).strip(" ,.")
            if len(name) >= 2:
                return f"{NAME}, {site}{name}{words}"
    if site and (m := AFTER_SITE.search(said)) and len(name := said[: m.start()].strip(" ,.")) >= 2:
        return f"{NAME}, {site}{name} {'dikhao' if m[1] else 'chalao'}"  # "Spotify pe Believer kholo"
    return f"{NAME}, {site}{said}" if front else None


# ---- Quick things: done at once, without the AI. Every sentence must fit as a whole, so one more word leaves it to the rules below. ----

COUNTS = {**UNITS, **TENS, **{w: n for n, words in {
    1: "a an ek", 2: "do", 3: "teen", 4: "char chaar", 5: "paanch panch", 6: "chhe che", 7: "saat", 8: "aath", 9: "nau", 10: "das", 15: "pandrah", 20: "bees", 25: "pachees",
    30: "tees", 40: "chalis", 45: "paintalis", 50: "pachas", 60: "saath", 0.5: "half aadha aadhe aadhi", 1.5: "dedh", 2.5: "dhai adhai"}.items() for w in words.split()}}
HOURS, MINUTES, SECONDS = "hours?|hrs?|ghant[ae]|ghanton", "minutes?|mins?|minat", "seconds?|secs?|sekand"
COUNTED = rf"(?:\d{{1,4}}|(?:{'|'.join(TENS)}) (?:{'|'.join(list(UNITS)[1:10])})|(?:a |an )?half(?: an?)?|{'|'.join(sorted(COUNTS, key=len, reverse=True))})(?: and a half)?"
ONE_TIME = rf"{COUNTED} (?:{HOURS}|{MINUTES}|{SECONDS})(?: and a half)?"
TIME = rf"(?:{ONE_TIME}(?: (?:and |aur )?{ONE_TIME}){{0,2}})"
ONE_TIME_PARTS = re.compile(rf"(?P<n>{COUNTED}) (?:(?P<h>{HOURS})|(?P<m>{MINUTES})|(?P<s>{SECONDS}))(?P<half> and a half)?\b")
CLOCK = re.compile(r"\b(\d{1,3}):(\d\d)(?::(\d\d))?\b")  # "go to 1:20:30"


def seconds(said):
    """ "1 hour and 20 minutes" is 4800, "dedh ghante" is 5400."""
    total = 0
    for m in ONE_TIME_PARTS.finditer(said):
        n = m["n"]
        half = 0.5 if m["half"] or n.endswith(" and a half") else 0
        words = n.replace(" and a half", "").split()
        n = 0.5 if "half" in words else sum(int(w) if w.isdigit() else COUNTS[w] for w in words)
        total += (n + half) * (3600 if m["h"] else 60 if m["m"] else 1)
    return round(total)


AHEAD, BACK = r"(?:ahead|forward|forwards|aage|further)", r"(?:back|backward|backwards|behind|peeche|piche|pichhe)"
IN_IT = rf"(?: (?:in|of|on|into) {IT})?"
MOVED = rf"(?: (?:{KARO}|jao|chalo|badhao|badha do|le jao|le chalo|bhagao|bhaga do))?"
WHOLE_START = rf"(?:the )?(?:very )?(?:start|beginning|starting|shuru)"
SEEK_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("seek {}", rf"(?:go|skip|jump|move|seek|forward|fast forward|rewind|start|play|continue|take|put|bring|set|run)(?: {IT}| mein)?(?: (?:ahead|forward|back|directly|straight|again))? (?:to|at|from|on|till|until)(?: the)? {TIME}(?: (?:mark|point|onwards))?{IN_IT}"),
    ("seek {}", rf"(?:{IT} (?:ko )?)?{TIME}(?: (?:mark|wala|wale))? (?:par|se|mein|tak)(?: {IT})? (?:jao|chalo|{KARO}|le jao|le chalo|{BAJAO}|play|start {KARO}|shuru {KARO}|chalu {KARO})"),
    ("seek {}", rf"skip (?:the )?(?:first|starting) {TIME}{IN_IT}"),
    ("seek +{}", rf"(?:skip|forward|fast forward)(?: {IT})?(?: {AHEAD})?(?: (?:by|for))?(?: the)?(?: next)? {TIME}(?: {AHEAD})?{IN_IT}"),
    ("seek +{}", rf"(?:go|jump|move|seek|take|bring)(?: {IT})? {AHEAD}(?: (?:by|for))? {TIME}{IN_IT}|(?:(?:go|jump|move|take)(?: {IT})? )?(?:{IT} (?:ko )?)?{TIME} {AHEAD}{MOVED}{IN_IT}|(?:{IT} (?:ko )?)?{TIME} (?:skip|forward) {KARO}"),
    ("seek -{}", rf"(?:rewind(?: {IT})?|(?:go|skip|jump|move|seek|take|bring)(?: {IT})? {BACK})(?: (?:by|for))?(?: the last)? {TIME}{IN_IT}|(?:(?:go|jump|move|skip|take)(?: {IT})? )?(?:{IT} (?:ko )?)?{TIME} {BACK}{MOVED}{IN_IT}|(?:{IT} (?:ko )?)?{TIME} rewind {KARO}"),
    ("seek +10", rf"(?:fast )?forward(?: {IT})?(?: {KARO})?{BIT}|(?:skip|move|jump) (?:{IT} )?{AHEAD}{BIT}{IN_IT}|{SOME}(?:{IT} (?:ko )?)?{SOME}(?:aage|forward) (?:{KARO}|badhao|badha do|bhagao|bhaga do|le jao)"),
    ("seek -10", rf"rewind(?: {IT})?(?: {KARO})?{BIT}|(?:skip|move|jump) (?:{IT} )?{BACK}{BIT}{IN_IT}|go back(?: (?:a )?(?:bit|little|little bit)){IN_IT}|{SOME}(?:{IT} (?:ko )?)?{SOME}(?:peeche|piche|pichhe) (?:{KARO}|le jao)"),
    ("seek 0", rf"start over|restart {THING}|start {IT} (?:over|again )?(?:over|from {WHOLE_START})(?: again)?|play (?:{IT} )?(?:again )?from {WHOLE_START}(?: again)?|from {WHOLE_START}|(?:go|skip|jump)(?: back)? to {WHOLE_START}(?: of {IT})?"
               rf"|(?:{IT} (?:ko )?)?(?:phir se |wapas )?(?:shuru|starting|beginning) se (?:{BAJAO}|play|(?:start|play|chalu|shuru) {KARO})"),
    ("shuffle off", rf"(?:turn|switch) off (?:the )?shuffle|(?:turn |switch )?(?:the )?shuffle off|(?:stop|disable|no) shuff(?:le|ling)|shuffle (?:band|off) {KARO}"),
    ("shuffle on", rf"(?:(?:turn|switch|put) on |enable |start )?(?:the )?shuffle(?: mode)?(?: on)?|(?:turn |switch |put )(?:the )?shuffle on|shuffle (?:{IT}|{KARO}|play|{MY}(?:songs|music|playlist))|shuffle (?:on|chalu) {KARO}|(?:play|put) (?:{IT}|{MY}(?:playlist|album)) on shuffle"),
    ("repeat off", rf"(?:turn|switch) off (?:the )?(?:repeat|loop)|(?:turn |switch )?(?:the )?(?:repeat|loop) off|(?:stop|disable|no) (?:repeat|repeating|loop|looping)(?: {IT})?|(?:repeat|loop) (?:band|off) {KARO}"),
    ("repeat one", rf"(?:keep )?(?:repeat|loop|repeating|looping) (?:{THING}|(?:this|the) one)|loop {THAT}|(?:put|play|keep) {IT} (?:on|in) (?:a )?(?:repeat|loop)|(?:iss? )?{THING} (?:ko )?(?:repeat|loop) (?:{KARO}|(?:par|mein) (?:{BAJAO}|{KARO}|dalo|daal do))|(?:keep )?playing {THING} again and again"),
    ("repeat on", rf"(?:turn|switch|put) on (?:the )?(?:repeat|loop)|(?:turn |switch )(?:the )?(?:repeat|loop) on|(?:repeat|loop) on|(?:repeat|loop) (?:on|chalu) {KARO}|repeat (?:all|{MY}(?:playlist|album))"),
]]


def player_extra(said):
    """ "go to 1 hour 20 minutes", "skip 30 seconds", "shuffle": one more order for the player, or None."""
    for what, pattern in SEEK_RULES:
        if pattern.fullmatch(said):
            return what.format(seconds(said))
    return None


PAGE_NAME = r"(?:(?:the|this|that|my|current|web|ye|iss) )*(?:page|webpage|screen|website|site|tab|feed|list|comments?|results?|chat)"
ON_THE_PAGE = rf"(?: (?:on|in|of) (?:{PAGE_NAME}|{THAT}))?"
DOWN, UP = r"(?:down|downwards?|neeche|niche|nichey)", r"(?:up|upwards?|upar|uper|oopar)"
MUCH = r"(?:(?: (?:a|an|the|thoda|zara|little|bit|slightly|more|again|further|lot|bahut|zyada|aur|one|once|twice|page|pages|times?|fast|quickly|please|two|three|four|five|six|\d))*)"
LESS = r"(?:(?:(?:thoda|zara|aur|bahut|zyada|a bit|a little|sa) )*)"
SCROLL = r"(?:scroll|scrolling|swipe|scrawl|scrol|scrool|stroll)"  # how Whisper writes it when it is not clear
TOP, BOTTOM = r"(?:very )?(?:top|start|beginning)", r"(?:very )?(?:bottom|end)"
LAST_TAB = r"(?:tab|page)"
AD = r"(?:(?:the|this|that|these|ye) )?(?:ads?|add|adds|advert|adverts|advertisements?|advertising)"
CC = r"(?:(?:the|english|hindi) )*(?:subtitles?|sub titles?|captions?|closed captions?|cc)"
SHORT = r"(?:short|shorts|shot|reel)"
WHICH = r"(?:(?:the|a|this) )?"
PAGE_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("top", rf"(?:{SCROLL}|go|jump|move|take mein)(?: back)?(?: all the way)?(?: {UP})?(?: back)? to (?:the )?{TOP}(?: of {PAGE_NAME})|{SCROLL}(?: back)?(?: all the way)?(?: {UP})?(?: to)? (?:the )?{TOP}|(?:go|jump|move|take mein)(?: back)?(?: all the way)?(?: {UP})? to (?:the )?(?:very )?top|{SCROLL} all the way {UP}"
            rf"|(?:page (?:ke )?sabse|page ke|sabse) {UP}(?: (?:jao|chalo|{KARO}|{SCROLL} {KARO}))"),
    ("bottom", rf"(?:{SCROLL}|go|jump|move|take mein)(?: back)?(?: all the way)?(?: {DOWN})? to (?:the )?{BOTTOM}(?: of {PAGE_NAME})|{SCROLL}(?: all the way)?(?: {DOWN})?(?: to)? (?:the )?{BOTTOM}|(?:go|jump|move|take mein)(?: all the way)?(?: {DOWN})? to (?:the )?(?:very )?bottom|{SCROLL} all the way {DOWN}"
               rf"|(?:page (?:ke )?sabse|page ke|sabse) (?:{DOWN}|end mein|last mein)(?: (?:jao|chalo|{KARO}|{SCROLL} {KARO}))"),
    ("up", rf"(?:keep )?{SCROLL}(?: {PAGE_NAME}| it)?(?: back)? {UP}{MUCH}{ON_THE_PAGE}|page up|{SCROLL} back|(?:page (?:ko )?)?{LESS}{UP} (?:{SCROLL} {KARO}|jao)|{SCROLL} {KARO} {UP}|page (?:ko )?{LESS}{UP} {KARO}|{LESS}{UP} {KARO} page"),
    ("down", rf"(?:keep )?{SCROLL}(?: {PAGE_NAME}| it)?(?: {DOWN})?{MUCH}{ON_THE_PAGE}|page down|{SCROLL} (?:karo|kar do|karte raho)|(?:page (?:ko )?)?{LESS}{DOWN} (?:{SCROLL} {KARO}|jao)|{SCROLL} {KARO} {DOWN}|page (?:ko )?{LESS}(?:{DOWN} |{SCROLL} ){KARO}|{LESS}{DOWN} {KARO} page|{LESS}{SCROLL} {KARO}"),
    ("refresh", rf"(?:refresh|reload)(?: (?:{PAGE_NAME}|{THAT}|everything))?(?: again)?|{PAGE_NAME} (?:ko )?(?:refresh|reload) {KARO}|(?:refresh|reload) {KARO}"),
    ("back", rf"(?:go |take mein )?back|page back|(?:go )?back to the page before|go back(?: (?:one|a))? page|(?:go |take mein )?(?:back )?to (?:the )?(?:previous|last) (?:page|screen)|(?:previous|pichla) page(?: par jao)?|{BACK} jao|wapas jao|back (?:jao|{KARO})"),
    ("forward", r"go forward(?: (?:one|a) page)?|(?:one )?page forward"),
    ("next tab", rf"(?:(?:go|switch|move|change) to |open |show(?: mein)? )?(?:the |my )?(?:next|other|agli|dusra|dusre|doosre) tab(?: (?:par jao|{KHOLO}|dikhao))?|(?:change|switch)(?: the)? tabs?|tab (?:change {KARO}|badlo|badlo do)"),
    ("previous tab", rf"(?:(?:go|switch|move|change)(?: back)? to |open |show(?: mein)? )?(?:the |my )?(?:previous|pichla) tab(?: (?:par jao|{KHOLO}|dikhao))?"),
    ("tab {}", rf"(?:(?:go|switch|move|change) to |open |show(?: mein)? )(?:the |my )?(?P<nth>first|second|third|fourth|fifth|last) tab|(?:(?:go|switch|move) to |open )?tab(?: number)? (?P<nr>\d|one|two|three|four|five)(?: (?:par jao|{KHOLO}))?|(?P<nth2>pehla|teesra|chautha|aakhri) tab (?:par jao|{KHOLO})"),
    ("reopen tab", rf"(?:re ?open|restore|bring back)(?: (?:the|my|that|last|closed|previous))* tab(?: (?:again|i (?:just )?closed|that i (?:just )?closed))?|open (?:the |my )?(?:last )?closed tab(?: again)?|open the tab (?:that )?i (?:just )?closed|undo close tab|band (?:kiya hua|wala) tab (?:wapas )?{KHOLO}"),
    ("zoom in", rf"(?:the |this )?(?:text|writing|font|letters?|words) (?:is|are|looks?) (?:too |very |so )?(?:small|tiny|little)|i (?:cant|cannot|can not) read (?:this|it|that)|zoom in{MUCH}{ON_THE_PAGE}|{LESS}zoom(?: in)? {KARO}|make {MY}(?:text|page|letters|words|font|writing) (?:big|bigger|larger){BIT}|(?:text|letters|font|page) (?:ko )?bada {KARO}"),
    ("zoom out", rf"zoom out{MUCH}{ON_THE_PAGE}|{LESS}zoom out {KARO}|make {MY}(?:text|page|letters|words|font|writing) (?:small|smaller){BIT}|(?:text|letters|font|page) (?:ko )?chota {KARO}"),
    ("zoom normal", rf"(?:reset|normal|remove) (?:the )?zoom|zoom (?:back )?to (?:normal|100(?: percent)?)|zoom (?:normal|reset|hundred|100)(?: {KARO})?|(?:set |put )(?:the )?zoom to (?:normal|100(?: percent)?)"),
    ("skip ad", rf"(?:skip|close|remove|cut) {AD}|{AD} (?:ko )?(?:skip {KARO}|hatao|hata do|band {KARO})"),
    ("subtitles on", rf"(?:(?:turn|switch|put) on|enable|show(?: mein)?|start|add|give mein) {CC}|(?:turn |switch |put )?{CC} on|{CC} (?:(?:on|chalu|start) {KARO}|lagao|laga do|dikhao)"),
    ("subtitles off", rf"(?:(?:turn|switch) off|disable|hide|stop|remove|close) {CC}|(?:turn |switch )?{CC} off|{CC} (?:(?:off|band) {KARO}|hatao|hata do)"),
    ("next short", rf"(?:(?:play|show(?: mein)?|go to|open|skip to) )?{WHICH}(?:next|agli|dusra|dusre) {SHORT}(?: (?:{BAJAO}|dikhao))?|skip (?:the |this ){SHORT}|{SHORT} (?:change {KARO}|badlo)"),
    ("previous short", rf"(?:(?:play|show(?: mein)?|go(?: back)? to|open) )?{WHICH}(?:previous|last|pichla) {SHORT}(?: (?:{BAJAO}|dikhao))?"),
]]

# The speed of a video. "1.5x" arrives here as "1 5x".
FILM = r"(?:(?:the|this|my|it|that) )?(?:video|movie|clip|lecture|playback|it|this|that)(?: (?:ka|ki|ke|ko))?"
SPEEDS = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("faster", rf"(?:play|make|run|watch|put) {FILM} (?:(?:a )?(?:bit|little|lot|little bit) )?(?:faster|quicker|fast)|speed {FILM} up(?: a (?:bit|little))?|speed up(?: {FILM})?|(?:increase|raise) (?:the )?(?:{FILM} )?speed|{FILM} (?:thoda |zara )?(?:(?:tez|fast) (?:chalao|chala do)|fast {KARO})|(?:{FILM} )?speed (?:thodi |zara )?(?:badhao|badha do|increase {KARO})|{FILM} is (?:too|so|very) slow"),
    ("slower", rf"(?:play|make|run|watch|put) {FILM} (?:(?:a )?(?:bit|little|lot|little bit) )?(?:slower|slow)|slow {FILM} down(?: a (?:bit|little))?|slow down(?: {FILM})?|(?:decrease|reduce|lower) (?:the )?(?:{FILM} )?speed|{FILM} (?:thoda |zara )?(?:(?:dheere|dheemi|slow) (?:chalao|chala do)|slow {KARO})|(?:{FILM} )?speed (?:thodi |zara )?(?:kam {KARO}|ghatao|ghata do)|{FILM} is (?:too|so|very) fast"),
    ("normal speed", rf"(?:(?:play|put|set|make|bring|turn|go|run)(?: {FILM})? )?(?:back )?(?:at |to |on )?(?:the )?(?:normal|regular|original|usual) speed(?: {KARO}| par {KARO}| par chalao)?|(?:reset|normalise|normalize) (?:the )?speed|speed (?:normal|reset)(?: {KARO})?"),
    ("speed 2", rf"(?:(?:play|run|watch|put|set)(?: {FILM})? )?(?:at |on |to )?(?:double|twice the) speed|double (?:the )?speed"), ("speed 0.5", rf"(?:(?:play|run|watch|put|set)(?: {FILM})? )?(?:at |on |to )?half (?:the )?speed"),
    ("speed {}", rf"(?:(?:play|run|watch|put|set|change|make)(?: {FILM})? )?(?:at |on |to )?(?:the )?(?:{FILM} )?(?:(?:playback )?speed (?:ko )?(?:to |at |of )?(?P<a>[0-2])(?: (?P<b>\d\d?))? ?(?:x|times)?(?: (?:par )?{KARO})?|(?P<a2>[0-2])(?: (?P<b2>\d\d?))? ?(?:x|times)(?: speed)?(?: par chalao| {KARO})?|(?P<a3>[0-2]) (?P<b3>\d\d?) speed)"),
]]


def speed(said):
    """ "faster", "slower", "normal speed" or "speed 1.5", or None."""
    for what, pattern in SPEEDS:
        if m := pattern.fullmatch(re.sub(r"(?<=\d)x\b", " x", said)):
            if "{}" not in what:
                return what
            d = m.groupdict(); a, b = next(((d["a" + k], d["b" + k]) for k in ("", "2", "3") if d["a" + k]))
            return None if a == "0" and not b else what.format(a + (f".{b}" if b else ""))
    return None


YOUTUBE_PAGES = [(page, re.compile(rf"(?:(?:{OPEN}|go(?: back)? to|go(?= home)|back to|take mein(?: back)? to|switch to|show(?: mein)?|play|watch|visit|bring up) )?(?:(?:the|my|on|of|some|ka|ki|ke|page) )*(?:{words})(?: (?:page|feed|section|tab|videos|list|playlist))?(?: (?:on|of|in))?"
                                   rf"(?: (?:{KHOLO}|dikhao|dikha do|{BAJAO}|par jao|par chalo))?{END}")) for page, words in [
    ("home", "home|homepage|home screen"), ("shorts", "shorts|short|shots"), ("subscriptions", "subscriptions?|subscribed(?: channels)?"), ("history", "history|watch history"),
    ("later", "watch later"), ("liked", "liked")]]
# Without "YouTube" only what nothing else is called.
ONLY_YOUTUBE = re.compile(rf"(?:.* )?(?:shorts|watch later|liked videos|subscriptions|(?:my|youtube) watch history)(?: .*)?")

WINDOW = r"(?:(?:the|this|that|my|current|ye|iss) )*(?:window|app)"
EVERY = r"(?:all(?: of)?(?: (?:the|my|open))*(?: (?:windows|apps))?|everything|every window|sab(?: kuch)?(?: windows| apps)?|(?:the |my )?windows)"
WINDOW_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("desktop", rf"(?:minimi[sz]e|hide) {EVERY}|{EVERY} (?:ko )?minimi[sz]e {KARO}|(?:show(?: mein)?|(?:go|take mein)(?: back)? to|switch to) (?:the |my )?desktop|clear {MY}screen|desktop (?:dikhao|dikha do|par jao|par chalo)"),
    ("undo", rf"(?:bring back|restore|show(?: mein)?|un ?minimi[sz]e) {EVERY}(?: (?:again|back))?|bring {EVERY} back"),
    ("minimize", rf"(?:minimi[sz]e|hide|put away) (?:{WINDOW})|{WINDOW} (?:ko )?(?:minimi[sz]e|hide) {KARO}|minimi[sz]e(?: {KARO})?"),
    ("maximize", rf"(?:maximi[sz]e|enlarge) {WINDOW}|make {WINDOW} (?:big|bigger|larger|full size)|{WINDOW} (?:ko )?(?:maximi[sz]e|bada) {KARO}"),
    ("restore", rf"(?:restore|un ?minimi[sz]e|un ?maximi[sz]e) {WINDOW}|make {WINDOW} (?:small|smaller|normal)"),
]]
# With an app in the sentence, only these words may be left.
APP_WINDOW = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("minimize", rf"(?:minimi[sz]e|hide|put away)(?: {WINDOW})?|(?:ko )?(?:minimi[sz]e|hide) {KARO}"),
    ("maximize", rf"maximi[sz]e(?: {WINDOW})?|(?:ko )?maximi[sz]e {KARO}|make (?:{WINDOW} )?(?:big|bigger|larger)"),
    ("restore", rf"(?:restore|un ?minimi[sz]e|un ?maximi[sz]e)(?: {WINDOW})?"),
]]

BRIGHT = r"(?:(?:the|my|this|your|screen|display|laptop|computer|monitor|laptops|screens|ka|ki|ke) )*(?:brightness|roshni)(?: (?:of|on) (?:(?:the|my|this) )*(?:screen|display|laptop|computer|monitor))?(?: ko)?"
LIT = r"(?:(?:the|my|this|laptop) )*(?:screen|display|monitor|laptop)"
AMOUNT = rf"(?P<n>\d{{1,3}}|{'|'.join(NUMBERS)}|minimum|lowest|highest)(?: (?:percent|per cent|pratishat))?"
BY = r"(?: (?:a|bit|little|lot|more|thoda|bahut|aur|zyada|slightly|again|further))*"
LAPTOP_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("brightness {}", rf"(?:(?:set|put|turn|change|make|keep|bring|take|increase|raise|decrease|reduce|lower)(?: up| down)? )?{BRIGHT}(?: up| down)?(?: (?:should|must|has to|needs to) be)?(?: (?:to|at|on|par))?(?: the)? {AMOUNT}(?: (?:par|tak))?(?: {KARO})?|(?:full|maximum|highest|minimum|lowest|half) brightness(?: {KARO})?"),
    ("brightness {}", rf"(?:make|set) (?:(?:the|my|this) )*(?:screen|display) {AMOUNT} bright"),
    ("brightness +{}", rf"(?:increase|raise|turn up|boost) {BRIGHT} by {AMOUNT}"), ("brightness -{}", rf"(?:decrease|reduce|lower|turn down|dim) {BRIGHT} by {AMOUNT}"),
    ("brightness +", rf"(?:increase|raise|boost|(?:turn|bring|put|bump) up|up) {BRIGHT}{BY}|(?:turn|bring|put) {BRIGHT}{BY} up{BY}|make {BRIGHT}{BIT} (?:higher|more)|{BRIGHT}{BIT} (?:up|higher)|{BRIGHT} (?:is )?{TOO} (?:low|kam)(?: hai)?|(?:thoda |aur |zara )*{BRIGHT}(?: si| sa)?{BIT}(?: si| sa)? (?:badhao|badha do|(?:increase|tez|zyada|up) {KARO})"
                     rf"|(?:make {LIT}|make {THAT}|a bit|a little|make)?{BIT} ?brighter|(?:brighten|light up) {LIT}|{LIT} (?:is )?{TOO} (?:dark|dim|dull)(?: hai)?|(?:give mein )?more {BRIGHT}"),
    ("brightness -", rf"(?:decrease|reduce|lower|drop|dim|(?:turn|bring|put) down) {BRIGHT}{BY}|(?:turn|bring|put) {BRIGHT}{BY} down{BY}|make {BRIGHT}{BIT} (?:lower|less)|{BRIGHT}{BIT} (?:down|lower)|{BRIGHT} (?:is )?{TOO} (?:high|zyada|much|tez)(?: hai)?|(?:thoda |aur |zara )*{BRIGHT}{BIT} (?:kam|decrease|ghatao|down|dheemi)(?: {KARO})?"
                     rf"|(?:make {LIT}|make {THAT}|make)?{BIT} ?(?:dimmer|darker)|(?:dim|darken) {LIT}|{LIT} (?:is )?{TOO} bright(?: hai)?|less {BRIGHT}"),
    ("battery", r"(?:how (?:much|many)|kitna|kitni) (?:percent|percentage|charge|charging|battery)(?: battery)?(?: (?:is left|left|hai|bachi hai|do i have))?|(?:(?:how much|whats|what is|check|tell mein|show(?: mein)?|how is|hows) )?(?:(?:the|my|laptop|laptops|ka|ki|current) )*(?:battery|charge)(?: (?:percentage|percent|level|status|life|charge|is|left|remaining|do|i|have|now|the|laptop|in|my|there|on))*|(?:(?:laptop|computer) (?:ka |ki |mein )?)?(?:battery|charge|charging) (?:kitna|kitni|kya)(?: (?:hai|bachi|bacha|percent|hui|hua|left))*"
                r"|(?:laptop|computer) (?:mein |ka |ki )?(?:battery|charge) (?:batao|bata do)|battery (?:batao|bata do)|is (?:it|(?:the |my )?(?:laptop|computer|battery)) charging"),
    ("time", rf"(?:tell mein )?(?:whats|what is) the time(?: (?:right )?now)?|(?:(?:tell mein|do you know) )?what time (?:is it|it is)(?: (?:right )?now)?|time|(?:tell mein|show mein|check) the time|(?:abhi )?(?:kya|kitna) time (?:hua|ho raha|ho gaya)(?: hai)?|(?:abhi )?time (?:kya|kitna)(?: (?:hua|ho raha|ho gaya))?(?: hai)?(?: abhi)?|(?:abhi )?kitne baje(?: (?:hai|hain))?|abhi (?:kya|kitna) time hai|(?:time|samay) (?:batao|bata do)|the time"),
    ("date", r"(?:tell mein )?(?:whats|what is) (?:the |todays )*(?:date|day)(?: (?:today|of today|now))?|(?:what|which) (?:day|date) is (?:it|today)(?: today)?|(?:tell mein )?(?:todays|the) date|aaj (?:ki |ka )?(?:(?:kya|kaun sa|kaun si|kaunsa|kaunsi) )?(?:date|tareekh|tarikh|din)(?: (?:kya|kaun sa|kaun si|kaunsa))?(?: hai)?|(?:aaj ki )?date (?:batao|bata do)|(?:aaj )?(?:ki )?(?:date|tarikh|tareekh) kya hai"),
    ("screenshot", rf"(?:(?:take|capture|click|grab|get|make|save) )?(?:(?:a|an|the|ek|another|one|my) )*(?:screen ?shots?|screen shots?|screen capture)(?: (?:of (?:{PAGE_NAME}|{THAT}|{WINDOW}|{LIT})|lo|low|le lo|lelo|khicho|kheecho|khich do|nikalo|click {KARO}|{KARO}|for mein))?|capture {LIT}|screen (?:ka|ki) (?:photo|picture|pic) (?:lo|le lo|khicho|kheecho|khich do)"),
]]

PHOTO = r"(?:photo|picture|pic|selfie|photograph|snap|tasveer|pics|photos|pictures)"
CAMERA_RULES = [(what, re.compile(rf"(?:{pattern}){END}")) for what, pattern in [
    ("photo", rf"(?:take|click|capture|shoot) (?:(?:a|an|one|my|our|another|ek|the|quick|more) )*{PHOTO}(?: of (?:mein|us|myself|ourselves))?|(?:(?:ek|meri|mera|hamari|aur) )*{PHOTO} (?:lo|le lo|lelo|khicho|kheecho|khich do|kheech do|kheechdo|khinch do|khincho|nikalo|(?:click|capture) {KARO})"),
    ("stop", r"(?:stop|end|finish)(?: (?:the|this|video|my|camera))* recording(?: (?:the|this|video|now))*|(?:video |camera )*recording (?:ko )?(?:(?:band|stop|khatam|end) (?:karo|kar do)|roko|rok do)|stop (?:the )?video recording"),
    ("record", rf"(?:start|begin)(?: (?:the|a|my|video|camera))* recording(?: (?:a|the|my|video|mein|now))*(?: of (?:mein|us|myself))?|(?:record|take|shoot|capture) (?:(?:a|an|the|one|another|my|ek|quick) )*video(?: of (?:mein|us|myself))?|record mein|(?:(?:ek|meri|mera) )*video (?:record {KARO}|recording (?:start|chalu|shuru|on) {KARO})|(?:video |camera )*recording (?:start|chalu|shuru|on) {KARO}"),
]]


def how_much(said):
    """How far to scroll or to zoom: 0 a little, 1 as usual, 3 a lot, or the number that was said."""
    if n := next((int(w) if w.isdigit() else UNITS[w] for w in said - {"one"} if w.isdigit() or w in UNITS), 0):
        return max(1, min(9, n))
    if "twice" in said:
        return 2
    if {"lot", "bahut", "zyada", "fast", "quickly"} & said:
        return 3
    return 0 if {"little", "bit", "thoda", "slightly", "zara"} & said else 1


def quick_command(p, names):
    """The player's time, pages, windows, the laptop and the camera. None when the sentence has any other word."""
    if m := CLOCK.search(p.text):  # "1:20:30" is hours, "1:20" is minutes
        a, b, c = m.groups()
        p = Phrase(p.text[: m.start()] + (f"{a} hours {int(b)} minutes {int(c)} seconds" if c else f"{a} minutes {int(b)} seconds") + p.text[m.end() :])
    whole = p.original(0, len(p.words))[:LONGEST]
    said = " ".join(p.canon)
    found = without_app(p, names, 0, len(p.words))
    entry = found[1] if found else None
    rest = " ".join(found[0].canon) if entry else said
    usable = not entry or entry.get("whole") and not entry.get("chat") or entry["launch"]["kind"] == "browser"
    where = entry["id"] if entry else ""

    if (not entry or where in ("youtube", "brave")) and (do := speed(rest)):
        return {"action": "page", "do": do, "n": 1, "app": "", "task": whole}
    if usable and (do := player_extra(rest)):
        return {"action": "media", "do": [do], "app": where, "task": whole}
    if not entry or where in ("youtube", "brave"):
        for page, pattern in YOUTUBE_PAGES:
            if pattern.fullmatch(rest) and (where == "youtube" and rest != "watch" or not entry and ONLY_YOUTUBE.fullmatch(said)):
                return {"action": "open", "app": "youtube", "page": page}
    for what, pattern in PAGE_RULES:
        for words in dict.fromkeys((said, rest)) if usable else (said,):
            if not (m := pattern.fullmatch(words)):
                continue
            g = m.groupdict()
            if "{}" in what:
                nth = g["nth"] or g["nth2"] or g["nr"]
                what = what.format("last" if nth in ("last", "aakhri") else ORDER.get(nth) or COUNT.get(nth) or nth)
            return {"action": "page", "do": what, "n": how_much({*words.split()}) if what in ("up", "down", "zoom in", "zoom out") else 1, "app": where if words is rest else "", "task": whole}
    for what, pattern in WINDOW_RULES:
        if pattern.fullmatch(said):
            return {"action": "window", "do": what, "app": ""}
    if entry:
        for what, pattern in APP_WINDOW:
            if pattern.fullmatch(rest):
                return {"action": "window", "do": what, "app": where}
    for what, pattern in LAPTOP_RULES:
        if m := pattern.fullmatch(said):
            n = m.groupdict().get("n")
            if "{}" in what:
                n = n or said.split()[0]
                what = what.format(0 if n in ("minimum", "lowest") else min(100, int(n) if n.isdigit() else NUMBERS.get(n, 100)))
            elif what[-1] in "+-":
                what += {0: "10", 3: "40"}.get(how_much({*said.split()} - {"zyada", *(["bahut"] if what[-1] == "-" else [])}), "20")
            return {"action": "laptop", "do": what}
    if not entry or where == "camera":
        for what, pattern in CAMERA_RULES:
            if pattern.fullmatch(rest) or pattern.fullmatch(said):
                return {"action": "camera", "do": what}
    if (not entry or where == "spotify") and LYRICS_OFF.fullmatch(rest):
        return {"action": "lyrics", "app": "", "song": "", "query": "", "off": True}
    return None


LYRICS_OFF = re.compile(rf"(?:close|hide|remove|get rid of|(?:turn|switch) off|exit|stop) {MY}lyrics(?: (?:page|screen|view|window|tab))?{END}|{MY}lyrics (?:off|(?:band|close|off|hide) {KARO}|hatao|hata do){END}")


def find_command(text, names, called):
    if called or name_end(Phrase(text)):
        text = tidy(text, names)
        own = re.search(r"(?i)\b(?:write|type)\b", text)  # the words to write stay as they were said
        text, own = (text[: own.start()], text[own.start():]) if own else (text, "")
        for pattern, right in MISHEARD:
            text = pattern.sub(right, text)
        text += own
        # "Jupiter, stop the song. Jupiter, stop the song.": said twice, or heard twice. The last one counts.
        parts = re.split(r"(?<=[.?!\u0964])\s+", text.strip())
        starts = [i for i, x in enumerate(parts) if i and name_end(Phrase(x)) and without_name(x)]
        if starts and not OWN_WORDS.match(" ".join(polite(Phrase(without_name(text))).canon)):
            text = " ".join(parts[starts[-1] :])
        plain = find_once(text, names, called)
        if (not plain or plain["action"] in ("unclear", "unknown_app", "task") and not plain.get("query") or plain and KAGANA.search(plain.get("query") or "")) and (proper := hindi_ending(text)):
            again = find_once(proper, names, called)
            if again and again.get("query"):
                return again
    done = find_once(text, names, called)
    if (called or name_end(Phrase(text))) and (not done or done["action"] == "unclear" or done["action"] == "task" and not done.get("query")):
        p = Phrase(without_name(text))
        twice = [i for i in range(1, len(p.words)) if p.folded[i] == p.folded[i - 1]]
        if twice and not OWN_WORDS.match(" ".join(p.canon)):  # "close close Spotify"
            once = find_once(" ".join([NAME] + [p.original(i, i + 1) for i in range(len(p.words)) if i not in twice]), names, called)
            done = once if once and once["action"] != "task" else done
    if done and done["action"] == "screen" and not done["on"]:
        c = set(Phrase(without_name(text)).canon)
        if NEVER & c and {"exit", "leave", "close", "remove", "hatao", "hata", "off", "out", "band", "minimize"} & c:
            return {"action": "no"}  # "don't exit full screen"
    if done and done["action"] == "close":
        c = Phrase(without_name(text)).canon
        if NEVER & set(c):
            return {"action": "no"}
        # All of Brave closes only when nothing else was named with it: "Brave wala ... band karo" was about something in it.
        if done["app"] == "brave" and re.search(r"\b(?:in|on|from|inside) (?:the |my )?(?:brave|browser)\b|\b(?:brave|browser) (?:wala|wali|par|mein|se|ka|ki|ke)\b", " ".join(c)):
            return {"action": "unclear", "heard": without_name(text)[:80]}
    return done


def find_once(text, names, called):
    done = find_exact(text, names, called)
    if done and (called or name_end(Phrase(text))) and done["action"] not in ("no", "stop", "write", "openwrite") and not done.get("on") is False:
        said = " ".join(polite(Phrase(without_name(text))).canon)
        if DONT.fullmatch(said) or DONT_HINDI.fullmatch(said) and (done.get("query") or "nahi").lower() in ("nahi", "nahin", "mat", "na") and done.get("app") != "whatsapp":
            if done["action"] == "task" and gist(polite(Phrase(without_name(text))), names):
                return gist(polite(Phrase(without_name(text))), names)  # "full screen mat karo"
            return {"action": "no"}  # "don't close Spotify", "gaana band mat karo"
        if done["action"] == "task" and re.search(r"(?i)\w (?:mat|nahi)$", done.get("query") or "") and (DONT_PLAY.fullmatch(said) or DONT_PLAY.fullmatch(without_name(text).lower().strip(" .,!?"))):
            return {"action": "no"}
    if not (called or name_end(Phrase(text))) or done and (done["action"] not in ("task", "unclear") or done.get("query")):
        return done
    p = polite(Phrase(without_name(text)))
    return p.words and not OWN_WORDS.match(" ".join(p.canon)) and gist(p, names) or done


def find_exact(text, names, called):
    p = Phrase(text)
    start = name_end(p)
    if not start and not called:
        # An answer to a question and a stop need no name. The listener passes them on only when one is expected.
        answer = (parse(text, names) or {}).get("action")
        return {"action": "yes" if answer == "yes" else "no", "named": False} if answer in ("yes", "no", "stop") else None
    rest = text[p.words[start][0] :] if start < len(p.words) else ""
    p = Phrase(rest)
    c = " ".join(p.canon)
    if re.fullmatch(rf"and {FULL}", c):  # "end full screen", misheard
        return {"action": "screen", "on": False, "app": ""}
    if not c or HELLO.fullmatch(c):
        return {"action": "called"}
    if HALT.fullmatch(c):
        return {"action": "no"}
    if CLOSE_THIS.fullmatch(" ".join(polite(p).canon)):
        return {"action": "close", "app": "front"}
    whole = p
    p = polite(p)
    if p is not whole:
        rest = p.text
        c = " ".join(p.canon)
        if HALT.fullmatch(c):  # "please stop" ends the task, never the assistant
            return {"action": "no"}
    hindi_this = re.match(r"iss? (?:gaana|song|video|tab|page|website) ", c)  # "is gaane ke lyrics" is Hindi, not a question
    if hindi_this and (done := close_inside(p, names, 0, len(p.words))):
        return done
    if done := quick_command(p, names):
        return done
    if done := online_search(p, names, 0, len(p.words)) or go_command(p, names, 0, len(p.words)):
        return done
    found = parse(rest, names)
    if found and found["action"] == "openwrite" and names.by_id[found["app"]].get("ai") and COMPOSE.match(found["text"]):
        return task_command(p, names, 0, len(p.words))
    if found and found["action"] != "unknown_app":
        told = re.match(r"(?:write|type)(?: down)? (?:play|search|open|close|watch|listen)\b", " ".join(p.canon))  # "write play Believer on Spotify": words, not a place
        return found["action"] == "write" and not told and write_in_app(p, names) or found
    lead = LEAD.match(c + " ")
    skip = min(lead.end(), len(c)) if lead else 0
    first = c[:skip].count(" ")
    if len(p.words) > first and not NOT_TASK.match(c, skip) and (done := player_command(p, names, first, len(p.words)) or screen_command(p, names, first, len(p.words))):
        return done
    if (not NOT_TASK.match(c, skip) or hindi_this) and (done := lyrics_command(p, names, first, len(p.words))):
        return done
    if not NOT_TASK.match(c, skip) and (done := pick_command(p, names, first, len(p.words))):
        return done
    if len(p.words) - first < 2 or NOT_TASK.match(c, skip) or WHICH_APP.fullmatch(c, skip):
        return found
    if done := look_up(p, names, first, len(p.words)) or close_inside(p, names, first, len(p.words)) or unclear_close(p, names, first, len(p.words)) or media_command(p, names, first, len(p.words)):
        return done
    if site := WEBSITE.fullmatch(p.original(first, len(p.words))):  # searched for, not opened by its address: that can be misheard
        return {"action": "open", "app": "brave", "query": site["a"] or site["b"] or site["c"]}
    if found or STATEMENT.match(c, skip) or (thing := OPEN_THING.fullmatch(c, skip)) and fold(thing["a"]) in NOT_APPS:  # "open the door"
        return found
    return task_command(p, names, first, len(p.words))


def parse(text, names):
    """The command in the words after the name, or None when they are not clearly a command."""
    p = Phrase(text)
    c = " ".join(p.canon)
    if not c:
        return None
    if YES.fullmatch(c) and not text.rstrip().endswith("?"):
        return {"action": "yes"}
    if NO.fullmatch(c):
        return {"action": "no"}

    lead = LEAD.match(c + " ")
    skip = min(lead.end(), len(c)) if lead else 0
    if STOP.fullmatch(c, skip):
        return {"action": "stop"}
    for name, pattern in EDITS:
        if pattern.fullmatch(c, skip):
            return {"action": "edit", "edit": name}
    for pattern in OPEN_WRITE:
        if m := pattern.fullmatch(c, skip):
            entry = find_name(p, names, *p.span(m, "name"))
            if entry and "id" in entry and entry.get("typing") and not needs_a_place(entry):
                return {"action": "openwrite", "app": entry["id"], "text": p.original(*p.span(m, "text"))[:LONGEST]}
            if entry:
                return None  # an app the assistant does not type in, or where the AI has to find the place first
    if m := WRITE_FIRST.fullmatch(c, skip):
        said = p.original(*p.span(m, "text" if m["text"] else "text2"))
        return {"action": "write", "text": said[:LONGEST]} if said and not NOT_TEXT.fullmatch(said) else None
    if m := WRITE_AS_RIGHT.fullmatch(c, skip):
        i, j = p.span(m, "text")
        first = c[:skip].count(" ")
        comma = p.text[p.words[first][1] : p.words[first + 1][0]].strip()
        if not comma and p.canon[i] not in AFTER_RIGHT:
            return {"action": "write", "text": p.original(i, j)[:LONGEST]}
    if m := WRITE_LAST.fullmatch(c, skip):
        i, j = p.span(m, "text")
        if p.folded[i] in NOT_DICTATED or p.canon[i:j] in (["kuch"], ["wo"], ["ye"]):
            return None
        return {"action": "write", "text": p.original(i, j)[:LONGEST]}
    for pattern in (CLOSE_FIRST, CLOSE_LAST):
        if m := pattern.fullmatch(c, skip):
            return close_command(p, names, *p.span(m, "name"))
    if m := OPEN_FIRST.fullmatch(c, skip):
        return open_command(p, names, *p.span(m, "name"), known_only=m["verb"].split()[0] in ("start", "launch"))
    if m := OPEN_LAST.fullmatch(c, skip):
        return open_command(p, names, *p.span(m, "name"), known_only=not m["verb"])
    return None


WEBSITE = re.compile(
    r"(?:open|launch|go to|visit) (?:the )?(?:(?P<a>[\w-]+(?:\.[\w-]+)+)|(?P<b>\w[\w -]*?) (?:web)?site)|(?P<c>[\w-]+(?:\.[\w-]+)+) (?:kholo|khol do|open karo)", re.I)
OPEN_THING = re.compile(rf"(?:{OPEN}|(?:turn|switch) (?:on|off)|close|shut) (?:(?:the|my|your|that) )?(?P<a>\w+){END}")
WHICH_APP = re.compile(rf"{CLOSE}(?: {THAT}| the (?:app|window))?|(?:{OBJECT})?(?:{CLOSE}|band) {KARO}")
NEEDS_ENGINE = re.compile(rf"(?:{OPEN} .+ (?:and|aur|then) .+|(?:calculate|work out|solve|search|find|look up|go to|play|send|message) .+)")


def needs_ai(p, names):
    """True for "open Brave and search ..." and "calculate ... in calculator": an app from the list, and something to do in it."""
    spans = [(i, i + n) for i in range(len(p.folded)) for n in (1, 2, 3) if i + n <= len(p.folded)]
    return bool(NEEDS_ENGINE.fullmatch(" ".join(p.canon))) and any("id" in (names.exact(p.folded[a:b]) or {}) for a, b in spans)


def tip(text, names):
    """Help for someone who probably meant a command. Nothing for ordinary talk."""
    p = Phrase(text)
    if start := name_end(p):
        if WHICH_APP.fullmatch(" ".join(p.canon[start:])):
            return f'Which app? For example: "{NAME}, close calculator".'
        return f'I heard my name, but no command I know. For example: "{NAME}, open Chrome".'
    for i in range(min(3, len(p.words))):  # the first words can be the name, misheard
        rest = p.original(i, len(p.words))
        found = (parse(rest, names) or {}).get("action")
        if found in ("open", "close", "openwrite", "folder") or not i and (found in ("write", "edit", "unknown_app") or needs_ai(p, names)):
            return f'Say my name first: "{NAME}, {rest}".'
        if found == "stop" and len(p.words) > 1:
            return f'To end me, say "{NAME}, stop listening".'
    return ""


def almost_yes(text):
    """True for "okay" or "yeah": meant as a yes, but people say these all the time, so they do not count as one."""
    return bool(ALMOST_YES.fullmatch(" ".join(Phrase(text).canon)))


def agrees(text):
    """True when a phrase ends in a clear yes. The words before it can be the name, misheard."""
    p = Phrase(text)
    return not text.rstrip().endswith("?") and any(YES.fullmatch(" ".join(p.canon[i:])) for i in range(min(4, len(p.canon))))


def anyone_stops(text):
    """True for a clear "stop". While the AI uses the computer, anybody may say that."""
    return bool(ANYONE_STOPS.fullmatch(" ".join(Phrase(text).canon)))


# Rough sounds, so that the same words written in two scripts or two spellings look alike.
SOUNDS = {}
for _sound, _letters in {
    "k": "kcgqxकखगघ", "s": "sjzचछजझशषस", "t": "tdटठडढतथदध", "p": "pbfvwपफबभव", "n": "nmनमणङञं", "l": "lrलरळ"
}.items():
    for _letter in _letters:
        SOUNDS[_letter] = _sound


def sounds(text):
    t = re.sub("ch|sh|c(?=[ei])", "s", re.sub("chr", "kr", fold(text)))
    return re.sub(r"(.)\1+", r"\1", "".join(SOUNDS.get(x, "") for x in t))


def alike(a, b):
    """True when two versions of a phrase could be the same speech. Measured: 0.75 or more when they were, 0.67 at most
    when the hint made Whisper write a command that nobody said."""
    from difflib import SequenceMatcher

    a, b = sounds(a), sounds(b)
    return bool(a and b) and SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.7


def load_own(path):
    """The names the person uses often, one per line (my-names.txt). Without the file: none."""
    try:
        with open(path, "rb") as f:
            start = f.read(2)
        # Notepad's "Unicode" files begin with these two bytes.
        with open(path, encoding="utf-16" if start in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace") as f:
            lines = [" ".join(x.split()) for x in f if not x.lstrip().startswith("#")]
    except OSError:
        return []
    return [x for x in dict.fromkeys(lines) if 3 < len(x) <= 40 and TOKEN.search(x)][:40]


def correct(text, own):
    """Puts in the person's own names where the words sound the same: "see them out" is "Seedhe Maut"."""
    from difflib import SequenceMatcher

    p, found = Phrase(text), []
    for name in own:
        q = Phrase(name)
        want, want_sound, n = "".join(q.folded), sounds("".join(q.folded)), len(q.words)
        if len(want_sound) < 3:
            continue  # too short to be sure
        for a in range(name_end(p), len(p.words)):
            for b in range(a + max(1, n - 1), min(len(p.words), a + n + 1) + 1):
                said = "".join(p.folded[a:b])
                own_s = re.search(r"['\u2019]s$", text[p.words[b - 1][0] : p.words[b - 1][1]])
                if own_s:
                    said = said[:-1]
                same_script = said.isascii() == want.isascii()
                letters = SequenceMatcher(None, said, want, autojunk=False).ratio() if same_script else 1.0
                sound = SequenceMatcher(None, sounds(said), want_sound, autojunk=False).ratio()
                if letters >= 0.6 and sound >= (0.85 if same_script else 0.95):
                    found.append((letters + sound, a, b, name + ("'s" if own_s else "")))
    used = set()
    for _, a, b, name in sorted(found, reverse=True):
        if used & set(range(a, b)):
            continue
        used |= set(range(a, b))
        p.words[a : b] = [(p.words[a][0], p.words[b - 1][1], name)] + [None] * (b - a - 1)
    out, at = "", 0
    for w in p.words:
        if w and len(w) == 3:
            out, at = out + text[at : w[0]] + w[2], w[1]
    return out + text[at:]


# ---- What the brain (brain.ps1) may see, and when it is asked. ----

# Messages, words to write, secrets, and whatever sends, deletes or pays: these never leave the computer this way.
PRIVATE = re.compile(
    r"\b(?:whats ?app|messages?|msgs?|sms|dms?|chats?|send|sent|reply|text|e-?mails?|mails?|gmail|write|type(?! of\b)|typing|dictate|say|saying|post|comment|share(?! price)|"
    r"pass ?words?|pass ?code|otp|pin|cvv|(?:credit|debit|atm|card) (?:card|number)|bank\w*|upi|buy|order|purchase|pay|payment|book (?:a|an|the|me|my)|delete|remove|erase|cancel|"
    r"(?:un)?subscribe|(?:un)?follow|submit|sign|log ?in|upload|transfer|donate|likh\w*|bhej\w*|bol(?:o|na|do|de)?|kharid\w*|hata\w*|mita\w*)\b"
    r"|\b(?:inform|notify|remind\w*|yaad (?:dila|kara|kar|rakh)\w*|my (?:\w+ )?(?:list|notes?)|(?:meri|mere) (?:list|notes?)|congratulate|apologi[sz]e|invite|ring|call(?! (?:it|this|that)\b)|wish (?!i\b|to\b)\w+|note|kaho|kehna|keh do|kehdo|let (?!me\b|us\b)\w+)\b"
    r"|\bping (?!pong\b|test\b|google\b|time\b)\w+|\bdrop (?:\w+ )?a line\b|\bget word to\b|\bforward (?:this|that|it|the \w+) to\b|\b(?:buzz|nudge|alert|update) (?!me\b|it\b|the\b|my\b|all\b)\w+ (?:that|about|when)\b"
    r"|\b(?:tell|ask) (?!me\b|us\b)|\bko\b.*\bbata\w*"
    r"|लिख|भेज|बोल|मैसेज|मेसेज|व्हाट्सएप|वॉट्सऐप|वाट्सएप|पासवर्ड|ओटीपी|खरीद|ख़रीद|हटा|मिटा|डिलीट|ऑर्डर|(?:^| )को .*बता", re.I)
# Words that point at something said before, or leave the choice open.
POINTS = set("same else another other others them him her similar something anything someone whatever previous earlier wahi vahi wohi usi usko uska uske uski unka unke iska iske iski "
             "isi dusra dusri dusre doosra doosri kuch koi waisa waisi aisa aisi वही उसी उसका उसके उसकी इसका इसके इसकी दूसरा दूसरी कुछ कोई वैसा ऐसा".split())
# These are in many titles ("Let It Go"), so they count only when nothing else is there.
WEAK = set("it its this that one ones these those again now current first last next old new the a an my of by in on for from to song songs video videos music please i asked said played ye yeh wo woh wala wali "
           "gaana gana ab phir se fir यह ये वो वह गाना वाला".split())


# "Play a random song by X": the brain chooses a real one, instead of a search for these words.
ANY_ONE = re.compile(r"\b(?:random|any|koi bhi|koi sa bhi)\b.*\b(?:songs?|tracks?|music|gaana|gaane|gana|gane|videos?)\b", re.I)


def without_own_name_as_singer(text):
    """ "Jupiter, play Believer by Jupiter": the name at the end calls the assistant, it is no singer. Only when something is
    to be played: words to write and messages stay as they were heard.
    "Jupiter, read my notes. Jupiter, read my notes.": once is enough; the recognizer sometimes writes a sentence twice."""
    said = text.split()
    bare = [w.strip(".,!?;:").lower() for w in said]
    for n in (2, 3):
        k = len(bare) // n
        if k > 1 and bare[0] == NAME.lower() and bare == bare[:k] * n:
            text = " ".join(said[:k])
    return re.sub(rf"^(\W*{NAME}\W+(?:please )?(?:play|put on|search|find)\b.*\w) by,? {NAME}[\s.,!?]*$", r"\1", text, flags=re.I)


def points_back(words, known=lambda words: None):
    """True for "the same", "something new by them": no name that could be looked for."""
    said = re.findall(r"[\w\u0900-\u097f]+", words.lower())
    return bool(said) and not known(words) and (bool(POINTS & set(said)) or set(said) <= WEAK)


YES_OR_NO = re.compile(r"(?:is|are|was|were|can|could|will|would|does|do|did|has|have|should) (?:it|there|this|that|they|he|she|[^ ]+(?: [^ ]+)?) (?:[^ ]+ ?)+$")  # "is it safe to eat raw eggs", also when no question mark was heard


def for_brain(command, text, called=False, known=lambda words: None):
    """(the words that the brain may see, whether it should be asked). ("", False): private, or not for the assistant."""
    p = Phrase(text)
    if not (called or name_end(p)):
        return "", False
    said = without_name(text) if name_end(p) else text
    said = said.strip(" ,.!")
    if not said or PRIVATE.search(said) or PRIVATE.search(helpers.hindi.latin(said)):
        return "", False
    if not command:
        c = " ".join(Phrase(said).canon)
        told = (NOT_TASK.match(c) or STATEMENT.match(c)) and not text.rstrip().endswith("?") and not re.search(r"(?: in| by| of| at)? (?:what|which|whom|who|how (?:many|much|old|long|far|tall))(?: \w+){0,2}$", c) and not re.match(r"(?:i|my|you|your|we|our|are you|can you|could you|will you|would you)\b", c) and not re.search(r"\b(?:batao|bata do|samjhao|sunao|suna do)$", c) and not (YES_OR_NO.match(c) and (not name_end(p) or re.search(r"(?i)jupiter\s*[,.!?:;\u2026-]", text) or re.match(r"(?:are|do|were)\b|\w+ (?:it|there|this|that|they|he|she)\b", c)))  # but "Jupiter is the biggest planet"  # "I had pizza" is told to Jupiter: talk
        return ("", False) if told else (said, True)  # one word can be the answer to its question
    steps = [command, *command.get("then", [])]
    if any(helpers.private(s) or s["action"] in ("write", "openwrite", "edit", "yes", "no", "stop", "called") or str(s.get("app")).startswith("whatsapp") for s in steps):
        return "", False
    return said, any(unsure(s, known) for s in steps)


def unsure(step, known):
    """True when the fixed rules only guessed."""
    a, query = step["action"], step.get("query") or ""
    if a == "task" and not (step.get("sum") or step.get("last") or step.get("site") or step.get("app") == "calculator"):
        return not query or points_back(query, known) or bool(ANY_ONE.search(step.get("task") or "")) and not known(query)
    if a in ("open", "lyrics"):
        return points_back(step.get("song") or query, known)
    return a in ("unclear", "unknown_app")


import helpers  # noqa: E402  it uses the names above
import message  # noqa: E402
