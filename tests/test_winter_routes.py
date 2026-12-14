"""Gate routes of the Activity server (web.py), with the Redis store faked. python tests/test_winter_routes.py"""
import asyncio, json, os, sys, tempfile, time, types
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DISCORD_APP_ID", "1")
os.environ.setdefault("CLIENT_SECRET", "test-progress-signing-secret")
sys.path.insert(0, str(ROOT / "tests"))
import test_winter as tw                      # reuses the fake store
cm = types.ModuleType("utils.config_manager")  # on Vercel the config manager is a stub too (see deploy.py)
cm.ConfigManager = type("ConfigManager", (), {"__init__": lambda s, f: None, "load_config": lambda s: {}})
sys.modules["utils.config_manager"] = cm
from utils.arcade import store
from utils.arcade import winter
fake = tw.Fake()
store.cmd = winter.cmd = fake
from utils.arcade import web as W
fake.kv["arc:winter"] = json.dumps(tw.SECRET)
site_temp = tempfile.TemporaryDirectory()
site = Path(site_temp.name)
(site / "winter").mkdir()  # web.py reads the built page relative to the site folder
(site / "winter/hearthwild.html").write_text(tw.PAGE, encoding="utf-8")
from aiohttp import web
W.load = lambda name: REC if name == "debrief" else {}
future = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 86400 * 5))   # a release five days away (read as Sydney time)
REC = {"pages": {}, "base": "rxyz", "release": future, "winter": True, "winter_start": "2026-12-13", "debug_ids": ["9"], "debug_key": "k3y"}

class Sessions(dict):
    local = {}
W.game.sessions = Sessions({"s1": dict(uid="1", mode="debrief"), "dbg": dict(uid="9", mode="debug"), "dbg_other": dict(uid="2", mode="debug")})

def test_winter_state_indexes_real_members_but_not_demo_sessions():
    call("POST", "/api/winter/state", {"session": "s1"})
    call("POST", "/api/winter/state", {"session": "dbg"})
    assert fake.sets["ws:members"] == {"1"}

def run_route(method, path, body=None, headers=None):
    previous = Path.cwd()
    winter.cmd = W.cmd = fake
    os.chdir(site)
    try:
        return asyncio.run(W.route(method, path, body or {}, headers or {}))
    finally:
        os.chdir(previous)

def call(method, path, body=None, headers=None):
    try: return json.loads(run_route(method, path, body, headers).text)
    except web.HTTPException as e: return e.status

def test_member_who_has_not_finished_goes_to_hearthwild_never_the_countdown():
    r = call("POST", "/api/debrief", {"session": "s1"}); assert r["winter"] and "release" not in r
    r = call("POST", "/api/debrief", {"session": "s1", "go": "countdown"}); assert r["winter"] and "teaser" not in r   # asking is not enough

def test_member_who_finished_gets_the_choice_then_the_countdown():
    fake.kv["ws:p:1"] = json.dumps({"lit": list(range(1, 13)), "met": True, "done": True})
    r = call("POST", "/api/debrief", {"session": "s1"}); assert r["winter"]                 # the game shows "visit again / continue"
    r = call("POST", "/api/debrief", {"session": "s1", "go": "countdown"}); assert r["teaser"] and r["release"]

def test_demo_session_sees_hearthwild_then_may_continue():
    r = call("POST", "/api/debrief", {"session": "dbg"}); assert r["winter"]
    assert call("POST", "/api/debrief", {"session": "dbg", "go": "countdown"})["teaser"]
    assert call("POST", "/api/debrief", {"session": "dbg_other", "go": "countdown"})["winter"]   # debug mode needs an allowed ID

def test_only_an_allowed_tester_can_preview_the_debrief():
    preview = run_route("POST", "/api/debrief", {"session": "dbg", "go": "debrief"})
    assert "url" in json.loads(preview.text) and "track=1" not in json.loads(preview.text)["url"]
    assert preview.cookies[W.PROGRESS_COOKIE]["max-age"] == "0"
    assert "release" not in call("POST", "/api/debrief", {"session": "dbg", "go": "debrief"})
    for s in ("s1", "dbg_other"):
        r = call("POST", "/api/debrief", {"session": s, "go": "debrief"}); assert r["winter"] and r["url"] == "/winter"

def test_real_debrief_progress_is_signed_persistent_and_monotonic():
    old = dict(REC)
    REC.update(winter=False, release="", pages={"1": "member-page"})
    try:
        opened = run_route("POST", "/api/debrief", {"session": "s1"})
        response = json.loads(opened.text)
        assert response["url"].endswith("?guided&track=1")
        set_cookie = opened.cookies[W.PROGRESS_COOKIE]
        assert set_cookie["httponly"] and set_cookie["secure"]
        cookie = f"{W.PROGRESS_COOKIE}={set_cookie.value}"
        headers = {"Cookie": cookie}

        assert call("POST", "/api/debrief/progress", {
            "year": 2026, "view": "server", "slide": 4, "total": 58,
        }, headers) == {"ok": True}
        assert call("POST", "/api/debrief/progress", {
            "year": 2026, "view": "server", "slide": 2, "total": 58,
        }, headers) == {"ok": True}
        assert call("POST", "/api/debrief/progress", {
            "year": 2026, "view": "personal", "slide": 3, "total": 29,
        }, headers) == {"ok": True}
        record = json.loads(fake.kv["debrief:p:2026:1"])
        assert record["server"]["slide"] == 4 and not record["server"]["completed"]
        assert record["personal"]["slide"] == 3 and not record["personal"]["completed"]
        assert fake.sets["debrief:members:2026"] == {"1"}
        assert fake.sets["debrief:years"] == {"2026"}
    finally:
        REC.clear()
        REC.update(old)

