import io
import shlex
import urllib.error

from cogs.music import stopped_early
from utils.arcade import store
from utils.music import levels


def test_headers_survive_discords_option_splitting():
    args = levels.header_args({"User-Agent": "TV app (x; y)", "Accept": "*/*"})
    assert shlex.split(shlex.join(args)) == ["-headers", "User-Agent: TV app (x; y)\r\nAccept: */*\r\n"]
    assert levels.header_args({}) == []


def test_stopped_early():
    item = {"duration": 240, "started_at": 100}
    assert stopped_early(item, 101)
    assert not stopped_early(item, 340)
    assert not stopped_early(dict(item, duration=4), 104)


def test_a_handshake_timeout_is_retried_once(monkeypatch):
    calls = []

    def urlopen(req, timeout):
        calls.append(req)
        if len(calls) == 1:
            raise urllib.error.URLError(TimeoutError("_ssl.c:975: The handshake operation timed out"))
        return io.BytesIO(b'{"result": "OK"}')

    monkeypatch.setenv("UPSTASH_REDIS_REST_URL", "https://example.invalid")
    monkeypatch.setenv("UPSTASH_REDIS_REST_TOKEN", "t")
    monkeypatch.setattr(store.urllib.request, "urlopen", urlopen)
    assert store.cmd("PING") == "OK" and len(calls) == 2
