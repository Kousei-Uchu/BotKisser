import discord
from discord.ext import commands
from discord import app_commands

from utils.db_handlers.fireboard_db import FireboardDB
from utils.config_manager import ConfigManager


SENSITIVE_CHANNEL_IDS = {
    1297506997452935248,
    1463515814991888662,
    1467881713404350674,
}


class Fireboard(commands.Cog):

    def __init__(self, bot):
        self.bot = bot
        self.db = FireboardDB()

        config = ConfigManager("config.json").load_config()
        self.config = config.get("fireboard", {})

        self.channel_id = self.config.get("channel_id")

        self.reactions = self.config.get("reactions", {
            "🔥": 5
        })

    def build_embeds(self, message, count, emoji):
        embeds = []

        main = discord.Embed(
            title=f"{emoji} {count}",
            description=message.content or "*No content*",
            color=discord.Color.orange()
        )

        main.set_author(
            name=str(message.author),
            icon_url=message.author.display_avatar.url
        )

        main.add_field(
            name="Jump",
            value=f"[Click Here]({message.jump_url})",
            inline=False
        )

        main.set_footer(text=f"#{message.channel.name}")

        if message.attachments:
            main.set_image(url=message.attachments[0].url)

        embeds.append(main)

        for att in message.attachments[1:]:
            e = discord.Embed(color=discord.Color.orange())
            e.set_image(url=att.url)
            embeds.append(e)

        return embeds

    async def count_reactors(self, message, emoji):
        users = set()

        for react in message.reactions:
            if str(react.emoji) == emoji:
                async for u in react.users():
                    if not u.bot and u.id != message.author.id:
                        users.add(u.id)

        return users

    def _is_sensitive_channel(self, channel) -> bool:
        cid = getattr(channel, "id", None)
        if cid in SENSITIVE_CHANNEL_IDS:
            return True
        parent_id = getattr(channel, "parent_id", None)
        if parent_id in SENSITIVE_CHANNEL_IDS:
            return True
        parent = getattr(channel, "parent", None)
        if parent is not None:
            if getattr(parent, "id", None) in SENSITIVE_CHANNEL_IDS:
                return True
            if getattr(parent, "parent_id", None) in SENSITIVE_CHANNEL_IDS:
                return True
        return False

    async def _refresh_entry(self, message, emoji):
        if emoji not in self.reactions or message.guild is None:
            return
        if self._is_sensitive_channel(message.channel):
            return
        fireboard_channel_id = self.channel_id
        if not fireboard_channel_id:
            return
        fireboard_channel = self.bot.get_channel(int(fireboard_channel_id))
        if fireboard_channel is None:
            return

        record = self.db.get_message(message.id) or self.db.get_original_from_repost(message.id)
        if record and int(record["message_id"]) != message.id:
            return
        users = await self.count_reactors(message, emoji)
        count = len(users)
        if record:
            if count < self.reactions[emoji]:
                try:
                    board_message = await fireboard_channel.fetch_message(record["repost_id"])
                    await board_message.delete()
                except discord.NotFound:
                    pass
                self.db.delete_message(message.id)
                return
            board_message = await fireboard_channel.fetch_message(record["repost_id"])
            await board_message.edit(embeds=self.build_embeds(message, count, emoji))
            self.db.replace_stats(message.id, users)
            return

        if count < self.reactions[emoji]:
            return
        post = await fireboard_channel.send(embeds=self.build_embeds(message, count, emoji))
        await post.add_reaction(emoji)
        self.db.save_message(
            message.id,
            post.id,
            message.channel.id,
            emoji,
            [attachment.url for attachment in message.attachments],
            guild_id=message.guild.id,
            author_id=message.author.id,
            content=message.content,
            created_at=message.created_at.isoformat(),
        )
        self.db.replace_stats(message.id, users)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        if self.bot.user and payload.user_id == self.bot.user.id:
            return
        emoji = str(payload.emoji)
        channel = self.bot.get_channel(payload.channel_id)
        if emoji not in self.reactions or channel is None:
            return
        try:
            message = await channel.fetch_message(payload.message_id)
        except discord.NotFound:
            return
        await self._refresh_entry(message, emoji)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload):
        emoji = str(payload.emoji)
        channel = self.bot.get_channel(payload.channel_id)
        if emoji not in self.reactions or channel is None:
            return
        try:
            message = await channel.fetch_message(payload.message_id)
        except discord.NotFound:
            return
        await self._refresh_entry(message, emoji)

    @commands.Cog.listener()
    async def on_raw_reaction_clear_emoji(self, payload):
        emoji = str(payload.emoji)
        channel = self.bot.get_channel(payload.channel_id)
        if emoji not in self.reactions or channel is None:
            return
        try:
            message = await channel.fetch_message(payload.message_id)
        except discord.NotFound:
            return
        await self._refresh_entry(message, emoji)

    @app_commands.command(name="fireleaderboard")
    async def fireleaderboard(self, interaction: discord.Interaction):
        data = self.db.get_leaderboard()

        embed = discord.Embed(
            title="🔥 Fireboard Leaderboard",
            color=discord.Color.orange()
        )

        position = 1

        for row in data:
            user = self.bot.get_user(row["user_id"])

            if not user:
                continue

            name = user.name

            embed.add_field(
                name=f"#{position} {name}",
                value=f"{row['fires']} fires",
                inline=False
            )

            position += 1

        await interaction.response.send_message(embed=embed)


async def setup(bot):
    await bot.add_cog(Fireboard(bot))