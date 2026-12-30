import time

import pytest

from utils.arcade import music


@pytest.fixture(autouse=True)
def store(monkeypatch):
    data = {}

    def cmd(op, key, *args):
        if op == "GET":
            return data.get(key)
        if op == "MGET":
            return [data.get(k) for k in (key, *args)]
        if op == "SET":
            data[key] = str(args[0])
        elif op == "DEL":
            data.pop(key, None)
        elif op in ("RPUSH", "LPUSH"):
            for value in args:
                data.setdefault(key, []).insert(0 if op == "LPUSH" else len(data[key]), value)
        elif op == "LPOP":
            return data[key].pop(0) if data.get(key) else None
        elif op == "LRANGE":
            return list(data.get(key, []))[args[0]:args[1] + 1]
        elif op == "LLEN":
            return len(data.get(key, []))
        elif op == "LTRIM":
            data[key] = data.get(key, [])[:args[1] + 1]
        elif op == "LREM":
            data[key].remove(args[1])
            return 1

    monkeypatch.setattr(music, "cmd", cmd)
    return data


def songs(n):
    return [music.normalize_item(f"ytsearch1:{i}", title=str(i)) for i in range(n)]


def titles():
    return [i["title"] for i in music.get_queue()]


def test_shuffle_off_restores_the_order_added():
    music.push_items(songs(20))
    music.handle("shuffle", {})
    assert titles() != [str(i) for i in range(20)]
    state = music.handle("unshuffle", {})
    assert titles() == [str(i) for i in range(20)] and not state["state"]["shuffle"]


@pytest.mark.parametrize("mode,how,queued,back", [
    ("off", "end", ["1"], 1), ("all", "end", ["1", "0"], 1), ("all", "skip", ["1", "0"], 1),
    ("one", "end", ["0", "1"], 0), ("one", "skip", ["1"], 1),
])
def test_repeat_modes(mode, how, queued, back):
    first, second = songs(2)
    music.push_items([second])
    music.handle("repeat", {"mode": mode})
    music.finish(first, how)
    assert titles() == queued
    assert music.cmd("LLEN", music.KEY_BACK) == back


@pytest.mark.parametrize("played,queued", [(1, ["0", "1"]), (30, ["1"])])
def test_skip_back_goes_to_previous_only_near_the_start(played, queued):
    first, second = songs(2)
    music.finish(first, "end")
    music.finish(dict(second, started_at=time.time() - played), "back")
    assert titles() == queued
    assert "started_at" not in music.get_queue()[-1]


def test_previous_twice_walks_further_back():
    first, second, third = songs(3)
    music.finish(first, "end")
    music.finish(second, "end")
    music.finish(dict(third, started_at=time.time()), "back")
    music.finish(dict(music.pop_next(), started_at=time.time()), "back")
    assert titles() == ["0", "1", "2"]


def test_previous_with_repeat_all_does_not_duplicate():
    first, second = songs(2)
    music.push_items([second])
    music.handle("repeat", {"mode": "all"})
    music.finish(first, "end")
    music.finish(dict(music.pop_next(), started_at=time.time()), "back")
    assert titles() == ["0", "1"]


def test_previous_after_the_queue_ends():
    music.finish(songs(1)[0], "end")
    music.handle("prev", {})
    assert titles() == ["0"]


@pytest.mark.parametrize("url", ["HTTP://192.168.0.1/x", "file:///etc/passwd", "ytsearch1:anything"])
def test_search_results_must_be_spotify_tracks(url):
    assert not music.handle("add", {"item": {"source_url": url}})["ok"]
    assert titles() == []


def test_adding_a_search_result():
    url = "https://open.spotify.com/track/abc123"
    assert music.handle("add", {"item": {"source_url": url, "title": "x", "duration": "junk"}})["ok"]
    assert music.get_queue()[0]["duration"] == 0
