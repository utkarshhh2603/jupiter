"""Conversation: when somebody talks to Jupiter and asks for nothing to be done, it only talks back. Every rule fits a whole sentence,
so "I am bored, play something" is still a task. What is not here goes to the brain (brain.ps1), which has the same rule.
{name} is the person's name, put in by assistant.ps1."""
import random
import re

import grammar as g

SO = r"(?: (?:so|very|such|getting|feeling|in a|really|too|quite|a bit|a little|just|feeling|getting|kind of|totally|bahut|bohot|thoda))*"
END = r"(?: (?:jupiter|today|now|right now|yaar|bhai|man|dude|buddy|please|again|aaj|abhi|then|these days|very much|a lot|so much))*"
I_AM = rf"(?:i am|im|i feel|i am feeling|feeling|i have been|main|mein|mai|i have been feeling){SO}"
HI = r"(?:(?:hi|hello|hey|hii|hiya|namaste|namaskar|yo|greetings|sat sri akal|salaam|good (?:afternoon|evening))(?: (?:there|again|ji|dear|friend|buddy))?)"
HOW = r"(?:how are you(?: doing| feeling)?|how r u|how is it going|how are things|how do you do|how have you been|whats up|what is up|sup|kya haal(?: hai| chaal)?(?: hai)?|kaise ho(?: tum| aap)?|tum kaise ho|aap kaise (?:ho|hain)|kaisa hai|kais[ai] (?:hai|ho) (?:tu|tum|aap)|(?:aur )?kya chal raha hai|aur (?:kya|kaisa) (?:haal|chal raha)(?: hai)?|aur sunao)"
JOKES = ["Why did the computer go to the doctor? It had a virus.", "Why do programmers like the dark? Because light attracts bugs.", "What do you call a bear with no teeth? A gummy bear.",
         "Why did the scarecrow win a prize? He was outstanding in his field.", "Why can a bicycle not stand by itself? It is two tired.", "What do you call fake spaghetti? An impasta.",
         "Why was the maths book sad? It had too many problems.", "I told my laptop I needed a break. Now it will not stop showing me beaches.", "Why did the tomato turn red? It saw the salad dressing.",
         "What did the zero say to the eight? Nice belt.", "Why do bees have sticky hair? They use honeycombs.", "Why are ghosts bad liars? You can see right through them.",
         "What is orange and sounds like a parrot? A carrot.", "Why did the coffee call the police? It got mugged."]
FACTS = ["Honey can stay good for thousands of years. Sealed jars from ancient tombs could still be eaten.", "Octopuses have three hearts, and their blood is blue.", "A day on Venus is longer than a year on Venus.",
         "Bananas are berries, but strawberries are not.", "Light from the Sun needs about 8 minutes to reach us.", "Wombats make droppings in the shape of cubes.", "The Eiffel Tower grows by some centimetres on hot days, because metal expands.",
         "Your heart beats about 100,000 times a day.", "Chess comes from an Indian game called chaturanga.", "There are more ways to shuffle 52 cards than there are atoms on Earth.",
         "Sea otters often hold hands while they sleep, so they do not drift apart.", "A cloud can weigh several hundred tonnes, and it still floats.", "Sharks were here before trees."]
MOVE = ["Start with just five minutes. Going on is easier than starting.", "Small steps every day beat one big step some day. You can do this.", "You do not need a perfect day. You need one good hour. Let us begin with it.",
        "Every expert was a beginner who did not stop. Go for it."]
HELP = ("I am really glad you told me. You do not have to go through this alone. Please talk to someone now: in India you can call Tele MANAS on 14416, free, day and night. "
        "If you are in danger, call 112. Is there someone you trust who can be with you?")

