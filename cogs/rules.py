import asyncio
from pathlib import Path
import json
import datetime
import logging
from typing import Any

import discord
from discord import app_commands
from discord.ext import commands

from utils.config_manager import ConfigManager
from utils.db_handlers.moderation_db import ModerationDB
from utils.sql_handler import SQLHandler

log = logging.getLogger(__name__)
REVIEWS_PATH = Path("data/rule_reviews.json")

ACTION_TYPES = {"none", "warn", "timeout", "kick", "ban"}
SEVERITIES = ("mild", "moderate", "high")
SEVERITY_LABELS = {"mild": "Mild", "moderate": "Moderate", "high": "High"}
ACTION_LABELS = {
    "none": "No action",
    "warn": "Warn",
    "timeout": "Timeout",
    "kick": "Kick",
    "ban": "Ban",
}


def _now_iso() -> str:
    return datetime.datetime.utcnow().isoformat()


def _normalize_action(action: Any) -> dict[str, Any]:
    if not isinstance(action, dict):
        action = {}
    action_type = str(action.get("type", "none")).strip().lower()
    if action_type not in ACTION_TYPES:
        action_type = "none"
    duration = action.get("duration_minutes")
    if duration in ("", None):
        duration = None
    else:
        try:
            duration = int(duration)
        except (TypeError, ValueError):
            duration = None
    if duration is not None:
        duration = max(1, min(40320, duration))
    if action_type != "timeout":
        duration = None
    return {"type": action_type, "duration_minutes": duration}


def _normalize_rule(rule: Any, index: int) -> dict[str, Any] | None:
    if not isinstance(rule, dict):
        return None
    enforcement = rule.get("enforcement") if isinstance(rule.get("enforcement"), dict) else {}
    mode = str(enforcement.get("mode", "single")).lower()
    if mode not in {"single", "severity"}:
        mode = "single"
    return {
        "id": str(rule.get("id") or f"rule-{index + 1}"),
        "title": str(rule.get("title") or f"Rule {index + 1}").strip() or f"Rule {index + 1}",
        "description": str(rule.get("description") or "").strip(),
        "enforcement": {
            "mode": mode,
            "action": _normalize_action(enforcement.get("action", {})),
            "mild": _normalize_action(enforcement.get("mild", {})),
            "moderate": _normalize_action(enforcement.get("moderate", {})),
            "high": _normalize_action(enforcement.get("high", {})),
        },
    }


def _action_summary(action: dict[str, Any]) -> str:
    action = _normalize_action(action)
    label = ACTION_LABELS.get(action["type"], "No action")
    if action["type"] == "timeout" and action.get("duration_minutes"):
        return f"{label} ({action['duration_minutes']} min)"
    return label


def _rule_matches(rule: dict[str, Any], query: str) -> bool:
    q = query.strip().lower()
    if not q:
        return False
    if q == rule["id"].lower():
        return True
    title = rule["title"].lower()
    if q == title:
        return True
    # allow "1" / "rule 1" / prefix/contains matches
    if q.isdigit():
        # match id suffix or leading number in title
        if rule["id"].lower() in {q, f"rule-{q}", f"rule_{q}"}:
            return True
        if title.startswith(q + " ") or title.startswith(q + ".") or title == q:
            return True
    return q in title or q in rule["id"].lower()


