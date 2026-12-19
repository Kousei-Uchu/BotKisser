#!/usr/bin/env python3
"""den_locscan.py - find every message that gives away where someone is (or what time it is for them).

Crawls message history and records every message that mentions a place or a time zone, together with the
5 messages before and 5 after it (11 in all), into a SQLite database you can sort and filter.

WHAT IT LOOKS FOR (the `kind` column)
  country, region, us_state, au_state, ca_province, uk_nation, city, demonym, flag_emoji, currency,
  city_state_pair   "Austin, TX"
  self_location     "I live in ...", "I'm from ...", "my country", "here in ..."
  tz_abbrev         EST, AEDT, CEST, UTC ...          tz_offset   UTC+10, GMT-5
  tz_iana           Australia/Sydney                  tz_name     "eastern time", "pacific standard time"
  tz_word           "timezone", "time zone", "tz"     dst         daylight savings, "clocks go back", "spring forward"
  local_time        "it's 3am here", "what time is it", "my time", "morning for me"
  time_diff         "5 hours ahead of you", "time difference"
  with --times:     time_clock (3pm, 14:30), time_word (midnight, noon), daypart (good morning, tonight),
                    sleep_wake (going to bed, just woke up)
  with --weak:      season, weather, holiday, unit (celsius, miles ...). Noisy, but good for hemisphere clues.
  with --extra F:   your own terms. One per line:  term<TAB>kind[<TAB>cap|upper]

Bot and webhook messages are scanned too (PluralKit-style proxies, relays, bots); the `sender_type` column says
user, bot or webhook so you can filter them.

Embeds are read too: a message's embed title, description, author name and fields are scanned (the `source`
column says where a match was: content, embed_title, embed_description, embed_author or embed_field), and the
embeds are saved as text in the `embeds` column. Embed footers and timestamps are never scanned: a message
whose only match would be in one of those is not logged at all.

`ambiguous = 1` means the term is also an everyday word or name (Georgia, Turkey, Jordan, Mobile...). Those
are only matched when capitalised, and flagged so you can filter them out.

USAGE (from the Den Debrief folder, venv active; .env is read like in den_debrief.py)
  python den_locscan.py                      pass 1: places and time zones, every channel the Den Debrief reads
  python den_locscan.py --only-times --export times.csv   later: ONLY time-of-day mentions, own database (den_locations_times.db)
  python den_locscan.py --times --db other.db   places AND times in one go (separate db)
  python den_locscan.py --benchmark          measure how much faster parallel reading is (writes nothing)
  python den_locscan.py --export hits.csv    also write a spreadsheet-friendly CSV when finished
  python den_locscan.py --export-only hits.csv   just export, no Discord needed
  Stopping is safe: run it again and it carries on from the last finished slice.

SPEED
  The big channels are cut into time slices, using raw API calls with no per-message objects, and --parallel
  jobs run at once across all channels.
  In practice Discord caps each channel at roughly 90 messages/s however many reads run at once (--benchmark
  shows it), so a channel is never given more than --per-channel workers and the others run beside it.
"""
import argparse
import asyncio
import csv
import getpass
import os
import re
import sqlite3
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DISCORD_EPOCH = 1420070400000
CTX = 5  # messages kept either side of a hit


def sf_time(i):
    return datetime.fromtimestamp(((i >> 22) + DISCORD_EPOCH) / 1000, timezone.utc)


def time_sf(dt):
    return (int(dt.timestamp() * 1000) - DISCORD_EPOCH) << 22


def utc_text(i):
    return sf_time(i).strftime("%Y-%m-%d %H:%M:%S")


# ======================================================================== word lists
def words(s):
    return [w.strip() for w in s.replace("\n", ",").split(",") if w.strip()]


