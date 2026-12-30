import logging

import discord


async def sync_commands(bot, guild_ids=()):
    """Global sync that keeps the Activity's Entry Point command, which tree.sync() would try to delete."""
    keep = ("name", "description", "type", "handler", "integration_types", "contexts", "default_member_permissions")
    entry = [{k: c[k] for k in keep if k in c}
             for c in await bot.http.get_global_commands(bot.application_id) if c["type"] == 4]
    payload = [c.to_dict(bot.tree) for c in bot.tree.get_commands()]
    # Don't force-lock all commands; leave default permissions as defined.
    await bot.http.bulk_upsert_global_commands(bot.application_id, payload + entry)
    # Commands registered to one server (left by an earlier guild sync) show up next to the global
    # ones, so every command is listed twice. This bot only uses global commands: clear the rest.
    for guild_id in guild_ids:
        try:
            if await bot.http.get_guild_commands(bot.application_id, guild_id):
                await bot.http.bulk_upsert_guild_commands(bot.application_id, guild_id, [])
                logging.getLogger(__name__).info("Removed duplicate server commands from %s", guild_id)
        except discord.HTTPException as e:
            logging.getLogger(__name__).warning("Could not check server commands in %s: %s", guild_id, e)
