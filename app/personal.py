"""What people tell about themselves: numbers, addresses, money, health, appointments, where things are. Nothing of it goes to the AI or
into the log. Jupiter says how to keep it on this laptop. Every rule fits a whole sentence."""
import random
import re

import grammar as g

MINE = r"(?:my|our|mera|meri|mere|(?:my )?(?:mom|mum|dad|mother|father|brother|sister|wife|husband|friend)s)"
IS = r"(?: (?:is|are|was|will be|hai|hain))"
NUMBER = (r"(?:(?:phone|mobile|contact|cell|telephone|landline|account|bank account|aadhaa?r|adhar|pan|pan card|aadhaa?r card|passport|licen[cs]e|driving licen[cs]e|roll|enrol?l?ment|registration|seat|pnr|ticket|locker|"
          r"room|flat|house|car|bike|scooter|vehicle|employee|student|customer|order|policy|card|id|serial|upi|ifsc|gst) )?(?:number|no|id)|aadhaa?r|pan|pnr|upi id|number plate")
FACT = rf"(?:{NUMBER}|(?:home |house |office |postal |email |e-?mail )?address|e-?mail(?: id)?|salary|income|stipend|pocket money|bank balance|balance|blood group|locker|parking spot|height|weight)"
SECRET = r"(?:pass ?words?|pass ?codes?|pin(?: code| number)?|otp|cvv|(?:credit|debit|atm) card(?: number)?|card number|(?:security|login|lock|door|locker|verification|secret) code)"
MONEY = r"(?:rs |rupees |rupaye )?\d[\d,.]*(?: (?:rupees|rs|rupaye|bucks|dollars|lakhs?|k|thousand|hundred))?"
ILL = (r"(?:fever|cold|cough|flu|headache|migraine|stomach ?ache|toothache|back ?(?:ache|pain)|pain|infection|injury|allergy|diabetes|sugar|bp|blood pressure|asthma|thyroid|covid|dengue|malaria|typhoid|cancer|anxiety|depression|"
       r"surgery|operation|fracture|period|periods|cramps|bukhar|khansi|zukam|sardi|sar dard|sir dard|pet dard|dard)")
ILL_NOW = r"(?:sick|ill|unwell|injured|diabetic|bleeding|bimar|beemar|in (?:the )?(?:hospital|icu)|admitted(?: (?:to|in) (?:the )?hospital)?)"
THEN = r"(?: (?:(?:since|for|from|again|right|and|in|on|with|after|these|this|due|because|at|every|last|all|so|but|yesterday) .+|today|again|now|yesterday|too|also|tomorrow|tonight))?"
WHO = r"(?:i|we|my (?:\w+ )?\w+|he|she|main|mein|mujhe|(?:mere|meri) \w+(?: ko)?)"
SOON = r"(?:today|tonight|tomorrow|day after tomorrow|aaj|kal|parso|this|next|on|at|in|from|around|by|morning|evening|monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
EVENT = r"(?:appointment|meeting|interview|flight|train|bus|exam|test|viva|class|lecture|presentation|deadline|submission|checkup|check-?up|session|booking|reservation)"
THINGS = r"(?:keys?|wallet|purse|charger|passport|documents?|papers|glasses|specs|umbrella|bike|car|scooter|cycle|remote|earphones|headphones|airpods|watch|bag|card|cards|money|cash|medicines?|tablets|spare \w+)"
PAPERS = r"(?:aadhaa?r|adhar|pan|passport|driving licen[cs]e|licen[cs]e|voter id|id card|ration card|bank statement|statement|salary slip|payslip|offer letter|marksheet|mark sheet|admit card|hall ticket|certificate|insurance|policy|rent agreement|visa|birth certificate)"

KEEP = "That stays between us. If I should remember it, say: remember that, and then the same words."
NO_SECRETS = "That sounds like a secret. I did not save it or send it anywhere. Please keep it in a password manager."
URGENT = "That can be serious. Please call 112 now, or ask someone near you to help."
GET_WELL = "I am sorry to hear that. I hope it gets better soon. If it gets worse, please see a doctor."
REMIND = "Good to know. Shall I remind you? Say, for example: remind me tomorrow at 9 about the appointment."