COUNTRIES = words("""afghanistan, albania, algeria, andorra, angola, antigua and barbuda, argentina, armenia, australia,
austria, azerbaijan, bahamas, bahrain, bangladesh, barbados, belarus, belgium, belize, benin, bhutan, bolivia, bosnia,
bosnia and herzegovina, botswana, brazil, brunei, bulgaria, burkina faso, burundi, cambodia, cameroon, canada, cape verde,
central african republic, chad, chile, china, colombia, comoros, congo, costa rica, croatia, cuba, cyprus, czech republic,
czechia, denmark, djibouti, dominica, dominican republic, ecuador, egypt, el salvador, equatorial guinea, eritrea, estonia,
eswatini, swaziland, ethiopia, fiji, finland, france, gabon, gambia, georgia, germany, ghana, greece, grenada, guatemala,
guinea, guinea bissau, guyana, haiti, honduras, hungary, iceland, india, indonesia, iran, iraq, ireland, israel, italy,
ivory coast, cote d'ivoire, côte d'ivoire, jamaica, japan, jordan, kazakhstan, kenya, kiribati, kosovo, kuwait, kyrgyzstan,
laos, latvia, lebanon, lesotho, liberia, libya, liechtenstein, lithuania, luxembourg, madagascar, malawi, malaysia,
maldives, mali, malta, marshall islands, mauritania, mauritius, mexico, micronesia, moldova, monaco, mongolia, montenegro,
morocco, mozambique, myanmar, burma, namibia, nauru, nepal, netherlands, holland, new zealand, nicaragua, niger, nigeria,
north korea, south korea, korea, north macedonia, norway, oman, pakistan, palau, palestine, panama, papua new guinea,
paraguay, peru, philippines, poland, portugal, qatar, romania, russia, rwanda, saint kitts and nevis, saint lucia,
st lucia, saint vincent, samoa, san marino, saudi arabia, senegal, serbia, seychelles, sierra leone, singapore, slovakia,
slovenia, solomon islands, somalia, south africa, south sudan, spain, sri lanka, sudan, suriname, sweden, switzerland,
syria, taiwan, tajikistan, tanzania, thailand, timor leste, east timor, togo, tonga, trinidad and tobago, trinidad,
tunisia, turkey, türkiye, turkiye, turkmenistan, tuvalu, uganda, ukraine, united arab emirates, united kingdom,
great britain, britain, united states, united states of america, america, the states, uruguay, uzbekistan, vanuatu,
vatican, vatican city, venezuela, vietnam, yemen, zambia, zimbabwe, hong kong, macau, puerto rico, greenland, guam,
new caledonia, french polynesia, usa, u.s.a, u.s, uk, u.k, uae, nz, eu, drc, aus, oz""")
REGIONS = words("""europe, asia, africa, north america, south america, central america, latin america, oceania, antarctica,
middle east, southeast asia, south east asia, scandinavia, balkans, caribbean, eastern europe, western europe, midwest,
east coast, west coast, pacific northwest, outback, down under, siberia, mediterranean, new england, deep south,
bay area, tri state area, the alps""")
US_STATES = words("""alabama, alaska, arizona, arkansas, california, colorado, connecticut, delaware, florida, hawaii, idaho,
illinois, indiana, iowa, kansas, kentucky, louisiana, maine, maryland, massachusetts, michigan, minnesota, mississippi,
missouri, montana, nebraska, nevada, new hampshire, new jersey, new mexico, new york, north carolina, north dakota, ohio,
oklahoma, oregon, pennsylvania, rhode island, south carolina, south dakota, tennessee, texas, utah, vermont, virginia,
washington, west virginia, wisconsin, wyoming, district of columbia, washington dc, jersey, georgia""")
AU_STATES = words("""new south wales, victoria, queensland, western australia, south australia, tasmania, northern territory,
australian capital territory, nsw, qld, act, tas""")
CA_PROVINCES = words("""british columbia, alberta, saskatchewan, manitoba, ontario, quebec, québec, new brunswick, nova scotia,
prince edward island, newfoundland, labrador, yukon, nunavut, northwest territories, bc, qc""")
UK_NATIONS = words("england, scotland, wales, northern ireland")
CITIES = words("""tokyo, osaka, kyoto, seoul, busan, beijing, shanghai, shenzhen, guangzhou, chengdu, taipei, bangkok, hanoi,
ho chi minh city, saigon, manila, quezon city, cebu, jakarta, bali, kuala lumpur, mumbai, delhi, new delhi, bangalore,
bengaluru, hyderabad, chennai, kolkata, pune, karachi, lahore, islamabad, dhaka, colombo, kathmandu, dubai, abu dhabi,
doha, riyadh, jeddah, tel aviv, jerusalem, tehran, baghdad, istanbul, ankara, cairo, alexandria, lagos, abuja, nairobi,
accra, addis ababa, johannesburg, cape town, durban, pretoria, casablanca, algiers, tunis, moscow, saint petersburg,
st petersburg, kyiv, kiev, kharkiv, minsk, warsaw, krakow, prague, vienna, budapest, bucharest, sofia, belgrade, zagreb,
athens, thessaloniki, rome, milan, naples, turin, florence, venice, madrid, barcelona, valencia, seville, lisbon, porto,
paris, lyon, marseille, toulouse, nice, berlin, munich, hamburg, frankfurt, cologne, stuttgart, dusseldorf, amsterdam,
rotterdam, the hague, brussels, antwerp, zurich, geneva, bern, stockholm, gothenburg, malmo, oslo, bergen, copenhagen,
helsinki, tallinn, riga, vilnius, reykjavik, dublin, cork, galway, belfast, london, manchester, birmingham, liverpool,
leeds, sheffield, bristol, newcastle, nottingham, leicester, glasgow, edinburgh, aberdeen, cardiff, swansea, oxford,
cambridge, brighton, southampton, portsmouth, plymouth, norwich, york, hull, reading, bath, derby, new york city, nyc,
brooklyn, manhattan, queens, bronx, los angeles, san francisco, san diego, san jose, sacramento, seattle, portland,
las vegas, phoenix, tucson, denver, salt lake city, dallas, houston, austin, san antonio, el paso, oklahoma city,
kansas city, st louis, chicago, minneapolis, detroit, cleveland, columbus, cincinnati, indianapolis, milwaukee, pittsburgh,
philadelphia, baltimore, boston, atlanta, miami, orlando, tampa, jacksonville, charlotte, raleigh, nashville, memphis,
new orleans, louisville, honolulu, anchorage, albuquerque, omaha, boise, toronto, montreal, vancouver, calgary,
edmonton, ottawa, winnipeg, halifax, mexico city, guadalajara, monterrey, tijuana, cancun, havana, san juan, kingston,
panama city, bogota, medellin, quito, lima, santiago, buenos aires, montevideo, sao paulo, são paulo, rio de janeiro, rio,
brasilia, caracas, sydney, melbourne, brisbane, perth, adelaide, canberra, hobart, darwin, gold coast, wollongong,
geelong, cairns, townsville, auckland, wellington, christchurch, hamilton, dunedin, queenstown, suva""")
DEMONYMS = words("""american, australian, aussie, canadian, canuck, british, brit, english, scottish, scot, welsh, irish, french,
german, dutch, belgian, swiss, austrian, italian, spanish, portuguese, swedish, norwegian, danish, finnish, icelandic,
polish, czech, hungarian, romanian, bulgarian, greek, turkish, russian, ukrainian, belarusian, serbian, croatian,
bosnian, albanian, lithuanian, latvian, estonian, israeli, palestinian, lebanese, syrian, iraqi, iranian, saudi, emirati,
egyptian, moroccan, algerian, tunisian, libyan, nigerian, ghanaian, kenyan, ethiopian, south african, ugandan,
tanzanian, indian, pakistani, bangladeshi, sri lankan, nepali, chinese, japanese, korean, taiwanese, thai, vietnamese,
filipino, filipina, indonesian, malaysian, singaporean, mexican, brazilian, argentinian, argentine, chilean, colombian,
peruvian, venezuelan, cuban, jamaican, kiwi, new zealander, texan, californian, floridian, new yorker, londoner,
scouse, geordie""")
# also everyday words or names: matched only when written with a capital, and flagged ambiguous
CAP_ONLY = set(words("""georgia, washington, jersey, turkey, chad, jordan, china, nice, mobile, reading, bath, derby, orange,
lincoln, victoria, virginia, montana, florence, austin, phoenix, charlotte, jackson, madison, guinea, holland, york, hull,
lima, cork, hamilton, sydney, polish, aus, oz, kiwi, america, wales, bali, rio, act, tas, bc, nice"""))
UPPER_ONLY = set(words("usa, u.s.a, u.s, uk, u.k, uae, nz, eu, drc, nsw, qld, act, tas, bc, qc, nyc"))
ALIASES = {
    "usa": "united states", "u.s.a": "united states", "u.s": "united states", "united states of america": "united states",
    "america": "united states", "the states": "united states", "uk": "united kingdom", "u.k": "united kingdom",
    "great britain": "united kingdom", "britain": "united kingdom", "uae": "united arab emirates", "nz": "new zealand",
    "aus": "australia", "oz": "australia", "burma": "myanmar", "swaziland": "eswatini", "czech republic": "czechia",
    "türkiye": "turkey", "turkiye": "turkey", "holland": "netherlands", "nyc": "new york city", "rio": "rio de janeiro",
    "saigon": "ho chi minh city", "bangalore": "bengaluru", "kiev": "kyiv", "nsw": "new south wales",
    "qld": "queensland", "act": "australian capital territory", "tas": "tasmania", "bc": "british columbia",
    "qc": "quebec", "québec": "quebec", "são paulo": "sao paulo", "st petersburg": "saint petersburg",
    "côte d'ivoire": "ivory coast", "cote d'ivoire": "ivory coast", "south east asia": "southeast asia",
    "timor leste": "east timor", "st lucia": "saint lucia", "washington dc": "district of columbia",
    "eu": "european union",
}