REPORT_TYPES = [
    {
        "value": "rule_violation",
        "label": "Rule violation",
        "description": "Report someone breaking a server rule (include rule/message link).",
        "color": 0xED4245,
        "anonymous": False,
        "subject_label": "Who/what rule was broken?",
        "subject_placeholder": "Member name/ID and which rule",
        "details_label": "What happened?",
        "details_placeholder": "Explain what happened. Include context and message links if possible.",
        "evidence_label": "Message links / evidence (optional)",
        "evidence_placeholder": "https://discord.com/channels/... or other evidence",
        "extra_label": "Rule number/name (optional)",
        "extra_placeholder": "e.g. Rule 2 / Be respectful",
    },
    {
        "value": "member_issue",
        "label": "Member issue",
        "description": "Harassment, bullying, spam, DMs, or other member behaviour concerns.",
        "color": 0xE67E22,
        "anonymous": False,
        "subject_label": "Who is this about?",
        "subject_placeholder": "Member name/ID",
        "details_label": "What happened?",
        "details_placeholder": "Describe the behaviour, when it happened, and where.",
        "evidence_label": "Message links / evidence (optional)",
        "evidence_placeholder": "Links, screenshots description, IDs",
        "extra_label": "Channel / context (optional)",
        "extra_placeholder": "#channel or DM / other context",
    },
    {
        "value": "safety_concern",
        "label": "Safety concern",
        "description": "Urgent safety issue (doxxing, threats, self-harm concern, minors safety).",
        "color": 0xFF0000,
        "anonymous": False,
        "subject_label": "Who is at risk / involved?",
        "subject_placeholder": "Member name/ID or 'unknown'",
        "details_label": "What is the safety concern?",
        "details_placeholder": "Share what happened and why it's urgent. If someone is in immediate danger, contact local emergency services too.",
        "evidence_label": "Links / evidence (optional)",
        "evidence_placeholder": "Message links, IDs, screenshots description",
        "extra_label": "Is anyone in immediate danger? (optional)",
        "extra_placeholder": "Yes/No + any urgent context",
    },
    {
        "value": "anonymous_tip",
        "label": "Anonymous tip",
        "description": "Send a tip to staff anonymously (your identity is not shown to staff).",
        "color": 0x5865F2,
        "anonymous": True,
        "subject_label": "What is this tip about?",
        "subject_placeholder": "Short subject",
        "details_label": "Tip details",
        "details_placeholder": "Share as much useful detail as you can. Your name will not be attached to this report.",
        "evidence_label": "Links / evidence (optional)",
        "evidence_placeholder": "Message links, IDs, screenshots description",
        "extra_label": "Where did this happen? (optional)",
        "extra_placeholder": "#channel / DM / elsewhere",
    },
    {
        "value": "appeal",
        "label": "Appeal",
        "description": "Appeal a warning, timeout, kick, ban, or other moderation action.",
        "color": 0xF1C40F,
        "anonymous": False,
        "subject_label": "What action are you appealing?",
        "subject_placeholder": "e.g. warn/timeout/ban + case ID if known",
        "details_label": "Why should this be reviewed?",
        "details_placeholder": "Explain your side clearly and respectfully. Include any relevant context.",
        "evidence_label": "Evidence / context (optional)",
        "evidence_placeholder": "Message links, screenshots description, timestamps",
        "extra_label": "What outcome are you asking for? (optional)",
        "extra_placeholder": "e.g. remove warning, reduce timeout, unban review",
    },
    {
        "value": "bot_issue",
        "label": "Botkisser issue",
        "description": "Report a bot bug, wrong command behavior, or dashboard issue.",
        "color": 0x95A5A6,
        "anonymous": False,
        "subject_label": "What went wrong?",
        "subject_placeholder": "Command/feature and short summary",
        "details_label": "Steps/details",
        "details_placeholder": "What did you do? What happened? What did you expect?",
        "evidence_label": "Screenshots / links (optional)",
        "evidence_placeholder": "Message links, screenshot description, error text",
        "extra_label": "Command / page (optional)",
        "extra_placeholder": "e.g. /enforce or dashboard Rules tab",
    },
    {
        "value": "server_issue",
        "label": "Server / channel issue",
        "description": "Broken permissions, channel problems, or server configuration issues.",
        "color": 0x3498DB,
        "anonymous": False,
        "subject_label": "Where is the issue?",
        "subject_placeholder": "Channel/category/feature",
        "details_label": "What's wrong?",
        "details_placeholder": "Describe the issue and what should be happening instead.",
        "evidence_label": "Screenshots / links (optional)",
        "evidence_placeholder": "Message links, screenshot description",
        "extra_label": "How urgent is it? (optional)",
        "extra_placeholder": "Low / Medium / High",
    },
    {
        "value": "other",
        "label": "Other",
        "description": "Anything else you need to report to staff.",
        "color": 0x99AAB5,
        "anonymous": False,
        "subject_label": "Subject",
        "subject_placeholder": "Short summary",
        "details_label": "Details",
        "details_placeholder": "Share the details staff need to understand and help.",
        "evidence_label": "Links / evidence (optional)",
        "evidence_placeholder": "Message links, IDs, screenshot description",
        "extra_label": "Extra context (optional)",
        "extra_placeholder": "Anything else",
    },
]

REPORT_TYPES_BY_VALUE = {item["value"]: item for item in REPORT_TYPES}
REPORT_TYPES_BY_LABEL = {item["label"]: item for item in REPORT_TYPES}


def get_report_type(value_or_label: str | None) -> dict:
    if not value_or_label:
        return REPORT_TYPES[-1]
    return REPORT_TYPES_BY_VALUE.get(value_or_label) or REPORT_TYPES_BY_LABEL.get(value_or_label) or REPORT_TYPES[-1]