RULES = [(answer, re.compile(p)) for answer, p in [
    (NO_SECRETS, rf"(?:.* )?{SECRET}{IS}? .*\d.*|(?:.* )?{SECRET}{IS} .+|{MINE} (?:\w+ )?{SECRET} .+|(?:the|my|your|this|a) (?:\w+ )?code is [\d ]+|(?:mera|meri) (?:\w+ )?{SECRET} .+"),
    (URGENT, rf"(?:{WHO} (?:am |is |are )?(?:having |have |has |got |feeling |feel )?(?:a |an |some |severe |bad |lot of )*(?:chest pain|heart attack|stroke|seizure)(?: .*)?|(?:i|he|she|my \w+) (?:cannot|can not|cant) breathe(?: .*)?|(?:i|he|she|my \w+) (?:am|is) bleeding(?: .*)?|(?:i|he|she|my \w+) (?:is unconscious|(?:has |have )?fainted)(?: .*)?)"),
    (GET_WELL, rf"{WHO} (?:am |is |are |was )?(?:also )?(?:having |have |has |had |got |getting |suffering from |down with |diagnosed with )(?:got )?(?:a |an |the |some |bad |very |high |mild |severe |my |slight |lot of )*(?:\w+ )?{ILL}{THEN}|{WHO} (?:am|is|are|was) (?:very |so |quite |feeling |a bit )*{ILL_NOW}(?: .*)?"
               rf"|{WHO} (?:am |is |are )?(?:taking|on) (?:my |some |the |his |her )?(?:medicines?|medication|tablets|antibiotics|insulin|pills)(?: .*)?|{WHO} (?:\w+ )?{ILL}(?: (?:hai|ho raha hai|ho rahi hai|ho gaya hai|ho gaya|tha))|{WHO} (?:\w+ )?(?:bimar|beemar) (?:hai|hoon|hu|hun|hain)|(?:.+ )?tabiyat (?:theek|thik|achi|acchi) nahi(?: hai| lag rahi)?|(?:.+ )?tabiyat kharab(?: hai| ho gayi)?|my (?:head|stomach|back|tooth|throat|leg|eyes?|neck|knee|hand|foot|ear) (?:is |are )?(?:hurts?|hurting|aching|paining)(?: .*)?"),
    (KEEP, rf"{MINE} (?!(?:favou?rite|lucky) )(?:\w+ )?{FACT}{IS} .+|{MINE} (?:\w+ )?{FACT} .*\d.*|(?:save|note|store|keep) (?:my|this) (?:\w+ )?(?:number|no|address|email) .+|i (?:earn|make|get paid) .*\d.*|i live (?:at|on) .+|(?:main|mein) .+ (?:mein|par) (?:rehta|rehti) (?:hoon|hu|hun)"),
    (KEEP, rf"(?:i|we|\w+) (?:still )?(?:owes?|owed|lent|gave|borrowed|(?:have|has|need|needs) to (?:pay|give)|spent|paid) (?:.* )?{MONEY}(?: .*)?|(?:mujhe )?\w+ ko {MONEY} dene (?:hai|hain)|\w+ (?:se|ne) (?:mujhe |mujhse )?{MONEY} (?:lene (?:hai|hain)|liye(?: hai| hain| the)?)"),
    (KEEP, rf"(?:my|the|mera|meri) (?:\w+ )?{THINGS} (?:is|are) (?:at|in|on|near|under|behind|with|inside|next to|parked) .+|(?:i|we) (?:parked|kept|left|put|hid|have (?:parked|kept|left|put)) (?!.*\?).+ (?:at|in|on|near|under|behind|inside|next to) .+|(?:i|we) (?:have )?parked (?:at|in|on|near|under|behind) .+"),
    (REMIND, rf"(?:(?:{SOON}(?: \w+)? )?(?:i|we) (?:have|have got|got)|there is|{MINE}) (?:a |an |my |the |some )?(?!(?:\w+ )?(?:question|doubt|idea|problem)\b)(?:\w+ ){{0,3}}?{EVENT}(?:{IS})?(?: .*)?\b{SOON}\b(?: .*)?|(?:{SOON}(?: \w+)? )(?:i|we) have (?:a |an |my |the )?(?:\w+ ){{0,3}}?{EVENT}(?: .*)?|(?:kal|aaj|parso) (?:mera |meri |mujhe )?(?:\w+ )*?(?:{EVENT}|ke paas jaana)(?: hai)?(?: .*)?"),
]]
# Behind the rules above: a statement about the person or the people around them stays here, unless it is clearly about something harmless.
# A list of private things was tried first (28 December 2026): 38 of 60 new sentences still went out. So the list is of harmless things.
ABOUT_ME = re.compile(r"(?:(?:but|because|today|yesterday|tomorrow|aaj|kal) )*(?:i|im|ive|we|weve|he|she|they|you can (?:reach|call)|call (?:me|mein) (?:on|at)|my|our|mine|it (?:was|is) (?:my|our)|(?:the|our) (?:meeting|rent|doctor|bank|loan|\w+ (?:number|code|keys?|password))|mom|mum|mummy|mumma|dad|daddy|papa|bhaiya|didi|nobody|no one|everyone at home|paise|ghar|main|mein|mai|mujhe|mujhko|mera|meri|mere|maine|hum|humne|humara|hamara|hamari|hamare|humari|humare|doctor|chabi|gaadi|\w+s (?:number|address|email|birthday|salary|house)|\w+ (?:ka|ki|ke) (?:number|address|email|ghar|birthday)|here is my)\b")
A_REQUEST = re.compile(r"(?:(?:i|we) (?:(?:want|need) (?!to (?:take|see|go|pay|meet|tell|hide|leave|visit)\b)|wanna|would like|wish|have a (?:question|doubt|idea|problem|request)|am (?:looking|curious|interested in|trying to (?:find|open|see|hear|watch|remember|understand))|wonder|bet you|guess (?:we|you|it)|(?:forgot|missed) (?:what|who|which|that|this)|have to (?:print|search|look|find|type|copy)|(?:accidentally )?(?:deleted|closed|opened|pressed|clicked|skipped|typed|muted|paused) (?:the|that|this|a|it)|cant (?:hear|see|find)|cannot (?:hear|see|find)|(?:do not|dont) (?:know|understand|want|like this|see|hear|need)|meant|said|(?:really |also )?(?:like|love|hate) (?:this|that|it|the|your|you)\b|think (?:you|this|it|that)|hear|see|am (?:bored|back|here|ready|done))|my \w+ (?:wants?|would like) to (?:listen|watch|hear|see|play)|mujhe .+ (?:chahiye|sunna|dekhna|batao|do)|(?:my|the|this|meri|mera) (?:\w+ )?(?:video|song|screen|laptop|volume|sound|page|tab|window|favou?rite|internet|wi ?fi|music|playlist|app|game|computer|mouse|keyboard|project|homework|essay|question|name is jupiter))\b")
TOUCHY = re.compile(r"\b(?:" + ILL + r"|flu|ill|sick|doctors?|dentist|hospital|clinic|medicines?|tablets|pills|therapy|therapist|pregnant|injured|hurts?|broke my|threw up|vomit\w*|vomiting|cough\w*|blood|tabiyat|dawai|bimar|beemar|dard|drunk|drugs|smok\w+|"
                    r"rent|loan|debt|emi|salary|bank|account|rupees|paise|udhaar|karz|insurance|tax|card|wallet|cash|fees|price i paid|"
                    r"boss|fired|resign\w*|promotion|job|quit my|girlfriend|boyfriend|wife|husband|crush|ex|broke up|divorce\w*|married|marriage|wedding|shaadi|engaged|date tonight|cheat\w*|affair|left me|"
                    r"gay|lesbian|bisexual|trans|muslim|hindu|christian|sikh|jain|atheist|caste|religion|vote[ds]?|voting|police|arrested|court|lawyer|visa|real name|full name|naam|years old|saal (?:ka|ki)|live (?:near|at)|stay (?:at|in|near)|rehta|rehti|drawer|khad[aie] (?:hai|hain)|alone|secret\w*|never told|hide|hiding|hid|bad videos|porn\w*|cry\w*|cried|bull(?:y|ied)\w*|panic|ran away|(?:my )?(?:parents|dad|mom|papa|mummy) (?:check|know|dont know|do not know)|tattoo|ghar par akel\w+|out of town|on holiday|going to \w+ (?:next|this|tomorrow|on|for|in))\b")