# (what, the ways to say it, the answers)
RULES = [(what, re.compile(rf"(?:{p}){END}"), a if isinstance(a, list) else [a]) for what, p, a in [
    ("help", rf"(?:i|main|mein) .*\b(?:want to die|kill(?:ing)? myself|end(?:ing)? my life|hurt(?:ing)? myself|end(?:ing)? it all|commit(?:ting)? suicide|feel like dying)\b.*|{I_AM} suicidal|i (?:do not|dont) want to (?:live|be alive)(?: anymore| any more)?|(?:main |mein )?(?:marna|mar jana) chaht[ai] (?:hoon|hu|hun|hoo)", HELP),
    ("hi", rf"{HI}(?: {HI})*", ["Hi, {name}! What can I do for you?", "Hello, {name}! Good to hear you.", "Hey, {name}! I am listening."]),
    ("how", rf"(?:{HI} )?{HOW}", ["I am doing great, {name}! How are you?", "All good here, and ready to help. How is your day going?", "Very well, thank you! And you?"]),
    ("fine", rf"(?:it|that|my day|the day) (?:is|was|went){SO} (?:fine|good|great|okay|ok|well|nice|amazing|not bad)|(?:i am|im|main|mein){SO} (?:okay|ok|well)|(?:i am|im|main|mein)?{SO} ?(?:fine|good|great|doing (?:good|great|well|fine)|all good|theek(?: hoon| hu| hun)?|badhiya|mast|not bad)(?: (?:too|also|as well|hoon|hu|hun))?(?: (?:thanks|thank you))?(?: (?:what|how|and) about you| and you)?", ["Glad to hear that!", "Nice! I am happy to hear it."]),
    ("bored", rf"{I_AM} (?:bored|bor(?:e|ed|ing) ?(?:ho (?:raha|rahi) (?:hoon|hu|hun))?)|i am bored (?:to death|out of my mind|at home)|(?:this|it|life) is(?: so)? boring|(?:bahut |bohot )?bore ho (?:raha|rahi) (?:hoon|hu|hun)|(?:there is |theres )?nothing to do|bore ho (?:raha|rahi) (?:hoon|hu|hun)|nothing to do", ["Let us change that. I can tell you a joke or a fun fact, or play something. Which one?", "Boredom is where good ideas start. Do you want a joke, a fact, or some music?"]),
    ("loss", r"(?:my|our|mera|meri|mere) (?:\w+ ){1,3}(?:died|is dead|is no more|passed away|has passed away|passed on|guzar (?:gaya|gayi|gaye)|nahi rah[aei])(?: .{1,40})?|(?:i|we) lost (?:my|our) (?:\w+ )?(?:father|mother|dad|mom|mum|brother|sister|grand\w+|friend|uncle|aunt|cousin|wife|husband|son|daughter|dog|cat|baby|nana|nani|dada|dadi)(?: .{1,40})?",
     ["I am so sorry for your loss, {name}. Please do not stay alone with this. Is there someone you can talk to?", "I am very sorry, {name}. Take all the time you need, and stay close to the people you love."]),
    ("give up", r"i (?:want to |wanna |just want to |will |am going to )?give up|i quit|i (?:cannot|can not|cant) do (?:this|it)(?: any ?more)?|(?:this|it) is (?:too|so|very) (?:hard|difficult|much)(?: for me)?|(?:mujhse|mere se) nahi ho(?:ga| raha| payega)",
     ["That sounds hard, {name}. Take a short break, then try one small step. If it is more than that, please talk to someone you trust.", "You have come this far, {name}. Rest a little, and then do just the next small thing."]),
    ("hug", r"(?:i (?:need|want) a|give (?:me|mein) a|can i (?:have|get) a) hug", ["Here is a big one from me, {name}.", "Consider yourself hugged, {name}."]),
    ("home", r"i am (?:back|home)(?: (?:from|at) (?:college|school|work|office|home|the office|the gym|my trip))?|i (?:just )?(?:came|got|reached) (?:back|home)(?: (?:from) \w+)?|main (?:ghar )?(?:aa gaya|aa gayi)(?: (?:hoon|hu|hun))?", ["Welcome back, {name}!", "Good to have you back, {name}. How was it?"]),
    ("love", r"do you (?:love|like) me|(?:kya )?(?:tum |tu )?(?:mujhse |mujhe )?pyaa?r karte ho(?: mujhse)?|i love you(?: too| so much)?|main (?:tumse|tujhse) pyaa?r karta (?:hoon|hu|hun)", ["I am a program, {name}, so I cannot love. But I am always glad to help you.", "That is sweet, {name}. I will always be here on your laptop."]),
    ("good morning hindi", r"(?:subah bakhair|suprabhat|shubh prabhat)", ["Suprabhat, {name}! Have a lovely day.", "Good morning, {name}!"]),
    ("how are you hindi", r"(?:aur )?(?:kaise|kaisi) ho (?:dost|yaar|bhai|aap|tum|jupiter)|(?:tum|aap|tu) (?:kaise|kaisi|kaisa) (?:ho|hain|hai)", ["Main theek hoon, {name}! And you?", "I am very well, {name}. How are you?"]),
    ("praise hindi", r"(?:tum|tu|aap) (?:bahut |bohot |sabse |kitne )?(?:ache|acche|achhe|acha|smart|mast|badhiya|pyare|kamaal(?: ke)?) (?:ho|hain|hai)", ["Shukriya, {name}!", "Thank you, {name}! That makes my day."]),
    ("tired hindi", r"(?:aaj |main )?(?:bahut |bohot )?thak (?:gaya|gayi)", ["Then take a break, {name}. You have earned it.", "Rest a little, {name}. Shall I play something quiet?"]),
    ("life good", r"life is (?:good|great|beautiful|amazing)|(?:zindagi) (?:achi|mast|badhiya) hai", ["I love to hear that, {name}.", "Then let us keep it that way, {name}."]),
    ("sad", rf"{I_AM} (?:sad|low|down|upset|unhappy|depressed|lonely|alone|not (?:feeling )?(?:good|okay|ok|well|happy)|terrible|bad|heartbroken|dukhi|udaas|udas)(?: (?:hoon|hu|hun))?|i (?:do not|dont) feel (?:good|well|okay)|(?:i had|today was|it was|this was) (?:a|such a|a very|a really) (?:bad|rough|terrible|hard|tough|long) (?:day|week)|i feel like crying|i (?:am|was) crying|nobody (?:likes|loves|cares about|understands) me|i (?:failed|lost|messed up)(?: (?:my|the|in my|in the) .+)?|i miss (?:my|him|her|them|home) ?.*|(?:my|our) .+ (?:died|passed away)|i broke up(?: .+)?|main (?:bahut |bohot )?(?:udaas|dukhi) (?:hoon|hu|hun)|(?:mera )?mood (?:kharab|off) hai|my mood is (?:bad|off)|(?:it (?:is|was) )?not (?:so |very |that )?(?:good|great|well)",
     ["I am sorry you feel like that, {name}. Do you want to tell me about it? Talking to a friend can help too.", "That sounds hard. I am here. Would some music or a joke help a little?"]),
    ("tired", rf"{I_AM} (?:tired|sleepy|exhausted|worn out|thak (?:gaya|gayi)(?: (?:hoon|hu|hun))?)|(?:mujhe )?neend aa rahi hai|(?:bahut |bohot )?thak (?:gaya|gayi) (?:hoon|hu|hun)|i (?:did not|didnt|could not|couldnt|can not|cant) sleep(?: (?:well|last night|at all|properly|at night))*|i am (?:so |very |really )?tired of .+|i want to sleep|i need (?:some )?(?:sleep|rest|a break)", ["Then take a break, {name}. You have earned it.", "Rest is part of the work. Drink some water and close your eyes for a bit."]),
    ("worried", rf"{I_AM} (?:nervous|anxious|worried|scared|stressed(?: out)?|tense|afraid|under (?:pressure|stress|a lot of (?:pressure|stress)))(?: (?:about|for|of) .+)?|(?:mujhe )?(?:tension|dar) (?:ho rahi|lag raha|ho raha) hai", ["Take a slow breath in, and a longer one out. One thing at a time. You can do this, {name}.", "That is normal before something important. Prepare the next small step, and leave the rest for later."]),
    ("luck", rf"(?:please )?wish me (?:good |all the best |best of )?luck(?: (?:for|with) .+)?|i have (?:a|an|my|the) (?:\w+ )?(?:exam|test|interview|match|presentation|viva|paper)(?: .+)?|(?:kal|aaj|parso) (?:mera |meri )?(?:exam|test|paper|interview|match|viva) hai", ["All the best, {name}! You are ready for this.", "Good luck, {name}! Sleep well before it, and read each question twice."]),
    ("birthday", r"(?:it is|today is|tomorrow is) my birthday|(?:aaj|kal) (?:mera )?(?:birthday|janamdin) hai", ["Happy birthday, {name}! I hope this year is a great one for you."]),
    ("happy", rf"(?:it was|today was|i had|this was) (?:a|such a|a very|a really) (?:good|great|nice|wonderful|amazing|awesome|lovely|perfect) (?:day|week|time)|{I_AM} (?:good|great|happy) mood|i got (?:a |the |an |my )?(?:new |good |great |full |first |dream )*(?:job|marks|grades|score|results?|promotion|phone|laptop|car|bike|dog|cat|puppy|internship|offer|prize|admission)(?: .+)?|{I_AM} (?:happy|excited|khush(?: (?:hoon|hu|hun))?|amazing|awesome|on top of the world|proud)|i (?:passed|cleared|won|did it|got the job|got selected)(?: (?:my|the) (?:\w+ )?(?:exams?|tests?|interview|match|game))?|my (?:exams?|tests?|interview|match|day) (?:went|was) (?:\w+ )?(?:well|good|great|amazing|awesome)", ["That is wonderful, {name}! Well done.", "Yes! That makes me happy too."]),
    ("angry", rf"{I_AM} (?:angry|annoyed|irritated|frustrated|mad|pissed(?: off)?)|(?:mujhe )?gussa aa raha hai", "I understand. Take a moment before you answer anybody. If it was me, tell me what went wrong."),
    ("hungry", r"i am (?:so |very |really )?(?:hungry|starving)|(?:mujhe )?(?:bahut |bohot )?bhook? lagi hai|what (?:should|can|shall) i (?:eat|cook|have for (?:lunch|dinner|breakfast))(?: (?:today|tonight|now))?", ["Something warm and simple, maybe dal and rice, or eggs on toast?", "Time for a break, then! Fruit and nuts are quick, and a proper meal is better."]),
    ("focus", r"i (?:can not|cannot|cant) (?:focus|concentrate|study)(?: (?:today|now|at all))?|i (?:keep|am) getting distracted|i am trying to (?:focus|study|concentrate)", ["Try 25 minutes with the phone far away, then a short break. Say \"set a timer for 25 minutes\".", "Pick one small thing and do only that for ten minutes. Starting is the hardest part."]),
    ("fight", r"i (?:had|got into) (?:a |an )?(?:big |bad )?(?:fight|argument)(?: with (?:my|a) .+)?|(?:my|a) (?:friend|brother|sister|boss|teacher) is (?:angry|mad|upset) (?:with|at) (?:me|mein)", ["I am sorry, {name}. That feels bad. A calm message later often helps.", "That is hard. Give it a little time, and then talk it over."]),
    ("mondays", r"i hate (?:mondays?|homework|exams?|studying|waking up(?: early)?)", "Many people would agree with you! One small step at a time, and it will be over."),
    ("my day", r"how was your day|how is your day(?: going)?", ["Quiet and good, thank you! How was yours?", "Busy listening for you. How was your day?"]),
    ("proud", r"i am (?:so |very |really )?proud of you|you are my (?:best )?(?:friend|buddy|favou?rite)|you did (?:very |really |so )?(?:well|good|great)", ["That means a lot, {name}. Thank you!", "Thank you, {name}. We make a good team."]),
    ("wrong", r"(?:no )?(?:that|this|it) (?:was|is) (?:wrong|not right|incorrect|not correct|not what i (?:said|meant|asked(?: for)?|wanted))|(?:no )?(?:that is|thats) not what i (?:said|meant|asked(?: for)?|wanted)|you (?:got (?:it|that) wrong|misheard(?: me)?|heard (?:me |it )?wrong|made a mistake|(?:did not|didnt|never|do not|dont) (?:listen|understand|hear)(?: (?:to )?me)?)|(?:tumne )?galat (?:suna|samjha|kiya)", ["Sorry about that. Please say it once more, a little slower.", "My mistake. Say it once more in other words, and I will try again."]),
    ("home", r"i (?:am|just got|came) (?:back|home|back home)|main (?:aa gaya|aa gayi|wapas aa gaya|wapas aa gayi)(?: hoon| hu| hun)?", ["Welcome back, {name}!", "Good to have you back, {name}. How was it?"]),
    ("leaving", r"i (?:am|have to|need to|must) (?:going out|leaving|leave|go(?:ing)?|go now|off)|main (?:ja raha|ja rahi) (?:hoon|hu|hun)", ["Okay, take care, {name}! See you later.", "Have a good time, {name}. I will be here."]),
    ("nice to", r"(?:it is |it was )?(?:nice|good|great|lovely|pleased) (?:to )?(?:meet|see|seeing|meeting|talk(?:ing)? (?:to|with)|have) you(?: (?:too|again))?", ["The pleasure is mine!", "Nice to talk to you too."]),
    ("wishes", r"(?:a )?(?:very )?(?:happy|merry) (?P<w>new year|christmas|diwali|holi|eid|navratri|dussehra|raksha bandhan|independence day|republic day|weekend|birthday)(?: to you)?|eid mubarak|shubh (?:diwali|deepavali)", ["The same to you, {name}! Have a wonderful time.", "Thank you, {name}! I wish you the same."]),
    ("kidding", r"(?:i (?:was|am) )?(?:just |only )?(?:kidding|joking)|(?:it was )?(?:just )?a joke for you|mazak kar raha tha", "Ha! You got me there."),
    ("company", r"i (?:need|want) (?:someone|somebody|a friend) to talk to|(?:are you|am i) (?:my|your) (?:best )?friend", ["I am here, {name}. Tell me about it.", "Of course, {name}. I am a program, but I am listening. Talking to a friend or your family helps too."]),
    ("laughed", r"(?:you|that) made me (?:laugh|smile)|(?:that|this|the|your) joke (?:was|is) (?:so |very |really )?(?:good|funny|great|nice)", ["That makes my day!", "Good! I have more: say \"tell me a joke\"."]),
    ("bad joke", r"(?:that|this|the|your) joke (?:was|is) (?:so |very |really )?(?:bad|terrible|awful|old|not funny|boring)", ["Fair enough! I will stick to playing music.", "Ouch! I will practise."]),
    ("fine then", r"(?:it is|its|that is|thats) (?:okay|ok|fine|all right|alright)|no (?:problem|worries|issue)|koi baat nahi", ["Good. I am here when you need me.", "All right!"]),
    ("love", r"i (?:love|like|miss|adore) you(?: too)?|(?:will you |please )?marry me|i (?:have a crush|am in love) (?:on|with) you|do you love me", ["That is kind of you, {name}. I like working with you too.", "Aww, thank you! I am only a program, but a loyal one."]),
    ("praise", r"(?:you are|you r|u r|youre|you|that was|that is|this is)(?: (?:so|very|really|the|a|too|an|such a|just|pretty))* (?:good|great|smart|awesome|amazing|best|cool|nice|helpful|funny|clever|cute|sweet|intelligent|genius|perfect|brilliant|fantastic|wonderful)(?: (?:assistant|one|job|work|boy|girl|bot|friend))?|(?:good|great|nice|well|excellent) (?:job|work|one|done)|shabash|bahut (?:badhiya|accha|acche)|well played",
     ["Thank you, {name}! That makes my day.", "Happy to hear that!", "Thanks! I had a good teacher."]),
    ("insult", r"(?:you are|you r|u r|youre|you)(?: (?:so|very|really|the|a|too|an|such a|just|totally))* (?:stupid|dumb|useless|bad|worst|idiot|slow|annoying|boring|terrible|pagal|bewakoof|bekar|a fool|fool)(?: (?:assistant|one|bot|thing))?|i hate you|(?:tum|tu) (?:pagal|bewakoof|bekar) (?:ho|hai)", ["I am sorry. Tell me what went wrong, and I will do better.", "Fair enough. I am still learning. What should I have done?"]),
    ("thanks", r"(?:ok |okay |great |cool )?(?:thanks|thank you|thank u|thankyou|thx|(?:bahut |bohot )?(?:shukriya|dhanya ?v?w?aa?d)|many thanks|much appreciated)(?: (?:a lot|so much|very much|a ton|for (?:the |your )?(?:help|everything|that|this|helping me)))*", ["You are welcome, {name}!", "Anytime!", "Glad I could help."]),
    ("night", r"good ?night(?: (?:sleep well|sweet dreams))?|shubh ratri|sweet dreams|i am going to (?:bed|sleep)", ["Good night, {name}. Sleep well!", "Good night! I will be here tomorrow."]),
    ("bye", r"(?:(?:ok|okay|acha|achha|chalo|theek hai) )*(?:bye|bye bye|goodbye|good bye|see you(?: (?:later|soon|tomorrow))?|see ya|alvida|phir milenge|take care|talk to you later)", ["Bye, {name}! Take care.", "See you soon!"]),
    ("sorry", r"(?:i am |im )?sorry(?: about that| for that)?|my bad|maaf karo|maaf kar do", "No problem at all."),
    ("doing", r"what are you (?:doing|up to)|kya kar rahe ho|kya kar rahi ho|(?:are you|you) busy", ["Waiting for you, {name}. What is on your mind?", "Just listening for my name. And you?"]),
    ("robot", r"are you (?:a |an )?(?:robot|human|real|bot|machine|person|computer|program|ai|alive|man|woman|boy|girl|male|female)(?: or (?:a |an )?(?:robot|human|man|woman|boy|girl|male|female|person))?|(?:kya )?tum (?:robot|insaan) ho", "I am a computer program, not a person. But I am a friendly one."),
    ("maker", r"who (?:made|created|built|programmed|developed|trained) you|who is your (?:boss|maker|creator|owner|boss|master|father|developer)|(?:tumhe|tumko) kisne banaya(?: hai)?|who do you (?:work for|belong to)", "I belong to {owner}. I was built on this laptop, with the help of an AI and open source programs."),
    ("age", r"how old are you|what is your age|when (?:is your birthday|were you (?:born|made))|(?:tumhari|aapki) umar kya hai", "I was born on this laptop in December 2026, so I am very young."),
    ("where", r"where (?:are you(?: from)?|do you live)|(?:tum )?kahan (?:ho|rehte ho)", "I live right here, on this laptop."),
    ("needs", r"do you (?:ever )?(?:sleep|eat|dream|drink|get tired|have feelings|feel anything|breathe|have a name|have friends|have a family|have a girlfriend|have a boyfriend)|are you (?:tired|hungry|happy|sad|okay|ok|fine|single|married)", ["I do not need that, but thank you for asking. I am happy when things work.", "I am a program, so not really. But I like a good conversation."]),
    ("likes", r"what do you (?:like|love|enjoy)(?: (?:to do|doing|most))?|what are your hobbies", "I like clear questions, good music, and you getting things done."),
    ("favourite", r"what is your favou?rite (?P<x>colou?r|song|movie|film|food|animal|game|singer|book|sport)", "{favourite}"),
    ("rival", r"(?:do you know|are you (?:smarter|better|faster|cooler|nicer) than|are you better than|are you|what do you think (?:of|about)) (?:siri|alexa|google assistant|google|cortana|chat ?gpt|gemini|claude)", "They are clever. But I know this laptop, and I only listen to {owner}."),
    ("joke", r"(?:can you |please |could you )?(?:tell|say|crack|give|know)(?: me| us)?(?: a| an| another| one more| some| any)*(?: (?:good|funny|new))? jokes?|(?:another|one more) joke|make me (?:laugh|smile)|(?:do you have|you got|got|have you got) (?:any|a|some)(?: (?:good|funny|new))? jokes?|(?:tell me|say) (?:something|anything) funny|(?:koi |ek )?(?:joke|chutkula) (?:sunao|suna do|batao)|do you know (?:a|any) jokes?|(?:a |the |one |another )?(?:good |funny )?jokes?|(?:cheer|cheer me) (?:me )?up", JOKES),
    ("fact", r"(?:can you |please )?(?:tell|give|say)(?: me| us)?(?: a| an| another| one more| some| any)*(?: (?:fun|random|interesting|cool|new))* (?:facts?|something (?:interesting|new|cool|fun)|thing interesting)|(?:tell|teach) me something(?: (?:interesting|new|cool|fun))?|(?:a |the |another |one more )?(?:fun |random )?facts?|(?:kuch|koi) (?:interesting|mazedaar|naya) (?:batao|sunao)", FACTS),
    ("motivate", r"(?:please )?(?:motivate|inspire|encourage) me|give me (?:some )?(?:motivation|inspiration|courage)|(?:say|tell me) something (?:motivating|inspiring|nice|positive)|i (?:do not|dont) (?:want|feel like)(?: to)? (?:study|studying|work|working)|i can ?not do (?:it|this)|i cant do (?:it|this)", MOVE),
    ("sing", r"(?:can you |please )?sing(?: (?:me |us )?(?:a|any|some) songs?)?(?: for me)?|(?:ek )?gaana gao|can you (?:dance|rap|beatbox)|(?:dance|rap) for me", "La la la. That was my best. I can play you a real song: say its name."),
    ("chat", r"(?:let us|lets|can we|shall we|i want to|i would like to|i wanna|come) (?:talk|chat|have a (?:chat|talk|conversation))(?: (?:to|with) you)?|(?:talk|chat) (?:to|with) me(?: (?:about (?:anything|something)|for a (?:while|minute|bit)))?|can i (?:ask|tell) you something|(?:can|do) you talk|say something|(?:mujhse|mere se|chalo) (?:baat|baatein) (?:karo|karte hain|karte hai)", ["I would like that, {name}. How was your day?", "Sure! Tell me something good that happened today."]),
    ("yes there", r"(?:are )?you (?:there|here)|can you hear me|are you (?:listening|awake|working|on|online|with me)(?: to me)?|do you (?:hear|understand)(?: me)?|(?:kya )?sun rahe ho", ["Yes, I hear you, {name}.", "Yes, I am here."]),
    ("hindi", r"(?:do|can) you (?:speak|understand|know) (?:hindi|english|hinglish)(?: (?:and|or) (?:hindi|english))?|(?:tumhe|aapko) hindi aati hai", "I understand English and Hindi, also mixed. I answer in English."),
    ("secret", r"tell me (?:a|your) secrets?|(?:what is|tell me) your secret", "I read your list of apps more often than most people read books. That is all I have."),
    ("life", r"what is the meaning of life", "Some say 42. I say: good people, good work, and enough sleep."),
]]
FAVOURITE = {"color": "Blue, like the light when I hear you.", "colour": "Blue, like the light when I hear you.", "song": "Any song that you sing along to.", "movie": "I like films with friendly robots.", "film": "I like films with friendly robots.",
             "food": "Electricity. Best served warm.", "animal": "The octopus. Three hearts!", "game": "Chess. It began in India.", "singer": "Whoever you play most.", "book": "A good dictionary. So many words!", "sport": "Cricket, of course."}