TZ_ABBREV = words("""UTC, GMT, BST, CET, CEST, EET, EEST, WET, WEST, MSK, IST, PKT, JST, KST, HKT, SGT, PHT, ICT, WIB, AEST, AEDT,
ACST, ACDT, AWST, NZST, NZDT, EST, EDT, CST, CDT, MST, MDT, PST, PDT, AKST, AKDT, HST, AST, ADT, NST, NDT, SAST, CAT,
WAT, EAT""")
TZ_AMBIGUOUS = set(words("CAT, WAT, EAT, WET, WEST, ICT, AST, HST, BST, IST"))


def build_lexicon(extra_file=None):
    """token-sequence -> (kind, canonical, mode) where mode is '' (any case), 'cap' or 'upper'"""
    lex = {}

    def norm(term):
        t = re.sub(r"['’]s\b", "", term.lower().replace("-", " "))
        return " ".join(w.rstrip(".'’") for w in t.split())

    def add(items, kind):
        for term in items:
            k = norm(term)
            if k in lex and lex[k][0] != kind and kind in ("us_state", "demonym", "city"):
                continue  # keep the first (more specific) reading
            mode = "upper" if k in {norm(u) for u in UPPER_ONLY} else "cap" if k in CAP_ONLY else ""
            lex[k] = (kind, norm(ALIASES.get(k, k)), mode)

    add(CITIES, "city")
    add(DEMONYMS, "demonym")
    add(REGIONS, "region")
    add(UK_NATIONS, "uk_nation")
    add(CA_PROVINCES, "ca_province")
    add(AU_STATES, "au_state")
    add(US_STATES, "us_state")
    add(COUNTRIES, "country")
    if extra_file:
        for line in Path(extra_file).read_text(encoding="utf-8").splitlines():
            p = line.rstrip("\n").split("\t")
            if len(p) >= 2 and p[0].strip() and not p[0].startswith("#"):
                lex[norm(p[0])] = (p[1].strip(), norm(p[0]), p[2].strip() if len(p) > 2 else "")
    return lex


# ======================================================================== matching
TOKEN = re.compile(r"[^\W_][\w.'’]*")
JUNK = re.compile(r"https?://\S+|<[^>\n]{1,200}>|```.*?```|`[^`\n]*`", re.S)
I = re.IGNORECASE


def rx(p, flags=I):
    return re.compile(p, flags)


