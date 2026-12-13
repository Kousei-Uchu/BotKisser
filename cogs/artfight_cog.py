"""
artfight.py
===========

A fully self-contained discord.py 2.x Cog that integrates ArtFight RSS feeds
with a Discord server.

Users link their ArtFight RSS feed to their Discord account. The cog then
periodically polls that feed, detects new "attacks", and posts them as rich
embeds (with a persistent delete button) into a per-user thread inside a
configured Forum Channel.

This file is intentionally self-contained: all configuration, data models,
persistent UI components, RSS handling, and the Cog itself live in this one
module. The only things left unimplemented are the storage-layer methods
(``save_user``, ``get_user``, ``save_guid``, etc.) which are marked with
``# TODO`` comments and should be wired up to whatever database the bot
uses (SQLite, Postgres, a JSON store, etc).

Requires: discord.py>=2.4, feedparser, aiohttp
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import mktime
from typing import Optional, Sequence

import aiohttp
import discord
import feedparser
from discord import app_commands
from discord.ext import commands, tasks

from utils.db_handlers.artfight_db import ArtFightDB

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #

#: The ID of the Forum Channel that attack threads should be posted into.
#: Replace this with the real channel ID before deploying.
FORUM_CHANNEL_ID: int = 1522427232902189086

#: How often (in seconds) the background polling loop runs. Every user that
#: is not paused will be polled once per interval, with requests spread
#: evenly across the interval instead of firing all at once.
POLL_INTERVAL_SECONDS: float = 900.0  # 15 minutes

#: The current ArtFight "season" year. Historical imports on first link only
#: import attacks published during this year.
CURRENT_ARTFIGHT_YEAR: int = 2026

#: Timeout (seconds) applied to each individual HTTP request made while
#: fetching an RSS feed.
REQUEST_TIMEOUT_SECONDS: float = 15.0

#: User-Agent header sent with every RSS request. Some hosts reject requests
#: from generic/blank user agents.
USER_AGENT: str = "ArtFightDiscordBot/1.0 (+https://github.com/)"

#: Maximum number of retry attempts when fetching a feed fails transiently.
MAX_RETRIES: int = 3

#: Base delay (seconds) used for exponential backoff between retries.
RETRY_BACKOFF_BASE: float = 1.5

#: Embed accent colour used for attack posts.
EMBED_COLOR: discord.Colour = discord.Colour.from_rgb(178, 34, 52)

#: Custom ID template used by the persistent delete button. ``{owner_id}``
#: is substituted with the Discord user ID of the linked ArtFight account
#: owner. This template is also used as the regex pattern for
#: ``discord.ui.DynamicItem`` so the button keeps working after restarts.
DELETE_BUTTON_CUSTOM_ID = "artfight:delete:user:{owner_id}"
DELETE_BUTTON_CUSTOM_ID_PATTERN = re.compile(r"artfight:delete:user:(?P<owner_id>[0-9]+)")


# --------------------------------------------------------------------------- #
# Logging
# --------------------------------------------------------------------------- #

logger = logging.getLogger("cogs.artfight")
logger.setLevel(logging.INFO)


# --------------------------------------------------------------------------- #
# Data models
# --------------------------------------------------------------------------- #

@dataclass(slots=True)
class LinkedUser:
    """Represents a Discord account linked to an ArtFight RSS feed."""

    discord_id: int
    artfight_username: str
    rss_url: str
    paused: bool = False


@dataclass(slots=True)
class Attack:
    """A single ArtFight "attack" parsed out of an RSS feed entry."""

    guid: str
    attacker: str
    attacked: str
    image_url: Optional[str]
    attack_url: str
    published: datetime
    title: str
    year: int


@dataclass(slots=True)
class FeedFetchResult:
    """Result of attempting to download and parse an RSS feed."""

    success: bool
    attacks: list[Attack] = field(default_factory=list)
    error: Optional[str] = None
    feed_title: Optional[str] = None


# --------------------------------------------------------------------------- #
# RSS / parsing helpers
# --------------------------------------------------------------------------- #

_ARTFIGHT_URL_USERNAME_RE = re.compile(
    r"artfight\.net/rss/(?:attacks|users)/(?P<username>[^/.]+)", re.IGNORECASE
)
_ARTFIGHT_TITLE_ATTACK_RE = re.compile(
    r"(?P<attacker>[^\s]+)\s+(?:attacked|has attacked)\s+(?P<attacked>[^\s]+)",
    re.IGNORECASE,
)


def is_artfight_rss_url(url: str) -> bool:
    """Return ``True`` if the given URL looks like an ArtFight RSS feed."""
    if not url:
        return False
    lowered = url.strip().lower()
    if not lowered.startswith(("http://", "https://")):
        return False
    if "artfight.net" not in lowered:
        return False
    if "rss" not in lowered:
        return False
    return True


def extract_username_from_url(url: str) -> Optional[str]:
    """Best-effort extraction of an ArtFight username from an RSS URL."""
    match = _ARTFIGHT_URL_USERNAME_RE.search(url)
    if match:
        return match.group("username")
    return None


def extract_username_from_feed_title(feed_title: Optional[str]) -> Optional[str]:
    """Best-effort extraction of a username from the feed's <title> tag.

    ArtFight feed titles commonly look like ``"Fox's Attacks"`` or
    ``"Attacks by Fox"``. This is only used as a fallback when the URL does
    not already reveal the username.
    """
    if not feed_title:
        return None
    possessive = re.match(r"^(?P<name>.+?)'s\s+Attacks$", feed_title.strip(), re.IGNORECASE)
    if possessive:
        return possessive.group("name")
    by_form = re.match(r"^Attacks\s+by\s+(?P<name>.+)$", feed_title.strip(), re.IGNORECASE)
    if by_form:
        return by_form.group("name")
    return None


def generate_fallback_guid(*parts: str) -> str:
    """Generate a stable hash-based GUID from arbitrary string parts.

    Used when an RSS entry has no usable ``guid``, ``id``, or ``link``.
    """
    joined = "|".join(p for p in parts if p)
    return "sha256:" + hashlib.sha256(joined.encode("utf-8")).hexdigest()


def resolve_entry_guid(entry: "feedparser.FeedParserDict") -> str:
    """Resolve a stable GUID for a feed entry, following the fallback chain:

    ``guid`` -> ``id`` -> ``link`` -> stable hash of title + published + summary.
    """
    guid = entry.get("guidislink") and entry.get("guid") or entry.get("guid")
    if guid:
        return str(guid)
    entry_id = entry.get("id")
    if entry_id:
        return str(entry_id)
    link = entry.get("link")
    if link:
        return str(link)
    return generate_fallback_guid(
        entry.get("title", ""), entry.get("published", ""), entry.get("summary", "")
    )


def parse_entry_datetime(entry: "feedparser.FeedParserDict") -> datetime:
    """Parse an entry's publication time into a timezone-aware UTC datetime.

    Falls back to "now" (UTC) if no parseable timestamp is present, so that
    downstream sorting never breaks on malformed feeds.
    """
    for key in ("published_parsed", "updated_parsed"):
        struct = entry.get(key)
        if struct:
            try:
                return datetime.fromtimestamp(mktime(struct), tz=timezone.utc)
            except (OverflowError, ValueError, TypeError):
                continue
    logger.warning("Entry %s has no parseable timestamp; defaulting to now.", entry.get("link"))
    return datetime.now(timezone.utc)


def extract_image_url(entry: "feedparser.FeedParserDict") -> Optional[str]:
    """Best-effort extraction of an image URL from a feed entry."""
    media_content = entry.get("media_content")
    if media_content:
        for item in media_content:
            url = item.get("url")
            if url:
                return url

    media_thumbnail = entry.get("media_thumbnail")
    if media_thumbnail:
        for item in media_thumbnail:
            url = item.get("url")
            if url:
                return url

    enclosures = entry.get("enclosures")
    if enclosures:
        for enclosure in enclosures:
            url = enclosure.get("href") or enclosure.get("url")
            if url:
                return url

    summary = entry.get("summary", "")
    if summary:
        img_match = re.search(r'<img[^>]+src="([^"]+)"', summary)
        if img_match:
            return img_match.group(1)

    return None


def parse_attacker_and_attacked(
    entry: "feedparser.FeedParserDict", fallback_username: str
) -> tuple[str, str]:
    """Determine the attacker and attacked usernames for an entry.

    ArtFight RSS titles are not perfectly standardized across feed variants,
    so this uses a regex heuristic first and falls back to treating the
    linked account's username as the attacker (since these are feeds of
    attacks *made by* that user) with "Unknown" for the target if nothing
    better can be determined.
    """
    title = entry.get("title", "") or ""
    match = _ARTFIGHT_TITLE_ATTACK_RE.search(title)
    if match:
        return match.group("attacker"), match.group("attacked")
    return fallback_username, "Unknown"


def parse_feed_entry_to_attack(
    entry: "feedparser.FeedParserDict", fallback_username: str
) -> Attack:
    """Convert a single feedparser entry into an :class:`Attack`."""
    guid = resolve_entry_guid(entry)
    published = parse_entry_datetime(entry)
    attacker, attacked = parse_attacker_and_attacked(entry, fallback_username)
    image_url = extract_image_url(entry)
    attack_url = entry.get("link", "")
    title = entry.get("title", "Untitled Attack")

    return Attack(
        guid=guid,
        attacker=attacker,
        attacked=attacked,
        image_url=image_url,
        attack_url=attack_url,
        published=published,
        title=title,
        year=published.year,
    )


class RSSClient:
    """Thin async wrapper around aiohttp for fetching and parsing RSS feeds."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def fetch(self, url: str, fallback_username: str) -> FeedFetchResult:
        """Download and parse an RSS feed, with retries and graceful failure.

        Never raises; all failure modes are captured in the returned
        :class:`FeedFetchResult`.
        """
        last_error: Optional[str] = None

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS)
                headers = {"User-Agent": USER_AGENT}
                async with self._session.get(
                    url, timeout=timeout, headers=headers, allow_redirects=True
                ) as response:
                    if response.status != 200:
                        last_error = f"HTTP {response.status} while fetching feed."
                        logger.warning(
                            "Attempt %d/%d: %s (%s)", attempt, MAX_RETRIES, last_error, url
                        )
                    else:
                        raw = await response.read()
                        return self._parse_raw(raw, fallback_username)
            except asyncio.TimeoutError:
                last_error = "Timed out while fetching the RSS feed."
                logger.warning("Attempt %d/%d: timeout fetching %s", attempt, MAX_RETRIES, url)
            except aiohttp.ClientError as exc:
                last_error = f"Network error while fetching feed: {exc}"
                logger.warning(
                    "Attempt %d/%d: client error fetching %s: %s", attempt, MAX_RETRIES, url, exc
                )

            if attempt < MAX_RETRIES:
                await asyncio.sleep(RETRY_BACKOFF_BASE * attempt)

        return FeedFetchResult(success=False, error=last_error or "Unknown error fetching feed.")

    def _parse_raw(self, raw: bytes, fallback_username: str) -> FeedFetchResult:
        """Parse raw feed bytes with feedparser, tolerating malformed XML."""
        parsed = feedparser.parse(raw)

        if parsed.bozo and not parsed.entries:
            error_detail = getattr(parsed, "bozo_exception", "malformed feed")
            logger.error("Feed is malformed and contains no usable entries: %s", error_detail)
            return FeedFetchResult(success=False, error="The RSS feed appears to be malformed.")

        feed_title = None
        feed_meta = parsed.get("feed", {})
        if feed_meta:
            feed_title = feed_meta.get("title")

        attacks: list[Attack] = []
        for entry in parsed.entries:
            try:
                attacks.append(parse_feed_entry_to_attack(entry, fallback_username))
            except Exception:  # noqa: BLE001 - a single bad entry must not break the feed
                logger.exception("Failed to parse a feed entry; skipping it.")
                continue

        return FeedFetchResult(success=True, attacks=attacks, feed_title=feed_title)