HARMLESS = re.compile(r"\b(?:watch\w*|listen\w*|hear|heard|(?:in|not in) (?:the|a) (?:\w+ )?mood|ads|(?:this|that|the (?:next|last|other)) (?:one|part|bit|scene)|videos?|subtitles?|hotstar|netflix|prime|instagram reels|podcasts?|lyrics|playlists?|page|tab|browser|volume|trailer|you (?:dont|do not|cant) know|eat|eating|ate|eaten|food|pizza\w*|burger\w*|dal|rice|roti|biryani|maggi|noodles|lunch|dinner|breakfast|snack\w*|cook\w*|cake|chocolate|ice cream|tea|chai|coffee|juice|(?:cold|soft) drinks?|"
                      r"movie\w*|film\w*|series|show|episode\w*|anime|cartoon\w*|song\w*|music|album\w*|singer\w*|guitar|piano|danc\w+|sing|singing|concert|book\w*|novel\w*|read|reading|story|poem\w*|"
                      r"match\w*|cricket|football|badminton|tennis|chess|game\w*|gaming|played|playing|won|scored|team|goal\w*|walk\w*|ran (?:\d|a|for)|running|gym|yoga|cycling|swim\w*|workout|exercis\w+|"
                      r"weather|rain\w*|hot|sunny|cloudy|summer|winter|monsoon|sunset|sunrise|moon|stars|sky|beach|mountain\w*|garden|plant\w*|flower\w*|dog\w*|cat|cats|puppy|kitten|bird\w*|"
                      r"stud(?:y|ied|ying)|maths?|physics|chemistry|biology|history|geography|english|homework|assignment to do|chapter\w*|learn\w*|coding|code|program\w*|python|website|(?:my|the|this) (?:laptop|computer|keyboard|mouse|internet)|"
                      r"minutes|hours|km|paint\w*|draw\w*|photo\w*|youtube|spotify|brave|colou?r|joke\w*)\b")
# The tone of the short reply. With "not" in it the news may be the other way round, so it stays neutral.
DANGER = re.compile(r"\b(?:hits|hit|beats|beat|slapped|slaps|kicked|threatens|threatened|abuses|abused|molested|touches|touched|stalking|blackmailing|blackmails|bullies|bullying) (?:me|mein|mujhe)\b|\bmujhe (?:maarta|maarti|marta|marti|maara)\b")
BAD = re.compile(r"\b(?:accident|reject\w*|cancel\w*|stolen|robbed|lost|broke|broken|left me|fired|laid off|died|dead|passed away|jail|fight\w*|fought|shouted|scolded|angry|scared|worried|fail\w*|alone|lonely|hates?|divorce\w*|hurt\w*|"
                 r"miscarriage|cry|crying|cried|mistake|confused|stuck|late|overslept|forgot|dizzy|numb|swollen|broke|notice from|police|a lot|not well|poor|cheated on|ignored|ignores|miss|missed|stressed|chori|jhagda|akel\w+|pareshan)\b")
GOOD = re.compile(r"\b(?:promot\w+|married|marriage|wedding|shaadi|engaged|pregnant|expecting|baby|bought|new (?:job|phone|car|bike|house|flat|laptop|scooter)|selected|admission|scholarship|finished|completed|quit smoking|stopped smoking|proud|lucky|"
                  r"visiting|coming (?:over|home|tomorrow|today)|going on a date|date tonight|in love|crush|got (?:the|a) (?:job|visa|raise|offer|award|prize)|better now|recovered|graduat\w+|topped|birthday|anniversary)\b")
SORRY = ["I am sorry to hear that, {name}. That stays between us.", "That does not sound easy, {name}. I hope it gets better soon.", "Oh no. I hope things turn out well, {name}."]
GLAD = ["Excellent news, {name}. It stays between us.", "I am very pleased for you, {name}.", "Splendid. I wish you all the best, {name}."]
SAFE = "I am sorry. That is not okay, and it is not your fault. If you are in danger, call 112. Please tell someone you trust."
OURS = [*SORRY, *GLAD, SAFE, "Thank you for telling me. That stays between us.", "Very good, {name}. That stays between us.", "I see. Thank you for telling me, {name}.", "Understood, {name}."]
# A question about it: what the person told Jupiter to remember.
ASKED = re.compile(rf"(?:(?:do you know |tell (?:mein|me) )?(?:what|which) (?:is|was) (?:my|our) (?!ip |mac |web |screen )(?P<a>(?:\w+ )?{FACT})|(?:when|what time) (?:is|are) (?:my|our|the) (?P<b>(?:next )?(?:\w+ )?{EVENT})|(?:mera|meri) (?P<c>(?:\w+ )?{FACT}) (?:kya|kitna|kitni) hai|(?:mera|meri) (?P<d>(?:\w+ )?{EVENT}) kab hai)(?: again| now)?")
FIND = re.compile(rf"(?:find|search(?: for)?|look(?: for)?|show(?: (?:mein|me))?|open) (?:my|mera|meri) (?P<x>(?:\w+ )?{PAPERS}(?: (?:card|copy|pdf|file|photo|scan))?)(?: (?:pdf|file|on (?:my|the|this) laptop))?|(?:mera|meri) (?P<y>(?:\w+ )?{PAPERS}(?: card)?) (?:dhundo|dhund do|kholo|khol do|dikhao|dikha do|kahan hai)")
# "My eyes hurt, make it darker": the second half is what counts.
AND_DO = re.compile(r"(?i)(?:,|\band|\bso|\bthen|\.)\s+(?:please |now |just |can you |jupiter,? )*(?:play|put on|turn|make it|make the|lower|raise|increase|decrease|open|close|start|stop|pause|skip|mute|set|show|find|search|lock|sleep the|shut|switch|remind|wake|call|send|tell|give me|help|no more|chalao|laga|band|kholo)\b")
ORDER = re.compile(r"(?:play|search|google|remind|open|close|write|type|send|message|text|tell|call|set|wake|add|put (?:the |my )?(?:volume|brightness|music|song|video|alarm|timer|brave|youtube|spotify)|turn|remember|when i say|if i say)\b")


