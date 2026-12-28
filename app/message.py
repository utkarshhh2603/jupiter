"""To whom a WhatsApp message goes, and what is in it. The words stay as they were said; the person always sees them before anything is sent."""
import re

import hindi

APP = r"(?:whats ?app|व्हाट्सएप|व्हाट्सऐप|वॉट्सऐप|वॉट्सएप|व्हाट्सप्प)"
ON = rf"(?: (?:on|in|through|via|over|using) (?:my |the )?{APP}| {APP} (?:pe|par|mein|me|per|पे|पर|में))"
SAYING = r"(?!.* (?:saying|that|ki|कि) )"  # then the words come after it, and it is not only about the chat
SAY = r"(?:[,:;-]+ ?| )(?:saying that |saying |that says |that |to say |and say |ki |कि )?"
KIND = r"(?:text message|message|msg|text|note|line|मैसेज)"
A_KIND = rf"(?:a |an |the |one |ek )?(?:quick |short |new )?(?:{APP} )?(?:{KIND}|{APP})"
SECOND = "ji|bhai|bhaiya|didi|sir|ma'am|madam|mam|uncle|aunty|aunt|chacha|mama|mami|dada|dadi|nana|nani|bro|जी|भाई|भैया|दीदी|सर|अंकल|आंटी"
# The first word, then a word that belongs to a name: with a capital ("Neha Sharma"), or "ji", "bhai", "uncle".
NOT_NAME = r"(?:I|I'm|I'll|I've|I'd|Happy|Good|Hi|Hello|Hey|Okay|Ok|Yes|No|Thanks|Thank|Congratulations|Please|The|We|Where|When|What|Why|How|Call|Come|To|That|On)\b"
WORD = r"(?:[^\s,:;]+)"
NAME = rf"(?:(?-i:my|mera|mere|meri|our) )?(?P<to>{WORD}(?: (?-i:(?!{NOT_NAME})[A-Z][\w'.]*|(?:{SECOND})\b)){{0,3}})"
LONG_NAME = rf"(?:(?:my|our|mera|mere|meri|मेरे|मेरी) )?(?P<to>{WORD}(?: {WORD}){{0,3}}?)"
BOL = r"(?:bolo|bol do|bol dena|bata do|batao|bata dena|kaho|keh do|kah do|likho|likh do|likh dena|बोलो|बोल दो|बता दो|बताओ|कहो|कह दो|लिखो|लिख दो)"
BHEJ = r"(?:bhejo|bhej do|bhej dena|bhejna|bhej|send karo|send kar do|भेजो|भेज दो|भेज देना)"
KARO = r"(?:karo|kar do|kar dena|kardo|करो|कर दो)"
T = r"(?P<text>.+)"

CALLS = [re.compile(x, re.I) for x in (
    rf"(?:make )?(?:a |an )?(?:(?:video|voice|audio) )?(?:call|ring|phone)(?: to)? {LONG_NAME}{ON}?",
    rf"{LONG_NAME} (?:ko|को)(?:{ON})? (?:(?:video|voice|वीडियो) )?(?:call|phone|कॉल|फोन) (?:{KARO}|lagao|laga do|लगाओ)")]
