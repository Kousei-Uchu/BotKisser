"""Shoals, Anchor, Ladder, Echo and Fathom. All answers stay on the server."""
import random, time, asyncio
from collections import Counter
from utils.arcade.brain import load, save, norm, llm
from utils.arcade.wordgame import lists

GAMES = ("shoals", "anchor", "ladder", "echo", "fathom")
DAILY_ONLY = ("echo", "fathom")
lock = asyncio.Lock()
ECHO = [f"Name {x}" for x in ("a pizza topping|a zoo animal|a board game|something in a fridge|a superpower|a holiday destination|a fruit|a musical instrument|a reason to be late|a breakfast food|a colour for a car|a school subject|something cold|a pet name|a sport|a movie snack|an ice cream flavour|something you lose often|a job from childhood dreams|a thing at the beach".split("|"))]
FACTS = [("Height of Mount Everest in metres", 8849), ("Bones in an adult human", 206), ("Keys on a standard piano", 88),
    ("UN member states", 193), ("Height of the Burj Khalifa in metres", 828), ("Elements on the periodic table", 118),
    ("Speed of light in km per second", 299792), ("Average distance to the Moon in km", 384400), ("Earth’s equator in km", 40075),
    ("A marathon in metres", 42195), ("Cards in a tarot deck", 78), ("Squares on a chessboard", 64), ("Minutes in a week", 10080),
    ("Height of Mount Fuji in metres", 3776), ("Height of Kilimanjaro in metres", 5895), ("Height of K2 in metres", 8611),
    ("Boiling point of water in Fahrenheit", 212), ("Teeth in a full adult set", 32), ("Dots on a six-sided die", 21), ("Pips in a double-six domino set", 168)]

def near(a, b):
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1

def climb(words):
    common, used = set(words["4"][:1500]), {p["start"] for p in load("ladder.sets").values()}
    for start in random.sample(sorted(common - used), 200):
        front, seen = [start], {start}
        for par in range(1, 6):
            front = [w for w in common - seen if any(near(w, f) for f in front)]
            seen |= set(front)
            if par >= 4 and front:
                return {"start": start, "goal": random.choice(front), "par": par}
    raise RuntimeError("Couldn’t build a ladder")

async def invent(slug, old):
    """A new Echo prompt or Fathom question, once the built-in ones are used up."""
    if slug == "echo":
        seen = {norm(x) for x in ECHO} | {norm(p["prompt"]) for p in old if "prompt" in p}
        ask = 'Write a party-game prompt starting "Name " with many possible short answers, no full stop. JSON only: {"prompt":"..."}'
    else:
        seen = {norm(q) for q, _ in FACTS} | {norm(p["q"]) for p in old if "q" in p}
        ask = 'Write a number-guessing trivia question with one settled whole-number answer that never changes over time. State the unit, no question mark. JSON only: {"q":"...","a":123}'
    for _ in range(3):
        v = await llm(ask, f"Do not repeat: {sorted(seen)[-200:]}")
        if slug == "echo":
            text = str(v.get("prompt", "")).strip(" .")
            if text.startswith("Name ") and norm(text) not in seen:
                return {"prompt": text}
        else:
            q, a = str(v.get("q", "")).strip(" ?."), v.get("a")
            if q and isinstance(a, int) and a > 0 and norm(q) not in seen:
                check = await llm('Answer with a whole number. JSON only: {"a":123}', q)
                if isinstance(check.get("a"), int) and abs(check["a"] - a) <= a * 0.01:  # second opinion
                    return {"q": q, "a": a}
    raise RuntimeError("Couldn’t write a new question. Try again.")

async def make(slug):
    old = list(load(f"{slug}.sets").values())
    if slug in DAILY_ONLY:
        pool = ECHO if slug == "echo" else FACTS
        fresh = [i for i in range(len(pool)) if i not in [p.get("i") for p in old]]
        if not fresh:
            return await invent(slug, old)
        return {"i": random.choice(fresh)}
    if slug == "shoals":
        for _ in range(3):
            v = await llm("Make a Connections-style word-grouping puzzle: four groups of four, 16 different single words. Each group has a specific rule that can be stated in a few words, not a vague theme. Every word fits exactly one group: avoid words with several common meanings, plurals mixed with singulars, and proper nouns. Make one group easy, one medium and two harder. "
                          'JSON only: {"groups":[{"name":"...","words":["a","b","c","d"]}]}',
                          f"Do not reuse these themes: {[g['name'] for p in old[-100:] for g in p['groups']]}")
            groups = [{"name": g["name"], "words": [w.upper() for w in g["words"]]} for g in v["groups"]]
            tiles = [w for g in groups for w in g["words"]]
            if len(groups) == 4 and all(len(g["words"]) == 4 for g in groups) and len(set(tiles)) == 16:
                return {"groups": groups, "tiles": random.sample(tiles, 16)}
        raise RuntimeError("Puzzle generation failed. Try again.")
    words = await lists()
    if slug == "ladder":
        return climb(words)
    base = random.choice([w for w in words["7"][:3000] if w not in [p["base"] for p in old]])
    return {"base": base, "anchor": random.choice(base), "letters": "".join(random.sample(base, 7))}