def plain(text):
    text = re.sub(r"(?<=\d),(?=\d)", "", text)  # a code is heard as "7,788"
    t = re.sub(r"\s+", " ", re.sub(r"[?!;:\"]|\.(?!\d)|,(?!\d)", " ", text.lower().replace("\u2019", "'").replace("'", ""))).strip()
    t = re.sub(r"^(?:(?:ok|okay|so|well|hey|and|by the way|you know|actually|listen|also|jupiter) )+", "", t)
    return re.sub(r"(?: (?:jupiter|please|yaar|bhai))+$", "", t)


def personal(text):
    t = plain(text)
    if not t or len(t) > 200 or AND_DO.search(text):
        return None
    if m := FIND.fullmatch(t):
        return {"action": "file", "do": "find", "name": m["x"] or m["y"], "kind": "", "open": bool(re.search(r"^open\b|\bkhol", t))}
    if re.match(r"(?:note|write|type)\b", t):  # helpers.note() says no to secrets itself
        return None
    if re.match(r"(?:remember|yaad rakhna)\b", t):
        return {"action": "show", "kind": "talk", "text": NO_SECRETS} if RULES[0][1].fullmatch(t) else None
    if ORDER.match(t):
        return None
    if m := ASKED.fullmatch(t):
        return {"action": "note", "do": "about", "what": next(x for x in m.groups() if x)}
    if text.rstrip().endswith("?"):
        return None
    for answer, pattern in RULES:
        if pattern.fullmatch(t):
            return {"action": "show", "kind": "talk", "text": answer}
    return None


def tone(t):
    if DANGER.search(t):
        return SAFE
    if not re.search(r"\b(?:not|no|never|nahi|dont|didnt|isnt|wont|cant)\b", t.replace("not well", "")):
        for words, answers in ((BAD, SORRY), (GOOD, GLAD)):
            if words.search(t):
                return random.choice(answers)
    return random.choice(OURS[-4:])


# "You know what, my landlord ...", "to be honest I ...": the statement begins later. Not after a word that belongs to a request or a
# question ("songs for my wedding", "is my laptop ok").
OPENING = re.compile(r"(?!(?:what|who|whom|whose|when|where|why|how|which|is|are|am|was|were|do|does|did|can|could|will|would|should|shall|may|has|have|had|tell|give|make|write|read|say|ask|explain|translate|spell|define|calculate|compare|suggest|recommend|kya|kaun|kab|kahan|kaise|kitna|kitne)\b|(?:the|a|an|best|some|any|good|nice|cheap|new|old|latest|top|more|other|that|this|those) (?!(?:\w+ )?(?:thing|part|problem|truth|fact|point|issue|reason|news|day|morning|afternoon|evening|night|week|month|year)\b))"
                     r"(?:[^ ]+ ){1,7}?(?<!\bfor )(?<!\bto )(?<!\bwith )(?<!\bof )(?<!\bon )(?<!\bin )(?<!\bat )(?<!\babout )(?<!\bfrom )(?<!\bnear )(?<!\bthat )(?<!\blike )(?<!\bif )(?<!\bas )(?<!\bby )(?<!\btake )(?<!\band )"
                     r"(?=(?:i|im|ive|we|weve|my|our|he|she|they|mera|meri|mere|mujhe|main|maine|hamara|humara|hum)\b)")


