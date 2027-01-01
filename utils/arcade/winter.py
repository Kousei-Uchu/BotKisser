"""Server-side puzzle rules for The Winter Signal."""

import json
import random
import re
import unicodedata
from datetime import date, datetime
from zoneinfo import ZoneInfo

from aiohttp import web

from utils.arcade.store import cmd


SYDNEY = ZoneInfo("Australia/Sydney")
PUZZLE_COUNT = 12
DEFAULT_START = "2026-12-13"
DEMO_TTL = 6 * 60 * 60


def build(html: str) -> tuple[str, dict]:
    """Remove answers and story text from the public page, returning those secrets separately."""
    def cut(page, name, blank):
        marker = f"const {name}="
        start = page.index(marker) + len(marker)
        value, end = json.JSONDecoder().raw_decode(page, start)
        return value, page[:start] + json.dumps(blank(value), ensure_ascii=False, separators=(",", ":")) + page[end:]

    puzzles, public_html = cut(
        html,
        "PZ",
        lambda values: [[month, riddle, "", "", []] for month, riddle, *_ in values],
    )
    letter, public_html = cut(public_html, "FIN", lambda _value: [])
    farewell, public_html = cut(public_html, "BYE", lambda _value: [])
    if len(puzzles) != PUZZLE_COUNT:
        raise ValueError(f"Expected {PUZZLE_COUNT} puzzles, found {len(puzzles)}")
    secret = {
        "puzzles": [
            {"answer": answer, "alt": alternatives, "memory": memory}
            for _, _, answer, memory, alternatives in puzzles
        ],
        "letter": letter,
        "farewell": farewell,
    }
    return public_html, secret


def content() -> dict:
    raw = cmd("GET", "arc:winter")
    if not raw:
        raise web.HTTPNotFound(text="Hearthwild has not been published yet")
    return json.loads(raw)


def puzzles() -> list:
    return content()["puzzles"]


def rewards(lit: list[int]) -> dict:
    stored = content()
    result = {"memos": {str(number): stored["puzzles"][number - 1]["memory"] for number in lit}}
    if len(lit) == PUZZLE_COUNT:
        result["letter"] = stored["letter"]
    return result


def normalize(text) -> str:
    decomposed = unicodedata.normalize("NFD", str(text)).upper()
    return re.sub(r"[^A-Z0-9]", "", decomposed)


def day(record: dict, now: datetime | None = None) -> int:
    now = now or datetime.now(SYDNEY)
    start = date.fromisoformat(str(record.get("winter_start") or DEFAULT_START))
    return max(1, min(PUZZLE_COUNT, (now.astimezone(SYDNEY).date() - start).days + 1))


def gate_on(record: dict) -> bool:
    return record.get("winter", True) is not False


def _key(user_id: str, demo: bool) -> str:
    return f"ws:{'d' if demo else 'p'}:{user_id}"


def progress(user_id: str, demo: bool = False) -> dict:
    raw = cmd("GET", _key(user_id, demo))
    record = json.loads(raw) if raw else {}
    lit = {
        int(number)
        for number in record.get("lit", [])
        if str(number).isdigit() and 1 <= int(number) <= PUZZLE_COUNT
    }
    hint_order = record.get("hint_order", {})
    if not isinstance(hint_order, dict):
        hint_order = {}
    return {
        "lit": sorted(lit),
        "met": bool(record.get("met")),
        "done": bool(record.get("done")),
        "hint_order": hint_order,
    }


def _save(user_id: str, demo: bool, record: dict) -> None:
    encoded = json.dumps(record)
    if demo:
        cmd("SET", _key(user_id, True), encoded, "EX", DEMO_TTL)
    else:
        cmd("SET", _key(user_id, False), encoded)


def is_done(user_id: str, demo: bool = False) -> bool:
    return demo or progress(user_id)["done"]


def debrief_finished(user_id: str, record: dict) -> bool:
    """Has this member reached the end of their debrief? The personal story counts; a member with no personal
    page (nothing was rendered for them) finishes with the server story instead."""
    has_page = str((record.get("pages") or {}).get(str(user_id)) or "") != ""
    for year in cmd("SMEMBERS", "debrief:years") or []:
        raw = cmd("GET", f"debrief:p:{year}:{user_id}")
        try:
            stored = json.loads(raw) if raw else {}
        except ValueError:
            continue
        done = lambda view: isinstance(stored.get(view), dict) and bool(stored[view].get("completed"))
        if done("personal") or (not has_page and done("server")):
            return True
    return False


def farewell_for(record: dict, user_id: str, demo: bool) -> dict:
    """N's farewell at the terminal. Testers (demo) can always hear it; everyone else only after finishing the debrief."""
    if not (demo or debrief_finished(user_id, record)):
        return {}
    lines = content().get("farewell")
    return {"farewell": lines} if lines else {}