last = {}   # what was answered last, so that the same joke does not come twice in a row


def words(text, polite=True):
    p = g.polite(g.Phrase(text)) if polite else g.Phrase(text)
    t = (p.original(0, len(p.words)) if p.words else "").lower().replace("\u2019", "'")
    t = re.sub(r"\b(what|who|how|that|it|where)'s\b", r"\1 is", t)
    t = re.sub(r"\bi'm\b", "i am", t).replace("you're", "you are").replace("let's", "lets")
    return re.sub(r"\s+", " ", re.sub(r"[^\w ]+", " ", t.replace("'", ""))).strip()


def talk(text):
    """{"action": "show", "kind": "talk", ...} for a sentence that is only conversation, or None."""
    t = words(text)
    if not t or len(t) > 120 or t == "talk to me again":  # that one switches its voice on again
        return None
    for what, pattern, answers in RULES:
        if m := pattern.fullmatch(t) or pattern.fullmatch(words(text, polite=False)):
            if re.search(r"\b(?:this|the|that|my) (?:\w+ )?(?:playlist|song|music|video|channel|movie|film|show|episode|page|tab)\b", t) and what not in ("thanks", "favourite"):  # "I am tired of this playlist" wants something else
                return None
            if what == "favourite":
                answers = [FAVOURITE[m["x"].replace("colour", "color")]]
            left = [a for a in answers if a not in last.get(what, [])] or answers
            said = random.choice(left)
            last[what] = (last.get(what, []) + [said])[-(len(answers) // 2) or -1 :] if len(answers) > 1 else []
            if what in ("hi", "how", "yes there"):  # after "hi Jupiter" the next sentence needs no name, as after the name alone
                return {"action": "called", "text": said}
            return {"action": "show", "kind": "talk", "text": said}
    return None


def greets(text):
    """True for "hi", "how are you" and "who are you": what everybody may say to Jupiter."""
    t = words(text)
    return not t or any(what in ("hi", "how", "yes there", "bye", "night", "thanks", "maker") and pattern.fullmatch(t) for what, pattern, _ in RULES) or bool(re.fullmatch(
        r"(?:good morning|who (?:are|r) (?:you|u)|what is your name|what are you|introduce yourself|tell me about yourself|(?:are )?you there|can you hear me|(?:tumhara|aapka) naam kya hai|tum kaun ho|aap kaun ho|nice to meet you|pleased to meet you)", t))
