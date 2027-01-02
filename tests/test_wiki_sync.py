"""The wiki's live data: enforcement tiers, and only the channels ordinary members can see."""
import json
from types import SimpleNamespace as NS

from utils.site import sync


def test_sync_wiki_writes_tiers_and_member_visible_channels(tmp_path, monkeypatch):
    monkeypatch.setattr(sync, "WIKI_JSON", tmp_path / "wiki-live.json")
    channel = lambda name, visible: NS(name=name, topic=None, type="text",
                                       permissions_for=lambda role: NS(view_channel=visible))
    guild = NS(get_role=lambda _id: object(),
               by_category=lambda: [(None, [channel("general", True), channel("staff-only", False)])])
    rule = {"title": "Be kind", "enforcement": {"mode": "severity", "mild": {"action": "warn"}}}

    sync._sync_wiki({"moderation_rules": {"rules": [rule]}}, guild)

    live = json.loads((tmp_path / "wiki-live.json").read_text(encoding="utf-8"))
    assert live["ruleEnforcement"][0]["mild"] == {"action": "warn"}
    assert [c["name"] for c in live["channels"][0]["channels"]] == ["general"]
