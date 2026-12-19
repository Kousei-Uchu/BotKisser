import asyncio

import discord
from discord.ext import commands
from discord import app_commands
import random
import requests
from utils.config_manager import ConfigManager
from utils.data_handler import DataHandler
import datetime
import logging
import time
from typing import Optional

import os
import shutil
import socket
import subprocess
import tempfile
import urllib.request

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

from mcstatus import JavaServer

from utils.paged_embed import LinkButton, PagedEmbed, Page

logger = logging.getLogger(__name__)


class Fun(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config = ConfigManager('config.json').load_config().get('fun', {})
        self.afk_users = {}  # user_id -> {status, time, ignored_channels}
        self.fire_data_handler = DataHandler('data/fireboard.json')
        self.fire_data = self.fire_data_handler.load_data()
        self.fire_data.setdefault('posts', {})

        # instance-level flag to prevent concurrent start_mc runs
        self.mc_start_in_progress = False

        self.command_configs = {
            'roll':        {'enabled': True, 'required_roles': ['@everyone'], 'permissions': []},
            'flip':        {'enabled': True, 'required_roles': ['@everyone'], 'permissions': []},
            'rps':         {'enabled': True, 'required_roles': ['@everyone'], 'permissions': []},
            'dadjoke':     {'enabled': True, 'required_roles': ['@everyone'], 'permissions': []},
            'cat':         {'enabled': True, 'required_roles': ['@everyone'], 'permissions': []},
            'dog':         {'enabled': True, 'required_roles': ['@everyone'], 'permissions': []},
        }

        for name, cfg in self.config.get('commands', {}).items():
            if name in self.command_configs:
                self.command_configs[name].update(cfg)

    _XVFB_DISPLAY = ":99"
    _XVFB_RESOLUTION = "1280x800x24"
    _CHROMIUM_BIN = (
        shutil.which("chromium-browser")
        or shutil.which("chromium")
        or shutil.which("google-chrome")
        or "/usr/bin/chromium-browser"
    )

    @staticmethod
    def _find_free_port() -> int:
        """Grab an OS-assigned free TCP port so we never collide with a leftover
        Chromium process (or anything else) already bound to a fixed port."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]

    @staticmethod
    def _check_mc_online(minecraft_ip: str) -> bool:
        """Blocking mcstatus lookup — always call via asyncio.to_thread from async code."""
        server = JavaServer.lookup(minecraft_ip)
        status = server.status()
        return status.players.max != 0

    @staticmethod
    def _cdp_endpoint_ready(port: int) -> bool:
        """Blocking check — always call via asyncio.to_thread from async code."""
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1):
                return True
        except Exception:
            return False

    async def start_server_and_wait_online(
        self,
        page_url: str,
        minecraft_ip: str,
        button_selector: str = "#qs-start",
        click_timeout: int = 20000,
        cdp_ready_timeout: float = 15.0,
        poll_interval: float = 5.0,
        poll_timeout: Optional[float] = 300.0,
    ) -> bool:
        """
        1. Launches a plain, real Chromium process — no Selenium/Playwright launch
           flags, no --headless — under an invisible Xvfb virtual display, so
           nothing appears on your actual screen.
        2. Attaches to it over the Chrome DevTools Protocol (CDP) using
           Playwright's connect_over_cdp, rather than launching the browser via
           Playwright itself. This avoids automation fingerprints that come from
           Playwright/Selenium's own launch process (e.g. the --enable-automation
           switch and related tells).
        3. Clicks the actual start button element via a real CDP-dispatched mouse
           click — the kind of trusted input event Google's click-fraud checks
           look for — rather than invoking a JS handler directly.
        4. Polls the Minecraft server at `minecraft_ip` via mcstatus until
           status.players.max != 0 (i.e. "online").
        5. Closes Chromium and the virtual display, only once the outcome (online
           or timed out) is known.

        Args:
            page_url: URL of the page to load and click the start button on.
            minecraft_ip: Address to pass to JavaServer.lookup().
            button_selector: CSS selector for the start button (adjust if the
                page's markup differs from the default guess).
            click_timeout: Milliseconds to wait for the button to appear/be clickable.
            cdp_ready_timeout: Seconds to wait for Chromium's debug port to come up.
            poll_interval: Seconds to sleep between mcstatus polls.
            poll_timeout: Max seconds to keep polling before giving up. None = poll forever.

        Requires `xvfb` and a Chromium/Chrome binary installed
        (e.g. `sudo apt install xvfb chromium-browser`), plus the `playwright`
        pip package (only used here as a CDP client, not as the browser launcher).
        """
        xvfb_proc = None
        chromium_proc = None
        user_data_dir = None
        chromium_log_file = None

        try:
            try:
                init_online = await asyncio.to_thread(
                    self._check_mc_online, minecraft_ip
                )
            except OSError as e:
                logger.info(
                    f"Minecraft server is not reachable yet ({e}). "
                    "Proceeding with startup..."
                )
                init_online = False

            if init_online:
                logger.info("Server is already online, no need to start.")
                return True

            if self.mc_start_in_progress:
                logger.info("Minecraft server start already in progress, skipping.")
                return True

            self.mc_start_in_progress = True

            env = os.environ.copy()
            env["DISPLAY"] = self._XVFB_DISPLAY

            # 1. Invisible virtual display — Chromium renders into this, not your screen
            logger.info(f"Starting Xvfb on display {self._XVFB_DISPLAY} ...")
            xvfb_proc = subprocess.Popen(
                ["Xvfb", self._XVFB_DISPLAY, "-screen", "0", self._XVFB_RESOLUTION],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            await asyncio.sleep(1.0)

            # 2. A plain Chromium process. No --headless, no automation switches —
            # just a debug port for us to attach to after the fact. We pick a
            # fresh random port every run so we can never accidentally attach to
            # some other (stale/unrelated) Chromium already listening somewhere.
            cdp_port = self._find_free_port()
            user_data_dir = tempfile.mkdtemp(prefix="mc-start-profile-")
            chromium_log_path = os.path.join(user_data_dir, "chromium-stderr.log")
            chromium_log_file = open(chromium_log_path, "wb")
            logger.info(f"Launching Chromium -> {page_url} (CDP port {cdp_port}) ...")
            chromium_proc = subprocess.Popen(
                [
                    self._CHROMIUM_BIN,
                    f"--remote-debugging-port={cdp_port}",
                    "--remote-debugging-address=127.0.0.1",
                    f"--user-data-dir={user_data_dir}",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--window-size=1280,800",
                    # Pi/Xvfb hardware commonly hangs on GPU/sandbox init without these
                    "--no-sandbox",
                    "--disable-gpu",
                    "--disable-dev-shm-usage",
                    "--disable-software-rasterizer",
                    "--disable-extensions",
                    "--mute-audio",
                    "--password-store=basic",
                    page_url,
                ],
                env=env,
                stdout=chromium_log_file,
                stderr=subprocess.STDOUT,
            )

            # 3. Wait for the CDP endpoint to come up, bailing out early if
            # Chromium itself has already died (rather than waiting the full timeout).
            cdp_deadline = time.monotonic() + cdp_ready_timeout
            cdp_ready = False
            while time.monotonic() < cdp_deadline:
                if chromium_proc.poll() is not None:
                    chromium_log_file.close()
                    log_tail = ""
                    try:
                        with open(chromium_log_path, "r", errors="replace") as f:
                            log_tail = f.read()[-2000:]
                    except Exception:
                        pass
                    logger.error(
                        f"Chromium exited early (code {chromium_proc.returncode}) before CDP came up. "
                        f"Last output:\n{log_tail}"
                    )
                    return False
                if await asyncio.to_thread(self._cdp_endpoint_ready, cdp_port):
                    cdp_ready = True
                    break
                await asyncio.sleep(0.3)

            if not cdp_ready:
                logger.error("Chromium's remote debugging port never came up.")
                return False

            async with async_playwright() as pw:
                browser = await pw.chromium.connect_over_cdp(
                    f"http://127.0.0.1:{cdp_port}", timeout=30000
                )

                context = browser.contexts[0] if browser.contexts else await browser.new_context()

                # Find the tab that actually navigated to our URL — there may be
                # an initial blank tab alongside the one we care about.
                page = None
                for candidate in context.pages:
                    if candidate.url == page_url or candidate.url.startswith(page_url.rstrip("/")):
                        page = candidate
                        break
                if page is None:
                    page = context.pages[-1] if context.pages else await context.new_page()
                    if page.url in ("about:blank", ""):
                        await page.goto(page_url, wait_until="domcontentloaded")

                try:
                    await page.wait_for_load_state("domcontentloaded", timeout=click_timeout)
                except PlaywrightTimeoutError:
                    pass  # likely already loaded

                logger.info("=== Page Content ===")
                logger.info(await page.content())

                # 4. A genuine, CDP-dispatched click on the actual button element
                logger.info(f"Clicking {button_selector} ...")
                try:
                    await page.click(button_selector, timeout=click_timeout)
                except PlaywrightTimeoutError as e:
                    logger.error(f"Could not find/click {button_selector}: {e}")
                    return False

                # 5. Poll mcstatus until the server reports online. Chromium stays
                # open and attached for the entire poll, and is only closed once
                # we know the outcome.
                logger.info(f"Polling {minecraft_ip} for online status...")
                start_time = time.monotonic()

                while True:
                    elapsed = time.monotonic() - start_time
                    if poll_timeout is not None and elapsed > poll_timeout:
                        logger.error(f"Timed out after {poll_timeout}s waiting for server to come online.")
                        return False

                    try:
                        online = await asyncio.to_thread(self._check_mc_online, minecraft_ip)
                    except Exception as e:
                        logger.info(f"Server not reachable yet ({e}), retrying in {poll_interval}s...")
                        await asyncio.sleep(poll_interval)
                        continue

                    if online:
                        logger.info("Server is online!")
                        return True

                    logger.info(f"Server reachable but not online yet (max players = 0), retrying in {poll_interval}s...")
                    await asyncio.sleep(poll_interval)

        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            return False
        finally:
            if chromium_proc is not None:
                chromium_proc.terminate()
                try:
                    chromium_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    chromium_proc.kill()
            if xvfb_proc is not None:
                xvfb_proc.terminate()
                try:
                    xvfb_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    xvfb_proc.kill()
            if chromium_log_file is not None and not chromium_log_file.closed:
                chromium_log_file.close()
            if user_data_dir:
                shutil.rmtree(user_data_dir, ignore_errors=True)
            logger.info("Chromium + virtual display closed.")
            self.mc_start_in_progress = False

    async def check_command_permissions(self, interaction: discord.Interaction, command_name: str):
        cfg = self.command_configs.get(command_name, {})
        if not cfg.get('enabled', True):
            return False
        for perm in cfg.get('permissions', []):
            if not getattr(interaction.user.guild_permissions, perm, False):
                return False
        req = cfg.get('required_roles', [])
        if req and '@everyone' not in req:
            user_roles = [str(role.id) for role in interaction.user.roles]
            if not any(role in user_roles for role in req):
                return False
        return True

    @app_commands.command(name="heart", description="Unit Heart")
    async def heart(self, interaction: discord.Interaction, memorycode: str):
        if memorycode == "MUSICAL MEMORIES":
            await interaction.response.send_message("disPxPyevwc")
        else:
            await interaction.response.send_message("X")

    @app_commands.command(name="roll", description="Roll a dice. Format: NdM (e.g., 2d6)")
    async def roll(self, interaction: discord.Interaction, dice: str = "d20"):
        if not await self.check_command_permissions(interaction, 'roll'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)
        try:
            if 'd' not in dice.lower():
                raise ValueError("Missing 'd' in dice format.")
            parts = dice.lower().split('d')
            qty = int(parts[0]) if parts[0] else 1
            sides = int(parts[1])
            if qty > 100 or sides > 1000:
                return await interaction.response.send_message("Max roll is 100d1000!", ephemeral=True)
            rolls = [random.randint(1, sides) for _ in range(qty)]
            total = sum(rolls)
            if qty == 1:
                await interaction.response.send_message(f"You rolled a {rolls[0]}!")
            else:
                await interaction.response.send_message(f"Rolls: {', '.join(map(str, rolls))} (Total: {total})")
        except Exception:
            await interaction.response.send_message("Invalid format! Use NdM, e.g. 2d6.", ephemeral=True)

    @app_commands.command(name="flip", description="Flip a coin.")
    async def flip(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, 'flip'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)
        await interaction.response.send_message(f"🪙 {random.choice(['Heads', 'Tails'])}!")

    @app_commands.command(name="rps", description="Play Rock, Paper, Scissors.")
    @app_commands.describe(choice="Choose rock, paper, or scissors")
    async def rps(self, interaction: discord.Interaction, choice: str):
        if not await self.check_command_permissions(interaction, 'rps'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)
        choice = choice.lower()
        if choice not in ["rock", "paper", "scissors"]:
            return await interaction.response.send_message("Choose rock, paper, or scissors!", ephemeral=True)
        bot_choice = random.choice(["rock", "paper", "scissors"])
        if choice == bot_choice:
            res = "It's a tie!"
        elif (choice == "rock" and bot_choice == "scissors") or \
             (choice == "paper" and bot_choice == "rock") or \
             (choice == "scissors" and bot_choice == "paper"):
            res = "You win!"
        else:
            res = "I win!"
        await interaction.response.send_message(f"You: {choice.title()}\nMe: {bot_choice.title()}\n**{res}**")

    @app_commands.command(name="pokemon", description="Play Who\'s That Pokémon?")
    async def pokemon(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, 'pokemon'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)
        await interaction.response.defer()
        try:
            import io, random as _random
            from PIL import Image, ImageEnhance
            # pick target + 3 decoys
            ids = _random.sample(range(1, 906), 4)  # up to Gen 8 for reliable sprites
            target_id = ids[0]
            def fetch_poke(pid):
                r = requests.get(f"https://pokeapi.co/api/v2/pokemon/{pid}", timeout=15)
                r.raise_for_status()
                d = r.json()
                name = d["name"].replace("-", " ").title()
                art = d["sprites"]["other"]["official-artwork"]["front_default"] or d["sprites"]["front_default"]
                return name, art
            target_name, art_url = await asyncio.to_thread(fetch_poke, target_id)
            decoy_names = []
            for pid in ids[1:]:
                try:
                    n,_ = await asyncio.to_thread(fetch_poke, pid)
                    decoy_names.append(n)
                except Exception:
                    decoy_names.append(f"Pokemon {pid}")
            if not art_url:
                return await interaction.followup.send("Could not fetch Pokémon image.", ephemeral=True)
            img_bytes = await asyncio.to_thread(lambda: requests.get(art_url, timeout=20).content)
            img = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
            # silhouette
            alpha = img.split()[-1]
            silhouette = Image.new("RGBA", img.size, (20, 20, 30, 255))
            black = Image.new("RGBA", img.size, (0, 0, 0, 255))
            silhouette.paste(black, mask=alpha)
            sil_buf = io.BytesIO()
            silhouette.save(sil_buf, format="PNG")
            sil_buf.seek(0)
            # reveal
            rev_buf = io.BytesIO()
            img.save(rev_buf, format="PNG")
            rev_buf.seek(0)

            options = decoy_names + [target_name]
            _random.shuffle(options)

            class PokeView(discord.ui.View):
                def __init__(self):
                    super().__init__(timeout=30)
                    self.answered = False
                    for name in options:
                        self.add_item(PokeButton(name, name == target_name))

            class PokeButton(discord.ui.Button):
                def __init__(self, name, correct):
                    super().__init__(label=name, style=discord.ButtonStyle.secondary)
                    self.correct = correct
                    self.name = name
                async def callback(self, btn_interaction: discord.Interaction):
                    view: PokeView = self.view
                    if view.answered:
                        return await btn_interaction.response.send_message("This round is already over.", ephemeral=True)
                    view.answered = True
                    for child in view.children:
                        if isinstance(child, discord.ui.Button):
                            child.disabled = True
                            if child.label == target_name:
                                child.style = discord.ButtonStyle.success
                            elif child is self and not self.correct:
                                child.style = discord.ButtonStyle.danger
                    rev_buf2 = io.BytesIO()
                    img.save(rev_buf2, format="PNG")
                    rev_buf2.seek(0)
                    file = discord.File(rev_buf2, filename="pokemon.png")
                    msg = f"✅ Correct! It's **{target_name}**!" if self.correct else f"❌ Nope — it's **{target_name}**!"
                    await btn_interaction.response.edit_message(content=msg, attachments=[file], view=view)

            sil_buf2 = io.BytesIO()
            silhouette.save(sil_buf2, format="PNG")
            sil_buf2.seek(0)
            await interaction.followup.send(content="**Who's That Pokémon?**", file=discord.File(sil_buf2, filename="who.png"), view=PokeView())
        except Exception:
            await interaction.followup.send("Could not start the Pokémon game right now.", ephemeral=True)

    @app_commands.command(name="dadjoke", description="Tell a dad joke.")
    async def dadjoke(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, 'dadjoke'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)
        try:
            r = requests.get("https://icanhazdadjoke.com/", headers={"Accept": "application/json"})
            r.raise_for_status()
            joke = r.json().get("joke", "No joke!")
            await interaction.response.send_message(joke)
        except Exception:
            await interaction.response.send_message("Could not fetch a joke.", ephemeral=True)

    @app_commands.command(name="cat", description="Get a random cat picture.")
    async def cat(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, 'cat'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)
        try:
            r = requests.get("https://api.thecatapi.com/v1/images/search")
            r.raise_for_status()
            url = r.json()[0]['url']
            await interaction.response.send_message(url)
        except Exception:
            await interaction.response.send_message("Could not fetch cat pic.", ephemeral=True)

    @app_commands.command(name="dog", description="Get a random dog picture.")
    async def dog(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, 'dog'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)
        try:
            r = requests.get("https://dog.ceo/api/breeds/image/random")
            r.raise_for_status()
            url = r.json().get('message')
            await interaction.response.send_message(url)
        except Exception:
            await interaction.response.send_message("Could not fetch dog pic.", ephemeral=True)

    @app_commands.command(name="fox", description="Get a random fox picture.")
    async def fox(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, 'fox'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)
        try:
            r = requests.get("https://randomfox.ca/floof/")
            r.raise_for_status()
            url = r.json().get('image')
            await interaction.response.send_message(url)
        except Exception:
            await interaction.response.send_message("Could not fetch fox pic.", ephemeral=True)

    @app_commands.command(name="mc_start", description="Start the Season 3 Minecraft Server")
    async def mc_start(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, 'mc_start'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)

        if self.mc_start_in_progress:
            return await interaction.response.send_message(
                "⏳ A server start is already in progress, please wait!", ephemeral=True
            )

        # Acknowledge immediately (this is the ONLY send_message call)
        await interaction.response.send_message("Minecraft server is starting!", ephemeral=True)

        try:
            # Playwright's async API runs natively on the bot's event loop —
            # no need to offload this to a thread the way Selenium required.
            success = await self.start_server_and_wait_online(
                page_url="https://falixnodes.net/s/153t0a31linyo",
                minecraft_ip="denseason3.falixsrv.me",

            )

            if success:
                await interaction.followup.send("Minecraft server has started!", ephemeral=True)
            else:
                await interaction.followup.send("Failed to start Minecraft server.", ephemeral=True)

        except Exception:
            logger.exception("Error starting Minecraft server")
            await interaction.followup.send("Error starting Minecraft server.", ephemeral=True)


    @app_commands.command(name="mc_setup", description="Setup instructions for joining the Minecraft server.")
    async def mc_setup(self, interaction: discord.Interaction):
        if not await self.check_command_permissions(interaction, 'mc_setup'):
            return await interaction.response.send_message("❌ You don't have permission!", ephemeral=True)

        await PagedEmbed.send(
            interaction,
            pages=[
                Page(
                    title="Minecraft Server Setup",
                    description=(
                        "**Welcome to the Minecraft Server Setup Guide!**\n\n"
                        "**Current Season Information**:\n"
                        "Season 3\n"
                        "Java + Bedrock\n"
                        "Version 26.2\n"
                        "Vanilla(ish)\n\n"
                        "You can use the buttons below to navigate through the setup steps. If you have any questions, feel free to ask in [the minecraft channel](https://discord.com/channels/1071601574616498248/1471397972431605965)!"
                    )
                ),
                Page(
                    title="Getting the Mods (1/2)",
                    description=(
                        "**THIS IS OPTIONAL FOR JAVA PLAYERS. BEDROCK PLAYERS MUST SKIP THIS STEP**.\n\n"
                        "Season 3 uses Customisable Player Models, it is not required, but is recommended as you can't see other players' 3D skin models without it.\n\n"
                        "Installing:\n"
                        "1. Click the button below that corresponds to your mod loader.\n"
                        "2. Place the downloaded .jar file in your mods folder."
                    ),
                    buttons=[
                        LinkButton(label="Forge", url="https://cdn.modrinth.com/data/h1E7sQNL/versions/wYhTjKll/CustomPlayerModelsLexForge-26.2-0.6.27a.jar?mr_download_reason=standalone"),
                        LinkButton(label="Fabric/Quilt", url="https://cdn.modrinth.com/data/h1E7sQNL/versions/brx1YJeR/CustomPlayerModels-Fabric-26.2-0.6.27a.jar?mr_download_reason=standalone"),
                        LinkButton(label="NeoForge", url="https://cdn.modrinth.com/data/h1E7sQNL/versions/xt94u2H8/CustomPlayerModels-26.2-0.6.27a.jar?mr_download_reason=standalone")
                    ]
                ),
                Page(
                    title="Getting the Mods (2/2)",
                    description=(
                        "**FABRIC/QUILT ONLY**.\n\n"
                        "Season 3 also uses Blåhaj of Undying, it is not required, but is recommended as you can't see the silly little Blåhaj without it.\n\n"
                        "Installing:\n"
                        "1. Click the buttons below.\n"
                        "2. Place both of the downloaded .jar files in your mods folder."
                    ),
                    buttons=[
                        LinkButton(label="Download Blåhaj of Undying (Fabric/Quilt)", url="https://cdn.modrinth.com/data/aJb4vlkM/versions/2eptaWxs/blahaj-totem-1.7.4%2B26.2.jar?mr_download_reason=standalone"),
                        LinkButton(label="Download Fabric API (Fabric/Quilt)", url="https://cdn.modrinth.com/data/P7dR8mSH/versions/3gT0I5vt/fabric-api-0.156.0%2B26.2.jar?mr_download_reason=dependency"),
                    ]
                ),
                Page(
                    title="Joining the Server",
                    description=(
                        "**To start up the server, just simply run the Botkisser command `/mc_start`. Starting the server takes ~2 minutes, Botkisser will let you know when it has started!**\n\n"
                        "**Java Players:**\n"
                        "Enter `mc.theden.rens.place` into the server address field, and name it 'The Den Season 3' (or whatever you want really).\n\n"
                        "**Bedrock Players:**\n"
                        "You can add the server to your server list by clicking the 'Add Server' button below, or by manually entering the IP `mc.theden.rens.place` and port `21662`.\n\n"
                        "**Joining an Older Version:**\n"
                        "You can connect to older seasons of the minecraft server by using the ip formatted as `mc*.theden.rens.place` where `*` is the season number. If no number is provided, you are automatically be connected to the latest season!"
                    )
                ),
                Page(
                    title="Rules and Etiquette",
                    description=(
                        "**Rules:**\n"
                        "1. The rules of the discord apply to Minecraft as well.\n"
                        "2. Be nice to others, dont be a dick.\n"
                        "3. Be fair, don't ruin it for others by cheating or exploiting.\n"
                        "4. Use your brain, you have one for a reason.\n\n"
                        "**Etiquette:**\n"
                        "Idk, work it out. Just be nice and don't be a dick. Don't do shit that will upset anyone, it's not that hard."
                    ),
                ),
                Page(
                    title="Custom Items and Commands",
                    description=(
                        "**Getting a Blåhaj**\n"
                        "In the discord, use the `/haj` command to get a Blåhaj of your choice. You can choose from a variety of colors and pride flags!\n"
                        "`/haj <player> <variant>` - Enter the player's username and the desired Blåhaj variant.\n"
                    ),
                ),
            ],
            ephemeral=True
        )

async def setup(bot):
    await bot.add_cog(Fun(bot))