async def handle(slug, s, action, b, space, today):
    if slug in DAILY_ONLY:
        s["mode"] = "daily"
    daily, uid = s["mode"] == "daily", s["uid"]
    words = await lists() if slug in ("anchor", "ladder") else None
    day = s.setdefault("day", today)

    def current(h):
        g = space(h, s["guild"])
        runs = g["days"].setdefault(day, {}) if daily else g["solo"].setdefault(uid, [])
        r = runs.get(uid) if daily else (runs[-1] if runs else None)
        if r and not daily and r["done"] and b.get("fresh"):
            r = None
        return g, runs, r

    async with lock:
        _, runs, r = current(load(slug))
        key = r["key"] if r else f"day:{day}" if daily else f"solo:{len(runs)}"
        sets = load(f"{slug}.sets")
        if key not in sets:
            sets[key] = await make(slug)
            save(f"{slug}.sets", sets)
    p = sets[key]
    h = load(slug)
    g, runs, r = current(h)
    if not r:
        r = dict(key=key, scores=[], done=False, moves=[], start=time.time(), bad=0)
        if daily:
            runs[uid] = r
        else:
            runs.append(r)
    was, v, out = r["done"], str(b.get("value", ""))[:80].strip(), {"input": True, "log": []}
    move = action == "move" and not was and v != ""

    def end(score, grid):
        r.update(done=True, scores=[score], grid=grid)

    if slug == "shoals":
        left = lambda: [x for x in p["groups"] if x["name"] not in r["moves"]]
        if move:
            chosen = set(v.split("|"))
            hit = next((x for x in left() if set(x["words"]) == chosen), None)
            if hit:
                r["moves"].append(hit["name"])
            elif len(chosen) == 4 and chosen <= set(p["tiles"]):
                r["bad"] += 1
                out["error"] = "One away" if any(len(chosen & set(x["words"])) == 3 for x in left()) else "Not a shoal"
            n = len(r["moves"])
            if n == 4 or r["bad"] >= 4:
                end(n + (4 - r["bad"] if n == 4 else 0), "🟩" * n + "⬛" * (4 - n))
        found = [w for x in p["groups"] if x["name"] in r["moves"] for w in x["words"]]
        shown = p["groups"] if r["done"] else [x for x in p["groups"] if x["name"] in r["moves"]]
        out.update(title="Shoals", text=f"Pick four that belong together. Mistakes left: {4 - r['bad']}", input=False,
                   chips=[] if r["done"] else [w for w in p["tiles"] if w not in found], pick=4,
                   log=[f"{x['name']}: {', '.join(x['words'])}" for x in shown])
    elif slug == "anchor":
        remain = r["start"] + 90 - time.time()
        if not was and remain <= 0:
            end(sum(len(w) - 2 for w in r["moves"]), f"{len(r['moves'])} words")
        elif move:
            w = v.lower()
            if 3 <= len(w) <= 7 and p["anchor"] in w and not Counter(w) - Counter(p["base"]) and w in words[str(len(w))] and w not in r["moves"]:
                r["moves"].append(w)
            else:
                out["error"] = "Not allowed, or already found"
        out.update(title="Anchor", text=f"Use {p['anchor'].upper()} in every word, three letters or more.",
                   chips=list(p["letters"].upper()), log=r["moves"][::-1], left=max(0, remain))
    elif slug == "ladder":
        last = r["moves"][-1] if r["moves"] else p["start"]
        if move:
            w = v.lower()
            if w == "give up":
                end(0, "gave up")
            elif near(last, w) and w in words["4"][:8000]:
                r["moves"].append(w)
                last = w
                if w == p["goal"]:
                    n = len(r["moves"])
                    end(max(1, 20 - 2 * max(0, n - p["par"])), f"{n} steps")
            else:
                out["error"] = "Change exactly one letter to make a word"
        out.update(title="Pressure Ladder", text=f"{p['start'].upper()} to {p['goal'].upper()}, one letter at a time. Par {p['par']}.",
                   log=[p["start"], *r["moves"]])
    elif slug == "echo":
        if move and norm(v):
            r.update(moves=[norm(v)], done=True, grid="🔊")
            said = Counter(x["moves"][0] for x in runs.values() if x["done"])
            for x in runs.values():
                if x["done"]:
                    x["scores"] = [said[x["moves"][0]] - 1]
        out.update(title="Echo", text=(p.get("prompt") or ECHO[p["i"]]) + ". Score a point for each player who says the same.",
                   log=[f"You said {r['moves'][0]}. Matches so far: {r['scores'][0]}"] if r["done"] else [])
    else:
        question, answer = (p["q"], p["a"]) if "q" in p else FACTS[p["i"]]
        if move:
            try:
                guess = float(v.replace(",", ""))
                score = round(100 * max(0, 1 - abs(guess - answer) / answer))
                r["moves"] = [v]
                end(score, f"{score}%")
            except ValueError:
                out["error"] = "Type a number"
        out.update(title="Fathom", text=question + "?",
                   log=[f"You said {r['moves'][0]}. The answer is {answer:,}."] if r["done"] else [])
    save(slug, h)
    out.update(done=r["done"], score=sum(r["scores"]), mode=s["mode"])
    return out, daily and r["done"] and not was
