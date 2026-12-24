#!/usr/bin/env python3
"""
presence_metrics.py: turn den-debrief-metrics.db into the `pres` / `games` payloads
that Den Debrief slides read (DATA.s.pres, DATA.s.games, and per-user DATA.u.pres / DATA.u.games).

Usage as a library (from server_wrapped.py):
    from presence_metrics import build
    out = build("den-debrief-metrics.db", names={"<user_id>": ("Display Name", "<avatar_url>"), ...})
    data["s"]["pres"]   = out["server"]["pres"]
    data["s"]["games"]  = out["server"]["games"]
    data["u"]["pres"]   = out["users"][user_id]["pres"]      # per-user wrapped
    data["u"]["games"]  = out["users"][user_id]["games"]

Rules taken from the investigation notes:
  * presence figures are ESTIMATED member-hours (24h max gap, consistent transition chains only)
  * online / idle / DND are kept separate; "around" = online + idle + DND
  * January (tracking began 16 Jan) and December (partial) are partial months, so months are
    compared as "average members around at any moment", never as raw totals
  * game detections are NOT playtime; app-like names are split out so they are not called games
"""
import json, re, sqlite3, sys
from datetime import datetime, timezone

# Applications / tools / launchers the activity feed reports alongside games.
APPS = {
    "krita", "dzsalauncher", "curseforge", "mcreator", "visual studio code", "modrinth",
    "echo", "medal", "outplayed", "archivetune", "slimevr", "tmodloader", "lunar client",
    "bluestacks 5", "essential mod", "hang status", "statlocker companion", "crystal launcher",
    "valorant tracker app", "watch together", "chrome", "geforce now", "crunchyroll",
    "pcsx2", "dolphin", "desmume with medal", "cider", "gilla", "universe sandbox",
}

def _is_app(norm):
    return norm in APPS


_PLATFORM_RE = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")


def clean_game(name):
    """\"Grand Theft Auto Online (Xbox Series X|S)\" -> \"Grand Theft Auto Online\": platform tags are noise."""
    out = _PLATFORM_RE.sub("", name or "").strip(" -:\u2013\u2014")
    return out or (name or "").strip()


def _merge_games(rows):
    """Merge rows whose cleaned names collide (same game tagged for two platforms). Rows are dicts with
    k, name, det, users, app; users is the larger of the two (the true union is not known here)."""
    out = {}
    for r in rows:
        nm = clean_game(r["name"])
        key = nm.lower()
        if key in out:
            o = out[key]
            o["det"] += r["det"]
            if "users" in r:
                o["users"] = max(o.get("users", 0), r["users"])
        else:
            out[key] = dict(r, name=nm)
    return sorted(out.values(), key=lambda x: -x["det"])


def _month_span_hours(first_ts, last_ts):
    """Tracked hours per YYYY-MM given the first/last status event (UTC ISO strings)."""
    a = datetime.fromisoformat(first_ts).replace(tzinfo=timezone.utc)
    b = datetime.fromisoformat(last_ts).replace(tzinfo=timezone.utc)
    out, cur = {}, a
    while cur < b:
        nxt = datetime(cur.year + (cur.month == 12), cur.month % 12 + 1, 1, tzinfo=timezone.utc)
        end = min(nxt, b)
        out[f"{cur.year}-{cur.month:02d}"] = (end - cur).total_seconds() / 3600
        cur = nxt
    return out


