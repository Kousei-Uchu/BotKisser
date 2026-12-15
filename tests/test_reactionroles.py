import asyncio
from unittest.mock import AsyncMock, Mock

import discord

from cogs.reactionroles import ReactionRoles, emoji_key, parse_message_ref, risky_permissions
from utils.db_handlers.reactionroles_db import ReactionRolesDB


def make_cog(tmp_path):
    bot = Mock()
    bot.user.id = 1
    return ReactionRoles(bot, ReactionRolesDB(str(tmp_path / "rr.db")))


def make_guild(role_in_member=False):
    role = Mock(position=3, managed=False, permissions=discord.Permissions(send_messages=True))
    role.id = 50
    role.is_default.return_value = False
    guild = Mock(owner_id=999)
    guild.id = 7
    guild.me.top_role.position = 10
    guild.get_role.return_value = role
    member = Mock(bot=False, roles=[role] if role_in_member else [])
    member.add_roles = AsyncMock()
    member.remove_roles = AsyncMock()
    guild.get_member.return_value = member
    return guild, role, member


def payload(message_id=100, emoji="✅", user_id=5, member=None):
    p = Mock(guild_id=7, message_id=message_id, user_id=user_id, member=member)
    p.emoji = discord.PartialEmoji.from_str(emoji)
    return p


def test_helpers():
    assert emoji_key(discord.PartialEmoji.from_str("❤️")) == emoji_key(discord.PartialEmoji.from_str("❤")) == "❤"
    assert emoji_key(discord.PartialEmoji.from_str("<:wave:123456789012345678>")) == "123456789012345678"
    assert parse_message_ref("https://discord.com/channels/1/2/3", 9) == (1, 2, 3)
    assert parse_message_ref("https://canary.discord.com/channels/1/2/3", 9) == (1, 2, 3)
    assert parse_message_ref(" 42 ", 9) == (None, 9, 42)
    assert parse_message_ref("nonsense", 9) is None
    assert risky_permissions(Mock(permissions=discord.Permissions(administrator=True, ban_members=True))) == ["administrator", "ban members"]
    assert risky_permissions(Mock(permissions=discord.Permissions(send_messages=True))) == []


def test_db_round_trip(tmp_path):
    db = ReactionRolesDB(str(tmp_path / "rr.db"))
    db.set(7, 8, 100, "✅", "✅", 50)
    db.set(7, 8, 100, "✅", "✅", 51)               # same emoji again replaces the role
    assert db.get(100, "✅")["role_id"] == "51" and len(db.for_guild(7)) == 1
    db.set(7, 8, 100, "123", "<:wave:123>", 52)
    assert db.message_ids() == {100}
    assert db.remove(100, "123") and not db.remove(100, "123")
    db.remove_role(51)
    assert db.message_ids() == set()


def test_react_gives_the_role_and_unreact_takes_it_away(tmp_path):
    cog, (guild, role, member) = make_cog(tmp_path), make_guild()
    cog.bot.get_guild.return_value = guild
    cog.db.set(7, 8, 100, "✅", "✅", role.id); cog._bound = cog.db.message_ids()

    asyncio.run(cog.on_raw_reaction_add(payload(member=member)))
    member.add_roles.assert_awaited_once()
    assert member.add_roles.await_args.args == (role,)

    member.roles.append(role)
    asyncio.run(cog.on_raw_reaction_add(payload(member=member)))
    assert member.add_roles.await_count == 1                      # already has it: nothing to do

    asyncio.run(cog.on_raw_reaction_remove(payload()))
    member.remove_roles.assert_awaited_once()
    member.roles.clear()
    asyncio.run(cog.on_raw_reaction_remove(payload()))
    assert member.remove_roles.await_count == 1                   # doesn't have it: nothing to do


def test_other_emoji_other_messages_bots_and_the_bot_itself_are_ignored(tmp_path):
    cog, (guild, role, member) = make_cog(tmp_path), make_guild()
    cog.bot.get_guild.return_value = guild
    cog.db.set(7, 8, 100, "✅", "✅", role.id); cog._bound = cog.db.message_ids()
    for p in (payload(emoji="❌", member=member), payload(message_id=101, member=member), payload(user_id=1, member=member)):
        asyncio.run(cog.on_raw_reaction_add(p))
    member.bot = True
    asyncio.run(cog.on_raw_reaction_add(payload(member=member)))
    member.add_roles.assert_not_awaited()