# (regex, kind, quick substring test on the lowercased text or None)
ALWAYS = [
    (rx(r"\b(?:UTC|GMT)\s?[+\-−–]\s?\d{1,2}(?::?\d{2})?\b"), "tz_offset", ("utc", "gmt")),
    (rx(r"\b(?:UTC|GMT|Zulu)\b", 0), "tz_abbrev", ("utc", "gmt", "zulu")),
    (rx(r"\b(?:Africa|America|Antarctica|Asia|Atlantic|Australia|Europe|Indian|Pacific|Etc|US)/[A-Za-z_+\-0-9]+(?:/[A-Za-z_]+)?\b", 0),
     "tz_iana", ("/",)),
    (rx(r"\b(?:eastern|central|mountain|pacific|atlantic|alaska|alaskan|hawaii|hawaiian|greenwich|british|irish|"
        r"central european|eastern european|western european|moscow|japan|korea|china|india|singapore|hong kong|"
        r"australian eastern|australian central|australian western|new zealand|brazil|west africa|east africa|"
        r"south africa)\s+(?:standard\s+|daylight\s+|summer\s+|mean\s+)?time\b"), "tz_name", ("time",)),
    (rx(r"\btime[\s\-]?zones?\b|\btz\b|\bzulu\b"), "tz_word", ("zone", "tz", "zulu")),
    (rx(r"\bdaylight[\s\-]+sav(?:ing)?s?(?:[\s\-]+time)?\b|(?-i:\bDST\b)|\b(?:summer|winter)\s*time\b|"
        r"\bclocks?\s+(?:go|going|went|change|changed|changes|changing|back|forward|spring|fall)\b|"
        r"\b(?:spring|fall)\s+(?:forward|back)\b|\b(?:turn|turned|put|putting|set|setting|move|moved|push|pushed)\s+"
        r"(?:the\s+|our\s+|my\s+)?clocks?\s+(?:back|forward|ahead)\b|\bdaylight\s+sav\b"), "dst",
     ("daylight", "dst", "clock", "summer time", "winter time", "summertime", "wintertime", "spring", "fall")),
    (rx(r"\b(?:it['’]?s|its|it is)\s+(?:currently\s+|like\s+|almost\s+|already\s+|only\s+)?(?:\d{1,2}(?::\d{2})?\s?(?:am|pm)?|"
        r"midnight|noon|morning|afternoon|evening|night|late|early|dark|light)\s+(?:here|for me|where i am|rn here|in my)\b|"
        r"\b(?:\d{1,2}(?::\d{2})?\s?(?:am|pm)|midnight|noon)\s+(?:here|for me|my time|local|where i)\b|"
        r"\b(?:morning|afternoon|evening|night|midnight|daytime|nighttime|dark|sunrise|sunset)\s+(?:here|for me)\b|"
        r"\bwhat\s+(?:time|day)\s+is\s+it\b|\bwhat(?:['’]?s| is)\s+the\s+time\b|\b(?:my|your|their|his|her|our)\s+time\b|"
        r"\blocal\s+time\b|\bwhat\s+time\s+(?:is|do)\b|\btime\s+(?:over\s+)?there\b|\bjet\s?lag(?:ged)?\b"),
     "local_time", ("here", "time", "jet", "for me")),
    (rx(r"\b\d+\s+hours?\s+(?:ahead|behind|earlier|later|difference|apart)\b|\btime\s+differences?\b|"
        r"\b(?:ahead|behind)\s+(?:of\s+)?(?:you|me|us|them)\b"), "time_diff", ("hour", "difference", "ahead", "behind")),
    (rx(r"\b(?:i|we)\s*(?:['’]?m|['’]?re|am|are)?\s*(?:live|lives|living|lived|reside|residing|grew up|grow up|raised|was born|were born|"
        r"born|moved|moving|relocated|relocating|am based|based|study|studying|work|working|stay|staying)\s+"
        r"(?:in|at|near|to|from|around|outside|out of)\s+(?:the\s+)?[\w'’\-]+(?:\s+[\w'’\-]+){0,2}|"
        r"\b(?:i|we)\s*['’]?m\s+from\s+(?:the\s+)?[\w'’\-]+(?:\s+[\w'’\-]+){0,2}|"
        r"\b(?:i|we)\s+am\s+from\s+(?:the\s+)?[\w'’\-]+(?:\s+[\w'’\-]+){0,2}|"
        r"\b(?:im|i['’]m|i am)\s+(?:currently\s+)?based\s+in\s+[\w'’\-]+(?:\s+[\w'’\-]+){0,2}|"
        r"\bhere\s+in\s+(?:the\s+)?[\w'’\-]+(?:\s+[\w'’\-]+){0,2}|\bdown\s+here\s+in\s+[\w'’\-]+(?:\s+[\w'’\-]+){0,2}|"
        r"\bmy\s+(?:country|city|state|province|town|area|region|hometown|home\s?town|suburb|neighbou?rhood|county)\b|"
        r"\bwhere\s+i\s+live\b|\bback\s+home\b|\bover\s+here\b|\bnear\s+me\b|\bin\s+my\s+(?:area|part of)\b"),
     "self_location", ("live", "from", "born", "moved", "grew up", "based", "here", "my ", "where i", "back home", "near me", "reside", "relocat", "work", "study", "stay")),
    (rx(r"\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)?,\s?(?:AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC)\b", 0),
     "city_state_pair", (",",)),
    (rx(r"\b(?:AUD|CAD|NZD|GBP|EUR|USD|JPY|CNY|INR|BRL|MXN|CHF|SEK|NOK|DKK|PLN|ZAR|SGD|HKD|KRW|PHP|IDR|MYR|THB|TRY|RUB|AED|SAR)\b", 0)
     , "currency", None),
    (rx(r"[£€¥₹₩₱]\s?\d|\b(?:euros?|rupees?|yen|pesos?|rand|zloty|krona|kroner|dirhams?|rubles?|roubles?|ringgit)\b"), "currency", ("£", "€", "¥", "₹", "₩", "₱", "euro", "rupee", "yen", "peso", "rand", "zloty", "kron", "dirham", "ruble", "rouble", "ringgit")),
]
TIMES = [
    (rx(r"\b(?:1[0-2]|0?[1-9])(?::[0-5]\d)?\s?(?:a\.?m\.?|p\.?m\.?)(?!\w)"), "time_clock", ("am", "pm", "a.m", "p.m")),
    (rx(r"(?<![\d:/.\-])(?:[01]?\d|2[0-3]):[0-5]\d(?![\d:/])"), "time_clock", (":",)),
    (rx(r"\bmidnight\b|\bnoon\b|\bmidday\b|\bo['’]?clock\b|\b(?:\d{1,2})\s?(?:hundred|hrs)\b"), "time_word", ("midnight", "noon", "midday", "clock", "hundred", "hrs")),
    (rx(r"\b(?:good\s+)?(?:morning|afternoon|evening|night)\b|\btonight\b|\bgoodnight\b|\bnight\s*night\b|\bnighty\s*night\b|"
        r"\b(?:gn|gm)\b|\b(?:this|last|tomorrow)\s+(?:morning|night|evening|afternoon)\b"), "daypart", ("morning", "afternoon", "evening", "night", "gn", "gm")),
    (rx(r"\b(?:going|heading|off|gonna|about|time)\s+(?:to\s+)?(?:bed|sleep)\b|\bwoke\s+up\b|\bwaking\s+up\b|\bjust\s+woke\b|"
        r"\bbed\s?time\b|\bgotta\s+sleep\b|\bto\s+bed\b|\binsomnia\b|\ball[\s\-]?nighter\b|\bstaying\s+up\b|\bup\s+(?:late|early)\b|"
        r"\bcan['’]?t\s+sleep\b|\bwake\s+up\b|\bsleepy\b|\bnap\b"), "sleep_wake", ("bed", "sleep", "woke", "wak", "insomnia", "nighter", "up late", "up early", "staying up", "nap")),
]
WEAK = [
    (rx(r"\b(?:summer|winter|autumn|spring|heat\s?wave|snow(?:ing|ed)?|blizzard|monsoon|cyclone|hurricane|bushfires?|"
        r"snow day|heatwave|freezing|sweltering)\b"), "season", ("summer", "winter", "autumn", "spring", "heat", "snow", "blizzard", "monsoon", "cyclone", "hurricane", "bushfire", "freezing", "sweltering")),
    (rx(r"\b(?:thanksgiving|black friday|boxing day|anzac|australia day|canada day|bonfire night|independence day|"
        r"diwali|eid|ramadan|lunar new year|golden week|christmas|new year['’]?s|halloween|easter|st\.? patrick|"
        r"fourth of july|4th of july|memorial day|labou?r day|victoria day|waitangi|guy fawkes|hanukkah|holi|obon)\b"),
     "holiday", ("thanksgiving", "friday", "boxing", "anzac", "day", "bonfire", "diwali", "eid", "ramadan", "lunar", "golden week", "christmas", "new year", "halloween", "easter", "patrick", "july", "waitangi", "fawkes", "hanukkah", "holi", "obon")),
    (rx(r"\b(?:celsius|fahrenheit|centigrade|kilomet(?:er|re)s?|miles?|kms?|metric|imperial|school\s+holidays|semester|"
        r"term\s+break|spring\s+break|summer\s+break|high\s+school|college|uni(?:versity)?)\b|°\s?[CF]\b"), "unit",
     ("celsius", "fahrenheit", "centigrade", "kilomet", "mile", "km", "metric", "imperial", "school", "semester", "break", "college", "uni", "°")),
]
FLAG_EMOJI = re.compile("[\U0001F1E6-\U0001F1FF]{2}")
FLAG_SHORT = re.compile(r":flag_([a-z]{2}):")


