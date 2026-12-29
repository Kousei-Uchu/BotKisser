async def sync_commands(bot):
    """Global sync that keeps the Activity's Entry Point command, which tree.sync() would try to delete."""
    keep = ("name", "description", "type", "handler", "integration_types", "contexts", "default_member_permissions")
    entry = [{k: c[k] for k in keep if k in c}
             for c in await bot.http.get_global_commands(bot.application_id) if c["type"] == 4]
    payload = [c.to_dict(bot.tree) for c in bot.tree.get_commands()]
    # Don't force-lock all commands; leave default permissions as defined.
    await bot.http.bulk_upsert_global_commands(bot.application_id, payload + entry)