# --------------------------------------------------------------------------- #
# Embed construction
# --------------------------------------------------------------------------- #

def build_attack_embed(attack: Attack) -> discord.Embed:
    """Build the rich embed used to present a single attack."""
    embed = discord.Embed(
        title="🗡️ ArtFight Attack",
        url=attack.attack_url or None,
        colour=EMBED_COLOR,
        timestamp=attack.published,
    )
    embed.add_field(name="Attacker", value=attack.attacker or "Unknown", inline=True)
    embed.add_field(name="Target", value=attack.attacked or "Unknown", inline=True)
    embed.add_field(
        name="Posted",
        value=discord.utils.format_dt(attack.published, style="R"),
        inline=True,
    )
    if attack.attack_url:
        embed.add_field(name="Attack URL", value=attack.attack_url, inline=False)
    if attack.image_url:
        embed.set_image(url=attack.image_url)
    embed.set_footer(text="ArtFight")
    return embed


# --------------------------------------------------------------------------- #
# Persistent delete button
# --------------------------------------------------------------------------- #

class DeleteAttackButton(
    discord.ui.DynamicItem[discord.ui.Button],
    template=DELETE_BUTTON_CUSTOM_ID_PATTERN.pattern,
):
    """A persistent delete button attached to every posted attack.

    Implemented with ``discord.ui.DynamicItem`` so that the button keeps
    working across bot restarts without needing to keep every historical
    ``View`` instance alive in memory: the owner's Discord ID is encoded
    directly into the button's ``custom_id`` and re-derived on interaction.
    """

    def __init__(self, owner_id: int) -> None:
        super().__init__(
            discord.ui.Button(
                label="Delete",
                style=discord.ButtonStyle.danger,
                emoji="🗑️",
                custom_id=DELETE_BUTTON_CUSTOM_ID.format(owner_id=owner_id),
            )
        )
        self.owner_id = owner_id

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: re.Match[str],
    ) -> "DeleteAttackButton":
        owner_id = int(match["owner_id"])
        return cls(owner_id)

    async def callback(self, interaction: discord.Interaction) -> None:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "Only the linked ArtFight account owner may delete this post.",
                ephemeral=True,
            )
            return

        try:
            if interaction.message is not None:
                await interaction.message.delete()
        except discord.NotFound:
            pass
        except discord.Forbidden:
            await interaction.response.send_message(
                "I don't have permission to delete this message.", ephemeral=True
            )
            return
        except discord.HTTPException:
            logger.exception("Failed to delete attack message via button.")
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    "Something went wrong deleting that message.", ephemeral=True
                )
            return

        if not interaction.response.is_done():
            try:
                await interaction.response.defer()
            except discord.HTTPException:
                pass


