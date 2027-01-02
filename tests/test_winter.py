"""Server rules for The Winter Signal. Run from the bot folder: python -m pytest tests/test_winter.py (or python tests/test_winter.py)"""
import pytest
import json, sys
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from aiohttp import web
from utils.arcade import winter

SYD = ZoneInfo("Australia/Sydney")
REC = {"winter_start": "2026-12-13"}
at = lambda d, h=0, m=0, s=0: datetime(2026, 12, d, h, m, s, tzinfo=SYD)

class Fake:
    def __init__(self): self.kv, self.lists, self.sets = {}, {}, {}
    def __call__(self, *a):
        op = a[0]
        if op == "GET": return self.kv.get(a[1])
        if op == "SADD":
            members = self.sets.setdefault(a[1], set())
            added = int(a[2] not in members)
            members.add(a[2])
            return added
        if op == "SMEMBERS": return list(self.sets.get(a[1], set()))
        if op == "SET":
            if "NX" in a and a[1] in self.kv: return None
            self.kv[a[1]] = a[2]; return "OK"
        if op == "DEL": return int(self.kv.pop(a[1], None) is not None)
        if op == "EVAL":
            _, _, _, record_key, members_key, years_key, view, slide, total, timestamp, uid, year = a
            record = json.loads(self.kv.get(record_key) or "{}")
            previous = record.get(view) or {}
            highest = min(int(total), max(int(slide), int(previous.get("slide", 0))))
            record[view] = {
                "slide": highest,
                "total": int(total),
                "completed": highest >= int(total),
                "updated_at": int(timestamp),
            }
            record["updated_at"] = int(timestamp)
            self.kv[record_key] = json.dumps(record)
            self.sets.setdefault(members_key, set()).add(uid)
            self.sets.setdefault(years_key, set()).add(str(year))
            return highest
        if op == "LPUSH": self.lists.setdefault(a[1], []).insert(0, a[2]); return 1
        if op == "LTRIM": self.lists[a[1]] = self.lists.get(a[1], [])[int(a[2]):int(a[3]) + 1]; return "OK"
        if op == "LRANGE": return self.lists.get(a[1], [])[int(a[2]):int(a[3]) + 1]
        raise AssertionError(op)

if not (ROOT / "winter/source.html").exists():  # kept out of git, so it isn't there in CI
    pytest.skip("winter/source.html isn't in this checkout", allow_module_level=True)
SOURCE = (ROOT / "winter/source.html").read_text(encoding="utf-8")
PAGE, SECRET = winter.build(SOURCE)

def fresh():
    winter.cmd = Fake(); winter.cmd.kv["arc:winter"] = json.dumps(SECRET); return winter.cmd

def ans(n): return winter.puzzles()[n - 1]["answer"]
def solve(uid, n, text, now, demo=False): return winter.handle("solve", {"n": n, "answer": text}, REC, uid, demo, now)

def test_days_follow_sydney_midnight():
    d = lambda *a: winter.day(REC, at(*a))
    assert d(13, 0, 0, 0) == 1 and d(13, 23, 59, 59) == 1
    assert d(14, 0, 0, 0) == 2
    assert d(23, 23, 59, 59) == 11
    assert d(24, 0, 0, 0) == 12            # lantern 12 wakes at 00:00 Christmas Eve
    assert d(25, 0, 0, 0) == 12 and d(12, 23, 0) == 1  # capped at both ends
    # a clock in another zone still gets Sydney's answer
    assert winter.day(REC, datetime(2026, 12, 13, 12, 59, tzinfo=ZoneInfo("UTC"))) == 1   # 23:59 on the 13th in Sydney
    assert winter.day(REC, datetime(2026, 12, 13, 13, 0, tzinfo=ZoneInfo("UTC"))) == 2    # 00:00 on the 14th in Sydney

def test_locked_lantern_refuses_even_the_right_answer():
    fresh()
    try: solve("1", 3, ans(3), at(14, 12)); assert False
    except web.HTTPForbidden: pass
    assert winter.progress("1")["lit"] == []

def test_solve_and_normalising():
    fresh()
    assert solve("1", 1, "nope", at(13, 9)) == {"ok": False}
    assert solve("1", 1, "", at(13, 9)) == {"ok": False}
    r = solve("1", 1, " s-l e e p! ", at(13, 9)); assert r["ok"] and r["lit"] == [1] and r["memory"]
    assert solve("1", 1, ans(1), at(13, 9))["lit"] == [1]            # solving twice adds nothing
    assert solve("1", 5, "100", at(17, 9))["ok"]                     # an accepted alternative
    assert solve("1", 2, "Mine craft", at(14, 0, 1))["ok"]

def test_progress_is_per_member_and_catching_up_works():
    fresh()
    for n in range(1, 9): assert solve("a", n, ans(n), at(20, 10))["ok"]   # joins on day 8, catches up in one sitting
    assert winter.progress("a")["lit"] == list(range(1, 9)) and winter.progress("b")["lit"] == []