def test_custom_emoji_matches_by_id(tmp_path):
    cog, (guild, role, member) = make_cog(tmp_path), make_guild()
    cog.bot.get_guild.return_value = guild
    cog.db.set(7, 8, 100, "123456789012345678", "<:wave:123456789012345678>", role.id); cog._bound = cog.db.message_ids()
    asyncio.run(cog.on_raw_reaction_add(payload(emoji="<:renamed:123456789012345678>", member=member)))
    member.add_roles.assert_awaited_once()


def test_a_deleted_role_or_message_cleans_up(tmp_path):
    cog, (guild, role, member) = make_cog(tmp_path), make_guild()
    cog.bot.get_guild.return_value = guild
    guild.get_role.return_value = None
    cog.db.set(7, 8, 100, "✅", "✅", role.id); cog._bound = cog.db.message_ids()
    asyncio.run(cog.on_raw_reaction_add(payload(member=member)))
    assert cog._bound == set() and cog.db.for_guild(7) == []

    cog.db.set(7, 8, 200, "✅", "✅", role.id); cog._bound = cog.db.message_ids()
    asyncio.run(cog.on_raw_message_delete(Mock(message_id=200)))
    assert cog._bound == set() and cog.db.for_guild(7) == []


def make_interaction(guild, role, can_manage=True, user_top=20, message=None):
    i = Mock(guild=guild, channel_id=8)
    i.user.id = 1000
    i.user.guild_permissions.manage_roles = can_manage
    i.user.top_role.position = user_top
    i.response.send_message = AsyncMock()
    i.response.defer = AsyncMock()
    i.followup.send = AsyncMock()
    guild.get_channel_or_thread.return_value = Mock(fetch_message=AsyncMock(return_value=message))
    return i


def make_message():
    m = Mock(jump_url="https://discord.com/channels/7/8/100")
    m.id, m.channel.id = 100, 8
    m.add_reaction = AsyncMock()
    return m


def test_add_command_happy_path(tmp_path):
    cog, (guild, role, member) = make_cog(tmp_path), make_guild()
    msg = make_message()
    i = make_interaction(guild, role, message=msg)
    asyncio.run(ReactionRoles.add.callback(cog, i, "100", "✅", role))
    msg.add_reaction.assert_awaited_once()
    assert cog.db.get(100, "✅")["role_id"] == str(role.id) and 100 in cog._bound


def test_add_command_refuses_unsafe_roles_and_missing_permission(tmp_path):
    cog, (guild, role, member) = make_cog(tmp_path), make_guild()
    msg = make_message()
    cases = [
        dict(can_manage=False),                                    # no Manage Roles
        dict(user_top=2),                                          # role above the person running it
    ]
    for kwargs in cases:
        i = make_interaction(guild, role, message=msg, **kwargs)
        asyncio.run(ReactionRoles.add.callback(cog, i, "100", "✅", role))
        i.response.send_message.assert_awaited_once()
    role.position = 10                                             # at or above my own top role
    i = make_interaction(guild, role, message=msg)
    asyncio.run(ReactionRoles.add.callback(cog, i, "100", "✅", role))
    i.response.send_message.assert_awaited_once()
    role.position = 3
    role.permissions = discord.Permissions(administrator=True)
    i = make_interaction(guild, role, message=msg)
    asyncio.run(ReactionRoles.add.callback(cog, i, "100", "✅", role))
    i.response.send_message.assert_awaited_once()
    msg.add_reaction.assert_not_awaited()
    assert cog.db.for_guild(7) == []


def test_remove_command_unbinds(tmp_path):
    cog, (guild, role, member) = make_cog(tmp_path), make_guild()
    msg = make_message(); msg.remove_reaction = AsyncMock()
    cog.db.set(7, 8, 100, "✅", "✅", role.id); cog._bound = cog.db.message_ids()
    i = make_interaction(guild, role, message=msg)
    asyncio.run(ReactionRoles.remove.callback(cog, i, "100", "✅"))
    assert cog.db.for_guild(7) == [] and cog._bound == set()
    msg.remove_reaction.assert_awaited_once()


def test_group_is_registered_with_manage_roles_default():
    cog = ReactionRoles(Mock(), Mock(message_ids=Mock(return_value=set())))
    group, = cog.get_app_commands()
    assert group.name == "reactionrole" and group.default_permissions.manage_roles
    assert {c.name for c in group.commands} == {"add", "remove", "list"}