# Hindi: the person or the family anywhere, and the end of a statement. A request ends with an order ("lagao", "karo").
HINDI_FAMILY = r"(?:papa|abba|abbu|ammi|maa|mummy|mumma|mom|dad|bhai|bhaiya|behen|behan|didi|biwi|pati|beta|beti|dada|dadi|nana|nani|chacha|chachi|mama|mami|bhabhi|jija|uncle|aunty|ladke|ladki|boss|padosi|dost)"
HINDI_END = r"\b(?:hai|hain|tha|thi|the|hoon|hun|gaya|gayi|gaye|diya|liya|li|kiya|hua|hui|hue|raha|rahi|rahe|aaya|aayi|aaye|mara|maara|lagta|lagti|laga|lagi|lage|paata|paati|karta|karti|a?ata|a?ati|rehta|rehti|rahta|rahti|hota|hoti|sakta|sakti|hoga|hogi|nahi)(?: (?:main|mujhe|mujhko|hai|hain|tha|thi|the|yaar|na|ab|aaj|kal|bahut|shayad))*$"
HINDI_TOUCHY = re.compile(r"\b(?:paison?|paise|tangi|karz|udhaar|kiraya|naukri|tankhwah|hospital|aspatal|bimar|beemar|bukhar|dard|operation|ilaaj|dawai|tabiyat|cancer|kidney|dil ka|heart|sugar|bp|exam|result|fail|shaadi|talaq|jhagda|rishta|police|case|adalat|maut|guzar|mar gay[aie]|zameen|ghar|sharab|sharaab|nasha|nashe|drugs|cigarette|jail|jel|police|pregnant|sagai|breakup|affair|depression|ghabrahat|raaz|secret|sharm|dar|rona|akela|akeli)\b")
HINDI_TOLD = re.compile(rf"(?=.*\b(?:mujhe|mujhse|mujhko|mujh|mera|meri|mere|maine|main|hum|humne|humse|humein|hamara|hamari|hamare|{HINDI_FAMILY} (?:ne|ko|ka|ki|ke|se|wale|log))\b).*{HINDI_END}|.*\b(?:hoon|hun|hu)(?: (?:main|yaar|na|ab|aaj))*$")
# Turned around, as in English: Hindi that asks nothing and orders nothing is told, so it stays.
HINDI_WORDS = re.compile(r"\b(?:hai|hain|tha|thi|ka|ki|ke|ko|se|ne|mein|bhi|nahi|nahin|aur|ye|yeh|wo|woh|usne|unhone|mera|meri|mere|main|maine|hum|humne|mujhe|mujhse|raha|rahi|rahe|gaya|gayi|gaye|liya|diya|kiya|kal|aaj|bahut|bohot|sab|kuch|abhi|phir|ab|wale|wali|wala|sirf|hua|hui|hoon|karte|karta|karti|apna|apni|apne)\b")
HINDI_ASKS = re.compile(r"\b(?:kya|kab|kaun|kaunsa|kaunsi|kaunse|kaise|kaisa|kaisi|kitna|kitni|kitne|kahan|kidhar|kyun|kyon|kyu|kis|kisne|kise|kiska|kiski|matlab|chahiye|sikhna|seekhna|sunna|sunni|dekhna|dekhni|padhna|khelna|jaanna|janna|karein|kijiye|dijiye|bataiye|sunaiye|batana|sunana|dikhana|samjhana|bataye|likho|pucho|poocho|puchho|bolo|karo|kholo|dhundo|khojo|dekho|rakho|gao|jupiter|play|open|search|find|show|google)\b|\b\w{2,}ao\b|\b(?:kar|bata|suna|dikha|laga|chala|baja|likh|khol|de|bana|samjha|hata) do\b|\b(?:do|lo|jao)$")
TO_BEGIN = re.compile(r"(?:(?:um|so|and|well|okay|yaar|bhai|oh|to be (?:honest|frank|fair)|honestly|frankly|seriously|basically|between (?:you and (?:me|mein)|us)|(?:the )?(?:thing|truth|fact|problem|bad news|good news) is(?: that)?|(?:oh )?(?:my )?god|fun fact|fyi|just so you know|in case you (?:wonder|did not know|care)|you (?:will not|wont) believe (?:it|this)|sach (?:bolu|bolun|kahu|kahun)(?: to)?|kya (?:batau|bataun|bolu|bolun)|pata hai|waise|arre|(?:[^ ]+ )?(?:din|dino|hafte|mahine|saal|ghante) se|by the way|confession|secret|long story short|turns out|not gonna lie|as you know|since you asked|for the record|asal mein|suno|ek baat (?:batau|bataun)|(?:last|kal) (?:night|raat)|earlier today|today|yesterday|this morning) ?)+(?=(?:i|im|ive|we|my|our|he|she|they|mera|meri|mere|mujhe|main|maine|hum|humara|hamara|hamari|hamare|papa|mummy|maa|mom|dad|bhaiya|didi|ghar)\b)")
ORDERS = re.compile(r"\b(?:message|text|tell|bolo|bol|bata|batao|bata do|send|bhejo|bhej|reply|call|mail|email|mails|delete|save|start|undo|click|ask|write|type|likho|check|book|order|add|create|make|draw|give|find|search|look|lock|get|show)\b")


# English that tells something and asks nothing, without "I" or "my": "the divorce papers came today".
TELLS = re.compile(r"(?!the (?:way|reason|time|place) (?!is\b|was\b))(?!(?:the|a|an) (?:\w+ )?\w+ that )(?!(?:the |a |an )?(?:\w+ )?(?:list|difference|meaning|definition|capital|recipe|plural|opposite|synonym|name|formula|population|price|cost|height|history|full form|wish|poem|idea|example|way|word|quote|summary)s? (?:of|for|between|to|that)\b)(?!.* (?:is|are|was|for|of|to)$)(?!the (?:most|best|least|worst|first|last|(?!(?:guest|forest|interest|request|harvest|protest|arrest|priest|chest)\b)[a-z]{2,}est) (?!.* (?:is|was|are|were|has|had)\b))(?:there (?:is|are|was|were|has|have)|(?:every(?:one|body)|no ?body|some(?:one|body)|people|(?:the |our |his |her |their |a |an |this |that |these |those )(?:[^ ]+ ){1,4}?|(?:grand(?:ma|pa|mother|father)|mother|father|sister|brother|son|daughter|uncle|aunt\w*|cousin|family|parents|neighbou?rs?) )(?: ?(?:at|in|from|of) (?:the |my |our )?[^ ]+ )? ?"
                   r"(?:is|are|was|were|has|have|had|came|went|got|gets?|took|left|lost|loses?|died|broke|hit|hits|keeps?|kept|hates?|says?|said|knows?|knew|found|stole|threw|sold|wants?|will|wont|cannot|cant|didnt|doesnt|dont|does|did|fell|falls?|feels?|felt|makes?|made|thinks?|thought|gave|gives?|tells|told|talks?|spoke|speaks?|cheats?|fights?|fought|drinks?|drank|smokes?|beats?|bit|bites?|sent|sends?|calls|spent|spends?|owes?|paid|pays?|ran|runs?|sleeps?|slept|cries|shouts?|treats?|refuses?|needs?|seems?|looks?|became|becomes?|turned|goes|comes?|saw|sees|heard|grew|lives?|works?|stopped|cannot|could|would|should|might|may|must|(?!(?:united|speed|hundred|need|seed|feed|weed|breed|naked|sacred|limited|advanced|used|red|bed|shed)\b)[a-z]{2,}ed(?! of\b)))\b")