def tree() -> list:
    result = []
    for raw in cmd("LRANGE", "ws:tree", 0, 149) or []:
        try:
            item = json.loads(raw)
            result.append({"u": float(item["u"]), "v": float(item["v"]), "c": int(item["c"])})
        except (ValueError, KeyError, TypeError):
            continue
    return result


def state(record: dict, user_id: str, demo: bool, now: datetime | None = None) -> dict:
    current = progress(user_id, demo)
    return {
        "day": PUZZLE_COUNT if demo else day(record, now),
        "start": str(record.get("winter_start") or DEFAULT_START),
        "demo": demo,
        "lit": current["lit"],
        "met": current["met"],
        "done": current["done"],
        "orn": tree(),
        **rewards(current["lit"]),
        **farewell_for(record, user_id, demo),
    }


def _puzzle_number(body: dict) -> int:
    try:
        number = int(body.get("n"))
    except (TypeError, ValueError) as exc:
        raise web.HTTPBadRequest(text="Bad lantern") from exc
    if not 1 <= number <= PUZZLE_COUNT:
        raise web.HTTPBadRequest(text="Bad lantern")
    return number


def handle(action: str, body: dict, record: dict, user_id: str, demo: bool, now: datetime | None = None) -> dict:
    """Validate one game action and return only data that is safe for the browser."""
    if action == "state":
        return state(record, user_id, demo, now)
    if action == "tree":
        return {"orn": tree()}
    if action == "merge":
        current = progress(user_id, demo)
        lit = list(current["lit"])
        for n in body.get("lit", []):
            try:
                n = int(n)
            except (TypeError, ValueError):
                continue
            if 1 <= n <= PUZZLE_COUNT and n not in lit:
                lit.append(n)
        current["lit"] = sorted(set(lit))
        if body.get("met"):
            current["met"] = True
        if body.get("done") and len(current["lit"]) >= PUZZLE_COUNT:
            current["done"] = True
        _save(user_id, demo, current)
        return {"ok": True, **state(record, user_id, demo, now)}
    if action == "met":
        current = progress(user_id, demo)
        current["met"] = True
        _save(user_id, demo, current)
        return {"ok": True}
    if action == "orn":
        try:
            ornament = {
                "u": max(-1.0, min(1.0, float(body["u"]))),
                "v": max(0.05, min(1.0, float(body["v"]))),
                "c": int(body["c"]) % 6,
            }
        except (KeyError, TypeError, ValueError) as exc:
            raise web.HTTPBadRequest(text="Bad ornament") from exc
        if not cmd("SET", f"ws:orn:{user_id}", 1, "NX", "EX", 1):
            return {"ok": False}
        cmd("LPUSH", "ws:tree", json.dumps(ornament))
        cmd("LTRIM", "ws:tree", 0, 149)
        return {"ok": True}

    number = _puzzle_number(body) if action in {"solve", "hint"} else None
    if number is not None and number > (PUZZLE_COUNT if demo else day(record, now)):
        raise web.HTTPForbidden(text="This lantern is still asleep")
    if action == "hint":
        current = progress(user_id, demo)
        answer = puzzles()[number - 1]["answer"]
        visible = max(1, min(int(body.get("h") or 1), len(answer) - 1))
        order = current["hint_order"].get(str(number))
        valid_order = (
            isinstance(order, list)
            and len(order) == len(answer)
            and all(type(index) is int for index in order)
            and sorted(order) == list(range(len(answer)))
        )
        if not valid_order:
            order = list(range(len(answer)))
            random.shuffle(order)
            current["hint_order"][str(number)] = order
            _save(user_id, demo, current)
        revealed = set(order[:visible])
        return {"text": f"{len(answer)} letters:  " + " ".join(
            letter if index in revealed else "_" for index, letter in enumerate(answer)
        )}
    if action == "solve":
        current = progress(user_id, demo)
        puzzle = puzzles()[number - 1]
        guess = normalize(body.get("answer", ""))
        accepted = {normalize(answer) for answer in puzzle.get("alt", [])}
        if not guess or (guess != normalize(puzzle["answer"]) and guess not in accepted):
            return {"ok": False}
        if number not in current["lit"]:
            current["lit"] = sorted([*current["lit"], number])
            _save(user_id, demo, current)
        return {"ok": True, "lit": current["lit"], "memory": puzzle["memory"], **rewards(current["lit"])}
    if action == "finish":
        current = progress(user_id, demo)
        if len(current["lit"]) < PUZZLE_COUNT:
            raise web.HTTPForbidden(text="Not every lantern is lit")
        if not current["done"]:
            current["done"] = True
            _save(user_id, demo, current)
        return {"ok": True}
    raise web.HTTPNotFound(text="Not found")
