"""What the Den Debrief is allowed to show: sensitive channels, and words that may not be used for a stat.

Two rules live here, both kept in one small JSON file (den_review.json, next to the database by default, or
--review-file / DEN_REVIEW_FILE). Nothing in it is a secret, but it is yours: it is not committed.

1. SENSITIVE CHANNELS (venting, support, anything private-ish)
   * Never shown as anyone's top / home / "hung out" / loudest-day channel, nor in the server's channel list.
   * Their messages still count for message totals, ranks, awards, activity charts and every other number.
   * Words typed in them never become a member's own word (signature word, "your top words", the word lists on
     trading cards, your words of the month and of your loudest day). Server-wide word stats still include them.
   A channel is treated as sensitive when its name contains the word sensitive / vent / venting / rant (whole
   words, so "events" and "advent" are fine), or when you mark it in --review, or list it by hand in the file.

   Level-up channels are flagged in --review but left unmarked: you choose.

2. DISALLOWED WORDS, per stat (see STATS). BLOCKED_WORDS (below) are always off limits for the signature, personal,
   month and loudest-day stats; "allow" in the file lifts any of them. Mark a word and it is skipped for that stat; the next best word takes
   its place. An entry is either "word" (nobody gets it for that stat) or "<member id>:word" (only that member).

File format:
    {
      "sensitive_channels": ["sensitive-channel", 123456789],
      "not_sensitive_channels": ["vent-and-event-planning"],
      "disallow": {"signature": ["1234:estrogen"], "month_words": ["pasta"]},
      "allow": {"signature": ["die"]}
    }
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

# stat key -> (title, what it covers)
STATS = {
    "signature": ("Signature words", "the word on each member's card, 'your signature word' slide and soulmate clue"),
    "user_words": ("Personal top words", "'your top words' and the word lists on trading cards / Den Party"),
    "server_words": ("The Den's top words", "the server's top 5 words"),
    "month_words": ("Words of the month", "the server's and each member's word of the month"),
    "day_words": ("Loudest-day words", "the words of the Den's loudest day and of each member's loudest day"),
    "gif_words": ("GIF keywords", "'what the GIFs said'"),
}
CHANNELS = "channels"
SENSITIVE_TOKENS = {"sensitive", "vent", "vents", "venting", "rant", "rants", "ranting"}
SUGGEST_CHANNEL_TOKENS = {"level", "levels", "levelup", "levelups"}  # flagged in --review, never marked for you
SUGGEST_STATS = ("signature", "user_words", "month_words", "day_words")
BLOCKED_WORDS = set((
    "suicide suicidal kms kys die death dead self harm cut cutting depression depressed dysphoria anxiety "
    "starving starve anorexia bulimia hrt trans cis masc ugly urself").split())  # chosen by you; "estrogen" is allowed
SUGGEST_WORDS = set()  # words to flag with a flag symbol in --review without blocking them


def flag(stat, word):
    return stat in SUGGEST_STATS and str(word).lower() in SUGGEST_WORDS


def _tokens(name):
    return set(re.findall(r"[a-z]+", (name or "").lower()))


def default_path(db_path=None):
    env = os.environ.get("DEN_REVIEW_FILE")
    if env:
        return Path(env)
    return Path(db_path).resolve().parent / "den_review.json" if db_path else Path(__file__).resolve().parent / "den_review.json"


class Review:
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.sensitive = []        # ids or names
        self.not_sensitive = []
        self.disallow = {k: set() for k in STATS}
        self.allow = {k: set() for k in STATS}
        if self.path and self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
            except (ValueError, OSError) as e:  # a typo in the file must not stop a render
                print(f"{self.path} ignored: {e}")
                raw = {}
            self.sensitive = list(raw.get("sensitive_channels", []))
            self.not_sensitive = list(raw.get("not_sensitive_channels", []))
            for k, v in (raw.get("disallow") or {}).items():
                self.disallow.setdefault(k, set()).update(str(x).lower() for x in v)
            for k, v in (raw.get("allow") or {}).items():
                self.allow.setdefault(k, set()).update(str(x).lower() for x in v)

    # ----------------------------------------------------------- channels
    @staticmethod
    def _listed(lst, cid, name):
        low = {str(x).lower() for x in lst}
        return str(cid).lower() in low or (name or "").lower() in low

    def channel_is_sensitive(self, cid, name):
        """Whether this one channel (not counting its parent) is sensitive."""
        if self._listed(self.not_sensitive, cid, name):
            return False
        return self._listed(self.sensitive, cid, name) or bool(_tokens(name) & SENSITIVE_TOKENS)

    def sensitive_ids(self, rows):
        """rows: (id, name, parent_id). Threads inherit from their parent channel."""
        by = {r[0]: r for r in rows}
        own = {cid for cid, name, _ in rows if self.channel_is_sensitive(cid, name)}
        out = set(own)
        for cid, _, parent in rows:
            if parent in own and not self._listed(self.not_sensitive, cid, by[cid][1]):
                out.add(cid)
        return out

    # ----------------------------------------------------------- words
    def ok(self, stat, word, uid=None):
        w = str(word).lower()
        if stat in SUGGEST_STATS and w in BLOCKED_WORDS and w not in self.allow.get(stat, ()):
            return False
        d = self.disallow.get(stat)
        if not d:
            return True
        return w not in d and (uid is None or f"{uid}:{w}" not in d)

    def block(self, stat, word, uid=None):
        self.disallow.setdefault(stat, set()).add((f"{uid}:" if uid is not None else "") + str(word).lower())

    # ----------------------------------------------------------- saving
    def save(self):
        if not self.path:
            raise RuntimeError("no review file path")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"sensitive_channels": self.sensitive, "not_sensitive_channels": self.not_sensitive,
                "disallow": {k: sorted(v) for k, v in sorted(self.disallow.items()) if v}}
        if any(self.allow.values()):
            data["allow"] = {k: sorted(v) for k, v in sorted(self.allow.items()) if v}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(self.path)


def load(args, db_path=None):
    return Review(getattr(args, "review_file", None) or default_path(db_path or getattr(args, "db", None)))


# ====================================================================== review sections (shared by CLI + Discord)
class Section:
    """One list to review. Marking an item means: sensitive (channels) or not allowed for this stat (words)."""

    def __init__(self, key, title, blurb, items):
        self.key, self.title, self.blurb = key, title, blurb
        self.items = items            # [{"id": str, "label": str, "marked": bool, "word": str, "uid": int|None, "cid": int|None}]


def channel_section(db, rev, year_start=None, year_end=None, limit=40):
    """Busiest channels, with the ones currently treated as sensitive already marked."""
    rows = db.execute("SELECT id, name, parent_id FROM channels").fetchall()
    sens = rev.sensitive_ids(rows)
    name = {r[0]: r[1] for r in rows}
    parent = {r[0]: r[2] for r in rows}
    counts = {}
    q = "SELECT channel_id, COUNT(*) FROM messages"
    args = ()
    if year_start is not None:
        q += " WHERE ts>=? AND ts<?"
        args = (year_start, year_end)
    for cid, n in db.execute(q + " GROUP BY 1", args):
        top = parent.get(cid) if parent.get(cid) in name else cid   # threads count towards their channel
        counts[top] = counts.get(top, 0) + n
    total = sum(counts.values()) or 1
    ranked = sorted(counts, key=lambda c: -counts[c])
    shown = ranked[:limit] + [c for c in sens if c in counts and c not in ranked[:limit] and parent.get(c) not in name]
    items = [dict(id=str(c), cid=c, word=None, uid=None, marked=c in sens,
                  label=("\u2691 " if _tokens(name.get(c)) & SUGGEST_CHANNEL_TOKENS and c not in sens else "") + f"#{re.sub(r'^[^A-Za-z0-9]+', '', name.get(c) or '?')[:60]}  ({counts[c]:,} msgs, "
                        f"{counts[c] * 100 / total:.1f}%)")
             for c in shown]
    return Section(CHANNELS, "Sensitive channels",
                   "Mark channels that must never be named as someone's top channel. Their messages still count "
                   "everywhere else, but words typed there never become a member's own word.", items)


def word_sections(S, U, rev):
    """The lists the pages would show right now, built from compute()'s output."""
    from collections import Counter, defaultdict

    def uniq(stat, pairs):
        """pairs: (word, who) -> one global item per distinct word."""
        who = defaultdict(list)
        for w, name in pairs:
            if w:
                who[w].append(name)
        items = []
        for w, names in sorted(who.items(), key=lambda kv: (not flag(stat, kv[0]), -len(kv[1]), kv[0])):
            tag = f"{len(names)} members" if len(names) > 1 else (names[0] or "server")
            items.append(dict(id=w, word=w, uid=None, cid=None, marked=False, label=("\u2691 " if flag(stat, w) else "") + f"{w}  ({tag})"))
        return items

    ordered = sorted(U.items(), key=lambda kv: kv[1].get("rank", 10 ** 9))
    out = []
    sig = [dict(id=f"{uid}:{u['word']}", word=u["word"], uid=uid, cid=None, marked=False,
                label=("\u2691 " if flag("signature", u["word"]) else "") + f"{u['name']}: {u['word']}")
           for uid, u in ordered if u.get("word")]
    sig.sort(key=lambda it: not it["label"].startswith("\u2691"))
    out.append(Section("signature", *STATS["signature"], sig))

    # personal top words, plus the words most common on the trading cards (those are in every page's source)
    items = uniq("user_words", [(w, u["name"]) for _, u in ordered for w, _n in (u.get("x") or {}).get("words", [])])
    seen = {i["word"] for i in items}
    cardw = Counter(w for c in S.get("cards", []) for w in (c.get("v") or []))
    extra = [(w, n) for w, n in cardw.most_common() if flag("user_words", w)] + cardw.most_common(80)
    done = set()
    for w, n in extra:
        if w in seen or w in done:
            continue
        done.add(w)
        items.append(dict(id=w, word=w, uid=None, cid=None, marked=False,
                          label=("\u2691 " if flag("user_words", w) else "") + f"{w}  (on {n} cards)"))
    out.append(Section("user_words", *STATS["user_words"], items))

    out.append(Section("server_words", *STATS["server_words"], uniq("server_words", [(w, None) for w, _ in S.get("words", [])])))

    mw = [(w, None) for _, w, _ in S.get("monthwords", [])] + \
         [(w, u["name"]) for _, u in ordered for _m, w, _n in (u.get("x") or {}).get("mw", [])]
    out.append(Section("month_words", *STATS["month_words"], uniq("month_words", mw)))

    dw = [(w, None) for w, _ in ((S.get("busiest") or {}).get("words") or [])] + \
         [(w, u["name"]) for _, u in ordered for w, _n in ((u.get("x") or {}).get("loud") or {}).get("words", [])]
    out.append(Section("day_words", *STATS["day_words"], uniq("day_words", dw)))

    out.append(Section("gif_words", *STATS["gif_words"], uniq("gif_words", [(w, None) for w, _ in S.get("gifkw", [])])))
    return [s for s in out if s.items]