# The same with a name in front: "Neha failed the exam". Not after a word that asks or orders: "spell wicked".
A_NAME = re.compile(r"(?!(?:play|spell|define|translate|describe|explain|compare|calculate|convert|find|name|list|show|tell|give|make|write|read|say|ask|open|close|search|google|look|watch|listen|put|turn|set|go|get|start|stop|is|are|was|were|do|does|did|can|could|will|would|should|has|have|had|what|who|whom|whose|when|where|why|how|which|suggest|recommend|summari[sz]e|solve|check|please|jupiter|most|best|any|some)\b)"
                    r"(?:cousin |uncle |aunty |auntie |bhai |didi |mr |mrs |miss )?[a-z]{3,}(?:s [a-z]+)? (?:is|was|has|had|came|went|got|gets|took|left|lost|died|broke|hit|hits|keeps|hates|stole|threw|fell|falls?|feels?|felt|makes?|made|thinks?|thought|gave|gives?|tells|told|talks?|spoke|speaks?|cheats?|fights?|fought|drinks?|drank|smokes?|beats?|bit|bites?|sent|sends?|calls|spent|spends?|owes?|paid|pays?|ran|runs?|sleeps?|slept|cries|shouts?|treats?|refuses?|needs?|seems?|looks?|became|becomes?|turned|goes|comes?|saw|sees|heard|grew|lives?|works?|stopped|cannot|could|would|should|might|may|must|(?!(?:united|speed|hundred|need|seed|feed|weed|breed|naked|sacred|limited|advanced|used|red|bed|shed)\b)[a-z]{2,}ed)\b(?! (?:of|by)\b)")
TO_US = re.compile(r" (?:me|us|himself|herself|themselves)\b")
DEVICE = re.compile(r"\b(?:screen|laptop|computer|battery|app|apps|window|windows|sound|speakers?|mic|microphone|timers?|alarms?|wi ?fi|internet|bluetooth|mouse|keyboard|file|files|folder|download\w*|link|button|cursor|text|font|letters|words|answer|voice|who|whom|what|how|which|whose|where|score|phones?|camera|calculator|jupiter|if|when|because of what)\b")


def stays(text, deep=False):
    """The last look before the AI: a statement about the person that no rule understood is answered here."""
    text = re.sub(r"(?i)^\W*(?:(?:so|and|hey|yaar|bhai|oh)\W+)?(?:(?:do )?you know what|guess what)(?:\W*[,.!?:-]\W*| (?=(?:my|our|mera|meri|mere)\b))", "", text)
    t = plain(text)
    inner = re.sub(r"^(?:(?:no|nahi|nahin|sorry|wait|oh|actually|well|so|ok|okay|i mean|i meant|i said|i was saying|matlab) )+(?=.)", "", t)  # "sorry, I meant my card ends in ..."
    if inner != t and (TOUCHY.search(inner) or re.search(r"\d|\b(?:my|our|mera|meri|mere|hamara)\b", inner)):
        t = inner
    if m := TO_BEGIN.match(t):
        t = t[m.end():]
    if deep and not ABOUT_ME.match(t) and not ORDERS.search(t) and (m := OPENING.match(t)) and (TOUCHY.search(t[m.end():]) or re.match(r"(?:my|our|mera|meri|mere|hamara|humara)\b", t[m.end():]) or re.search(r"\d", t[m.end():])):
        t = t[m.end():]
    if text.rstrip().endswith("?") or AND_DO.search(text):
        return None
    if re.search(r"\b(?:kab|kahan|kaun\w*|kitn[aei])\b", t) and not TOUCHY.search(t):
        return None  # "mujhe Goa jaana hai, kab jaana sahi rahega"
    if re.search(r"\b\w{3,}ao$", t) and HINDI_WORDS.search(t):
        return None  # "mujhe hasao"
    if deep and A_NAME.match(t) and not ORDERS.search(t) and not DEVICE.search(t) and (TOUCHY.search(t) or TO_US.search(t) or re.match(r"(?:cousin |uncle |aunty |auntie |mr |mrs |miss )?[a-z]+ (?:has |had )?(?:failed|cheated|lied|fought|slapped|kissed|proposed|quit|died|left|hurt|hates?|stole|broke|lost|tried to)\b", t)):
        return {"action": "show", "kind": "talk", "text": tone(t)}
    if deep and TELLS.match(t) and not ORDERS.search(t) and (TOUCHY.search(t) or TO_US.search(t) or re.match(r"(?:grand\w+|mother|father|sister|brother|son|daughter|uncle|aunt\w*|cousin|family|parents|neighbou?rs?|people|everyone|everybody|nobody|someone|somebody)\b", t) or not HARMLESS.search(t) and not DEVICE.search(t)):
        return {"action": "show", "kind": "talk", "text": tone(t)}
    if deep and re.match(rf"(?:mere |meri |hamare )?(?!bhai (?!ne\b|ka\b|ki\b|ko\b)|dost (?!ne\b|ka\b|ki\b|ko\b)){HINDI_FAMILY} ", t) and re.search(HINDI_END, t) and not HINDI_ASKS.search(t):
        return {"action": "show", "kind": "talk", "text": tone(t)}  # "papa video dekh rahe the": about the family, also with a harmless word in it
    if deep and len(HINDI_WORDS.findall(t)) + 2 * len(re.findall(r"\b\w+(?:ega|egi|enge|engi|unga|ungi|oonga|oongi)\b", t)) >= 2 and not HINDI_ASKS.search(t) and (TOUCHY.search(t) or not HARMLESS.search(t)):
        return {"action": "show", "kind": "talk", "text": tone(t)}
    if (ABOUT_ME.match(t) or deep and (HINDI_TOLD.match(t) or HINDI_TOUCHY.search(t) and re.search(HINDI_END, t))) and not A_REQUEST.match(t) and not re.search(r"\b(?:kya|kaise|kyun|jupiter|please|can you|tell|remind|play|open|search|find|show|turn|stop|pause|close|set|put on|switch|help|skip|volume|chalao|kholo|batao|karo|kar do)\b", t) and (re.search(r"\d{4}|\d\d years", t) or re.search(rf"\b{EVENT}\b.*\d", t) or TOUCHY.search(re.sub(r"\bcold (?:drink|coffee|water|pizza)\w*", "", t)) or not HARMLESS.search(t)) or len(re.sub(r"\D", "", t)) >= 6 and not re.match(r"(?:what|who|when|where|why|which|how|is|are|do|does|did|can|play|search|google|find|open|tell|show|add|convert|calculate|work out|multiply|divide)\b", t):
        return {"action": "show", "kind": "talk", "text": REMIND if re.search(rf"\b{EVENT}\b|\b(?:dentist|rent|doctor|fees)\b.*\b(?:tomorrow|kal|due|at \d)", t) and re.search(rf"\b{SOON}\b", t) else tone(t)}
    return None