class Matcher:
    def __init__(self, times=False, weak=False, extra=None, only_times=False):
        self.only = only_times  # time-of-day mentions and nothing else
        self.lex = {} if only_times else build_lexicon(extra)
        self.maxn = max((len(k.split()) for k in self.lex), default=1)
        self.rules = list(TIMES) if only_times else list(ALWAYS) + (TIMES if times else []) + (WEAK if weak else [])

    def find(self, text):
        """-> list of (kind, term as written, canonical, ambiguous)"""
        if not text:
            return []
        text = JUNK.sub(" ", text)
        out, seen = [], set()

        def add(kind, term, canon, amb=0):
            key = (kind, canon.lower())
            if key not in seen:
                seen.add(key)
                out.append((kind, term, canon, amb))

        for m in (() if self.only else FLAG_EMOJI.finditer(text)):
            code = "".join(chr(ord(c) - 0x1F1E6 + 65) for c in m.group())
            add("flag_emoji", m.group(), code)
        for m in (() if self.only else FLAG_SHORT.finditer(text)):
            add("flag_emoji", m.group(), m.group(1).upper())
        # places: look every run of up to maxn tokens up in the lexicon
        toks = [(m.group(), re.sub(r"['’]s$", "", m.group().lower()).rstrip(".'’")) for m in TOKEN.finditer(text)]
        i = 0
        while i < len(toks) and not self.only:
            for n in range(min(self.maxn, len(toks) - i), 0, -1):
                key = " ".join(t[1] for t in toks[i:i + n])
                hit = self.lex.get(key)
                if not hit:
                    continue
                kind, canon, mode = hit
                raw = " ".join(t[0] for t in toks[i:i + n])
                if mode == "cap" and not raw[0].isupper():
                    continue
                if mode == "upper" and raw.rstrip(".") != raw.rstrip(".").upper():
                    continue
                add(kind, raw, canon, 1 if mode else 0)
                i += n - 1
                break
            i += 1
        for t in ([] if self.only else toks):  # time zone abbreviations: only when written in capitals
            if t[0].rstrip(".") in TZ_ABBREV:
                a = t[0].rstrip(".")
                add("tz_abbrev", a, a, 1 if a in TZ_AMBIGUOUS else 0)
        for m in ([] if self.only else re.finditer(r"\b\d{1,2}(?::\d{2})?\s?(?i:am|pm)?\s?(ET|PT|CT|MT)\b", text)):
            add("tz_abbrev", m.group(1), m.group(1), 1)
        low = text.lower()
        for rule, kind, guard in self.rules:
            if guard and not any(g in low for g in guard):
                continue
            for m in rule.finditer(text):
                s = re.sub(r"\s+", " ", m.group()).strip()
                add(kind, s, s.lower())
        return out


# ======================================================================== scanning one slice
def embed_parts(m):
    """The parts of a message's embeds that count for matching: title, description, author name, fields.
    Footers and timestamps are deliberately left out."""
    parts = []
    for e in m.get("embeds") or []:
        if e.get("title"):
            parts.append(("embed_title", e["title"]))
        if e.get("description"):
            parts.append(("embed_description", e["description"]))
        if (e.get("author") or {}).get("name"):
            parts.append(("embed_author", e["author"]["name"]))
        for f in e.get("fields") or []:
            parts.append(("embed_field", f"{f.get('name') or ''}\n{f.get('value') or ''}"))
    return parts


def embed_text(m):
    """Everything in the embeds as readable text for the database (footer and timestamp included, labelled)."""
    out = []
    for e in m.get("embeds") or []:
        bits = []
        for label, v in (("author", (e.get("author") or {}).get("name")), ("title", e.get("title")),
                         ("description", e.get("description"))):
            if v:
                bits.append(f"{label}: {v}")
        bits += [f"field {f.get('name') or ''}: {f.get('value') or ''}" for f in e.get("fields") or []]
        if (e.get("footer") or {}).get("text"):
            bits.append(f"footer: {e['footer']['text']}")
        if e.get("timestamp"):
            bits.append(f"timestamp: {e['timestamp']}")
        if e.get("url"):
            bits.append(f"url: {e['url']}")
        if bits:
            out.append("[embed] " + " | ".join(bits))
    return "\n".join(out)