WAYS = CALLS + [re.compile(x, re.I) for x in (
    # only the chat
    rf"(?:search for|search|find|look for) (?!for )(?:the chat (?:with|of) )?(?:my )?{LONG_NAME}(?:'s chat)?{ON}?",
    rf"(?:open|show|show me|go to|see|read|check|read me) (?:the |my )?(?:{APP} )?(?:chat|chats|messages?|conversation) (?:with|of|from|by) (?:my )?{LONG_NAME}{ON}?",
    rf"(?:open|show|show me|go to|see|read|check|read me) (?:my |the )?(?:last|latest|new|newest|recent|unread) (?:{APP} )?(?:messages?|texts?) (?:with|of|from|by) (?:my )?{LONG_NAME}{ON}?",
    rf"(?:open|show me|show|go to|see|read me|read|check) (?!me )(?:my )?{LONG_NAME}(?:'s|’s) (?:last |latest |new |unread )?(?:{APP} )?(?:chat|messages?|conversation|texts?){ON}?",
    rf"{LONG_NAME} (?:ka|ki|ke|का|की|के) (?:{APP} )?(?:chat|message|messages|चैट|मैसेज)(?:{ON})? (?:kholo|khol do|dikhao|padho|खोलो|खोल दो|दिखाओ|पढ़ो)",
    rf"{SAYING}(?:send|drop|shoot|write) {A_KIND} to {LONG_NAME}{ON}?", rf"(?:send|drop|shoot|write) (?!a |an |the ){NAME} {A_KIND}{ON}?",
    rf"(?:message|text|reply to|reply|write to|ping|{APP}) {NAME}{ON}?",
    rf"{LONG_NAME} (?:ko|को)(?:{ON})? (?:ek )?(?:{KIND} (?:{BHEJ}|{KARO}|{BOL})|{APP} {KARO}|{KIND})",
    # with words
    rf"(?:(?:send|drop|shoot|write) )?{A_KIND}{ON}? to {NAME}{ON}?{SAY}{T}",
    rf"(?:send|drop|shoot|leave|give|write) (?!a |an |the |to ){LONG_NAME} {A_KIND}{ON}?{SAY}{T}",
    rf"let {LONG_NAME} know{ON}?{SAY}{T}",
    rf"(?:tell|inform|message|text|ping|remind|reply to|reply|write to|write|wish|{APP}) (?!a |an |the |to ){LONG_NAME}{ON}(?: ?[,:;-]+ ?| )(?:saying that |saying |that |to |ki )?{T}",
    rf"ask (?!a |an |the ){LONG_NAME}{ON} (?:to )?{T}",
    rf"(?:tell|inform|message|text|ping|remind|reply to|{APP}) (?!a |an |the ){LONG_NAME} (?:that|saying that|saying|ki) {T}",
    rf"(?:send|write|reply|reply with|say) {T} to {NAME}{ON}?",
    rf"ask {NAME} (?:to )?{T}", rf"wish {NAME} {T}",
    rf"(?:tell|inform|message|text|ping|remind|reply to|reply|write to|{APP}) {NAME}(?: ?[,:;-]+ ?| )(?:to )?{T}",
    rf"send {NAME} (?!to ){T}",
    rf"{LONG_NAME} (?:ko|को)(?:{ON})? (?:ek )?(?:{KIND} (?:{BHEJ}|{KARO}|{BOL})|{APP} {KARO}|{BOL}){SAY}{T}",
    rf"{LONG_NAME} (?:ko|को)(?:{ON})? {T} (?:{BHEJ}|{KIND} {KARO}|{BOL})",
)]
POLITE = re.compile(r"(?:(?:please|can you|could you|will you|would you|just|kindly|hey|okay|ok|zara|ab|now|quickly|and|then|aur|phir) |jupiter[,.!]? )+", re.I)
OPEN_FIRST = re.compile(rf"(?:(?:open|launch|start|go to|use) (?:my |the )?{APP}(?: app)?(?:,| and| then| to|, and)*|{APP} (?:kholo|khol do|khol kar|खोलो|खोल कर)(?:,| aur| और| phir)*|(?:on|in|using) (?:my |the )?{APP},?|{APP} (?:pe|par|mein|per|पे|पर|में),?) ", re.I)
END = re.compile(r"[\s.!।]+$")
LAST = re.compile(rf"(?:,? (?:please|for me|right now|(?:and|then|and then|aur) (?:close|exit|quit) (?:it|{APP})))+$", re.I)
NOBODY = re.compile(rf"(?:me|us|it|him|her|them|you|everyone|everybody|someone|somebody|who|a|an|the|to|my|all|all my .*|on|mujhe|usko|isko|unko|(?:.* )?{APP}|{KIND})", re.I)
NOW_YOU = ((r"^(where|when|what|why|how|who)(.*?) (?:he|she|they)(?: is| are|'s)$", r"\1\2 are you"), (r"^(?:if|whether) (?:he|she|they)(?: is| are|'s) ", "are you "),
           (r"^(?:if|whether) (?:he|she|they) (can|will|could|would|has|have) ", lambda m: ("have" if m[1] == "has" else m[1]) + " you "), (r"^(where|when|what|why|how)(.*?) (?:he|she|they) (will|can|would|could) ", r"\1\2 \3 you "))


def split(task):
    """{"to": name, "text": words} for a request about one chat, or None. No text: only the chat is meant."""
    said = END.sub("", " ".join(str(task).split()))
    for _ in range(3):
        said = POLITE.sub("", said, count=1) if POLITE.match(said) else said
        said = said[m.end():] if (m := OPEN_FIRST.match(said)) else said
    ends = said.endswith("?")
    said = END.sub("", LAST.sub("", END.sub("", said.rstrip("?"))))
    for way in WAYS:
        if not (m := way.fullmatch(said)):
            continue
        to = re.sub(r"(?:'s|’s)$", "", m["to"].strip(" ,.")).strip()
        text = (m.groupdict().get("text") or "").strip(" ,")
        if NOBODY.fullmatch(to) or len(to) < 2:
            continue
        text = re.sub(rf"{ON}$", "", " " + text, flags=re.I).strip(" ,")
        if said[:4].lower() == "ask ":
            for a, b in NOW_YOU:
                text, n = re.subn(a, b, text, count=1, flags=re.I)
                if n:
                    break
            if re.match(r"(?:where|when|what|why|how|who|which|are|is|can|will|could|would|have|do|does|did)\b", text, re.I):
                text = text.rstrip("?") + "?"
        elif said[:5].lower() in ("tell ", "let m", "infor"):
            text = re.sub(r"\b(I(?:'ll| will| can| want to| am going to|'m going to) (?:\w+ )?)(?:him|her|them)$", r"\1you", text)
        return {"to": to, **({"call": True} if way in CALLS else {}), "text": text + ("?" if ends and text and not text.endswith("?") and said[:4].lower() != "send" else "")}
    return None


# People save their parents under other names than they say.
FAMILY = [("mom", "mummy", "maa", "mumma", "mum", "mother", "mommy", "ma"), ("dad", "papa", "daddy", "father", "pitaji", "pappa", "papaji")]


def parts(step):
    """The fields for assistant.ps1: to, text, also (other names to look for), call. Only for a task in the WhatsApp app."""
    if step.get("action") != "task" or step.get("app") != "whatsapp" or not (one := split(step.get("task", ""))):
        return {}
    to = hindi.latin(one["to"]).strip()
    also = [x for family in FAMILY if to.lower().replace(" ", "") in family for x in family if x != to.lower()][:4]
    return {"to": to, "text": one["text"], **({"also": also} if also else {}), **({"call": True} if one.get("call") else {})}
