import discord
from discord.ext import commands, tasks
from discord import app_commands
import asyncio
import datetime
from utils.config_manager import ConfigManager
from utils.db_handlers.sticky_db import StickyDB

# ------------------------
# COG LAYER
# ------------------------
class Sticky(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config = ConfigManager('config.json').load_config().get('sticky', {})
        self.db = StickyDB()
        self.sticky_messages = {}       # channel_id -> discord.Message
        self.pending_updates = {}       # channel_id -> asyncio.Task
        self.inactivity_time = self.config.get("inactivity_time", 5)  # seconds
        self.update_versions = {}       # channel_id -> int
        self.in_progress = set()        # channel_ids currently mid delete/send — do not cancel

        self.command_configs = {
            'stick': {'enabled': True, 'required_roles': ['@everyone'], 'permissions': ['manage_messages']},
            'unstick': {'enabled': True, 'required_roles': ['@everyone'], 'permissions': ['manage_messages']},
            'editstick': {'enabled': True, 'required_roles': ['@everyone'], 'permissions': ['manage_messages']},
        }

        self.sticky_ready_task.start()

    @tasks.loop(count=1)
    async def sticky_ready_task(self):
        await self.bot.wait_until_ready()
        await self._restore_sticky_messages()

    async def _restore_sticky_messages(self):
        for channel_id, msg_id, content, _ in self.db.all():
            channel = self.bot.get_channel(int(channel_id))
            if not channel:
                continue
            try:
                msg = await channel.fetch_message(int(msg_id))
            except discord.NotFound:
                msg = await channel.send(content)
                self.db.set(channel_id, msg.id, content)
            self.sticky_messages[channel_id] = msg

    # ------------------------
    # INVALIDATION HELPER
    # ------------------------
    def _invalidate(self, cid: str):
        """Bump version and cancel any in-flight debounce task for this channel.

        Any code path that changes sticky state outside the debounce
        mechanism (stick/unstick/editstick) must call this so stale tasks
        don't clobber the new state later.
        """
        self.update_versions[cid] = self.update_versions.get(cid, 0) + 1
        task = self.pending_updates.pop(cid, None)
        if task and not task.done() and cid not in self.in_progress:
            task.cancel()

    async def _debounced_update(self, channel, version: int):
        """Wait until channel is inactive, then update sticky message."""
        cid = str(channel.id)

        try:
            await asyncio.sleep(self.inactivity_time)

            # ❗ ensure this is the latest task
            if self.update_versions.get(cid) != version:
                return

            sticky = self.db.get(cid)
            if not sticky:
                return

            # From this point on we're committed to a delete+send pair.
            # Mark in_progress so on_message won't cancel us mid-flight,
            # which is what causes duplicate sends / missed deletes.
            self.in_progress.add(cid)

            # ✅ use memory instead of fetch
            old_msg = self.sticky_messages.get(cid)
            if old_msg:
                try:
                    await old_msg.delete()
                except discord.NotFound:
                    pass
                except discord.HTTPException:
                    pass  # e.g. missing permissions or rate limited; don't abort the resend

            new_msg = await channel.send(sticky["content"])
            self.db.set(cid, new_msg.id, sticky["content"])
            self.sticky_messages[cid] = new_msg

        except asyncio.CancelledError:
            return

        finally:
            self.in_progress.discard(cid)
            # only remove if it's THIS task
            if self.pending_updates.get(cid) is asyncio.current_task():
                self.pending_updates.pop(cid, None)

    # ------------------------
    # COMMANDS
    # ------------------------
    async def check_command_permissions(self, interaction, name):
        cfg = self.command_configs.get(name, {})
        if not cfg.get('enabled', True):
            return False
        if any(not getattr(interaction.user.guild_permissions, perm, False) for perm in cfg.get('permissions', [])):
            return False
        req_roles = cfg.get('required_roles', [])
        if req_roles and '@everyone' not in req_roles:
            user_roles = {str(r.id) for r in interaction.user.roles}
            if not set(req_roles) & user_roles:
                return False
        return True

    @app_commands.command(name="stick", description="Stick a message to the channel")
    async def stick(self, interaction: discord.Interaction, message: str):
        if not await self.check_command_permissions(interaction, "stick"):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)

        cid = str(interaction.channel.id)
        self._invalidate(cid)

        message = message.replace("\\n", "\n")
        sent_msg = await interaction.channel.send(message)
        self.sticky_messages[cid] = sent_msg
        self.db.set(cid, sent_msg.id, message)

        await interaction.response.send_message("📌 Message stuck to channel!", ephemeral=True)
        await interaction.delete_original_response()

    @app_commands.command(name="unstick", description="Remove sticky message from this channel")
    async def unstick(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, "unstick"):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)

        cid = str(interaction.channel.id)
        sticky = self.db.get(cid)
        if not sticky:
            return await interaction.response.send_message("ℹ️ No sticky message here.", ephemeral=True)

        self._invalidate(cid)

        try:
            msg = await interaction.channel.fetch_message(sticky["message_id"])
            await msg.delete()
        except discord.NotFound:
            pass

        self.db.remove(cid)
        self.sticky_messages.pop(cid, None)

        await interaction.response.send_message("🗑️ Sticky message removed.", ephemeral=True)

    @app_commands.command(name="editstick", description="Edit the sticky message in this channel")
    async def edit_stick(self, interaction: discord.Interaction, new_message: str):
        if not await self.check_command_permissions(interaction, "stick"):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)

        cid = str(interaction.channel.id)
        sticky = self.db.get(cid)
        if not sticky:
            return await interaction.response.send_message("ℹ️ No sticky message to edit.", ephemeral=True)

        self._invalidate(cid)

        new_message = new_message.replace("\\n", "\n")

        try:
            msg = await interaction.channel.fetch_message(sticky["message_id"])
            await msg.edit(content=new_message)
            self.db.set(cid, msg.id, new_message)
            self.sticky_messages[cid] = msg
            await interaction.response.send_message("✏️ Sticky message updated.", ephemeral=True)
        except discord.NotFound:
            return await interaction.response.send_message("❌ Could not find sticky message to edit.", ephemeral=True)

    # ------------------------
    # MESSAGE HANDLER
    # ------------------------
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not isinstance(message.channel, (discord.TextChannel, discord.Thread)):
            return

        cid = str(message.channel.id)

        if cid in self.sticky_messages and message.id != self.sticky_messages[cid].id:
            self.db.update_activity(cid)

            # 🔢 increment version
            self.update_versions[cid] = self.update_versions.get(cid, 0) + 1
            version = self.update_versions[cid]

            # ❌ cancel old task — but never if it's already mid delete/send
            task = self.pending_updates.get(cid)
            if task and not task.done() and cid not in self.in_progress:
                task.cancel()

            # 🆕 create new task with version
            self.pending_updates[cid] = asyncio.create_task(
                self._debounced_update(message.channel, version)
            )


async def setup(bot):
    await bot.add_cog(Sticky(bot))