def scan(msgs, first, last, matcher):
    """msgs ascending; indexes first..last-1 are the slice.
    -> [(index, found)] for matching messages (bots and webhooks included); found = [(kind, term, canonical, ambiguous, source)]"""
    out = []
    for i in range(first, last):
        m = msgs[i]
        if m.get("type", 0) not in (0, 19, 20, 23):  # normal, reply, slash-command and context-menu replies
            continue
        found = [(*f, "content") for f in matcher.find(m.get("content") or "")]
        for source, text in embed_parts(m):
            found += [(*f, source) for f in matcher.find(text)]
        if found:
            out.append((i, found))
    return out


def sender_type(m):
    return "webhook" if m.get("webhook_id") else "bot" if m["author"].get("bot") else "user"


def name_of(a):
    return a.get("global_name") or a.get("username") or str(a.get("id"))


def assemble(inner, hits, pre, post):
    """Full list = pre + inner + post. Returns (rows) with 11-message contexts, indexes fixed up."""
    full = pre + inner + post
    off = len(pre)
    res = []
    for i, found in hits:
        j = i + off
        res.append((full[j], found, full[max(0, j - CTX): j + CTX + 1], j - max(0, j - CTX)))
    return res


async def fetch_slice(http, cid, lo, hi, pages_cb=None):
    """All messages with lo <= id < hi, ascending. Walks backwards from hi (Discord returns newest first)."""
    got, cursor = [], hi
    while True:
        batch = await http.logs_from(cid, 100, before=cursor)
        if not batch:
            break
        ids = [int(m["id"]) for m in batch]
        got.extend(m for m in batch if int(m["id"]) >= lo)
        if pages_cb:
            pages_cb(len(batch))
        cursor = min(ids)
        if len(batch) < 100 or cursor <= lo:
            break
    got.sort(key=lambda m: int(m["id"]))
    return got


async def process_slice(http, cid, lo, hi, matcher, pages_cb=None):
    inner = await fetch_slice(http, cid, lo, hi, pages_cb)
    hits = await asyncio.to_thread(scan, inner, 0, len(inner), matcher)
    pre = post = []
    if hits:
        if hits[0][0] < CTX:  # a hit near the start needs the messages before the slice
            pre = (await http.logs_from(cid, CTX, before=lo))[::-1]
            pre.sort(key=lambda m: int(m["id"]))
        if hits[-1][0] >= len(inner) - CTX:
            post = await http.logs_from(cid, CTX, after=hi - 1)
            post.sort(key=lambda m: int(m["id"]))
    return len(inner), assemble(inner, hits, pre, post)


# ======================================================================== database
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS jobs(channel_id INTEGER, channel TEXT, lo INTEGER, hi INTEGER, done INTEGER DEFAULT 0,
    msgs INTEGER DEFAULT 0, hits INTEGER DEFAULT 0, note TEXT, PRIMARY KEY(channel_id, lo));
CREATE TABLE IF NOT EXISTS matches(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT, kind TEXT, term TEXT, canonical TEXT, ambiguous INTEGER,
    author_id TEXT, author_name TEXT, ts_utc TEXT, channel_id TEXT, channel TEXT, link TEXT, content TEXT,
    source TEXT, embeds TEXT, sender_type TEXT);
CREATE INDEX IF NOT EXISTS matches_msg ON matches(message_id);
CREATE INDEX IF NOT EXISTS matches_kind ON matches(kind, canonical);
CREATE INDEX IF NOT EXISTS matches_author ON matches(author_id);
CREATE TABLE IF NOT EXISTS context(
    message_id TEXT, pos INTEGER, ctx_message_id TEXT, author_id TEXT, author_name TEXT, ts_utc TEXT, content TEXT,
    embeds TEXT, sender_type TEXT, PRIMARY KEY(message_id, pos));