def test_finish_needs_all_twelve_and_countdown_gate():
    fresh()
    try: winter.handle("finish", {}, REC, "a", False, at(24, 1)); assert False
    except web.HTTPForbidden: pass
    for n in range(1, 13): solve("a", n, ans(n), at(24, 1))
    assert not winter.is_done("a")
    assert winter.handle("finish", {}, REC, "a", False, at(24, 1)) == {"ok": True}
    assert winter.is_done("a") and not winter.is_done("b")

def test_demo_is_separate_open_and_expires():
    f = fresh()
    st = winter.handle("state", {}, REC, "me", True, at(13, 9)); assert st["day"] == 12 and st["demo"] and not st["done"]
    assert solve("me", 12, ans(12), at(13, 9), demo=True)["ok"]       # every lantern open in a demo
    assert winter.progress("me")["lit"] == []                         # the real record is untouched
    assert winter.is_done("me", True) and not winter.is_done("me")
    assert any(k.startswith("ws:d:") for k in f.kv) and not any(k.startswith("ws:p:") for k in f.kv)

def test_hints_never_give_the_whole_word_and_state_hides_answers():
    fresh()
    h = winter.handle("hint", {"n": 1, "h": 99}, REC, "a", False, at(13, 9))["text"]
    assert "_" in h and ans(1) not in h.replace(" ", "")
    solve("a", 1, ans(1), at(13, 9))
    blob = json.dumps(winter.handle("state", {}, REC, "a", False, at(13, 9)))
    for n in range(2, 13): assert ans(n) not in blob.upper() or len(ans(n)) < 4

def test_hints_reveal_random_positions_in_a_stable_order():
    fake = fresh()
    with patch("utils.arcade.winter.random.shuffle", side_effect=lambda order: order.reverse()):
        first = winter.handle("hint", {"n": 1, "h": 1}, REC, "a", False, at(13, 9))
        second = winter.handle("hint", {"n": 1, "h": 2}, REC, "a", False, at(13, 9))
    assert first["text"].endswith("_ _ _ _ P")
    assert second["text"].endswith("_ _ _ E P")
    saved = json.loads(fake.kv["ws:p:a"])
    assert saved["hint_order"]["1"] == [4, 3, 2, 1, 0]
    assert "hint_order" not in winter.handle("state", {}, REC, "a", False, at(13, 9))

def test_tree_validates_and_rate_limits():
    fresh()
    assert winter.handle("orn", {"u": 9, "v": -3, "c": 11}, REC, "a", False)["ok"]
    assert winter.handle("orn", {"u": 0, "v": .5, "c": 1}, REC, "a", False) == {"ok": False}   # too fast
    assert winter.tree() == [{"u": 1.0, "v": .05, "c": 5}]
    try: winter.handle("orn", {"u": "x"}, REC, "b", False); assert False
    except web.HTTPBadRequest: pass

def test_published_page_has_no_answers_memories_or_letter():
    assert '"Dear Den,"' in SOURCE and "Dear Den," not in PAGE
    for z in SECRET["puzzles"]:
        assert z["memory"] not in PAGE and f'"{z["answer"]}"' not in PAGE
    for line in SECRET["letter"][1:]:
        assert line not in PAGE

def test_letter_arrives_only_with_the_twelfth_lantern():
    fresh()
    for n in range(1, 12): assert "letter" not in solve("a", n, ans(n), at(24, 1))
    assert "letter" not in winter.handle("state", {}, REC, "a", False, at(24, 1))
    assert solve("a", 12, ans(12), at(24, 1))["letter"] == SECRET["letter"]
    assert winter.handle("state", {}, REC, "a", False, at(24, 1))["letter"] == SECRET["letter"]

def test_n_farewell_is_hidden_until_the_debrief_is_finished():
    fresh()
    assert "N.\n" not in PAGE and "came back for me" not in PAGE and "came back for me" in SOURCE
    assert SECRET["farewell"][0] == "Oh, you came back for me."
    rec = {**REC, "pages": {"a": "tok"}}
    progress = lambda uid, view, slide, total: winter.cmd("EVAL", "lua", 3, f"debrief:p:2026:{uid}", "debrief:members:2026",
                                                         "debrief:years", view, slide, total, 1, uid, 2026)
    state = lambda uid, demo=False: winter.handle("state", {}, rec, uid, demo, at(24, 1))
    assert "farewell" not in state("a")                       # nothing watched yet
    progress("a", "server", 40, 40)
    assert "farewell" not in state("a")                       # the server story alone isn't the debrief for someone with a page
    progress("a", "personal", 30, 45)
    assert "farewell" not in state("a")                       # not finished
    assert state("a", demo=True)["farewell"] == SECRET["farewell"]   # testers can always preview it
    progress("a", "personal", 45, 45)
    assert state("a")["farewell"] == SECRET["farewell"]
    assert "farewell" not in state("b")                       # somebody else
    progress("b", "server", 40, 40)                           # no personal page: the server story is their debrief
    assert state("b")["farewell"] == SECRET["farewell"]

def test_switch_off_and_unknown_action():
    assert not winter.gate_on({"winter": False}) and winter.gate_on({})
    fresh()
    try: winter.handle("nope", {}, REC, "a", False); assert False
    except web.HTTPNotFound: pass

if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"): v(); print("ok", k)
