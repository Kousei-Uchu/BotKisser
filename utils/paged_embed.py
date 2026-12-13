import discord
from dataclasses import dataclass, field
from typing import Callable, Awaitable, Optional, Union
from discord.ext import commands

# ==========================================================
# Data Models
# ==========================================================

@dataclass
class Field:
    name: str
    value: str
    inline: bool = False


@dataclass
class LinkButton:
    label: str
    url: str


@dataclass
class ActionButton:
    label: str
    callback: Callable[[discord.Interaction], Awaitable]
    style: discord.ButtonStyle = discord.ButtonStyle.primary


Button = Union[LinkButton, ActionButton]


@dataclass
class Page:
    title: str
    description: str = ""
    color: discord.Color = discord.Color.blurple()

    fields: list[Field] = field(default_factory=list)
    buttons: list[Button] = field(default_factory=list)

    footer: Optional[str] = None
    thumbnail: Optional[str] = None
    image: Optional[str] = None


# ==========================================================
# View
# ==========================================================

class _PagedView(discord.ui.View):

    def __init__(
        self,
        pages: list[Page],
        author_id: int,
        timeout: int = 300
    ):
        super().__init__(timeout=timeout)

        self.pages = pages
        self.author_id = author_id
        self.index = 0

        self.build()

    # ------------------------------------------------------

    def current_embed(self):

        page = self.pages[self.index]

        embed = discord.Embed(
            title=page.title,
            description=page.description,
            color=page.color
        )

        for f in page.fields:
            embed.add_field(
                name=f.name,
                value=f.value,
                inline=f.inline
            )

        footer = page.footer or ""
        footer += f" • Page {self.index+1}/{len(self.pages)}"

        embed.set_footer(text=footer)

        if page.thumbnail:
            embed.set_thumbnail(url=page.thumbnail)

        if page.image:
            embed.set_image(url=page.image)

        return embed

    # ------------------------------------------------------

    def build(self):

        self.clear_items()

        #
        # Page buttons
        #

        page = self.pages[self.index]

        for button in page.buttons:

            if isinstance(button, LinkButton):

                self.add_item(
                    discord.ui.Button(
                        label=button.label,
                        url=button.url,
                        style=discord.ButtonStyle.link,
                        row=0
                    )
                )

            elif isinstance(button, ActionButton):

                b = discord.ui.Button(
                    label=button.label,
                    style=button.style,
                    row=0
                )

                async def callback(interaction, func=button.callback):
                    await func(interaction)

                b.callback = callback
                self.add_item(b)

        #
        # Previous
        #

        previous = discord.ui.Button(
            label="◀",
            style=discord.ButtonStyle.secondary,
            disabled=self.index == 0,
            row=1
        )

        async def previous_callback(interaction):
            self.index -= 1
            self.build()

            await interaction.response.edit_message(
                embed=self.current_embed(),
                view=self
            )

        previous.callback = previous_callback
        self.add_item(previous)

        #
        # Next
        #

        next = discord.ui.Button(
            label="▶",
            style=discord.ButtonStyle.secondary,
            disabled=self.index == len(self.pages)-1,
            row=1
        )

        async def next_callback(interaction):
            self.index += 1
            self.build()

            await interaction.response.edit_message(
                embed=self.current_embed(),
                view=self
            )

        next.callback = next_callback
        self.add_item(next)

    # ------------------------------------------------------

    async def interaction_check(self, interaction):

        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "This menu isn't for you.",
                ephemeral=True
            )
            return False

        return True

    # ------------------------------------------------------

    async def on_timeout(self):

        for item in self.children:
            item.disabled = True

        try:
            await self.message.edit(view=self)
        except:
            pass


# ==========================================================
# Public API
# ==========================================================

class PagedEmbed:

    @staticmethod
    async def send(
        target: Union[
            discord.Interaction,
            commands.Context,
            discord.abc.Messageable
        ],
        pages: list[Page],
        *,
        timeout: int = 300,
        ephemeral: bool = True
    ):

        if not pages:
            raise ValueError("At least one page is required.")

        #
        # Determine author
        #

        if isinstance(target, discord.Interaction):
            author = target.user

        elif isinstance(target, commands.Context):
            author = target.author

        else:
            raise TypeError(
                "Target must be an Interaction or Context."
            )

        view = _PagedView(
            pages,
            author.id,
            timeout
        )

        #
        # Send
        #

        if isinstance(target, discord.Interaction):

            await target.response.send_message(
                embed=view.current_embed(),
                view=view,
                ephemeral=ephemeral,
            )

            view.message = await target.original_response()

        else:

            view.message = await target.send(
                embed=view.current_embed(),
                view=view,
                ephemeral=ephemeral,
            )

        return view