"""


def open_out(path):
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    for table, col in (("matches", "source"), ("matches", "embeds"), ("matches", "sender_type"),
                       ("context", "embeds"), ("context", "sender_type")):  # older files
        if col not in {r[1] for r in db.execute(f"PRAGMA table_info({table})")}:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")
    return db


def save_slice(db, job, rows, guild, chan_id, chan_name, nmsgs):
    lo, hi = job
    db.execute("DELETE FROM context WHERE CAST(message_id AS INTEGER)>=? AND CAST(message_id AS INTEGER)<? "
               "AND message_id IN (SELECT message_id FROM matches WHERE channel_id=?)", (lo, hi, str(chan_id)))
    db.execute("DELETE FROM matches WHERE channel_id=? AND CAST(message_id AS INTEGER)>=? AND CAST(message_id AS INTEGER)<?",
               (str(chan_id), lo, hi))
    n = 0
    for msg, found, ctx, at in rows:
        mid = str(msg["id"])
        link = f"https://discord.com/channels/{guild}/{chan_id}/{mid}"
        for kind, term, canon, amb, source in found:
            db.execute("INSERT INTO matches(message_id,kind,term,canonical,ambiguous,author_id,author_name,ts_utc,"
                       "channel_id,channel,link,content,source,embeds,sender_type) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (mid, kind, term, canon, amb, str(msg["author"]["id"]), name_of(msg["author"]),
                        utc_text(int(mid)), str(chan_id), chan_name, link, msg.get("content") or "", source,
                        embed_text(msg), sender_type(msg)))
            n += 1
        for k, c in enumerate(ctx):
            db.execute("INSERT OR REPLACE INTO context(message_id,pos,ctx_message_id,author_id,author_name,ts_utc,"
                       "content,embeds,sender_type) VALUES(?,?,?,?,?,?,?,?,?)",
                       (mid, k - at, str(c["id"]), str(c["author"]["id"]), name_of(c["author"]),
                        utc_text(int(c["id"])), c.get("content") or "", embed_text(c), sender_type(c)))
    db.execute("UPDATE jobs SET done=1, msgs=?, hits=?, note=NULL WHERE channel_id=? AND lo=?", (nmsgs, n, chan_id, lo))
    db.commit()
    return n


def export_csv(db, path):
    ctx = {}
    for mid, pos, name, ts, text, emb in db.execute(
            "SELECT message_id,pos,author_name,ts_utc,content,embeds FROM context ORDER BY message_id,pos"):
        line = f"{'>>' if pos == 0 else '  '} [{ts}] {name}: {text}" + (f" {emb}" if emb else "")
        ctx.setdefault(mid, []).append(line.replace("\n", " ⏎ "))
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ts_utc", "kind", "term", "canonical", "ambiguous", "author_id", "author_name", "channel",
                    "message_id", "link", "message", "found in", "embeds", "sender type",
                    "context (5 before, the hit marked >>, 5 after)"])
        n = 0
        for r in db.execute("SELECT ts_utc,kind,term,canonical,ambiguous,author_id,author_name,channel,message_id,"
                            "link,content,source,embeds,sender_type FROM matches ORDER BY ts_utc"):
            w.writerow([*r, "\n".join(ctx.get(r[8], []))])
            n += 1
    print(f"Wrote {n:,} matches to {path}")


# ======================================================================== planning and running
def plan_jobs(src, db, args, scan_end):
    """One (channel, lo, hi) job per slice. Big channels are cut into time slices."""
    since = time_sf(datetime.strptime(args.since, "%Y-%m-%d").replace(tzinfo=timezone.utc)) if args.since else 0
    want = {int(x) for x in args.channels.split(",") if x.strip()} if args.channels else None
    chans = src.execute("SELECT c.id,c.name,(SELECT COUNT(*) FROM messages m WHERE m.channel_id=c.id),"
                        "(SELECT MIN(ts) FROM messages m WHERE m.channel_id=c.id),"
                        "(SELECT MAX(ts) FROM messages m WHERE m.channel_id=c.id) FROM channels c WHERE c.skip=0").fetchall()
    if db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]:  # resuming: keep the slices of the first run
        size = {c[0]: c[2] or 0 for c in chans}
        return [(c, nm, lo, hi, size.get(c, 0)) for c, nm, lo, hi in
                db.execute("SELECT channel_id,channel,lo,hi FROM jobs ORDER BY channel_id,lo")
                if want is None or c in want]
    jobs = []
    for cid, name, n, t0, t1 in chans:
        if want is not None and cid not in want:
            continue
        lo0, hi0 = max(cid, since), scan_end
        if hi0 <= lo0:
            continue
        step = None
        if n and n >= args.slice_threshold and t1 > t0:
            per_day = n / ((t1 - t0) / 86400 + 1)
            step = timedelta(days=max(0.25, min(60, args.slice_msgs / per_day)))
        if step is None:
            jobs.append((cid, name, lo0, hi0, n or 0))
            continue
        lo = lo0
        while lo < hi0:
            hi = min(hi0, time_sf(sf_time(lo) + step))
            jobs.append((cid, name, lo, hi, n))
            lo = hi
    for cid, name, lo, hi, _ in jobs:
        db.execute("INSERT OR IGNORE INTO jobs(channel_id,channel,lo,hi) VALUES(?,?,?,?)", (cid, name, lo, hi))
    db.commit()
    return jobs


async def run_jobs(http, db, jobs, matcher, args, guild):
    import discord
    todo = [j for j in jobs if not db.execute("SELECT done FROM jobs WHERE channel_id=? AND lo=?", (j[0], j[2])).fetchone()[0]]
    print(f"{len(jobs) - len(todo)} of {len(jobs)} jobs already done; reading {len(todo)} with {args.parallel} at a time "
          f"(at most {args.per_channel} per channel: Discord limits each channel separately).", flush=True)
    stats = Counter()
    t0 = time.time()
    # Discord caps reading at roughly 90 messages/s per channel, however many reads run at once, so no channel is
    # given more than --per-channel workers. The rest work on other channels, which have their own limits.
    pending, active, names = {}, Counter(), {}
    for j in sorted(todo, key=lambda j: j[2]):
        pending.setdefault(j[0], __import__("collections").deque()).append(j)
        names[j[0]] = j[1]
    cond = asyncio.Condition()
    failed = []

    async def take():
        async with cond:
            while True:
                ready = [c for c, d in pending.items() if d and active[c] < args.per_channel]
                if ready:
                    c = max(ready, key=lambda c: len(pending[c]))  # most work left first
                    active[c] += 1
                    return pending[c].popleft()
                if not any(pending.values()):
                    return None
                await cond.wait()

    async def release(cid):
        async with cond:
            active[cid] -= 1
            cond.notify_all()

    async def worker():
        while True:
            job = await take()
            if job is None:
                return
            try:
                await do(job)
            finally:
                await release(job[0])

    async def do(job):
        if True:
            cid, name, lo, hi, _ = job
            for attempt in range(6):
                try:
                    nmsgs, rows = await process_slice(http, cid, lo, hi, matcher, lambda k: stats.update(pages=1, msgs=k))
                    stats["hits"] += save_slice(db, (lo, hi), rows, guild, cid, name, nmsgs)
                    stats["jobs"] += 1
                    break
                except (discord.Forbidden, discord.NotFound) as e:
                    db.execute("UPDATE jobs SET done=1, note=? WHERE channel_id=? AND lo=?", (type(e).__name__, cid, lo))
                    db.commit()
                    print(f"#{name}: {type(e).__name__}, skipped", flush=True)
                    break
                except Exception as e:  # noqa: BLE001  network blips etc.
                    if attempt == 5:
                        failed.append(name)
                        print(f"#{name} slice failed ({e!r}); it will be retried next run", flush=True)
                    else:
                        await asyncio.sleep(2 ** attempt)

    async def report():
        while True:
            await asyncio.sleep(10)
            el = time.time() - t0
            left = max(pending.items(), key=lambda kv: len(kv[1]), default=(None, ()))
            tail = f"; longest queue: #{names[left[0]]}, {len(left[1])} slices left" if left[1] else ""
            print(f"[{el:6.0f}s] {stats['jobs']}/{len(todo)} jobs, {stats['msgs']:,} messages read "
                  f"({stats['msgs'] / el:,.0f}/s), {stats['hits']:,} matches{tail}", flush=True)

    rep = asyncio.create_task(report())
    try:
        await asyncio.gather(*(worker() for _ in range(args.parallel)))
    finally:
        rep.cancel()
    el = time.time() - t0
    print(f"Done in {el:.0f}s: {stats['msgs']:,} messages read ({stats['msgs'] / max(el, 1):,.0f}/s), {stats['hits']:,} matches."
          + (f" {len(failed)} slices failed: run again to retry." if failed else ""), flush=True)


async def benchmark(http, src, args):
    top = src.execute("SELECT c.id,c.name,COUNT(*) n FROM channels c JOIN messages m ON m.channel_id=c.id WHERE c.skip=0 "
                      "GROUP BY c.id ORDER BY n DESC LIMIT 1").fetchone()
    cid, name = top[0], top[1]
    now = time_sf(datetime.now(timezone.utc))
    print(f"Benchmark on #{name}: reading 5 pages (500 messages) per task, from different points in its history.")
    for p in (1, 2, 4, 8, 16):
        spots = [now - int((now - cid) * (k + 1) / (p + 1)) for k in range(p)]

        async def task(cur):
            n = 0
            for _ in range(5):
                b = await http.logs_from(cid, 100, before=cur)
                if not b:
                    break
                n += len(b)
                cur = min(int(m["id"]) for m in b)
            return n
        t = time.time()
        got = sum(await asyncio.gather(*(task(s) for s in spots)))
        el = time.time() - t
        print(f"  {p:2d} at once: {got:5d} messages in {el:5.1f}s = {got / el:6.0f} messages/s", flush=True)
    print("Pick the --parallel value where the rate stops climbing.")


def load_env(path=HERE / ".env"):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip().removeprefix("export ").strip(), v.strip().strip("'\""))


def main():
    load_env()
    ap = argparse.ArgumentParser(description="Find every message that mentions a place or time zone, with context.")
    ap.add_argument("--guild", type=int, default=int(os.environ.get("DISCORD_GUILD") or 0) or None)
    ap.add_argument("--source", default="den_debrief.db", type=Path, help="Den Debrief database (supplies the channel list)")
    ap.add_argument("--db", default="den_locations.db", type=Path, help="where results go")
    ap.add_argument("--since", help="only read messages from this date on, YYYY-MM-DD (default: the whole history)")
    ap.add_argument("--channels", help="comma-separated channel IDs to read (default: all the Den Debrief reads)")
    ap.add_argument("--times", action="store_true", help="also match times of day, good morning/night, sleep and wake talk")
    ap.add_argument("--only-times", action="store_true",
                    help="ONLY time-of-day mentions (no places or time zones); writes to den_locations_times.db unless --db is given")
    ap.add_argument("--weak", action="store_true", help="also match seasons, weather, holidays, units (noisy)")
    ap.add_argument("--extra", help="file of your own terms: term<TAB>kind[<TAB>cap|upper]")
    ap.add_argument("--parallel", type=int, default=16, help="slices read at the same time, across all channels (default 16)")
    ap.add_argument("--per-channel", type=int, default=2,
                    help="at most this many at once in one channel (default 2; Discord limits each channel to roughly "
                         "90 messages/s no matter what, --benchmark shows it)")
    ap.add_argument("--slice-threshold", type=int, default=15000, help="channels with more messages than this are sliced")
    ap.add_argument("--slice-msgs", type=int, default=3000, help="aim for about this many messages per slice")
    ap.add_argument("--benchmark", action="store_true", help="measure reading speed at 1-16 at once, write nothing")
    ap.add_argument("--export", type=Path, help="write a CSV of every match (with context) when done")
    ap.add_argument("--export-only", type=Path, metavar="CSV", help="just write the CSV from an existing database")
    ap.add_argument("--fresh", action="store_true", help="forget progress and read everything again")
    args = ap.parse_args()

    if args.only_times:
        args.times = True
        if args.db == Path("den_locations.db"):
            args.db = Path("den_locations_times.db")
    if args.export_only:
        export_csv(sqlite3.connect(args.db), args.export_only)
        return
    if not args.guild:
        sys.exit("--guild is required (or set DISCORD_GUILD in .env).")
    if not args.source.exists():
        sys.exit(f"{args.source} not found: run from the Den Debrief folder, or pass --source.")
    import discord
    token = os.environ.get("DISCORD_TOKEN") or getpass.getpass("Discord bot token: ").strip()
    src = sqlite3.connect(args.source)

    async def go():
        client = discord.Client(intents=discord.Intents.none())
        await client.login(token)
        try:
            if args.benchmark:
                await benchmark(client.http, src, args)
                return
            if args.fresh and args.db.exists():
                args.db.unlink()
            db = open_out(args.db)
            opts = f"times={args.times} only_times={args.only_times} weak={args.weak} extra={args.extra} since={args.since}"
            old = db.execute("SELECT v FROM meta WHERE k='opts'").fetchone()
            if old and old[0] != opts:
                sys.exit(f"{args.db} was made with different options ({old[0]}). Use another --db, or --fresh.")
            db.execute("INSERT OR REPLACE INTO meta VALUES('opts',?)", (opts,))
            end = db.execute("SELECT v FROM meta WHERE k='scan_end'").fetchone()
            scan_end = int(end[0]) if end else time_sf(datetime.now(timezone.utc))
            db.execute("INSERT OR REPLACE INTO meta VALUES('scan_end',?)", (str(scan_end),))
            matcher = Matcher(args.times, args.weak, args.extra, args.only_times)
            jobs = plan_jobs(src, db, args, scan_end)
            await run_jobs(client.http, db, jobs, matcher, args, args.guild)
            print("Matches by kind:", dict(db.execute("SELECT kind,COUNT(*) FROM matches GROUP BY kind ORDER BY 2 DESC").fetchall()))
            if args.export:
                export_csv(db, args.export)
        finally:
            await client.close()

    try:
        asyncio.run(go())
    except KeyboardInterrupt:
        print("\nStopped. Run again to carry on.")


if __name__ == "__main__":
    main()
