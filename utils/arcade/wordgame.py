import json, random, re, asyncio, aiohttp
from utils.arcade.brain import load, save
SRC = "https://raw.githubusercontent.com/harshnative/words-dataset/HEAD/wordsFreq.json"
lock = asyncio.Lock()

async def lists():
    d = load("wordlist")
    if not d:
        async with aiohttp.ClientSession() as s, s.get(SRC) as r:
            r.raise_for_status()
            raw = json.loads(await r.text())
        d = {str(n): sorted((w for w in raw if len(w) == n and re.fullmatch("[a-z]+", w)),
                            key=lambda w: -raw[w])[:15000] for n in range(3, 9)}
        save("wordlist", d)
    return d

BAD = re.compile("vulgar|offensive|slur|slang|plural of|surname|given name", re.I)

async def define(word):
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=4)) as s:
            async with s.get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}") as r:
                if r.status == 404:
                    return ""
                if r.status != 200:
                    print("define", word, "status", r.status)
                    return None
                m = (await r.json())[0]["meanings"][0]
        return f"({m['partOfSpeech']}) {m['definitions'][0]['definition']}"
    except Exception as e:
        print("define", word, "failed:", repr(e))
        return None

async def pick(words, n, half, exclude):  # half keeps daily and solo answers apart
    short = set(words.get(str(n - 1), []))
    top = words[str(n)][:600 if n == 3 else 2500][half::2]
    pool = [w for w in top if w not in exclude and not (w[-1] == "s" and w[:-1] in short)]
    for i, w in enumerate(random.sample(pool, min(30, len(pool)))):
        if i < 6:
            d = await define(w)
            if d == "" or (d and BAD.search(d)):
                continue
        return w
    raise RuntimeError("No new word found")

def marks(guess, word):
    left = [w for g, w in zip(guess, word) if g != w]
    out = ""
    for g, w in zip(guess, word):
        if g == w:
            out += "g"
        elif g in left:
            left.remove(g)
            out += "y"
        else:
            out += "x"
    return out

async def handle(s, action, b, space, today):
    words, uid, daily = await lists(), s["uid"], s["mode"] == "daily"
    n = 5 if daily else max(3, min(8, int(b.get("length", 5))))
    word = None
    if daily:
        day = s.setdefault("day", today)
        async with lock:
            sets = load("words.sets")
            if day not in sets:
                sets[day] = await pick(words, 5, 0, set(sets.values()))
                save("words.sets", sets)
            word = sets[day]

    def current(h):
        g = space(h, s["guild"])
        if daily:
            runs = g["days"].setdefault(day, {})
            return runs.get(uid), runs
        runs = g["solo"].setdefault(uid, [])
        return next((r for r in runs if not r["done"] and len(r["word"]) == n), None), runs

    r, runs = current(load("words"))
    if not r and not daily:
        word = await pick(words, n, 1, {x["word"] for x in runs})
    h = load("words")  # reload: others may have saved while we waited
    r, runs = current(h)
    if not r:
        r = dict(word=word, guesses=[], scores=[], done=False, won=False)
        if daily:
            runs[uid] = r
        else:
            runs.append(r)
    was, out = r["done"], {}
    if action == "guess" and not was:
        guess = str(b.get("guess", "")).lower()
        if len(guess) != len(r["word"]) or (guess not in words[str(n)] and guess != r["word"]):
            out["error"] = "Not in the word list"
        else:
            r["guesses"].append(guess)
            used = len(r["guesses"])
            r["won"] = guess == r["word"]
            r["done"] = r["won"] or used >= 6
            if r["done"]:
                rows = " ".join(marks(x, r["word"]).translate(str.maketrans("gyx", "🟩🟨⬛")) for x in r["guesses"])
                r["scores"] = [7 - used if r["won"] else 0]
                r["grid"] = f"{used if r['won'] else 'X'}/6 {rows}"
    save("words", h)
    out |= dict(guesses=[[x, marks(x, r["word"])] for x in r["guesses"]], length=len(r["word"]),
                done=r["done"], won=r["won"], mode=s["mode"])
    if r["done"]:
        out["answer"] = r["word"]
        try:
            out["definition"] = await define(r["word"])
        except Exception:
            out["definition"] = None
    return out, daily and r["done"] and not was