class RulesCog(commands.Cog):
    """Server rules lookup and enforcement commands."""

    rules = app_commands.Group(name="rules", description="Server rules lookup and enforcement")

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.config_manager = ConfigManager("config.json")
        self.sql = SQLHandler("data/bot.db")
        self.db = ModerationDB(self.sql)

    # ---------------- pending reviews ----------------
    # kept on disk so the Approve and Reject buttons still work after a restart
    def _load_reviews(self) -> dict[str, Any]:
        try:
            return json.loads(REVIEWS_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_review(self, message_id: int, record: dict[str, Any] | None) -> None:
        reviews = self._load_reviews()
        if record is None:
            reviews.pop(str(message_id), None)
        else:
            reviews[str(message_id)] = record
        REVIEWS_PATH.parent.mkdir(exist_ok=True)
        tmp = REVIEWS_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(reviews), encoding="utf-8")
        tmp.replace(REVIEWS_PATH)

    async def cog_load(self) -> None:
        self._restore_task = asyncio.create_task(self._restore_reviews())

    async def _restore_reviews(self) -> None:
        await self.bot.wait_until_ready()
        for message_id, r in self._load_reviews().items():
            try:
                guild = self.bot.get_guild(r["guild"])
                target = guild.get_member(r["target"]) or await guild.fetch_member(r["target"])
                requester = guild.get_member(r["requester"]) or await guild.fetch_member(r["requester"])
                view = ReviewRequestView(self, target=target, rule=r["rule"], severity=r["severity"],
                                         action=r["action"], reason=r["reason"], requester=requester)
                self.bot.add_view(view, message_id=int(message_id))
            except Exception:
                log.warning("Could not restore review request %s", message_id, exc_info=True)

    # ---------------- config/helpers ----------------
    def _load_config(self) -> dict[str, Any]:
        try:
            return self.config_manager.load_config() or {}
        except Exception:
            return {}

    def _load_rules_cfg(self) -> dict[str, Any]:
        config = self._load_config()
        raw = config.get("moderation_rules")
        if not isinstance(raw, dict):
            raw = {}
        rules = []
        for i, item in enumerate(raw.get("rules", []) if isinstance(raw.get("rules"), list) else []):
            normalized = _normalize_rule(item, i)
            if normalized:
                rules.append(normalized)
        return {
            "enabled": bool(raw.get("enabled", True)),
            "show_enforcement": bool(raw.get("show_enforcement", False)),
            "review_channel_id": raw.get("review_channel_id"),
            "rules": rules,
        }

    def _get_rule(self, query: str) -> dict[str, Any] | None:
        rules = self._load_rules_cfg()["rules"]
        # exact/id/number first pass
        for rule in rules:
            if _rule_matches(rule, query):
                return rule
        # loose contains fallback
        q = query.strip().lower()
        for rule in rules:
            if q and q in rule["title"].lower():
                return rule
        return None

    def _resolve_action(self, rule: dict[str, Any], severity: str | None) -> tuple[dict[str, Any], str | None]:
        enforcement = rule.get("enforcement", {})
        mode = enforcement.get("mode", "single")
        if mode == "severity":
            sev = (severity or "").strip().lower()
            if sev not in SEVERITIES:
                return _normalize_action({}), None
            return _normalize_action(enforcement.get(sev, {})), sev
        return _normalize_action(enforcement.get("action", {})), None

    def _mod_cfg(self) -> dict[str, Any]:
        return self._load_config().get("moderation", {})

    def _review_channel_id(self) -> int | None:
        rules_cfg = self._load_rules_cfg()
        for candidate in (rules_cfg.get("review_channel_id"), self._mod_cfg().get("mod_log_channel_id")):
            try:
                if candidate:
                    return int(candidate)
            except (TypeError, ValueError):
                continue
        return None

    def _can_member_moderate_target(self, moderator: discord.Member, target: discord.Member) -> bool:
        if target.id == moderator.id:
            return False
        if target.id == moderator.guild.owner_id:
            return False
        if moderator.id == moderator.guild.owner_id:
            return True
        if target.top_role >= moderator.top_role:
            return False
        return True

    def _has_action_permission(self, moderator: discord.Member, action_type: str) -> bool:
        perms = moderator.guild_permissions
        if action_type == "warn":
            return perms.kick_members or perms.moderate_members or perms.manage_guild
        if action_type == "timeout":
            return perms.moderate_members or perms.manage_guild
        if action_type == "kick":
            return perms.kick_members or perms.manage_guild
        if action_type == "ban":
            return perms.ban_members or perms.manage_guild
        if action_type == "none":
            return True
        return False

    def _bot_can_apply(self, guild: discord.Guild, target: discord.Member, action_type: str) -> tuple[bool, str]:
        me = guild.me
        if me is None:
            return False, "I couldn't resolve my bot member in this server."
        if action_type == "none":
            return True, ""
        if not self._can_member_moderate_target(me, target):
            return False, "I can't moderate that member due to role hierarchy."
        perms = me.guild_permissions
        if action_type == "warn":
            return True, ""
        if action_type == "timeout":
            return (perms.moderate_members, "I need the Moderate Members permission.")
        if action_type == "kick":
            return (perms.kick_members, "I need the Kick Members permission.")
        if action_type == "ban":
            return (perms.ban_members, "I need the Ban Members permission.")
        return False, "Unsupported action."

    async def _send_modlog(self, guild: discord.Guild, embed: discord.Embed) -> None:
        channel_id = self._mod_cfg().get("mod_log_channel_id")
        if not channel_id:
            return
        channel = guild.get_channel(int(channel_id))
        if channel is None:
            try:
                channel = await guild.fetch_channel(int(channel_id))
            except Exception:
                return
        try:
            await channel.send(embed=embed)
        except Exception:
            pass

    async def _log_case(self, guild_id: int, action: str, user_id: int, moderator_id: int, reason: str, duration: str | None = None) -> None:
        try:
            self.db.add_modlog(
                guild_id=str(guild_id),
                action=action,
                user_id=user_id,
                moderator_id=moderator_id,
                reason=reason,
                duration=duration,
            )
        except Exception:
            log.exception("Failed to add modlog case")

    # ---------------- actions ----------------
    async def _apply_action(self, *, guild: discord.Guild, moderator: discord.Member, target: discord.Member, rule: dict[str, Any], severity: str | None, action: dict[str, Any], reason: str) -> str:
        action_type = action["type"]
        duration_min = action.get("duration_minutes")
        sev_label = SEVERITY_LABELS.get(severity or "", "")
        reason_full = f"[Rule: {rule['title']}" + (f" | Severity: {sev_label}]" if sev_label else "]") + f" {reason}"
        duration_text = f"{duration_min}m" if duration_min else None

        if action_type == "none":
            return "No moderation action was configured for this rule."

        if action_type == "warn":
            self.db.add_warning(str(guild.id), str(target.id), reason_full, moderator.id)
            await self._log_case(guild.id, "Warn", target.id, moderator.id, reason_full)
            try:
                await target.send(self._mod_cfg().get("warn_message", "You have been warned: {reason}").format(reason=reason_full))
            except Exception:
                pass
            return "Warning recorded and user notified (if DMs were open)."

        if action_type == "timeout":
            minutes = duration_min or 60
            until = discord.utils.utcnow() + datetime.timedelta(minutes=minutes)
            await target.timeout(until, reason=reason_full[:512])
            await self._log_case(guild.id, "Timeout", target.id, moderator.id, reason_full, f"{minutes}m")
            try:
                msg = self._mod_cfg().get("mute_message", "You have been muted {duration}: {reason}")
                await target.send(msg.format(duration=f"for {minutes} minutes", reason=reason_full))
            except Exception:
                pass
            return f"Timeout applied ({minutes} minutes)."

        if action_type == "kick":
            try:
                msg = self._mod_cfg().get("kick_message", "You have been kicked: {reason}")
                await target.send(msg.format(reason=reason_full))
            except Exception:
                pass
            await target.kick(reason=reason_full[:512])
            await self._log_case(guild.id, "Kick", target.id, moderator.id, reason_full)
            return "Member kicked."

        if action_type == "ban":
            try:
                msg = self._mod_cfg().get("ban_message", "You have been banned {duration}: {reason}")
                await target.send(msg.format(duration="", reason=reason_full))
            except Exception:
                pass
            await target.ban(reason=reason_full[:512], delete_message_days=0)
            # an earlier temporary ban's timer would otherwise lift this one
            self.db.clear_timed_actions(guild.id, target.id, "ban")
            await self._log_case(guild.id, "Ban", target.id, moderator.id, reason_full)
            return "Member banned."

        return "Unsupported action type."

    # ---------------- UI ----------------
    async def _send_confirmation(self, interaction: discord.Interaction, *, target: discord.Member, rule: dict[str, Any], severity: str | None, action: dict[str, Any], reason: str) -> None:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)
        moderator = interaction.user
        action_type = action["type"]
        planned = _action_summary(action)

        # hierarchy/permission checks
        if action_type != "none" and not self._can_member_moderate_target(moderator, target):
            return await interaction.response.send_message("You cannot moderate this member due to role hierarchy.", ephemeral=True)
        bot_ok, bot_msg = self._bot_can_apply(interaction.guild, target, action_type)
        if not bot_ok:
            return await interaction.response.send_message(bot_msg, ephemeral=True)

        if not self._has_action_permission(moderator, action_type):
            view = ReviewRequestView(self, target=target, rule=rule, severity=severity, action=action, reason=reason, requester=moderator)
            embed = view.review_embed(interaction.guild)
            channel = interaction.guild.get_channel(self._review_channel_id()) if self._review_channel_id() else None
            if channel is None and self._review_channel_id():
                try:
                    channel = await interaction.guild.fetch_channel(self._review_channel_id())
                except Exception:
                    channel = None
            if channel is None:
                return await interaction.response.send_message(
                    "You don't have permission to apply this action, and no admin review channel is configured.",
                    ephemeral=True,
                )
            message = await channel.send(embed=embed, view=view)
            self._save_review(message.id, {
                "guild": interaction.guild.id, "target": target.id, "requester": moderator.id,
                "rule": rule, "severity": severity, "action": action, "reason": reason,
            })
            return await interaction.response.send_message(
                f"You don't have permission to apply **{planned}**. I sent this request for admin review.",
                ephemeral=True,
            )

        view = ConfirmEnforcementView(self, target=target, rule=rule, severity=severity, action=action, reason=reason, moderator=moderator)
        embed = view.confirm_embed()
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

    # ---------------- commands ----------------
    @rules.command(name="show", description="Show information about a server rule.")
    @app_commands.describe(rule="Rule number, ID, or title", ephemeral="Show only to you (default: false)")
    async def rules_show(self, interaction: discord.Interaction, rule: str, ephemeral: bool = False):
        rules_cfg = self._load_rules_cfg()
        if not rules_cfg["enabled"]:
            return await interaction.response.send_message("Rules are currently disabled.", ephemeral=True)
        found = self._get_rule(rule)
        if not found:
            return await interaction.response.send_message("I couldn't find that rule. Check the rule number/title.", ephemeral=True)

        embed = discord.Embed(title=f"???? {found['title']}", description=found["description"] or "No description provided.", color=discord.Color.green())
        embed.add_field(name="Rule ID", value=found["id"], inline=True)
        # enforcement info hidden unless toggle enabled
        if rules_cfg["show_enforcement"]:
            mode = found["enforcement"]["mode"]
            if mode == "severity":
                lines = [f"**{SEVERITY_LABELS[k]}:** {_action_summary(found['enforcement'][k])}" for k in SEVERITIES]
                embed.add_field(name="Enforcement (by severity)", value="\n".join(lines), inline=False)
            else:
                embed.add_field(name="Enforcement", value=_action_summary(found["enforcement"]["action"]), inline=False)
        embed.set_footer(text="Use /enforce to apply this rule (staff permissions required).")
        await interaction.response.send_message(embed=embed, ephemeral=ephemeral)

    @rules_show.autocomplete("rule")
    async def rule_autocomplete(self, interaction: discord.Interaction, current: str):
        rules = self._load_rules_cfg().get("rules", [])
        q = current.lower().strip()
        matches = []
        for r in rules:
            label = f"{r['title']}"[:100]
            if not q or q in r["title"].lower() or q in r["id"].lower():
                matches.append(app_commands.Choice(name=label, value=r["id"]))
            if len(matches) >= 25:
                break
        return matches

    @app_commands.default_permissions(moderate_members=True)
    @app_commands.guild_only()
    @app_commands.command(name="enforce", description="Enforce a server rule against a member (with confirmation).")
    @app_commands.describe(
        user="Member the rule applies to",
        rule="Rule number, ID, or title",
        severity="Severity (for rules configured with Mild/Moderate/High)",
        reason="Reason/details for enforcement",
    )
    @app_commands.choices(severity=[
        app_commands.Choice(name="Mild", value="mild"),
        app_commands.Choice(name="Moderate", value="moderate"),
        app_commands.Choice(name="High", value="high"),
    ])
    async def rules_enforce(self, interaction: discord.Interaction, user: discord.Member | None = None, rule: str | None = None, severity: app_commands.Choice[str] | None = None, reason: str | None = None):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message("This command can only be used in a server.", ephemeral=True)

        rules_cfg = self._load_rules_cfg()
        if not rules_cfg["enabled"]:
            return await interaction.response.send_message("Rules are currently disabled.", ephemeral=True)
        if not rules_cfg["rules"]:
            return await interaction.response.send_message("No rules are configured yet. Add them in the dashboard Rules & Enforcement tab.", ephemeral=True)

        severity_value = severity.value if severity else None

        # Missing args => embed-based flow
        if user is None or not rule or not reason:
            view = EnforcementFlowView(self, rules_cfg["rules"], preselected_user=user, preselected_rule=rule, preselected_severity=severity_value, preselected_reason=reason)
            embed = discord.Embed(
                title="Rule enforcement",
                description=(
                    "Use this flow to enforce a server rule.\n\n"
                    "1. Select the rule and severity (if needed)\n"
                    "2. Select the member and enter reason\n"
                    "3. Confirm the planned action\n\n"
                    "No action is taken until you confirm. If you don't have permission for the planned action, it will be sent for admin review."
                ),
                color=discord.Color.orange(),
            )
            embed.set_footer(text="No action is taken until confirmation.")
            return await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        found = self._get_rule(rule)
        if not found:
            return await interaction.response.send_message("I couldn't find that rule. Check the rule number/title.", ephemeral=True)

        action, resolved_severity = self._resolve_action(found, severity_value)
        if found["enforcement"]["mode"] == "severity" and resolved_severity is None:
            return await interaction.response.send_message("This rule uses severity levels. Please choose Mild, Moderate, or High.", ephemeral=True)

        await self._send_confirmation(interaction, target=user, rule=found, severity=resolved_severity, action=action, reason=reason)

    @rules_enforce.autocomplete("rule")
    async def enforce_rule_autocomplete(self, interaction: discord.Interaction, current: str):
        return await self.rule_autocomplete(interaction, current)

    # ---- reporting ----
    def _report_type_embed(self) -> discord.Embed:
        embed = discord.Embed(
            title="Make a report",
            description=(
                "Choose the report type that best matches your issue.\n\n"
                "Your report will be sent to the staff team. "
                "If you choose **Anonymous tip**, your identity will not be shown to staff."
            ),
            color=discord.Color.blurple(),
        )
        for item in REPORT_TYPES:
            name = item["label"] + (" (anonymous)" if item.get("anonymous") else "")
            embed.add_field(name=name, value=item["description"], inline=False)
        embed.set_footer(text="Pick a type from the menu below.")
        return embed

    async def _submit_report(self, interaction: discord.Interaction, *, report_type: dict, subject: str, details: str, evidence: str, extra: str, anonymous: bool) -> bool:
        config = self._load_config()
        # choose staff channel: reporting.report_channel_id -> moderation.mod_log_channel_id
        channel_id = None
        for candidate in (
            (config.get("reporting") or {}).get("channel_id") if isinstance(config.get("reporting"), dict) else None,
            (config.get("reporting") or {}).get("report_channel_id") if isinstance(config.get("reporting"), dict) else None,
            (config.get("moderation") or {}).get("mod_log_channel_id") if isinstance(config.get("moderation"), dict) else None,
        ):
            try:
                if candidate:
                    channel_id = int(candidate)
                    break
            except (TypeError, ValueError):
                continue
        if not channel_id:
            return False
        channel = self.bot.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(channel_id)
            except Exception:
                return False
        embed = discord.Embed(
            title="New report" + (" (anonymous tip)" if anonymous else ""),
            color=discord.Color(report_type.get("color", 0x5865F2)),
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(name="Report type", value=report_type["label"], inline=True)
        if anonymous:
            embed.add_field(name="Reporter", value="Anonymous (hidden)", inline=True)
        else:
            embed.add_field(name="Reporter", value=f"{interaction.user.mention} (`{interaction.user.id}`)", inline=True)
        embed.add_field(name=report_type.get("subject_label", "Subject"), value=subject[:1024], inline=False)
        embed.add_field(name=report_type.get("details_label", "Details"), value=details[:1024], inline=False)
        if evidence and evidence.strip():
            embed.add_field(name=report_type.get("evidence_label", "Evidence / links"), value=evidence[:1024], inline=False)
        if extra and extra.strip():
            embed.add_field(name=report_type.get("extra_label", "Extra context"), value=extra[:1024], inline=False)
        embed.set_footer(text=("Submitted anonymously via /report" if anonymous else "Submitted via /report"))
        try:
            await channel.send(embed=embed)
            return True
        except Exception:
            log.exception("Failed to send report")
            return False

    @app_commands.command(name="report", description="Report an issue to staff privately.")
    @app_commands.describe(report_type="Optional report type to preselect", details="Optional short summary")
    @app_commands.rename(report_type="type")
    @app_commands.choices(report_type=[app_commands.Choice(name=item["label"], value=item["value"]) for item in REPORT_TYPES])
    async def report(self, interaction: discord.Interaction, report_type: app_commands.Choice[str] | None = None, details: str | None = None):
        # If type provided, open modal directly; otherwise send embed-based type selection flow.
        if report_type is not None:
            selected = get_report_type(report_type.value)
            modal = ReportModal(self, selected)
            if details:
                modal.details.default = details[:1500]
            return await interaction.response.send_modal(modal)

        embed = self._report_type_embed()
        # Prefer DM flow as requested
        dm_ok = await _maybe_send_dm(interaction.user, embed=embed, view=ReportTypeView(self))
        if dm_ok:
            await interaction.response.send_message("Check your DMs to complete your report.", ephemeral=True)
        else:
            # fallback to ephemeral in-channel flow
            await interaction.response.send_message("I couldn't DM you, so here's the report flow here (only you can see it).", embed=embed, view=ReportTypeView(self), ephemeral=True)


class ConfirmEnforcementView(discord.ui.View):
    def __init__(self, cog: RulesCog, *, target: discord.Member, rule: dict[str, Any], severity: str | None, action: dict[str, Any], reason: str, moderator: discord.Member):
        super().__init__(timeout=300)
        self.cog = cog
        self.target = target
        self.rule = rule
        self.severity = severity
        self.action = action
        self.reason = reason
        self.moderator = moderator
        self.result: str | None = None

    def confirm_embed(self) -> discord.Embed:
        embed = discord.Embed(title="Confirm rule enforcement", description="Review the planned action below. Nothing will happen until you confirm.", color=discord.Color.red())
        embed.add_field(name="Target", value=f"{self.target.mention} (`{self.target.id}`)", inline=True)
        embed.add_field(name="Rule", value=self.rule["title"], inline=True)
        embed.add_field(name="Severity", value=SEVERITY_LABELS.get(self.severity or "", "N/A"), inline=True)
        embed.add_field(name="Planned action", value=_action_summary(self.action), inline=True)
        embed.add_field(name="Reason", value=self.reason[:1000], inline=False)
        embed.set_footer(text="Confirmation required.")
        return embed

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.moderator.id:
            await interaction.response.send_message("This confirmation isn't for you.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Confirm enforcement", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Claim the view before the first await so a double click can't punish twice
        if self.result is not None:
            return await interaction.response.send_message("This has already been handled.", ephemeral=True)
        self.result = "applying"
        for item in self.children:
            item.disabled = True
        await interaction.response.defer()
        try:
            result = await self.cog._apply_action(guild=interaction.guild, moderator=self.moderator, target=self.target, rule=self.rule, severity=self.severity, action=self.action, reason=self.reason)
        except Exception as e:
            log.exception("Rule enforcement failed")
            await interaction.edit_original_response(content=f"❌ Enforcement failed: {e}", embed=None, view=self)
            return
        self.result = "applied"
        embed = discord.Embed(title="Rule enforced", description=result, color=discord.Color.green())
        embed.add_field(name="Target", value=f"{self.target.mention}", inline=True)
        embed.add_field(name="Rule", value=self.rule["title"], inline=True)
        embed.add_field(name="Severity", value=SEVERITY_LABELS.get(self.severity or "", "N/A"), inline=True)
        embed.add_field(name="Action", value=_action_summary(self.action), inline=True)
        embed.add_field(name="Reason", value=self.reason[:1000], inline=False)
        await interaction.edit_original_response(embed=embed, view=self)

        # mod log channel embed
        log_embed = discord.Embed(title="Rule enforcement", color=discord.Color.orange(), timestamp=discord.utils.utcnow())
        log_embed.add_field(name="Target", value=f"{self.target} (`{self.target.id}`)", inline=True)
        log_embed.add_field(name="Moderator", value=f"{self.moderator} (`{self.moderator.id}`)", inline=True)
        log_embed.add_field(name="Rule", value=self.rule["title"], inline=True)
        log_embed.add_field(name="Severity", value=SEVERITY_LABELS.get(self.severity or "", "N/A"), inline=True)
        log_embed.add_field(name="Action", value=_action_summary(self.action), inline=True)
        log_embed.add_field(name="Reason", value=self.reason[:1024], inline=False)
        if interaction.guild:
            await self.cog._send_modlog(interaction.guild, log_embed)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.result is not None:
            return await interaction.response.send_message("This has already been handled.", ephemeral=True)
        for item in self.children:
            item.disabled = True
        self.result = "cancelled"
        await interaction.response.edit_message(content="Enforcement cancelled.", embed=None, view=self)

class ReviewRequestView(discord.ui.View):
    def __init__(self, cog: RulesCog, *, target: discord.Member, rule: dict[str, Any], severity: str | None, action: dict[str, Any], reason: str, requester: discord.Member):
        super().__init__(timeout=None)
        self.cog = cog
        self.target = target
        self.rule = rule
        self.severity = severity
        self.action = action
        self.reason = reason
        self.requester = requester
        self.status = "pending"

    def review_embed(self, guild: discord.Guild) -> discord.Embed:
        embed = discord.Embed(title="Enforcement review requested", description="A rule enforcement request needs review by staff with permission to apply the planned action.", color=discord.Color.orange())
        embed.add_field(name="Target", value=f"{self.target.mention} (`{self.target.id}`)", inline=True)
        embed.add_field(name="Rule", value=self.rule["title"], inline=True)
        embed.add_field(name="Severity", value=SEVERITY_LABELS.get(self.severity or "", "N/A"), inline=True)
        embed.add_field(name="Requested by", value=f"{self.requester.mention} (`{self.requester.id}`)", inline=True)
        embed.add_field(name="Planned action", value=_action_summary(self.action), inline=True)
        embed.add_field(name="Status", value=self.status.title(), inline=True)
        embed.add_field(name="Reason", value=self.reason[:1024], inline=False)
        embed.set_footer(text="Approve/Reject requires permission for the planned action.")
        return embed

    async def _can_review(self, interaction: discord.Interaction) -> bool:
        if not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Server only.", ephemeral=True)
            return False
        if not self.cog._has_action_permission(interaction.user, self.action["type"]):
            await interaction.response.send_message("You don't have permission to approve this action.", ephemeral=True)
            return False
        if not self.cog._can_member_moderate_target(interaction.user, self.target):
            await interaction.response.send_message("You can't moderate this target due to role hierarchy.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Approve & apply", style=discord.ButtonStyle.success, custom_id="rulereview:approve")
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._can_review(interaction):
            return
        if self.status != "pending":
            return await interaction.response.send_message(f"This request is already {self.status}.", ephemeral=True)
        bot_ok, bot_msg = self.cog._bot_can_apply(interaction.guild, self.target, self.action["type"])
        if not bot_ok:
            return await interaction.response.send_message(bot_msg, ephemeral=True)
        # Claim the request before the first await so a second reviewer is turned away
        self.status = "being applied"
        await interaction.response.defer()
        try:
            result = await self.cog._apply_action(guild=interaction.guild, moderator=interaction.user, target=self.target, rule=self.rule, severity=self.severity, action=self.action, reason=f"{self.reason} (approved from review; requested by {self.requester})")
        except Exception as e:
            log.exception("Review approval failed")
            self.status = "pending"
            return await interaction.followup.send(f"Failed to apply: {e}", ephemeral=True)
        self.status = "approved"
        self.cog._save_review(interaction.message.id, None)
        for item in self.children:
            item.disabled = True
        embed = self.review_embed(interaction.guild)
        embed.color = discord.Color.green()
        embed.add_field(name="Review result", value=f"Approved by {interaction.user.mention}: {result}", inline=False)
        await interaction.edit_original_response(embed=embed, view=self)
        try:
            await self.requester.send(f"Your rule enforcement request for **{self.target}** ({self.rule['title']}) was approved and applied.")
        except Exception:
            pass

    @discord.ui.button(label="Reject", style=discord.ButtonStyle.danger, custom_id="rulereview:reject")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._can_review(interaction):
            return
        if self.status != "pending":
            return await interaction.response.send_message(f"This request is already {self.status}.", ephemeral=True)
        self.status = "rejected"
        self.cog._save_review(interaction.message.id, None)
        for item in self.children:
            item.disabled = True
        embed = self.review_embed(interaction.guild)
        embed.color = discord.Color.red()
        embed.add_field(name="Review result", value=f"Rejected by {interaction.user.mention}", inline=False)
        await interaction.response.edit_message(embed=embed, view=self)
        try:
            await self.requester.send(f"Your rule enforcement request for **{self.target}** ({self.rule['title']}) was rejected.")
        except Exception:
            pass


class EnforcementModal(discord.ui.Modal, title="Rule enforcement"):
    user_id = discord.ui.TextInput(label="Member user ID", placeholder="Discord user ID", required=True)
    rule_input = discord.ui.TextInput(label="Rule (number/name/ID)", placeholder="e.g. 1 or Be respectful", required=True)
    severity_input = discord.ui.TextInput(label="Severity (mild/moderate/high, optional)", placeholder="mild / moderate / high", required=False)
    reason_input = discord.ui.TextInput(label="Reason", style=discord.TextStyle.paragraph, placeholder="What happened?", required=True, max_length=1000)

    def __init__(self, cog: RulesCog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message("Server only.", ephemeral=True)
        try:
            target_id = int(str(self.user_id.value).strip())
        except ValueError:
            return await interaction.response.send_message("Invalid user ID.", ephemeral=True)
        target = interaction.guild.get_member(target_id)
        if target is None:
            try:
                target = await interaction.guild.fetch_member(target_id)
            except Exception:
                return await interaction.response.send_message("Member not found in this server.", ephemeral=True)
        found = self.cog._get_rule(str(self.rule_input.value))
        if not found:
            return await interaction.response.send_message("Rule not found.", ephemeral=True)
        sev = str(self.severity_input.value).strip().lower() or None
        action, resolved_severity = self.cog._resolve_action(found, sev)
        if found["enforcement"]["mode"] == "severity" and resolved_severity is None:
            return await interaction.response.send_message("This rule uses severity levels. Enter mild, moderate, or high.", ephemeral=True)
        reason = str(self.reason_input.value).strip()
        await self.cog._send_confirmation(interaction, target=target, rule=found, severity=resolved_severity, action=action, reason=reason)


class EnforcementFlowView(discord.ui.View):
    def __init__(self, cog: RulesCog, rules: list[dict[str, Any]], *, preselected_user=None, preselected_rule=None, preselected_severity=None, preselected_reason=None):
        super().__init__(timeout=600)
        self.cog = cog
        self.rules = rules
        self.preselected_user = preselected_user
        self.preselected_rule = preselected_rule
        self.preselected_severity = preselected_severity
        self.preselected_reason = preselected_reason

    @discord.ui.button(label="Open enforcement form", style=discord.ButtonStyle.primary)
    async def open_form(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = EnforcementModal(self.cog)
        if self.preselected_user:
            modal.user_id.default = str(self.preselected_user.id)
        if self.preselected_rule:
            modal.rule_input.default = str(self.preselected_rule)[:100]
        if self.preselected_severity:
            modal.severity_input.default = str(self.preselected_severity)
        if self.preselected_reason:
            modal.reason_input.default = str(self.preselected_reason)[:1000]
        await interaction.response.send_modal(modal)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(content="Enforcement flow cancelled.", embed=None, view=self)


# ---------------- Report command ----------------

class ReportModal(discord.ui.Modal):
    def __init__(self, cog: RulesCog, report_type: dict):
        super().__init__(title=f"Report: {report_type['label'][:45]}")
        self.cog = cog
        self.report_type = report_type
        self.subject = discord.ui.TextInput(
            label=report_type["subject_label"][:45],
            required=True,
            max_length=150,
            placeholder=report_type.get("subject_placeholder", "")[:100],
        )
        self.details = discord.ui.TextInput(
            label=report_type["details_label"][:45],
            style=discord.TextStyle.paragraph,
            required=True,
            max_length=1500,
            placeholder=report_type.get("details_placeholder", "")[:100],
        )
        self.evidence = discord.ui.TextInput(
            label=report_type["evidence_label"][:45],
            style=discord.TextStyle.paragraph,
            required=False,
            max_length=1000,
            placeholder=report_type.get("evidence_placeholder", "")[:100],
        )
        self.extra = discord.ui.TextInput(
            label=report_type["extra_label"][:45],
            required=False,
            max_length=300,
            placeholder=report_type.get("extra_placeholder", "")[:100],
        )
        self.add_item(self.subject)
        self.add_item(self.details)
        self.add_item(self.evidence)
        self.add_item(self.extra)

    async def on_submit(self, interaction: discord.Interaction):
        report_type = self.report_type
        anonymous = bool(report_type.get("anonymous"))
        embed = discord.Embed(
            title="Confirm report submission",
            description="Please confirm your report details before sending to staff." + (" (This report will be sent anonymously.)" if anonymous else ""),
            color=discord.Color.orange(),
        )
        embed.add_field(name="Report type", value=report_type["label"], inline=True)
        embed.add_field(name="Anonymous", value="Yes - your identity will not be shown to staff" if anonymous else "No - staff can see who submitted this", inline=True)
        embed.add_field(name=str(self.subject.label), value=str(self.subject.value)[:1024], inline=False)
        embed.add_field(name=str(self.details.label), value=str(self.details.value)[:1024], inline=False)
        if str(self.evidence.value).strip():
            embed.add_field(name=str(self.evidence.label), value=str(self.evidence.value)[:1024], inline=False)
        if str(self.extra.value).strip():
            embed.add_field(name=str(self.extra.label), value=str(self.extra.value)[:1024], inline=False)
        view = ReportConfirmView(
            self.cog,
            report_type=report_type,
            subject=str(self.subject.value),
            details=str(self.details.value),
            evidence=str(self.evidence.value),
            extra=str(self.extra.value),
            anonymous=anonymous,
        )
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


class ReportConfirmView(discord.ui.View):
    def __init__(self, cog: RulesCog, *, report_type: dict, subject: str, details: str, evidence: str, extra: str, anonymous: bool):
        super().__init__(timeout=600)
        self.cog = cog
        self.report_type = report_type
        self.subject = subject
        self.details = details
        self.evidence = evidence
        self.extra = extra
        self.anonymous = anonymous

    @discord.ui.button(label="Send report", style=discord.ButtonStyle.success)
    async def send(self, interaction: discord.Interaction, button: discord.ui.Button):
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(content="Submitting report...", embed=None, view=self)
        ok = await self.cog._submit_report(
            interaction,
            report_type=self.report_type,
            subject=self.subject,
            details=self.details,
            evidence=self.evidence,
            extra=self.extra,
            anonymous=self.anonymous,
        )
        if ok:
            msg = "✅ Thanks - your anonymous tip was sent to staff." if self.anonymous else "✅ Thanks - your report was sent to staff for review."
            await interaction.edit_original_response(content=msg, view=None)
        else:
            await interaction.edit_original_response(content="❌ I couldn't send your report to staff right now. Please contact a moderator directly.", view=None)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        for item in self.children:
            item.disabled = True
        await interaction.response.edit_message(content="Report cancelled.", embed=None, view=self)


class ReportTypeSelect(discord.ui.Select):
    def __init__(self, cog: RulesCog):
        options = []
        for item in REPORT_TYPES:
            options.append(discord.SelectOption(
                label=item["label"],
                value=item["value"],
                description=item["description"][:100],
                emoji="🕵️" if item.get("anonymous") else ("⚖️" if item["value"] == "appeal" else "🚨" if item["value"] == "safety_concern" else "📝"),
            ))
        super().__init__(placeholder="Choose a report type...", min_values=1, max_values=1, options=options)
        self.cog = cog

    async def callback(self, interaction: discord.Interaction):
        report_type = get_report_type(self.values[0])
        await interaction.response.send_modal(ReportModal(self.cog, report_type))


class ReportTypeView(discord.ui.View):
    def __init__(self, cog: RulesCog):
        super().__init__(timeout=600)
        self.cog = cog
        self.add_item(ReportTypeSelect(cog))


class ReportStartView(discord.ui.View):
    def __init__(self, cog: RulesCog):
        super().__init__(timeout=600)
        self.cog = cog

    @discord.ui.button(label="Open report form", style=discord.ButtonStyle.primary)
    async def open(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = self.cog._report_type_embed()
        await interaction.response.send_message(embed=embed, view=ReportTypeView(self.cog), ephemeral=True)


async def _maybe_send_dm(user: discord.abc.User, *, embed: discord.Embed, view: discord.ui.View) -> bool:
    try:
        await user.send(embed=embed, view=view)
        return True
    except Exception:
        return False


async def setup(bot: commands.Bot):
    await bot.add_cog(RulesCog(bot))