def apply(rev, section, marked_ids):
    """Write one reviewed section into rev. marked_ids = the ids still marked when the person finished."""
    marked = set(marked_ids)
    if section.key == CHANNELS:
        for it in section.items:
            cid, was = it["cid"], it["marked"]
            now = it["id"] in marked
            if now == was:
                continue
            ident = cid
            for lst in (rev.sensitive, rev.not_sensitive):
                lst[:] = [x for x in lst if str(x) != str(ident)]
            (rev.sensitive if now else rev.not_sensitive).append(ident)
        return
    for it in section.items:
        if it["id"] in marked:
            rev.block(section.key, it["word"], it["uid"])


# ====================================================================== terminal front end
def _parse_picks(text, n):
    """'3, 5-8, 12' -> {3,5,6,7,8,12} (1-based, ignoring anything out of range)."""
    picks = set()
    for part in re.split(r"[,\s]+", text.strip()):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if m:
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            picks.update(i for i in range(min(a, b), max(a, b) + 1) if 1 <= i <= n)
    return picks


def run_cli(sections, rev, inp=input, out=print):
    """Walk through each list. Type numbers to toggle them, Enter when the list is right, q to stop reviewing.
    Everything marked so far is saved either way. Returns True if every list was reviewed."""
    done = True
    for si, sec in enumerate(sections, 1):
        marked = {it["id"] for it in sec.items if it["marked"]}
        verb = "sensitive" if sec.key == CHANNELS else "NOT allowed"
        while True:
            out(f"\n[{si}/{len(sections)}] {sec.title}: {sec.blurb}")
            out(f"    [x] = {verb}. Type numbers to toggle (e.g. 3,5-8). Enter = this list is done, q = stop reviewing.")
            half = (len(sec.items) + 1) // 2 if len(sec.items) > 12 else len(sec.items)
            for r in range(half):
                cols = []
                for i in (r, r + half):
                    if i < len(sec.items):
                        it = sec.items[i]
                        cols.append(f"{i + 1:>3} [{'x' if it['id'] in marked else ' '}] {it['label']}"[:46].ljust(46))
                out("  " + "  ".join(cols).rstrip())
            try:
                ans = inp("> ").strip().lower()
            except EOFError:
                ans = "q"
            if ans in ("", "n", "done"):
                break
            if ans in ("q", "quit"):
                done = False
                break
            for i in _parse_picks(ans, len(sec.items)):
                iid = sec.items[i - 1]["id"]
                marked ^= {iid}
        apply(rev, sec, marked)
        rev.save()
        if not done:
            break
    out(f"\nSaved to {rev.path}." if rev.path else "\nReview finished.")
    return done