def build(db_path, names=None, top_n=5, msgs=None, optout=(), only=None, eligible=None):
    """
    names  : {"user_id": (display_name, avatar)}; anyone missing shows as "Mystery member".
    msgs   : {"user_id": message_count} used for the "yet N messages" lines. Pass the counts from
             den_debrief.db so private channels never leak into the slides; falls back to the
             analytics database's own users.message_count when omitted.
    optout : user ids who must never be named in a server-wide presence or games slide.
             They still count towards the totals, they just cannot win a slot.
    only   : if given, the user ids still in the server. Anyone else counts towards the totals but is
             never named, ranked or given a per-user entry.
    eligible: if given, the user ids who interact with the server enough to take a named slot in the resident,
             idler, fortress and solo-game spots (the caller decides what "enough" is). Everyone else still
             counts towards the totals and keeps their own page; they just can't win those slots. The lurker
             award ignores it: that one is for people who are always around and never talk.
    """
    names = names or {}
    here = (lambda u: True) if only is None else {str(u) for u in only}.__contains__
    optout = {str(u) for u in optout}
    ok = (lambda u: True) if eligible is None else (lambda u, _e={str(x) for x in eligible}: str(u) in _e)
    c = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    q = lambda sql, *a: c.execute(sql, a).fetchall()

    first_ts, last_ts = q("select min(timestamp), max(timestamp) from status_changes")[0]
    span = _month_span_hours(first_ts, last_ts)

    # ---- server presence -------------------------------------------------------------
    # Group status stats use the same filters as the slides that name people (opted out, left the server, below
    # the interaction floor), so someone kept out of the individual slides is not in the collective numbers either.
    counted = lambda u: str(u) not in optout and here(u) and ok(u)
    on = idle = dnd = 0.0
    for uid, o_, i_, d_ in q("select user_id,online_hours,idle_hours,dnd_hours from presence_by_user"):
        if counted(uid):
            on += o_ or 0; idle += i_ or 0; dnd += d_ or 0
    around = on + idle + dnd
    by_month = {}
    for uid, m, hrs_ in q("select user_id,month,non_offline_hours from presence_by_user_month"):
        if counted(uid):
            by_month[m] = by_month.get(m, 0) + (hrs_ or 0)
    months = []
    for m in sorted(by_month):
        hrs = span.get(m, 0) or 1
        tot = by_month[m]
        months.append({"m": m, "avg": round(tot / hrs, 1), "hours": round(tot),
                       "partial": m == min(span) or m == max(span)})
    best = max([x for x in months if not x["partial"]] or months, key=lambda x: x["avg"])  # ask about full months only

    # member-seconds online/idle/DND per (week, half-hour UTC), same layout as the server's message bins
    utc = lambda s: (lambda d: d if d.tzinfo else d.replace(tzinfo=timezone.utc))(datetime.fromisoformat(s))
    ubase = int(datetime(utc(first_ts).year, 1, 1, tzinfo=timezone.utc).timestamp()) - 86400
    bins = {}
    for uid, t0, t1 in q("select user_id,start_time,end_time from presence_segments "
                         "where status in ('online','idle','dnd')"):
        if not counted(uid):
            continue
        a, b = utc(t0).timestamp() - ubase, utc(t1).timestamp() - ubase
        while a < b:
            slot = int(a // 1800)
            end = min(b, (slot + 1) * 1800)
            key = slot // 48 // 7 * 48 + slot % 48
            bins[key] = bins.get(key, 0) + end - a
            a = end
    hw = [round(bins.get(i, 0)) for i in range((max(bins, default=0) // 48 + 1) * 48)]

    # member-seconds online/idle/DND per (week, half-hour UTC), same layout as the server's message bins
    utc = lambda s: (lambda d: d if d.tzinfo else d.replace(tzinfo=timezone.utc))(datetime.fromisoformat(s))
    ubase = int(datetime(utc(first_ts).year, 1, 1, tzinfo=timezone.utc).timestamp()) - 86400
    bins = {}
    for uid, t0, t1 in q("select user_id,start_time,end_time from presence_segments "
                         "where status in ('online','idle','dnd')"):
        if not counted(uid):
            continue
        a, b = utc(t0).timestamp() - ubase, utc(t1).timestamp() - ubase
        while a < b:
            slot = int(a // 1800)
            end = min(b, (slot + 1) * 1800)
            key = slot // 48 // 7 * 48 + slot % 48
            bins[key] = bins.get(key, 0) + end - a
            a = end
    hw = [round(bins.get(i, 0)) for i in range((max(bins, default=0) // 48 + 1) * 48)]

    rows = q("""select p.user_id, p.online_hours, p.idle_hours, p.dnd_hours, p.non_offline_hours,
                       coalesce(u.message_count,0)
                from presence_by_user p
                left join users u on u.user_id = p.user_id
                where p.non_offline_hours > 0""")
    people = [dict(id=r[0], on=r[1], idle=r[2], dnd=r[3], tot=r[4], msgs=r[5]) for r in rows]
    if msgs is not None:
        for p in people:
            p["msgs"] = msgs.get(p["id"], 0)
    tracked_days = (datetime.fromisoformat(last_ts) - datetime.fromisoformat(first_ts)).total_seconds() / 86400

    def who(p):
        n, a = names.get(p["id"], (None, None))
        return {"id": p["id"], "name": n, "avatar": a}

    def top(key, n=top_n, pred=lambda p: True, rev=True, named=True):
        return sorted([p for p in people if pred(p) and p["id"] not in optout and here(p["id"])
                       and (not named or ok(p["id"]))], key=key, reverse=rev)[:n]

    residents = [dict(who(p), hours=round(p["tot"]), perday=round(p["tot"] / tracked_days, 1)) for p in top(lambda p: p["tot"])]
    # awards: a member can only win one so the slide spreads the trophies around
    awards, taken = [], set()
    def award(key, icon, sel, val, **extra):
        for p in sel:
            if p["id"] in taken: continue
            taken.add(p["id"])
            awards.append(dict(who(p), key=key, icon=icon, v=val(p), **extra)); return
    award("resident", "🏠", top(lambda p: p["tot"], 5),           lambda p: round(p["tot"]))
    award("idler",    "😴", top(lambda p: p["idle"], 5),          lambda p: round(p["idle"]),
          pct=None)
    award("fortress", "⛔", top(lambda p: p["dnd"], 5),           lambda p: round(p["dnd"]))
    award("lurker",   "👀", top(lambda p: p["tot"] / (p["msgs"] + 1), 8, lambda p: p["tot"] >= 1000, named=False), lambda p: round(p["tot"]),
          msgs=None)
    for a in awards:
        p = next(x for x in people if x["id"] == a["id"])
        a["msgs"] = p["msgs"]
        if a["key"] == "idler": a["pct"] = round(p["idle"] / p["tot"] * 100)
        if a["key"] == "fortress": a["pct"] = round(p["dnd"] / p["tot"] * 100)

    pres = {"hw": hw, "days": tracked_days, 
        "around": round(around), "years": round(around / 8766, 1),
        "split": [round(on / around * 100), round(idle / around * 100), round(dnd / around * 100)],
        "split_h": [round(on), round(idle), round(dnd)],
        "members": len([p for p in people if p["tot"] >= 1 and counted(p["id"])]),
        "months": months, "best": best["m"], "best_avg": best["avg"],
        "residents": residents, "awards": awards,
        "since": first_ts[:10], "upto": last_ts[:10],
        "avg": round(around / (tracked_days * 24), 1),
    }

    # ---- games -----------------------------------------------------------------------
    g = q("select normalized_game, display_name, detection_count, distinct_users from games_summary order by detection_count desc")
    games = _merge_games([dict(k=n, name=d, det=dc, users=du, app=_is_app(n)) for n, d, dc, du in g])
    by_user = {}
    for uid, n, d, dc in q("select user_id, normalized_game, display_name, detection_count from games_by_user order by detection_count desc"):
        by_user.setdefault(uid, []).append(dict(k=n, name=d, det=dc, app=_is_app(n)))
    by_user = {u: _merge_games(L) for u, L in by_user.items()}
    # a game tagged for two platforms is one game: count each person once, whichever tag they were seen with
    seen = {}
    for L in by_user.values():
        for e in L:
            seen[e["name"].lower()] = seen.get(e["name"].lower(), 0) + 1
    for x in games:
        x["users"] = seen.get(x["name"].lower(), x["users"])

    real = [x for x in games if not x["app"]]
    apps = [x for x in games if x["app"]]
    solo = []
    for x in real:
        if x["users"] == 1 and x["det"] >= 100:
            uid = next(u for u, L in by_user.items() if any(e["k"] == x["k"] for e in L))
            if uid in optout or not here(uid) or not ok(uid):
                continue
            w = who({"id": uid})
            solo.append(dict(x, pid=uid, pname=w["name"], pavatar=w["avatar"]))
    solo = solo[:4]
    gm = {
        "top_game": real[:5],
        "top_app": apps[:1],
        "widest": sorted(real, key=lambda x: (-x["users"], -x["det"]))[:5],
        "solo": solo,
        "distinct": len(real), "distinct_apps": len(apps),
        "detections": sum(x["det"] for x in games),
    }

    # ---- per user (for personal wrappeds) ----------------------------------------------
    current = [p for p in people if here(p["id"])]
    ranks = {p["id"]: i + 1 for i, p in enumerate(sorted(current, key=lambda p: -p["tot"]))}
    um = {}
    for uid, rows_ in {r[0]: None for r in q("select user_id from presence_by_user")}.items():
        pm = q("select month, non_offline_hours from presence_by_user_month where user_id=? order by month", uid)
        p = next((x for x in current if x["id"] == uid), None)
        if not p: continue
        mine = by_user.get(uid, [])
        mg = [e for e in mine if not e["app"]][:3]
        um[uid] = {
            "pres": {"hours": round(p["tot"]), "rank": ranks[uid], "of": len(current),
                     "split": [round(p["on"] / p["tot"] * 100), round(p["idle"] / p["tot"] * 100), round(p["dnd"] / p["tot"] * 100)],
                     "perday": round(p["tot"] / tracked_days, 1),
                     "peak_month": max(pm, key=lambda x: x[1])[0] if pm else None,
                     "months": [round(dict(pm).get(f"{first_ts[:4]}-{i:02d}", 0)) for i in range(1, 13)]},
            "games": {"top": mg, "apps": [e for e in mine if e["app"]][:2], "n": len([e for e in mine if not e["app"]])},
        }
    return {"server": {"pres": pres, "games": gm}, "users": um}


if __name__ == "__main__":
    db = sys.argv[1] if len(sys.argv) > 1 else "den-debrief-metrics.db"
    print(json.dumps(build(db)["server"], indent=1, ensure_ascii=False)[:4000])
