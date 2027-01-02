import discord
from discord.ext import commands
from discord import app_commands
import json
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from dotenv import load_dotenv
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from utils.config_manager import ConfigManager
from utils.arcade.sync import sync_commands
from dev.dashboard.app import start_dashboard

load_dotenv()


def setup_logging() -> None:
    level_name = os.getenv("BOT_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    root = logging.getLogger()
    if not root.handlers:
        stream = logging.StreamHandler()
        stream.setFormatter(fmt)
        root.addHandler(stream)

        log_file = os.getenv("BOT_LOG_FILE", "bot.log").strip()
        if log_file:
            try:
                os.makedirs(os.path.dirname(log_file) or ".", exist_ok=True)
                fh = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
                fh.setFormatter(fmt)
                root.addHandler(fh)
            except OSError:
                # Console logging still works; don't fail startup for file issues.
                pass
    root.setLevel(level)


setup_logging()
log = logging.getLogger(__name__)

GUILD_ID = 1071601574616498248
ALLOWED_GUILD_IDS = {int(x) for x in (os.getenv("ALLOWED_GUILD_IDS") or str(GUILD_ID)).replace(";", ",").split(",") if x.strip().isdigit()}

intents = discord.Intents.all()
bot = commands.Bot(
    allowed_contexts=discord.app_commands.AppCommandContext(guild=True),
    command_prefix=os.getenv("COMMAND_PREFIX", "!"), # Omitted prefix due to required argument but I don't want members knowing the prefix used to bypass the permission checks I was too lazy to set up properly
    intents=intents,
    # Makes discord.py dispatch on_socket_raw_receive/send (journaled as size + opcode only; very chatty, off by default).
    enable_debug_events=os.getenv("BOT_ENABLE_DEBUG_EVENTS", "").strip().lower() in ("1", "true", "yes", "on"),
    help_command=None,
    activity=discord.Activity(type=discord.ActivityType.watching, name="You")
)

@bot.check
async def _guild_allowlist(ctx):
    if ctx.guild is None:
        return False
    return ctx.guild.id in ALLOWED_GUILD_IDS

async def _interaction_allowlist(interaction: discord.Interaction) -> bool:
    if interaction.guild_id in ALLOWED_GUILD_IDS:
        return True
    if interaction.type is discord.InteractionType.application_command:
        await interaction.response.send_message("Botkisser only works inside The Den.", ephemeral=True)
    return False

# interaction_check is a method to override, not a decorator: assigning it is what installs the check
bot.tree.interaction_check = _interaction_allowlist

@bot.event
async def on_guild_join(guild: discord.Guild):
    if guild.id not in ALLOWED_GUILD_IDS:
        log.warning("Leaving unauthorized guild %s (%s)", guild.id, guild.name)
        await guild.leave()

config_manager = ConfigManager('config.json')
config = config_manager.load_config()


@bot.event
async def on_ready():
    print(f'Logged in as {bot.user.name} ({bot.user.id})')


async def load_cogs():
    for filename in os.listdir('./cogs'):
        if filename.endswith('.py'):
            try:
                await bot.load_extension(f'cogs.{filename[:-3]}')
                print(f'Loaded cog: {filename}')
            except Exception as e:
                print(f'Failed to load cog {filename}: {e}')


# setup_hook runs once before the bot connects - safe for cog loading and tree sync
async def setup_hook():
    await load_cogs()
    analytics_cog = bot.get_cog("Analytics")
    if analytics_cog is None:
        raise RuntimeError("The Analytics cog is required to record Discord events.")
    analytics_cog.db.attach_dispatch_logger(bot)
    await sync_commands(bot, ALLOWED_GUILD_IDS)
    try:
        start_dashboard(bot)
    except (OSError, RuntimeError) as e:
        print(f"Dashboard failed to start: {e}")

bot.setup_hook = setup_hook


@bot.command()
@commands.has_permissions(administrator=True)
async def reload(ctx, cog_name: str):
    try:
        await bot.reload_extension(f'cogs.{cog_name}')
        await ctx.send(f'Reloaded {cog_name} successfully!')
    except Exception as e:
        await ctx.send(f'Failed to reload {cog_name}: {e}')


bot.run(os.getenv("DISCORD_TOKEN"))