# ---- Strict privacy ("Jupiter, strict privacy"): only a question, an order or a topic may go to the AI ----
WH = r"(?:what|whats|who|whos|whom|whose|which|when|where|wheres|why|how|hows)"
AUX = r"(?:is|are|was|were|do|does|did|can|could|will|would|should|shall|may|has|have|am)"
DO = r"(?:tell|give|show|find|open|explain|write|translate|compare|suggest|recommend|help|make|play|put|turn|set|go|get|start|stop|search|google|look|check|read|say|sing|teach|describe|define|summari[sz]e|solve|calculate|convert|list|name|count|draw|create|generate|draft|rewrite|fix|correct|change|switch|move|scroll|click|press|type|select|copy|paste|close|pause|resume|skip|mute|unmute|increase|decrease|raise|lower|bring|take|send|book|order|add|remove|delete|save|download|upload|install|update|refresh|reload|zoom|rotate|record|watch|listen|let|lets|use|try|run|call|ask|remind|wake|continue|repeat|spell|pick|choose|guess|imagine|pretend|quiz|test|motivate|cheer|entertain|surprise|inspire|recite|narrate|discuss|debate|solve|prove|plan|prepare|organi[sz]e|sort|filter|enter|submit|hide|minimi[sz]e|maximi[sz]e|split|crop|print|share|post|reply|forward|dial|text|message|keep|do|be)"
VERB = r"(?:is|are|was|were|has|have|had|does|did|do|will|would|wont|cant|cannot|dont|didnt|doesnt|isnt|wasnt|i|im|we|he|she|they|came|went|got|took|left|lost|died|broke|hit|hits|keeps?|said|says|knows?|found|stole|threw|sold|wants?|fell|feels?|felt|made|makes?|thinks?|gave|told|drinks|fights|fought|cheats?|beats|owes|paid|needs|seems|looks|comes|goes|saw|split|hurts?|(?!(?:united|speed|hundred|need|seed|feed|weed|breed|naked|sacred|limited|advanced|used|red|bed|shed|fried|baked|animated|based|related|famous|dubbed)\b)[a-z]{2,}ed)"
POLITE = re.compile(r"^(?:(?:please|can you|could you|will you|would you|just|now|then|also|and|so|ok|okay|hey|yaar|bhai|maybe|quickly|zara|jara|kindly|go ahead and|id like you to|i (?:want|need) you to|i want to|i wanna|lets) )+")
# "Failed again in chemistry", "Meera wears a wig", "feeling very low since Sunday"
SHORT_NEWS = re.compile(r"(?:(?:just|already|again|almost|still|finally) )?(?:failed|feeling|felt|feel|lost|got|had|have|missed|broke|quit|bad day|good day|no (?:money|sleep|friends|job|luck|one)|too (?:tired|sad|stressed)|so (?:tired|sad|stressed)|very (?:tired|sad|low)|not (?:feeling|sleeping|eating|well)|house number|flat (?:number|no)|room number)\b|[a-z]+ (?:and [a-z]+ )?[a-z]{2,}s (?:a|an|the|his|her|my|our|their|at|with|from|all|every|too|so|like|in|on|to)\b|.* (?:me|us|myself)$|.*\b(?:caught|scolded|slapped|touched|touches|suspended|expelled|miscarried|pending)\b")

TOPIC = re.compile(r"(?:(?:the |some )?(?:\w+ ){0,2})?(?:symptoms?|side effects?|remed(?:y|ies)|causes?|treatments?|cures?|types?|kinds?|stages?|rates?|rules|tips|steps|ways|places|flights|trains|hotels|jobs|courses|laws?|age|price|cost|average|meaning|history|ideas|names|benefits|uses|ilaaj|ilaj|matlab|fayde|nuksan|jagah|exercises|stretches|times|tricks?|recipes?)(?: \w+){0,5}$")
# "The longest river in the world", "difference between a virus and a bacteria", "a poem about rain"
KNOWLEDGE = re.compile(r"(?:(?:the|a|an|some|one|two|three|five|ten) )?(?:\w+ ){0,2}(?:difference|summary|facts|poem|story|quotes|captions?|full form|definition|synonyms?|opposite|word|capital|population|currency|plot|cast|author|list|plan|wishes|recipe|movies|books|songs|games|something|name|reviews?) (?:of|for|about|between|to|like|on|in|with)\b.*|(?:(?:the|a) )?(?:first|last|next|best|worst|most|least|top|latest|national|sabse|(?!(?:test|guest|protest|request|interest|west|rest|chest|arrest|forest|honest|harvest|nest|latest|contest|invest|manifest)\b)\w{3,}est)\b(?: \w+){1,7}$|(?:the )?weather\b.*|the (?:\w+ ){1,3}of (?!(?:my|our|his|her|their)\b)\w+.*|(?:\w+ ){1,4}for (?:beginners|kids|children|students|adults|\w{3,}ing\b.*|a (?:trek|trip|party|wedding|picnic|beginner|puppy|friend))|(?:things|places|ways|movies|books|games) to \w+.*|.+ ke (?:tareeke|tarike|liye tips|upay|nuskhe)")
INFORM = re.compile(r"(?:the )?(?:steps|ways) to (?:reset|fix|clean|update|connect|restart|install|set up)\b.*|(?:the |some )?(?:difference|distance|meaning|definition|facts|full form|advantages|disadvantages|origin|formula|(?:chemical )?symbol|slogan|outline|essay|height|population|gharelu nuskhe) (?:between|of|about|for|on)\b(?!.*\b(?:my|our|his|her|their)\b)|.+ ke liye (?:gharelu )?(?:nuskhe|upay|tips)$|(?:the )?\w{3,}est (?:movie|film|book|song|match|war|bridge|building|river|train|word) ever\b|an? (?:\w+ )?(?:slogan|outline|essay|trick) (?:for|on|about)\b")
# Only for strict privacy: "the first kiss with Rohan", "a list of debts"
SECRETS = re.compile(r"\b(?:kiss\w*|run(?:ning)? away|(?:last|first) (?:message|text|call|chat|night|fight|date|kiss)|(?:message|text|call|chat)s? (?:from|with)|debts?|alcohol|jail|breakup|pregnan\w+|tumou?rs?|cancer|date with|jhagda|rash|bruise\w*|lump|affair|kidney|kilos|dads|moms|boy from|girl from|scan|report from|warning letter|letter from|key under|with [a-z]+s (?:husband|wife))\b")
NUMBERS = re.compile(r"(?:\b(?:zero|one|two|three|four|five|six|seven|eight|nine|double|ek|do|teen|char|paanch|chhe|saat|aath|nau)\b ?){3,}|(?<!under )(?<!below )(?<!above )(?<!over )(?<!year )(?<!in )\b\d{4,}")
WORKS_WITH = re.compile(r"\b(?:videos?|songs?|music|subtitles?|page|tab|browser|volume|website|youtube|spotify|brave|chrome|brightness)\b")