def build_delete_view(owner_id: int) -> discord.ui.View:
    """Build a fresh view containing the persistent delete button."""
    view = discord.ui.View(timeout=None)
    view.add_item(DeleteAttackButton(owner_id))
    return view


# --------------------------------------------------------------------------- #
# The Cog
# --------------------------------------------------------------------------- #

class ArtFightCog(commands.GroupCog, name="af", description="Manage your linked ArtFight RSS feed."):
    """Discord Cog integrating ArtFight RSS feeds.

    Slash commands are grouped under ``/af``: ``link``, ``pause``,
    ``resume``, ``unlink``, ``whois``, and ``sync``. A background task polls
    every linked, non-paused user on a staggered schedule and posts new
    attacks into per-user forum threads.
    """

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self._session: Optional[aiohttp.ClientSession] = None
        self._rss_client: Optional[RSSClient] = None
        self._sync_locks: dict[int, asyncio.Lock] = {}

    # ------------------------------------------------------------------ #
    # Lifecycle
    # ------------------------------------------------------------------ #

    async def cog_load(self) -> None:
        """Called by discord.py when the cog is loaded."""
        from utils.db_handlers.artfight_db import ArtFightDB
        self._db = ArtFightDB()
        self._session = aiohttp.ClientSession()
        self._rss_client = RSSClient(self._session)
        self.bot.add_dynamic_items(DeleteAttackButton)
        self.poll_loop.start()
        logger.info("ArtFightCog loaded; polling every %.0f seconds.", POLL_INTERVAL_SECONDS)

    async def cog_unload(self) -> None:
        """Called by discord.py when the cog is unloaded."""
        self.poll_loop.cancel()
        if self._session is not None:
            await self._session.close()
        logger.info("ArtFightCog unloaded.")

    def _lock_for(self, discord_id: int) -> asyncio.Lock:
        """Return (creating if necessary) a per-user sync lock.

        Prevents overlapping manual + automatic syncs for the same user from
        racing each other and double-posting attacks.
        """
        lock = self._sync_locks.get(discord_id)
        if lock is None:
            lock = asyncio.Lock()
            self._sync_locks[discord_id] = lock
        return lock

    # ------------------------------------------------------------------ #
    # Placeholder database methods
    # ------------------------------------------------------------------ #
    # These must be implemented against whatever storage backend the bot
    # uses. Everything else in this Cog already calls them with the correct
    # signatures and expected return types.

    async def save_user(self, user: LinkedUser) -> None:
        """Persist a linked user (insert or update)."""
        await self._db.save_user(user)

    async def delete_user(self, discord_id: int) -> None:
        """Delete a linked user record."""
        await self._db.delete_user(discord_id)

    async def get_user(self, discord_id: int) -> Optional[LinkedUser]:
        """Fetch a linked user by Discord ID, or ``None`` if not linked."""
        return await self._db.get_user(discord_id)

    async def get_user_by_username(self, artfight_username: str) -> Optional[LinkedUser]:
        """Fetch a linked user by ArtFight username, or ``None`` if not found."""
        return await self._db.get_user_by_username(artfight_username)

    async def get_all_users(self) -> Sequence[LinkedUser]:
        """Return every linked user, paused or not."""
        return await self._db.get_all_users()

    async def save_guid(self, discord_id: int, guid: str) -> None:
        """Record that a given attack GUID has been processed for a user."""
        await self._db.save_guid(discord_id, guid)

    async def guid_exists(self, discord_id: int, guid: str) -> bool:
        """Return ``True`` if the given GUID has already been processed."""
        return await self._db.guid_exists(discord_id, guid)

    async def delete_guid_cache(self, discord_id: int) -> None:
        """Delete all cached GUIDs for a user (used on unlink)."""
        await self._db.delete_guid_cache(discord_id)

    async def save_thread(self, discord_id: int, thread_id: int) -> None:
        """Cache the forum thread ID associated with a linked user."""
        await self._db.save_thread(discord_id, thread_id)

    async def get_thread(self, discord_id: int) -> Optional[int]:
        """Return the cached forum thread ID for a user, if any."""
        return await self._db.get_thread(discord_id)

    async def delete_thread_cache(self, discord_id: int) -> None:
        """Delete the cached thread ID for a user (used on unlink)."""
        await self._db.delete_thread_cache(discord_id)

    # ------------------------------------------------------------------ #
    # Forum thread management
    # ------------------------------------------------------------------ #

    async def _get_forum_channel(self) -> Optional[discord.ForumChannel]:
        """Fetch and validate the configured forum channel."""
        channel = self.bot.get_channel(FORUM_CHANNEL_ID)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(FORUM_CHANNEL_ID)
            except discord.NotFound:
                logger.error("Configured forum channel %s does not exist.", FORUM_CHANNEL_ID)
                return None
            except discord.Forbidden:
                logger.error("Missing permissions to access forum channel %s.", FORUM_CHANNEL_ID)
                return None
            except discord.HTTPException:
                logger.exception("Failed to fetch forum channel %s.", FORUM_CHANNEL_ID)
                return None

        if not isinstance(channel, discord.ForumChannel):
            logger.error("Configured channel %s is not a Forum Channel.", FORUM_CHANNEL_ID)
            return None

        return channel

    async def _get_or_create_thread(
        self, user: LinkedUser, year: int
    ) -> Optional[discord.Thread]:
        """Get the forum thread for a user's attacks, creating it if needed.

        Resolution order:
        1. Cached thread ID (validated to still exist).
        2. Search existing forum threads (active + archived) by title.
        3. Create a new thread.
        """
        forum = await self._get_forum_channel()
        if forum is None:
            return None

        expected_title = f"{user.artfight_username} - {year}"

        cached_thread_id = await self.get_thread(user.discord_id)
        if cached_thread_id is not None:
            thread = forum.get_thread(cached_thread_id)
            if thread is None:
                try:
                    thread = await self.bot.fetch_channel(cached_thread_id)  # type: ignore[assignment]
                except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                    thread = None
            if isinstance(thread, discord.Thread):
                return thread
            logger.info(
                "Cached thread %s for user %s no longer exists; recreating.",
                cached_thread_id,
                user.discord_id,
            )
            await self.delete_thread_cache(user.discord_id)

        for thread in forum.threads:
            if thread.name == expected_title:
                await self.save_thread(user.discord_id, thread.id)
                return thread

        try:
            async for thread in forum.archived_threads(limit=200):
                if thread.name == expected_title:
                    await self.save_thread(user.discord_id, thread.id)
                    return thread
        except discord.HTTPException:
            logger.exception("Failed to search archived threads in forum %s.", forum.id)

        try:
            created = await forum.create_thread(
                name=expected_title,
                content=(
                    f"Tracking ArtFight attacks for **{user.artfight_username}** "
                    f"({year}). New attacks will be posted here automatically."
                ),
            )
            thread = created.thread
            await self.save_thread(user.discord_id, thread.id)
            logger.info("Created new forum thread '%s' (%s).", expected_title, thread.id)
            return thread
        except discord.Forbidden:
            logger.error("Missing permissions to create a thread in forum %s.", forum.id)
        except discord.HTTPException:
            logger.exception("Failed to create forum thread '%s'.", expected_title)

        return None

    # ------------------------------------------------------------------ #
    # Core sync logic
    # ------------------------------------------------------------------ #

    async def _post_attack(self, thread: discord.Thread, user: LinkedUser, attack: Attack) -> bool:
        """Post a single attack embed (with delete button) into a thread.

        Returns ``True`` on success.
        """
        embed = build_attack_embed(attack)
        view = build_delete_view(user.discord_id)
        try:
            await thread.send(embed=embed, view=view)
            return True
        except discord.Forbidden:
            logger.error("Missing permissions to post in thread %s.", thread.id)
        except discord.HTTPException:
            logger.exception("Failed to post attack %s for user %s.", attack.guid, user.discord_id)
        return False

    async def sync_user(self, user: LinkedUser, *, historical: bool = False) -> int:
        """Synchronize a single linked user's RSS feed.

        Downloads the feed, filters to new (unprocessed) attacks from the
        current ArtFight year, posts them oldest-first, and records their
        GUIDs. Returns the number of attacks newly posted.

        If ``historical`` is ``True`` this behaves identically; the flag
        exists purely for clearer log messages during the initial import
        after linking.
        """
        assert self._rss_client is not None, "cog_load must run before syncing"

        async with self._lock_for(user.discord_id):
            result = await self._rss_client.fetch(user.rss_url, user.artfight_username)

            if not result.success:
                logger.warning(
                    "Failed to sync user %s (%s): %s",
                    user.discord_id,
                    user.artfight_username,
                    result.error,
                )
                return 0

            current_year_attacks = [a for a in result.attacks if a.year == CURRENT_ARTFIGHT_YEAR]
            current_year_attacks.sort(key=lambda a: a.published)

            new_attacks: list[Attack] = []
            for attack in current_year_attacks:
                try:
                    already_seen = await self.guid_exists(user.discord_id, attack.guid)
                except NotImplementedError:
                    raise
                except Exception:  # noqa: BLE001
                    logger.exception(
                        "Error checking GUID cache for user %s; skipping attack %s to be safe.",
                        user.discord_id,
                        attack.guid,
                    )
                    continue
                if already_seen:
                    logger.debug("Skipping already-processed attack %s.", attack.guid)
                    continue
                new_attacks.append(attack)

            if not new_attacks:
                logger.info(
                    "%s sync complete for %s: no new attacks.",
                    "Historical" if historical else "Regular",
                    user.artfight_username,
                )
                return 0

            thread = await self._get_or_create_thread(user, CURRENT_ARTFIGHT_YEAR)
            if thread is None:
                logger.error(
                    "Could not resolve a forum thread for %s; deferring %d attack(s).",
                    user.artfight_username,
                    len(new_attacks),
                )
                return 0

            posted_count = 0
            for attack in new_attacks:
                success = await self._post_attack(thread, user, attack)
                if success:
                    await self.save_guid(user.discord_id, attack.guid)
                    posted_count += 1
                    logger.info(
                        "Posted new attack %s for %s.", attack.guid, user.artfight_username
                    )

            logger.info(
                "%s sync complete for %s: posted %d new attack(s).",
                "Historical" if historical else "Regular",
                user.artfight_username,
                posted_count,
            )
            return posted_count

    # ------------------------------------------------------------------ #
    # Background polling
    # ------------------------------------------------------------------ #

    @tasks.loop(seconds=POLL_INTERVAL_SECONDS)
    async def poll_loop(self) -> None:
        """Poll every non-paused linked user, staggered across the interval."""
        try:
            users = await self.get_all_users()
        except NotImplementedError:
            logger.debug("get_all_users is not yet implemented; skipping poll cycle.")
            return
        except Exception:  # noqa: BLE001
            logger.exception("Failed to load linked users for polling.")
            return

        active_users = [u for u in users if not u.paused]
        if not active_users:
            return

        delay_between_users = POLL_INTERVAL_SECONDS / len(active_users)

        for user in active_users:
            try:
                await self.sync_user(user)
            except Exception:  # noqa: BLE001
                logger.exception(
                    "Unhandled error while polling user %s (%s); continuing.",
                    user.discord_id,
                    user.artfight_username,
                )
            await asyncio.sleep(delay_between_users)

    @poll_loop.before_loop
    async def before_poll_loop(self) -> None:
        await self.bot.wait_until_ready()

    # ------------------------------------------------------------------ #
    # Slash commands
    # ------------------------------------------------------------------ #

    @app_commands.command(name="link", description="Link your ArtFight RSS feed to your Discord account.")
    @app_commands.describe(url="Your ArtFight RSS feed URL.")
    async def link(self, interaction: discord.Interaction, url: Optional[str] = None) -> None:
        if url is None:
            await interaction.response.send_message(
                "**How to find your ArtFight RSS feed:**\n"
                "1. Log into ArtFight and go to your profile.\n"
                "2. Find the RSS feed link for your attacks "
                "(usually something like `https://www.artfight.net/rss/attacks/<username>.rss`).\n"
                "3. Copy that URL, then run `/af link <rss url>` with it.\n\n"
                "Once linked, I'll automatically import this year's attacks and keep "
                "posting new ones as they happen!",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)

        if not is_artfight_rss_url(url):
            await interaction.followup.send(
                "That doesn't look like a valid ArtFight RSS feed URL. It should point to "
                "`artfight.net` and include `rss` in the path.",
                ephemeral=True,
            )
            return

        assert self._rss_client is not None
        candidate_username = extract_username_from_url(url) or "unknown"
        result = await self._rss_client.fetch(url, candidate_username)

        if not result.success:
            await interaction.followup.send(
                f"I couldn't read that RSS feed: {result.error or 'unknown error.'}",
                ephemeral=True,
            )
            return

        username = extract_username_from_url(url) or extract_username_from_feed_title(
            result.feed_title
        )
        if not username:
            await interaction.followup.send(
                "I fetched the feed but couldn't automatically determine your ArtFight "
                "username from it. Please double check the URL is your personal attacks feed.",
                ephemeral=True,
            )
            return

        try:
            existing_by_username = await self.get_user_by_username(username)
        except NotImplementedError:
            existing_by_username = None
        if existing_by_username is not None and existing_by_username.discord_id != interaction.user.id:
            await interaction.followup.send(
                f"The ArtFight account **{username}** is already linked to another Discord user.",
                ephemeral=True,
            )
            return

        try:
            existing_for_discord = await self.get_user(interaction.user.id)
        except NotImplementedError:
            existing_for_discord = None
        if existing_for_discord is not None and existing_for_discord.rss_url == url:
            await interaction.followup.send(
                "You've already linked this exact RSS feed.", ephemeral=True
            )
            return

        linked_user = LinkedUser(
            discord_id=interaction.user.id,
            artfight_username=username,
            rss_url=url,
            paused=False,
        )

        try:
            await self.save_user(linked_user)
        except NotImplementedError:
            await interaction.followup.send(
                "Linking isn't fully wired up yet (database not implemented).", ephemeral=True
            )
            return
        except Exception:  # noqa: BLE001
            logger.exception("Failed to save linked user %s.", interaction.user.id)
            await interaction.followup.send(
                "Something went wrong saving your link. Please try again.", ephemeral=True
            )
            return

        logger.info("Linked Discord user %s to ArtFight user '%s'.", interaction.user.id, username)

        await interaction.followup.send(
            f"Linked to ArtFight user **{username}**! Starting your initial sync now — "
            f"this year's attacks will start appearing shortly.",
            ephemeral=True,
        )

        asyncio.create_task(self._safe_initial_sync(linked_user))

    async def _safe_initial_sync(self, user: LinkedUser) -> None:
        """Run the initial historical sync in the background, never raising."""
        try:
            await self.sync_user(user, historical=True)
        except Exception:  # noqa: BLE001
            logger.exception("Initial historical sync failed for user %s.", user.discord_id)

    @app_commands.command(name="pause", description="Pause automatic polling of your ArtFight feed.")
    async def pause(self, interaction: discord.Interaction) -> None:
        try:
            user = await self.get_user(interaction.user.id)
        except NotImplementedError:
            await interaction.response.send_message(
                "This isn't fully wired up yet (database not implemented).", ephemeral=True
            )
            return

        if user is None:
            await interaction.response.send_message(
                "You don't have an ArtFight account linked. Use `/af link` first.",
                ephemeral=True,
            )
            return

        user.paused = True
        await self.save_user(user)
        logger.info("Paused polling for user %s.", interaction.user.id)
        await interaction.response.send_message("Polling paused. Use `/af resume` to continue.", ephemeral=True)

    @app_commands.command(name="resume", description="Resume automatic polling of your ArtFight feed.")
    async def resume(self, interaction: discord.Interaction) -> None:
        try:
            user = await self.get_user(interaction.user.id)
        except NotImplementedError:
            await interaction.response.send_message(
                "This isn't fully wired up yet (database not implemented).", ephemeral=True
            )
            return

        if user is None:
            await interaction.response.send_message(
                "You don't have an ArtFight account linked. Use `/af link` first.",
                ephemeral=True,
            )
            return

        user.paused = False
        await self.save_user(user)
        logger.info("Resumed polling for user %s.", interaction.user.id)

        await interaction.response.defer(ephemeral=True, thinking=True)
        posted = await self.sync_user(user)
        await interaction.followup.send(
            f"Resumed! Sync complete — {posted} new attack(s) posted.", ephemeral=True
        )

    @app_commands.command(name="unlink", description="Unlink your ArtFight account from Discord.")
    async def unlink(self, interaction: discord.Interaction) -> None:
        try:
            user = await self.get_user(interaction.user.id)
        except NotImplementedError:
            await interaction.response.send_message(
                "This isn't fully wired up yet (database not implemented).", ephemeral=True
            )
            return

        if user is None:
            await interaction.response.send_message(
                "You don't have an ArtFight account linked.", ephemeral=True
            )
            return

        await self.delete_user(interaction.user.id)
        await self.delete_thread_cache(interaction.user.id)
        await self.delete_guid_cache(interaction.user.id)
        self._sync_locks.pop(interaction.user.id, None)

        logger.info("Unlinked ArtFight user '%s' (Discord %s).", user.artfight_username, interaction.user.id)
        await interaction.response.send_message(
            f"Unlinked **{user.artfight_username}**. Your thread and history cache have been cleared.",
            ephemeral=True,
        )

    @app_commands.command(name="whois", description="Look up a linked ArtFight <-> Discord pair.")
    @app_commands.describe(
        af_user="An ArtFight username to look up.",
        dc_user="A Discord user to look up.",
    )
    async def whois(
        self,
        interaction: discord.Interaction,
        af_user: Optional[str] = None,
        dc_user: Optional[discord.User] = None,
    ) -> None:
        if (af_user is None) == (dc_user is None):
            await interaction.response.send_message(
                "Please provide exactly one of `af_user` or `dc_user`.", ephemeral=True
            )
            return

        try:
            if af_user is not None:
                user = await self.get_user_by_username(af_user)
                if user is None:
                    await interaction.response.send_message(
                        f"No linked Discord account found for ArtFight user **{af_user}**.",
                        ephemeral=True,
                    )
                    return
                await interaction.response.send_message(
                    f"ArtFight → Discord: **{user.artfight_username}** → <@{user.discord_id}>",
                    ephemeral=True,
                )
            else:
                assert dc_user is not None
                user = await self.get_user(dc_user.id)
                if user is None:
                    await interaction.response.send_message(
                        f"{dc_user.mention} has no linked ArtFight account.", ephemeral=True
                    )
                    return
                await interaction.response.send_message(
                    f"Discord → ArtFight: {dc_user.mention} → **{user.artfight_username}**",
                    ephemeral=True,
                )
        except NotImplementedError:
            await interaction.response.send_message(
                "This isn't fully wired up yet (database not implemented).", ephemeral=True
            )

    @app_commands.command(name="sync", description="Manually sync your ArtFight feed right now.")
    async def sync(self, interaction: discord.Interaction) -> None:
        try:
            user = await self.get_user(interaction.user.id)
        except NotImplementedError:
            await interaction.response.send_message(
                "This isn't fully wired up yet (database not implemented).", ephemeral=True
            )
            return

        if user is None:
            await interaction.response.send_message(
                "You don't have an ArtFight account linked. Use `/af link` first.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        posted = await self.sync_user(user)
        await interaction.followup.send(f"Sync complete — {posted} new attack(s) posted.", ephemeral=True)


# --------------------------------------------------------------------------- #
# Extension entrypoint
# --------------------------------------------------------------------------- #

async def setup(bot: commands.Bot) -> None:
    """Standard discord.py extension entrypoint."""
    await bot.add_cog(ArtFightCog(bot))