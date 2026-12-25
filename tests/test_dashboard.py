import asyncio
import json
import os
import re
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from dev.dashboard.app import create_app, start_dashboard
from utils.db_handlers.analytics_db import AnalyticsDB


class DashboardTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.data_path = self.root / "data"
        self.data_path.mkdir()
        self.config_path = self.root / "config.json"
        self.config_path.write_text(
            json.dumps({"site": {"name": "The Den"}, "service": {"api_key": "do-not-show-this"}}),
            encoding="utf-8",
        )
        self.log_path = self.root / "bot.log"
        self.log_path.write_text("\n".join(f"log line {index}" for index in range(400)), encoding="utf-8")
        self.app = create_app(
            password="a-strong-test-password",
            config_path=self.config_path,
            log_path=self.log_path,
            data_path=self.data_path,
        )
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self.temporary.cleanup()

    def login(self):
        response = self.client.get("/login")
        token = re.search(
            r'name="csrf_token" value="([^"]+)"',
            response.get_data(as_text=True),
        ).group(1)
        self.client.post(
            "/login",
            data={"password": "a-strong-test-password", "csrf_token": token},
        )
        return self.client.get("/api/session").get_json()["csrf_token"]

    def test_api_requires_login(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        response = self.client.get("/api/config")
        self.assertEqual(response.status_code, 401)

    def test_passwordless_dashboard_requires_tailscale_only_listener(self):
        app = create_app(
            password="",
            config_path=self.config_path,
            log_path=self.log_path,
            data_path=self.data_path,
        )
        app.config["TESTING"] = True
        client = app.test_client()

        self.assertEqual(client.get("/api/config").status_code, 503)

        app = create_app(
            password="",
            tailscale_only=True,
            config_path=self.config_path,
            log_path=self.log_path,
            data_path=self.data_path,
        )
        app.config["TESTING"] = True
        client = app.test_client()
        page = client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Tailscale-only access", page.data)
        self.assertNotIn(b"Sign out", page.data)

        csrf = re.search(
            rb'<meta name="csrf-token" content="([^"]+)"',
            page.data,
        ).group(1).decode()
        config = client.get("/api/config").get_json()["config"]
        config["site"]["name"] = "Updated without a password"
        response = client.put(
            "/api/config",
            json={"config": config},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(response.status_code, 200)
        saved = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["site"]["name"], "Updated without a password")

    def test_lan_listener_requires_tls(self):
        with patch.dict(os.environ, {
            "DASHBOARD_PASSWORD": "a-strong-test-password",
            "DASHBOARD_HOST": "0.0.0.0",
            "DASHBOARD_PORT": "8080",
        }, clear=True):
            with self.assertRaisesRegex(RuntimeError, "requires.*TLS"):
                start_dashboard(object())

    def test_passwordless_listener_requires_tailscale_ip_and_uses_no_tls(self):
        fake_server = Mock()
        with (
            patch.dict(os.environ, {
                "DASHBOARD_HOST": "100.80.0.10",
                "DASHBOARD_PORT": "8080",
            }, clear=True),
            patch("dev.dashboard.app.make_server", return_value=fake_server) as make_server,
            patch("dev.dashboard.app.threading.Thread") as thread_class,
            patch("dev.dashboard.app.asyncio.get_running_loop", return_value=None),
        ):
            self.assertIs(start_dashboard(object()), fake_server)
            self.assertIsNone(make_server.call_args.kwargs["ssl_context"])
            thread_class.return_value.start.assert_called_once()

        with patch.dict(os.environ, {
            "DASHBOARD_HOST": "0.0.0.0",
            "DASHBOARD_PORT": "8080",
        }, clear=True):
            self.assertIsNone(start_dashboard(object()))

    def test_config_hides_and_preserves_sensitive_values(self):
        csrf = self.login()
        response = self.client.get("/api/config")
        self.assertEqual(response.status_code, 200)
        config = response.get_json()["config"]
        self.assertEqual(config["service"]["api_key"], "[hidden]")
        self.assertNotIn("do-not-show-this", response.get_data(as_text=True))

        config["site"]["name"] = "Updated Den"
        response = self.client.put(
            "/api/config",
            json={"config": config},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(response.status_code, 200)
        saved = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["site"]["name"], "Updated Den")
        self.assertEqual(saved["service"]["api_key"], "do-not-show-this")

    def test_config_write_requires_csrf_and_rejects_new_secret_keys(self):
        csrf = self.login()
        config = self.client.get("/api/config").get_json()["config"]
        response = self.client.put("/api/config", json={"config": config})
        self.assertEqual(response.status_code, 403)

        config["service"]["private_key"] = "must-not-be-saved"
        response = self.client.put(
            "/api/config",
            json={"config": config},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(response.status_code, 400)
        saved = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertNotIn("private_key", saved["service"])

    def test_log_api_returns_only_requested_recent_lines(self):
        self.login()
        response = self.client.get("/api/logs?limit=20")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(len(data["lines"]), 20)
        self.assertEqual(data["lines"][0], "log line 380")
        self.assertEqual(data["lines"][-1], "log line 399")

    def test_analytics_reads_scoped_stats(self):
        db = sqlite3.connect(self.data_path / "analytics.db")
        db.executescript(
            """
            CREATE TABLE users (guild_id TEXT, user_id TEXT, message_count INTEGER, last_active TEXT);
            CREATE TABLE channel_activity (guild_id TEXT, user_id TEXT, channel_id TEXT, count INTEGER);
            CREATE TABLE server_hours (guild_id TEXT, hour INTEGER, count INTEGER);
            CREATE TABLE games (guild_id TEXT, user_id TEXT, game TEXT, count INTEGER);
            INSERT INTO users VALUES ('12345', '54321', 7, '2026-12-01T10:00:00');
            INSERT INTO users VALUES ('12345', '99999', 6, '2026-12-01T11:00:00');
            INSERT INTO channel_activity VALUES ('12345', '54321', '11111', 7);
            INSERT INTO server_hours VALUES ('12345', 10, 7);
            INSERT INTO games VALUES ('12345', '54321', 'chess', 3);
            """
        )
        db.commit()
        db.close()
        db = sqlite3.connect(self.data_path / "leveling.db")
        db.execute(
            "CREATE TABLE leveling (guild_id TEXT, user_id TEXT, level INTEGER, xp INTEGER)"
        )
        db.commit()
        db.close()
        self.login()

        response = self.client.get("/api/analytics?guild_id=12345")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(
            data["summary"],
            {"users": 2, "messages": 13, "channels": 1, "events": 0},
        )
        self.assertEqual(data["top_channels"][0]["channel_id"], "11111")
        self.assertEqual(data["games"][0]["game"], "chess")

        first_page = self.client.get(
            "/api/analytics/details?guild_id=12345&dataset=members&limit=1&offset=0"
        ).get_json()
        second_page = self.client.get(
            "/api/analytics/details?guild_id=12345&dataset=members&limit=1&offset=1"
        ).get_json()
        self.assertEqual(first_page["total"], 2)
        self.assertEqual(first_page["rows"][0]["user_id"], "54321")
        self.assertTrue(first_page["has_more"])
        self.assertEqual(second_page["rows"][0]["user_id"], "99999")
        self.assertFalse(second_page["has_more"])

    def test_event_journal_filters_and_cursor_pagination(self):
        db = sqlite3.connect(self.data_path / "analytics.db")
        db.execute("""
            CREATE TABLE event_log (
                event_id INTEGER PRIMARY KEY,
                guild_id TEXT,
                event_type TEXT,
                occurred_at TEXT,
                actor_id TEXT,
                target_id TEXT,
                channel_id TEXT,
                payload_json TEXT
            )
        """)
        db.executemany(
            """INSERT INTO event_log
               (event_id, guild_id, event_type, occurred_at, actor_id, target_id, channel_id, payload_json)
               VALUES (?, '12345', ?, ?, '54321', NULL, '11111', ?)""",
            [
                (1, "message", "2026-12-01T10:00:00+00:00", '[{"content":"full message"}]'),
                (2, "message", "2026-12-01T10:01:00+00:00", '[{"content":"another message"}]'),
                (3, "member_join", "2026-12-01T10:02:00+00:00", '[{"name":"new member"}]'),
            ],
        )
        db.commit()
        db.close()
        self.login()

        page = self.client.get("/api/events?guild_id=12345&limit=2").get_json()
        self.assertEqual([row["event_id"] for row in page["events"]], [3, 2])
        self.assertTrue(page["has_more"])
        self.assertEqual(page["next_before"], 2)

        next_page = self.client.get(
            f"/api/events?guild_id=12345&limit=2&before={page['next_before']}"
        ).get_json()
        self.assertEqual([row["event_id"] for row in next_page["events"]], [1])
        self.assertFalse(next_page["has_more"])
        self.assertEqual(next_page["events"][0]["payload"][0]["content"], "full message")

        filtered = self.client.get(
            "/api/events?guild_id=12345&type=message&q=full%20message"
        ).get_json()
        self.assertEqual([row["event_id"] for row in filtered["events"]], [1])

    def test_winter_progress_is_scoped_and_includes_member_progress(self):
        self.login()
        stored_progress = {
            "54321": json.dumps({"lit": [1, 3, 5], "met": True, "done": False}),
            "99999": json.dumps({"lit": list(range(1, 13)), "met": True, "done": True}),
        }

        def redis_command(operation, *keys):
            if operation == "SMEMBERS" and keys == ("ws:members",):
                return list(stored_progress)
            if operation == "MGET":
                return [stored_progress.get(key.removeprefix("ws:p:")) for key in keys]
            raise AssertionError((operation, keys))

        with (
            patch.dict(os.environ, {"ARCADE_SERVER_ID": "12345"}),
            patch("utils.arcade.store.cmd", side_effect=redis_command),
            patch("utils.arcade.store.load", return_value={"54321": "Stored Name"}),
        ):
            response = self.client.get("/api/winter/progress?guild_id=12345")
            self.assertEqual(response.status_code, 200)
            data = response.get_json()
            self.assertEqual(data["participants"], 2)
            self.assertEqual(data["completed"], 1)
            self.assertEqual(data["average_lit"], 7.5)
            self.assertEqual(data["members"][0]["user_id"], "99999")
            self.assertEqual(data["members"][0]["lit_count"], 12)
            self.assertEqual(data["members"][1]["member_name"], "Stored Name")
            self.assertEqual(data["members"][1]["lit"], [1, 3, 5])
            self.assertEqual(data["members"][1]["progress_percent"], 25)
            self.assertEqual(self.client.get("/api/winter/progress?guild_id=67890").status_code, 404)

    def test_debrief_progress_is_scoped_and_includes_server_and_personal_slides(self):
        self.login()
        stored_progress = {
            "54321": json.dumps({
                "server": {"slide": 7, "total": 58, "completed": False},
                "personal": {"slide": 4, "total": 29, "completed": False},
                "updated_at": 1765600000,
            }),
            "99999": json.dumps({
                "server": {"slide": 58, "total": 58, "completed": True},
                "updated_at": 1765600010,
            }),
        }

        def redis_command(operation, *keys):
            if operation == "SMEMBERS" and keys == ("debrief:years",):
                return ["2026"]
            if operation == "SMEMBERS" and keys == ("debrief:members:2026",):
                return list(stored_progress)
            if operation == "MGET":
                return [stored_progress.get(key.rsplit(":", 1)[-1]) for key in keys]
            raise AssertionError((operation, keys))

        def redis_load(name):
            if name == "names":
                return {"54321": "Stored Name"}
            if name == "debrief":
                return {"pages": {"54321": "member-page"}}
            raise AssertionError(name)

        with (
            patch.dict(os.environ, {"ARCADE_SERVER_ID": "12345"}),
            patch("utils.arcade.store.cmd", side_effect=redis_command),
            patch("utils.arcade.store.load", side_effect=redis_load),
        ):
            response = self.client.get("/api/debrief/progress?guild_id=12345")
            self.assertEqual(response.status_code, 200)
            data = response.get_json()
            self.assertEqual(data["year"], 2026)
            self.assertEqual(data["participants"], 2)
            self.assertEqual(data["server_total"], 58)
            self.assertEqual(data["personal_total"], 29)
            self.assertEqual(data["server_completed"], 1)
            self.assertEqual(data["personal_completed"], 0)
            self.assertEqual(data["personal_available"], 1)
            self.assertEqual(data["members"][0]["user_id"], "99999")
            self.assertTrue(data["members"][0]["server"]["completed"])
            self.assertFalse(data["members"][0]["personal_available"])
            self.assertEqual(data["members"][1]["member_name"], "Stored Name")
            self.assertEqual(data["members"][1]["server"]["progress_percent"], 12)
            self.assertEqual(data["members"][1]["personal"]["slide"], 4)
            self.assertEqual([m["kind"] for m in data["members"]], ["server", "full"])
            self.assertEqual(data["members"][1]["story"]["slide"], 4)
            self.assertEqual((data["completed"], data["full_completed"], data["full_participants"]), (1, 0, 1))
            self.assertEqual(self.client.get("/api/debrief/progress?guild_id=67890").status_code, 404)

    def test_debrief_preview_serves_synced_pages_in_a_sandbox_behind_a_signed_link(self):
        self.login()
        folder = self.root / "debrief"
        (folder / "u").mkdir(parents=True)
        (folder / "assets").mkdir()
        (folder / "index.html").write_text("<p>server</p>", encoding="utf-8")
        (folder / "u" / "tok123.html").write_text("<script>1</script>", encoding="utf-8")
        (folder / "assets" / "a.png").write_bytes(b"png")
        (folder / "links.txt").write_text("1\tSecret\tu/tok123.html", encoding="utf-8")
        (folder / "pages.json").write_text(json.dumps({"54321": "tok123"}), encoding="utf-8")
        with patch.dict(os.environ, {"DEBRIEF_DIR": str(folder)}):
            pages = self.client.get("/api/debrief/pages?guild_id=12345").get_json()
            self.assertTrue(pages["available"])
            self.assertEqual([m["user_id"] for m in pages["members"]], ["54321"])

            opened = self.client.get("/debrief-preview/open/54321")
            self.assertEqual(opened.status_code, 302)
            link = opened.headers["Location"]
            self.assertTrue(link.endswith("/u/tok123.html?guided"))
            self.assertTrue(self.client.get("/debrief-preview/open/54321?plain=1").headers["Location"].endswith("tok123.html"))
            self.assertEqual(self.client.get("/debrief-preview/open/777").status_code, 404)
            self.assertTrue(self.client.get("/debrief-preview/open/server").headers["Location"].split("?")[0].endswith("/index.html"))

            # the signed link needs no cookie (the sandboxed page's own requests carry none)...
            anonymous = self.app.test_client()
            page = anonymous.get(link.split("?")[0])
            self.assertEqual(page.status_code, 200)
            self.assertIn("sandbox allow-scripts", page.headers["Content-Security-Policy"])
            self.assertNotIn("allow-same-origin", page.headers["Content-Security-Policy"])
            base = link.rsplit("/u/", 1)[0]
            self.assertEqual(anonymous.get(f"{base}/assets/a.png").status_code, 200)
            # ...but only for the page files: nothing else in the folder, no traversal, no forged or expired links
            for blocked in ("links.txt", "pages.json", "u/../links.txt", "u/%2e%2e/links.txt"):
                self.assertEqual(anonymous.get(f"{base}/{blocked}").status_code, 404, blocked)
            self.assertEqual(anonymous.get("/debrief-preview/t/9999999999.deadbeef/index.html").status_code, 404)
            self.assertEqual(anonymous.get("/debrief-preview/t/1.deadbeef/index.html").status_code, 404)
        self.assertEqual(self.app.test_client().get("/debrief-preview/open/54321").status_code, 302)  # sends strangers to /login
        self.assertIn("/login", self.app.test_client().get("/debrief-preview/open/54321").headers["Location"])

    def test_warning_is_recorded_and_audited(self):
        csrf = self.login()
        response = self.client.post(
            "/api/moderation/warnings",
            json={"guild_id": "12345", "user_id": "54321", "reason": "Test warning"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(response.status_code, 201)

        moderation = self.client.get("/api/moderation?guild_id=12345").get_json()
        self.assertEqual(moderation["warnings"][0]["user_id"], "54321")
        self.assertEqual(moderation["modlogs"][0]["moderator_id"], 0)
        self.assertEqual(moderation["audit"][0]["action"], "warning_created")

    def test_discord_dashboard_reads_run_on_the_bot_loop(self):
        class FakePermissions:
            manage_roles = True
            moderate_members = True
            kick_members = True
            ban_members = True
            administrator = False

        class FakeRole:
            id = 22222
            name = "Community"
            managed = False
            permissions = FakePermissions()

            def is_assignable(self):
                return True

        class FakeMember:
            id = 54321
            name = "test-member"
            display_name = "Test Member"
            bot = False
            joined_at = None
            roles = [FakeRole()]
            top_role = 1
            kicked = False

            async def add_roles(self, role, reason=None):
                if role not in self.roles:
                    self.roles.append(role)

            async def kick(self, reason=None):
                self.kicked = True

        class FakeChannel:
            id = 33333
            name = "general"
            type = type("FakeChannelType", (), {"name": "text"})()
            category_id = None

        class FakeGuild:
            id = 12345
            name = "The Den"
            member_count = 1
            members = [FakeMember()]
            channels = [FakeChannel()]
            default_role = object()
            roles = [default_role, FakeRole()]
            me = type("BotMember", (), {
                "guild_permissions": FakePermissions(),
                "top_role": 10,
            })()
            owner_id = 99999

            def get_member(self, member_id):
                return next((member for member in self.members if member.id == member_id), None)

            def get_role(self, role_id):
                return next((role for role in self.roles if getattr(role, "id", None) == role_id), None)

            def get_channel(self, channel_id):
                return next((channel for channel in self.channels if channel.id == channel_id), None)

        class FakeBot:
            guilds = [FakeGuild()]
            user = "BotKisser"
            latency = 0.05

            def is_ready(self):
                return True

            def get_guild(self, guild_id):
                return next((guild for guild in self.guilds if guild.id == guild_id), None)

        bot = FakeBot()
        guild = bot.guilds[0]
        member = guild.members[0]
        loop = asyncio.new_event_loop()
        thread = threading.Thread(target=loop.run_forever, daemon=True)
        thread.start()
        app = create_app(
            bot,
            loop=loop,
            password="a-strong-test-password",
            config_path=self.config_path,
            log_path=self.log_path,
            data_path=self.data_path,
        )
        app.config["TESTING"] = True
        client = app.test_client()
        response = client.get("/login")
        csrf = re.search(r'name="csrf_token" value="([^"]+)"', response.get_data(as_text=True)).group(1)
        client.post("/login", data={"password": "a-strong-test-password", "csrf_token": csrf})

        try:
            self.assertEqual(client.get("/api/guilds").get_json()[0]["name"], "The Den")
            self.assertEqual(client.get("/api/overview").get_json()["bot_name"], "BotKisser")
            members = client.get("/api/members?guild_id=12345").get_json()
            self.assertEqual(members["guild"]["id"], "12345")
            self.assertEqual(members["cached_member_count"], 1)
            self.assertEqual(members["members"][0]["display_name"], "Test Member")
            resources = client.get("/api/resources?guild_id=12345").get_json()
            self.assertEqual(resources["channels"][0]["name"], "general")
            self.assertEqual(resources["roles"][0]["name"], "Community")

            csrf = client.get("/api/session").get_json()["csrf_token"]
            role_response = client.post(
                "/api/members/54321/roles",
                json={"guild_id": "12345", "role_id": "22222", "action": "add"},
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(role_response.status_code, 200)

            action_response = client.post(
                "/api/members/54321/action",
                json={
                    "guild_id": "12345",
                    "action": "kick",
                    "reason": "Test kick",
                    "confirm_id": "54321",
                },
                headers={"X-CSRF-Token": csrf},
            )
            self.assertEqual(action_response.status_code, 200)
            self.assertTrue(member.kicked)
            db = sqlite3.connect(self.data_path / "bot.db")
            try:
                record = db.execute("SELECT action, moderator_id FROM modlogs").fetchone()
            finally:
                db.close()
            self.assertEqual(record, ("kick", 0))
        finally:
            loop.call_soon_threadsafe(loop.stop)
            thread.join(timeout=2)
            loop.close()


class AnalyticsEventJournalTests(unittest.IsolatedAsyncioTestCase):
    async def test_event_payload_is_persisted_with_full_content_and_sensitive_keys_removed(self):
        with tempfile.TemporaryDirectory() as temporary:
            db_path = Path(temporary) / "analytics.db"
            journal = AnalyticsDB(db_path=str(db_path))
            try:
                journal.queue_event("message", [{
                    "guild_id": "12345",
                    "channel_id": "11111",
                    "author": {"id": 54321, "password": "do-not-store"},
                    "content": "full private message",
                    "token": "do-not-store",
                }])
                await journal.flush()

                row = journal.db.fetchone(
                    "SELECT guild_id, actor_id, channel_id, payload_json FROM event_log"
                )
                payload = json.loads(row["payload_json"])
                self.assertEqual(row["guild_id"], "12345")
                self.assertEqual(row["actor_id"], "54321")
                self.assertEqual(row["channel_id"], "11111")
                self.assertEqual(payload[0]["content"], "full private message")
                self.assertNotIn("token", payload[0])
                self.assertNotIn("password", payload[0]["author"])
            finally:
                await journal.close()


if __name__ == "__main__":
    unittest.main()