def asks(text):
    """True for a question, an order or a topic ("the capital of France"). Measured: see people_strict.txt."""
    t = plain(text)
    if re.match(r"(?:can|could|will|would|do|did) (?:you|i|we) (?:believe|imagine|trust|picture|confess|know (?:that )?[a-z]+ (?:is|was|has|got|cheated|left|lost|failed)|tell you|share|keep a secret|talk about [a-z]+s)\b", t):
        return False  # "can you believe Priya cheated on Rohan?": no question for the AI
    if text.rstrip().endswith("?"):
        return True
    u = POLITE.sub("", t)
    if re.match(rf"(?:{WH}|{AUX}|{DO})\b", u) or re.match(r"(?:can|could|will|would) (?:you|i|we|a|an|the|one) (?!believe|imagine|guess|talk|share|say|confess|keep|tell you|trust|picture)\w+", t) or re.search(rf"\b{WH}(?: \w+){{0,3}}$", u) and not re.match(r"(?:i|we|he|she|they|nobody|everyone)\b", u) or A_REQUEST.match(t):
        return True
    if HINDI_ASKS.search(t) or re.search(r"\b(?:\w{2,}ao|do|dena|karo|lo|dijiye|kijiye|bata|btao|bajao|chahiye)$", t):
        return True
    ours = re.search(r"\b(?:i|im|me|my|mine|we|us|our|he|she|his|her|they|their|mera|meri|mere|mujhe|hamara|papa|mummy|mom|dad)\b", t)
    if INFORM.match(t):
        return True
    if SECRETS.search(t):
        return False
    if (TOPIC.match(t) or KNOWLEDGE.match(t) and not TOUCHY.search(t)) and not ours and not re.search(rf"\b{VERB}\b", t):
        return True
    if re.search(r"\bsabse\b|\b(?:ka|ki|ke) (?:ilaaj|ilaj|matlab|upay|tareeka|tarika|rajdhani|fayda|nuksan)$", t) and not ours and not re.search(HINDI_END, t):
        return True
    if re.search(HINDI_END, t) or re.search(r"\bagain$", t):
        return False
    if NUMBERS.search(t) or TOUCHY.search(t) or SHORT_NEWS.match(t) or re.match(r"\w+ (?:\w+ )?\w+ing (?:out|down|up|off|again|every|all|at|with|from)\b", t) or re.search(r"\b(?:baaki|baki|bacha|bachi)\b", t):
        return False
    # Without any sign of a question only a few words may go: "Romeo and Juliet summary", not "an old man stares at the girls".
    return bool(DEVICE.search(t) or WORKS_WITH.search(t)) or len(t.split()) <= 4 and len(HINDI_WORDS.findall(t)) < 2 and not re.search(rf"\b{VERB}\b", t)


# "Dadi ko thand laga", "maine kal gaana suna": told, although the last word can also mean "play it".
JUST_TOLD = re.compile(rf"(?:(?:maine|humne|usne|unhone|tumne|tune|kisi ne|sab ne|\w+ ne) .+|(?:use|usko|unko|wo|woh|tumhe|main|hum|{HINDI_FAMILY})\b(?! (?:gaana|gana|song|wala|waala|playlist|video)\b).*|(?:mujhe|humein) .*|(?:mera|meri|mere|hamara|hamari|humara|humari) (?!.*\b(?:gaana|gaane|gana|song|songs|playlist|video|favou?rite|pasand\w*|mix|album|list)\b).+) (?:laga|lagi|chala|chali|suna|suni|baja|baji|dekha|dekhi|gaya|gayi|gaye|diya|liya|kiya|tha|thi|hai|hain)")


def just_told(text):
    """What to say when this is only told, or None. "mujhe Kesariya suna" is an order: with "mujhe" only "laga" counts."""
    t = plain(text)
    if re.search(r"\b(?:gaana|gana|gaane|song|songs) (?:laga|chala|suna|baja)$", t) and not re.match(r"(?:maine|humne|usne|unhone|\w+ ne) ", t):
        return None  # "papa ka gaana laga"
    if not JUST_TOLD.fullmatch(t) or re.match(r"(?:mujhe|humein) ", t) and not re.search(r"(?:laga|lagi|gaya|gayi|hai|tha|thi)$", t) or HINDI_ASKS.search(t):
        return None
    return {"action": "show", "kind": "talk", "text": tone(t)}


KEPT = {"action": "show", "kind": "talk", "text": "I kept that on this laptop. If it was a question, please begin with: tell me."}
