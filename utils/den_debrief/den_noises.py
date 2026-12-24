"""Silly noise slides: woofs, meows, awoos and friends, plus :3."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

LIST = Path(__file__).with_name("den_noises.json")  # {"bark": ["woof", ...], ...}; without it the patterns below are used

SCHEMA = """
CREATE TABLE IF NOT EXISTS noises(
  channel_id INTEGER, day TEXT, msg INTEGER, user_id INTEGER, ts INTEGER, kind TEXT, word TEXT, n INTEGER,
  PRIMARY KEY(msg, kind, word));
"""
KINDS = {k: (label, re.compile(p)) for k, label, p in (
    ("bark", "Woof", r"w+o{1,}f+|w+r+u+f+|a+r+f+|b+a+r+k+|b+o+r+k+"),
    ("meow", "Meow", r"m+e+o+w+|m+i+a+o*u*w+|m+r+o+w+|m+r+a+o+w+|m+r{2,}[pa]*|m+e+w+"),
    ("nya", "Nya", r"(?:n+y+a+h*)+"),
    ("awoo", "Awoo", r"a+w+o{2,}"),
    ("rawr", "Rawr", r"r+a+w+r+"),
    ("grr", "Grr", r"g+r{2,}"),
    ("purr", "Purr", r"p+u+r{2,}"),
    ("chirp", "Chirp", r"c+h+i+r+p+|s+q+u+e+a+k+"),
    ("farm", "Moo & quack", r"m+o{2,}|q+u+a+c+k+|r+i+b+b+i+t+"),
)}
FACE = re.compile(r"(?<![\w:<])>?[:;=xX]-?3+[cC]?(?![\w:])")
JUNK = re.compile(r"```.*?```|`[^`]*`|https?://\S+|<a?:\w+:\d+>|<[@#][!&]?\d+>", re.S)


HORSE = 863166412255920148  # inside joke: Astra is a horse


def squash(w):
    """'woooooof' -> 'wooof', so every stretch of a word counts as one entry."""
    return re.sub(r"(.)\1{3,}", r"\1\1\1", w)


def find(text):
    """Counter of (kind, word): every space-separated word (kind ''), plus ':3' and friends (kind 'face')."""
    text = JUNK.sub(" ", text or "")
    out = Counter(("face", ":3") for _ in FACE.findall(text))
    for w in FACE.sub(" ", text).lower().split():
        w = w.strip(".,!?;:*~_-+=^\"'`()[]{}<>|\\/…“”‘’")
        if w and "@" not in w and any(c.isalpha() for c in w):
            out[("", w[:80])] += 1
    return out


def matcher():
    """word -> kind (or None), from den_noises.json if it exists."""
    if LIST.exists():
        table = {squash(w.lower()): k for k, ws in json.loads(LIST.read_text("utf-8")).items() for w in ws}
        return lambda w: table.get(squash(w))
    return lambda w: next((k for k, (_, rx) in KINDS.items() if rx.fullmatch(w)), None)


def label(k):
    return KINDS[k][0] if k in KINDS else k.title()


def build(db, start, end, present, name_of, avatar_of, skip=()):
    """(server stats, {uid: personal stats}). Needs the messages table for chains."""
    skip = set(skip)
    kinds, faces, total = Counter(), Counter(), 0
    per, spell, longest, noisy = defaultdict(Counter), defaultdict(Counter), {}, defaultdict(int)
    kind_of, tally = matcher(), Counter()
    for cid, mid, uid, kind, word, n in db.execute(
            "SELECT channel_id,msg,user_id,kind,word,n FROM noises WHERE ts>=? AND ts<?", (start, end)):
        if cid in skip:
            continue
        if kind == "face":
            faces[uid] += n
            continue
        tally[squash(word)] += n
        kind = kind_of(word)
        if not kind:
            continue
        kinds[kind] += n
        total += n
        noisy[mid] += n
        per[uid][kind] += n
        spell[uid][word] += n
        if len(word) > len(longest.get((uid, kind), "")):
            longest[(uid, kind)] = word
    folder = db.execute("PRAGMA database_list").fetchone()[2]
    if folder:  # the word list to sort through: next to the database, never in the published folder
        Path(folder).with_name("noise_words.tsv").write_text(
            "".join(f"{w}\t{n}\n" for w, n in tally.most_common()), "utf-8")
    if not total and not faces:
        return None, {}

    def who(uid, **kw):
        return dict(name=name_of(uid), avatar=avatar_of(uid), **kw)

    # chain: noisy messages back to back in one channel, under 2 minutes apart, 2+ people
    best, run, people, prev = (0, 0), 0, set(), (None, 0)
    for cid, mid, uid, ts in db.execute(
            "SELECT channel_id,id,author_id,ts FROM messages WHERE ts>=? AND ts<? ORDER BY channel_id,ts,id", (start, end)):
        if cid in skip:
            continue
        if cid != prev[0] or ts - prev[1] > 120 or mid not in noisy:
            run, people = 0, set()
        if mid in noisy:
            run += 1
            people.add(uid)
            if len(people) > 1 and run > best[0]:
                best = (run, len(people))
        prev = (cid, ts)

    awards = []
    for title, icon, score in (("Top Woofer", "🐶", lambda u: per[u]["bark"]),
                               ("Head Meower", "🐱", lambda u: per[u]["meow"] + per[u]["nya"]),
                               ("Champion Howler", "🌕", lambda u: per[u]["awoo"]),
                               ("Widest Repertoire", "🎼", lambda u: len(per[u])),
                               (":3 Connoisseur", "✨", lambda u: faces[u])):
        ids = [u for u in set(per) | set(faces) if present(u)]
        u = max(ids, key=score, default=None)
        if u is not None and score(u):
            awards.append(who(u, title=title, icon=icon, v=score(u)))
    if present(HORSE):
        awards.append(who(HORSE, title="Resident Horse", icon="🐴", v="neigh"))
    awoos = [(len(w), u, w) for (u, k), w in longest.items() if k == "awoo" and present(u)]
    top = max(awoos, default=None)
    server = dict(
        total=total, faces=sum(faces.values()), chain=best[0], chainppl=best[1], awards=awards,
        board=[[label(k), n, round(n * 100 / total, 1)] for k, n in kinds.most_common()],
        awoo=who(top[1], word=top[2], len=top[0]) if top else None)
    users = {}
    for u in set(per) | set(faces):
        c = per[u]
        t = sum(c.values())
        users[u] = dict(
            total=t, faces=faces[u],
            board=[[label(k), n, round(n * 100 / t, 1)] for k, n in c.most_common(5)],
            word=spell[u].most_common(1)[0][0] if t else None,
            long=max((w for (i, _), w in longest.items() if i == u), key=len, default=None))
    return server, users
