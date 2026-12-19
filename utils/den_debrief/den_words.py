"""Which words are worth showing? Used for "favourite word", words of the month, the busiest-day words,
Den Party and the server's most used words.

Filler (grammar, 'cause, rn, tbh, laughing, link junk, keyboard mashing) is dropped; punchy words (swears,
'bruh', 'wtf', 'cooked', server lore) are kept. It is applied when the pages are BUILT as well as when
messages are read, so tuning it never needs a recrawl.

Tune it without touching code: put a den_words.json next to den_debrief.py
    {"ban": ["prob", "honestly"], "keep": ["bro", "idk"]}
"keep" always wins over everything; "ban" adds to the filler list. Run
    python den_debrief.py --word-report
to see what's being shown and what's being cut, and adjust from there.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent

# The original list from den_debrief.py (what the crawl has always dropped).
_CORE = """
the and for are but not you all any can had her was one our out get has him his how its may new now old see two way who
did yes use she too that this with have from they will would there their what about which when your said them then than
were been being into just like also some very much more most only over such even back well here dont didnt doesnt cant
wont isnt arent wasnt thats theres youre theyre ive youve weve ill hes shes lol lmao yeah yep nah okay ok really
actually literally maybe thing things gonna wanna gotta got going know think want need make made still stuff people
because could should does let lets say says every anything everything someone where why whom those these other another
after before again ever around though while until since each both either neither whose into onto upon off own same
come came coming take took taking goes went gone doing done tell told look looks looking feel feels felt sure pretty
kinda sorta basically honestly already always never something better good time right mean wait tho omg gonna
yea yeah ya guys guy man dude bro lmfao lmaooo hahaha haha hahah
"""

# New: the filler that was still getting through.
_MORE = """
cause cuz coz bcuz bc prob probs probably rn tbh ngl imo imho lmk idc fyi btw thru nvm
thanks thank thx ty pls plz please sorry hello hey hiya wow huh hmm hmmm welp aww aww uhh umm
yes yeah yup nope alright fine anyway anyways quite rather almost enough often sometimes usually else
guess seems seem seemed
totally completely absolutely definitely obviously exactly simply truly seriously apparently eventually finally
mostly super
good great nice cool bad best worse worst big small little long high low first last next different many few able true
put puts putting give gave giving given keep kept call called try tried trying used using ask asked send sent
find found getting gets
lot lots bit bunch kind sort part point case fact idea place
today tomorrow yesterday tonight week weeks year years day days minute minutes hour hours
everyone anyone nobody nothing whatever whoever however whenever wherever
might must shall needs needed wants wanted
message messages channel channels reply replied replying
http https www com org net tenor gif gifs png jpg jpeg webp mp4 mov html attachment attachments cdn media embed
"""

# Never filtered, whatever else says so. Swears and reactions are the good stuff.
_KEEP = """
fuck fucking fucked fuckin fucker fuckers shit shitty bullshit damn dammit bruh wtf idk smh cooked real oof ugh yea
yikes bruhh cringe based cope seethe goblin gremlin
"""

def _words(s):
    return {w for w in s.split() if w}

BAN = _words(_CORE) | _words(_MORE)
KEEP = _words(_KEEP)

_OVR = HERE / "den_words.json"
if _OVR.exists():
    try:
        _o = json.loads(_OVR.read_text(encoding="utf-8"))
        BAN |= {str(w).lower() for w in _o.get("ban", [])}
        KEEP |= {str(w).lower() for w in _o.get("keep", [])}
    except (ValueError, OSError) as e:  # a typo in the file must not stop a render
        print(f"den_words.json ignored: {e}")
BAN -= KEEP
STOP = BAN  # the name den_debrief.py has always used

_LAUGH = re.compile(r"^(?:h+[aeo]+h*)+$|^l+[ou]+l+z*$|^lm+[af]+o+$|^[ah]+$|^(?:ha|he|ho|hi|ah|eh|oh|uh|um|ye|ya|no|ok)+h*$")
_STRETCH = re.compile(r"(.)\1{2,}")     # nooooo, yooo, waaay
_VOWELS = set("aeiouy")


@lru_cache(maxsize=200_000)
def boring(w):
    """True if this word shouldn't be shown as interesting."""
    if w in KEEP:
        return False
    if w in BAN or len(w) < 3:
        return True
    if _LAUGH.match(w) or _STRETCH.search(w):
        return True
    if len(w) >= 5 and not (_VOWELS & set(w)):   # vowel-less keyboard mashing: "hjklhjkl"
        return True
    return False
