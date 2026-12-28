"""Hindi in its own letters, as the rules read it: "मुझे बुखार है" is "mujhe bukhar hai". Whisper writes real spoken Hindi this way.

latin(text) uses the word list below, and library.roman() for all other words."""

import re
import unicodedata

import grammar as g
import library

HINDI = re.compile("[\u0900-\u097f]")
WORDS = """
hai:है,हे hain:हैं tha:था thi:थी the:थे ka:का ki:की,कि ke:के ko:को se:से ne:ने mein:में,मे,मेँ par:पर pe:पे bhi:भी aur:और,ओर ye:ये,यह wo:वो,वह woh:वोह
main:मैं,मै mujhe:मुझे mujhse:मुझसे mujhko:मुझको mera:मेरा meri:मेरी mere:मेरे maine:मैंने,मैने hum:हम humne:हमने hamara:हमारा hamari:हमारी hamare:हमारे tum:तुम tumhe:तुम्हें aap:आप usne:उसने unhone:उन्होंने uski:उसकी uska:उसका uske:उसके
nahi:नहीं,नही,नहि mat:मत haan:हाँ,हां na:ना ho:हो hoon:हूँ,हूं,हु,हुं hua:हुआ hui:हुई hue:हुए raha:रहा rahi:रही rahe:रहे gaya:गया gayi:गई,गयी gaye:गए,गये diya:दिया liya:लिया li:ली di:दी kiya:किया tha:था
karo:करो kar:कर do:दो dena:देना lo:लो le:ले karna:करना karte:करते karta:करता karti:करती karein:करें lagao:लगाओ,लगाव laga:लगा chalao:चलाओ,चलाव chala:चला bajao:बजाओ baja:बजा sunao:सुनाओ suna:सुना dikhao:दिखाओ,दिखाव dikha:दिखा batao:बताओ,बताव bata:बता
kholo:खोलो khol:खोल band:बंद,बन्द roko:रोको rok:रोक badhao:बढ़ाओ,बढाओ badha:बढ़ा,बढा hatao:हटाओ hata:हटा likho:लिखो likh:लिख bhejo:भेजो bhej:भेज bolo:बोलो bol:बोल kaho:कहो dhundo:ढूंढो,ढूँढो,ढूंडो daalo:डालो daal:डाल jodo:जोड़ो jao:जाओ aao:आओ chalo:चलो suno:सुनो dekho:देखो uthana:उठाना utha:उठा jaga:जगा jagana:जगाना samjhao:समझाओ hasao:हँसाओ,हंसाओ
kya:क्या kab:कब kaun:कौन kaunsa:कौनसा kaise:कैसे kaisa:कैसा kaisi:कैसी kitna:कितना kitni:कितनी kitne:कितने kahan:कहाँ,कहां kyun:क्यों,क्यूँ kis:किस kisne:किसने sa:सा si:सी
awaaz:आवाज़,आवाज,अवाज volume:वॉल्यूम,वोल्यूम,वाल्यूम gaana:गाना gaane:गाने song:सॉन्ग video:वीडियो,विडियो agla:अगला agli:अगली dusra:दूसरा pichla:पिछला pichli:पिछली peeche:पीछे aage:आगे phir:फिर,फ़िर wapas:वापस thoda:थोड़ा,थोडा thodi:थोड़ी zyada:ज़्यादा,ज्यादा bahut:बहुत,बहत kam:कम tez:तेज़,तेज dheere:धीरे halki:हल्की zor:ज़ोर,जोर
ek:एक teen:तीन char:चार,चर paanch:पाँच,पांच chhe:छह,छः,छे saat:सात aath:आठ nau:नौ das:दस gyarah:ग्यारह barah:बारह pandrah:पंद्रह,पन्द्रह bees:बीस tees:तीस chalis:चालीस pachas:पचास saath:साठ aadha:आधा aadhe:आधे saade:साढ़े,सारहे,साढे,साढ़ी,साढी sava:सवा paune:पौने dedh:डेढ़ dhai:ढाई
second:सेकंड,सेकेंड minute:मिनट,मिनत,मिनिट ghante:घंटे,घंते,घण्टे ghanta:घंटा,घण्टा baje:बजे,बजी baj:बज bajkar:बजकर subah:सुबह,सुभा,सुबा dopahar:दोपहर shaam:शाम raat:रात aaj:आज kal:कल parso:परसों abhi:अभी ab:अब baad:बाद din:दिन hafte:हफ्ते,हफ़्ते mahine:महीने saal:साल
yaad:याद dila:दिला dilana:दिलाना,दुलाना timer:टाइमर,टाईमर,टायमर alarm:अलार्म,अलाम reminder:रिमाइंडर list:लिस्ट,लिस्त note:नोट screenshot:स्क्रीनशॉट screen:स्क्रीन brightness:ब्राइटनेस,ब्राईटनेस battery:बैटरी,बैट्री charge:चार्ज time:टाइम,टाईम samay:समय tareekh:तारीख,तारीख़,तारीक mausam:मौसम barish:बारिश garmi:गर्मी thand:ठंड
kaise:कैसे dhanyavaad:धन्यवाद shukriya:शुक्रिया namaste:नमस्ते bore:बोर khush:खुश thak:थक accha:अच्छा,अच्चा acche:अच्छे yaar:यार bhai:भाई joke:जोक sab:सब kuch:कुछ sirf:सिर्फ,सिर्फ़ wala:वाला wali:वाली wale:वाले liye:लिए,लिये baare:बारे matlab:मतलब
papa:पापा maa:माँ,मां mummy:मम्मी mom:मॉम dad:डैड bhaiya:भैया behen:बहन,बहिन didi:दीदी biwi:बीवी pati:पति beta:बेटा beti:बेटी dada:दादा dadi:दादी nana:नाना nani:नानी chacha:चाचा dost:दोस्त boss:बॉस
bukhar:बुखार,बुख़ार dard:दर्द doctor:डॉक्टर,डाक्टर hospital:हॉस्पिटल,अस्पताल operation:ऑपरेशन surgery:सर्जरी dawai:दवाई,दवा cancer:कैंसर sugar:शुगर tabiyat:तबीयत,तबियत bimar:बीमार accident:एक्सीडेंट
salary:सैलरी,सैली,सेलरी paise:पैसे,पैसा paison:पैसों loan:लोन bank:बैंक udhaar:उधार karz:कर्ज,कर्ज़ kiraya:किराया naukri:नौकरी rupaye:रुपये,रुपए,रूपये bill:बिल emi:ईएमआई account:अकाउंट,खाता number:नंबर,नम्बर pin:पिन password:पासवर्ड otp:ओटीपी card:कार्ड address:एड्रेस,पता aadhaar:आधार
shaadi:शादी talaq:तलाक,तलाक़ breakup:ब्रेकअप girlfriend:गर्लफ्रेंड boyfriend:बॉयफ्रेंड pyaar:प्यार ghar:घर exam:एग्जाम,एग्ज़ाम,परीक्षा result:रिजल्ट,रिज़ल्ट fail:फेल,फ़ेल police:पुलिस case:केस court:कोर्ट naam:नाम asli:असली raaz:राज़,राज
bye:बाय laptop:लैपटॉप,लेपटॉप,लैपटाप computer:कंप्यूटर,कम्प्यूटर lock:लॉक wifi:वाईफाई,वाइफाइ,वाईफ़ाई,वाय-फाय bluetooth:ब्लूटूथ window:विंडो,विन्डो windows:विंडोज़,विंडोज tab:टैब page:पेज folder:फोल्डर,फ़ोल्डर file:फाइल,फ़ाइल screenshot:स्क्रीनशाट chhoti:छोटी chhota:छोटा bada:बड़ा badi:बड़ी samay:समय bye:बायबाय doodh:दूध ande:अंडे bread:ब्रेड cheeni:चीनी chai:चाय paani:पानी chawal:चावल sabzi:सब्ज़ी,सब्जी
message:मैसेज,मेसेज whatsapp:व्हाट्सएप,वॉट्सऐप,वाट्सएप,व्हाट्सऐप youtube:यूट्यूब spotify:स्पॉटिफाई,स्पॉटिफाय,स्पोटिफाई brave:ब्रेव notepad:नोटपैड google:गूगल,गूगुल
"""
# Simple orders as Whisper writes them. When a noisy sentence was not clear, the sound itself is compared with these (Listener.nearest_order).
ORDERS = """
आवाज़ बढ़ाओ|आवाज़ कम करो|आवाज़ धीमी करो|आवाज़ तेज़ करो|आवाज़ थोड़ी कम करो|आवाज़ थोड़ी बढ़ाओ|आवाज़ बंद करो
volume बढ़ाओ|volume कम करो|थोड़ा तेज़ करो|थोड़ा कम करो|अगला गाना चलाओ|अगला गाना|दूसरा गाना चलाओ
अगला वीडियो चलाओ|पिछला गाना चलाओ|गाना रोको|गाना रोक दो|गाना बंद करो|वीडियो रोको|वीडियो रोक दो|वीडियो चलाओ
full screen करो|full screen हटाओ|वीडियो बड़ा करो|brightness बढ़ाओ|brightness कम करो|screenshot लो
screenshot ले लो|laptop lock करो|Wi-Fi बंद करो|Wi-Fi चालू करो|Bluetooth बंद करो|Bluetooth चालू करो|Spotify खोलो
Spotify बंद करो|Brave खोलो|Brave बंद करो|YouTube खोलो|YouTube बंद करो|notepad खोलो|notepad बंद करो
calculator खोलो|calculator बंद करो|time क्या हुआ है|कितने बजे हैं|time बताओ|आज कौन सा दिन है|आज क्या तारीख है
battery कितनी है|मौसम कैसा है|आज मौसम कैसा है|बाहर का मौसम कैसा है|कल मौसम कैसा रहेगा|मेरी list दिखाओ
list में क्या है|alarm हटा दो|alarm बंद करो|timer बंद करो|timer में कितना time बचा है|सब window छोटी करो
कैसे हो|एक joke सुनाओ|एक चुटकुला सुनाओ
""".strip().replace("\n", "|").split("|")
KNOWN, ALIKE = {}, {}  # exactly this word; and with vowels that are easily mixed up ("है" and "हे")
for item in WORDS.split():
    lat, ds = item.split(":")
    for d in ds.split(","):
        KNOWN.setdefault(unicodedata.normalize("NFC", d), lat)
        ALIKE.setdefault(g.fold(d), lat)


def word(w):
    return KNOWN.get(unicodedata.normalize("NFC", w)) or ALIKE.get(g.fold(w)) or library.roman(w)


def latin(text):
    """The sentence in Latin letters. What is in them already stays as it is."""
    if re.search("कम|तेज|तेज़|बंद|बढ़|बढ|धीमी|धीरे|ज़्यादा|ज्यादा", text):
        text = text.replace("आवास", "आवाज़")  # "awaaz" is often heard as "aawaas" (housing)
    text = re.sub("[\u0900-\u0963\u0966-\u097f\u200c\u200d]+", lambda m: word(m[0]), text.replace("\u0964", "."))
    text = re.sub(r"(?i)\blist me\b", "list mein", text)
    text = re.sub(r"(?i)\bkhol (?=mausam|barish|garmi|subah|shaam|raat)", "kal ", text)  # "kal" heard as "khol"
    text = re.sub(r"(?i)\bsaade, (?=\d)", "saade ", text)
    text = re.sub(r"(?i)\bsamay\b", "time", text)
    return re.sub(r"(?i)\b(brightness|volume|awaaz) (?:ko )?pad?hao\b", r"\1 badhao", text)  # "बढ़ाओ" is often heard as "पढ़ाओ"