def test_debrief_progress_rejects_missing_or_invalid_identity_and_inputs():
    old = dict(REC)
    try:
        assert call("POST", "/api/debrief/progress", {
            "year": 2026, "view": "server", "slide": 1, "total": 58,
        }) == 401
        REC["pages"] = {"1": "member-page"}
        headers = {"Cookie": f"{W.PROGRESS_COOKIE}={W.progress_cookie('1', True)[:-1]}x"}
        assert call("POST", "/api/debrief/progress", {
            "year": 2026, "view": "server", "slide": 1, "total": 58,
        }, headers) == 401
        headers = {"Cookie": f"{W.PROGRESS_COOKIE}={W.progress_cookie('1')}"}
        assert call("POST", "/api/debrief/progress", {
            "year": 2026, "view": "personal", "slide": 1, "total": 29,
        }, headers) == 403
        headers = {"Cookie": f"{W.PROGRESS_COOKIE}={W.progress_cookie('1', True)}"}
        assert call("POST", "/api/debrief/progress", {
            "year": 2026, "view": "personal", "slide": 1, "total": 29,
        }, headers) == {"ok": True}
        assert call("POST", "/api/debrief/progress", {
            "year": 2026, "view": "server", "slide": 59, "total": 58,
        }, headers) == 400
    finally:
        REC.clear()
        REC.update(old)

def test_browser_countdown_needs_the_test_key():
    assert call("POST", "/api/countdown", {}) == 403
    assert call("POST", "/api/countdown", {"debug": "wrong"}) == 403
    assert call("POST", "/api/countdown", {"debug": "k3y"})["url"].endswith("index.html")

def test_after_release_hearthwild_still_comes_first():
    REC["release"] = "2020-01-01T00:00:00"
    for body in ({"session": "dbg_other"}, {"session": "dbg_other", "go": "countdown"}):
        r = call("POST", "/api/debrief", body); assert r["winter"] and r["url"] == "/winter"
    assert call("POST", "/api/countdown", {}) == 403                       # no way round it from a browser
    assert call("POST", "/api/countdown", {"debug": "k3y"})["url"].endswith("index.html")
    fake.kv["ws:p:1"] = json.dumps({"lit": list(range(1, 13)), "met": True, "done": True})
    assert call("POST", "/api/winter/state", {"session": "s1"})["open"] is True
    assert call("POST", "/api/debrief", {"session": "s1"})["winter"]       # still asked: visit again, or continue
    r = call("POST", "/api/debrief", {"session": "s1", "go": "countdown"}); assert "teaser" not in r and "/rxyz/" in r["url"]
    REC["winter"] = False                                                   # switched off: straight to the debrief
    assert "/rxyz/" in call("POST", "/api/debrief", {"session": "dbg_other"})["url"]; REC["winter"] = True
    REC["release"] = future; REC["winter"] = False
    assert call("POST", "/api/debrief", {"session": "dbg_other"})["teaser"]; REC["winter"] = True

def test_winter_api_needs_a_session_and_serves_a_page_without_answers():
    assert call("POST", "/api/winter/state", {"session": "nope"}) == 401
    st = call("POST", "/api/winter/state", {"session": "s1"}); assert st["day"] >= 1 and st["done"] and not st["demo"]
    assert call("POST", "/api/winter/state", {"session": "dbg"})["demo"] is True
    assert run_route("GET", "/winter").text == tw.PAGE

def test_tester_can_open_another_members_page_and_nobody_else_can():
    REC["pages"]["2"] = "tok2"; REC["winter"] = True; REC["release"] = future     # before release, Hearthwild still on
    W.game.sessions.update({"v_ok": dict(uid="9", mode="view:2"), "v_no": dict(uid="1", mode="view:2"),
                            "v_none": dict(uid="9", mode="view:7"), "v_bad": dict(uid="9", mode="view:x")})
    r = call("POST", "/api/debrief", {"session": "v_ok"})
    assert "/rxyz/u/tok2.html" in r["url"] and "track" not in r["url"] and "winter" not in r   # straight to their page, no progress recorded
    assert call("POST", "/api/debrief", {"session": "v_no"}) == 403          # not in debug_user_ids
    assert call("POST", "/api/debrief", {"session": "v_none"}) == 404        # no personal page
    assert "winter" in call("POST", "/api/debrief", {"session": "v_bad"})     # junk after "view:" is an ordinary session
    del REC["pages"]["2"]

if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"): v(); print("ok", k)
