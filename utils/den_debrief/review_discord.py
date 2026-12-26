"""The /debrief-admin render review:true walkthrough: the same lists as `den_debrief.py --review`, in Discord.

Each list is a paged multi-select. Ticked = sensitive (channels) / not allowed for that stat (words).
Pages of 25 keep every list inside Discord's limits; ticks are kept as you flip between pages.
The lists name members and words, so they go to the admin by DM (falling back to an ephemeral follow-up).
"""
from __future__ import annotations

import asyncio

import discord

import den_review  # utils/den_debrief is on sys.path while rendering (runner._ensure_import_path)

PAGE = 25
TIMEOUT = 900  # seconds of nobody touching the buttons before the render is cancelled


def page_count(n: int) -> int:
    return max(1, -(-n // PAGE))


def render_text(sec, marked: set, page: int) -> str:
    """The message body for one page of one list."""
    pages = page_count(len(sec.items))
    verb = "sensitive" if sec.key == den_review.CHANNELS else "not allowed"
    lines = [f"**{sec.title}**: {sec.blurb}",
             f"Tick what is **{verb}**. Page {page + 1}/{pages} · {len(marked)} ticked in this list.", ""]
    for it in sec.items[page * PAGE:(page + 1) * PAGE]:
        lines.append(f"{'☑' if it['id'] in marked else '☐'} {it['label']}")
    return "\n".join(lines)[:1990]


class ReviewView(discord.ui.View):
    """One list. `await view.result` is True (Done), False (stop and cancel the render) or None (timed out)."""

    def __init__(self, sec, owner_id: int):
        super().__init__(timeout=TIMEOUT)
        self.sec, self.owner_id = sec, owner_id
        self.marked = {it["id"] for it in sec.items if it["marked"]}
        self.page = 0
        self.result: asyncio.Future = asyncio.get_running_loop().create_future()
        self._build()

    # --- layout
    def _page_items(self):
        return self.sec.items[self.page * PAGE:(self.page + 1) * PAGE]

    def _build(self):
        self.clear_items()
        items = self._page_items()
        sel = discord.ui.Select(
            placeholder="Tick items on this page",
            min_values=0, max_values=max(1, len(items)),
            options=[discord.SelectOption(label=it["label"][:100], value=it["id"][:100],
                                          default=it["id"] in self.marked) for it in items] or
                    [discord.SelectOption(label="(nothing)", value="-")])
        sel.callback = self._on_select
        self.add_item(sel)
        pages = page_count(len(self.sec.items))
        for label, style, cb, disabled in (
                ("◀", discord.ButtonStyle.secondary, self._prev, self.page == 0),
                ("▶", discord.ButtonStyle.secondary, self._next, self.page >= pages - 1),
                ("Done with this list", discord.ButtonStyle.success, self._done, False),
                ("Stop (cancel render)", discord.ButtonStyle.danger, self._stop, False)):
            b = discord.ui.Button(label=label, style=style, disabled=disabled)
            b.callback = cb
            self.add_item(b)

    async def _redraw(self, i: discord.Interaction):
        self._build()
        await i.response.edit_message(content=render_text(self.sec, self.marked, self.page), view=self)

    async def interaction_check(self, i: discord.Interaction) -> bool:
        if i.user.id != self.owner_id:
            await i.response.send_message("This review belongs to someone else.", ephemeral=True)
            return False
        return True

    # --- callbacks
    async def _on_select(self, i: discord.Interaction):
        ids = {it["id"] for it in self._page_items()}
        picked = set(i.data.get("values", [])) - {"-"}
        self.marked = (self.marked - ids) | (picked & ids)   # the page's ticks replace this page's old ticks only
        await self._redraw(i)

    async def _prev(self, i):
        self.page = max(0, self.page - 1)
        await self._redraw(i)

    async def _next(self, i):
        self.page = min(page_count(len(self.sec.items)) - 1, self.page + 1)
        await self._redraw(i)

    async def _finish(self, i, value, note):
        for c in self.children:
            c.disabled = True
        await i.response.edit_message(content=f"{note}", view=self)
        if not self.result.done():
            self.result.set_result(value)
        self.stop()

    async def _done(self, i):
        await self._finish(i, True, f"✅ {self.sec.title}: saved ({len(self.marked)} ticked).")

    async def _stop(self, i):
        await self._finish(i, False, f"⏹ {self.sec.title}: stopped. Nothing was rendered.")

    async def on_timeout(self):
        if not self.result.done():
            self.result.set_result(None)


class DiscordReview:
    """Walks the admin through lists, one message each. Used as the render's review hook."""

    def __init__(self, interaction: discord.Interaction):
        self.i = interaction

    async def _send(self, text, view=None):
        try:
            return await self.i.user.send(text, view=view) if view else await self.i.user.send(text)
        except discord.Forbidden:  # DMs closed: ephemeral follow-up instead (valid for 15 minutes from the command)
            return await self.i.followup.send(text, view=view, ephemeral=True) if view else \
                await self.i.followup.send(text, ephemeral=True)

    async def run(self, sections, rev) -> bool:
        """True = every list reviewed and saved; False = stopped or timed out (nothing should be rendered)."""
        for sec in sections:
            view = ReviewView(sec, self.i.user.id)
            await self._send(render_text(sec, view.marked, 0), view)
            res = await view.result
            if not res:
                if res is None:
                    await self._send("⌛ Review timed out, so nothing was rendered. Run it again when you're ready.")
                return False
            den_review.apply(rev, sec, view.marked)
            rev.save()
        return True


def make_hook(interaction: discord.Interaction):
    """review_hook for run_for_guild(): channels first (they change the word lists), then the words."""
    import den_debrief  # noqa: PLC0415

    async def hook(db, args):
        flow = DiscordReview(interaction)
        await flow._send("**Debrief review.** Two steps: which channels are sensitive, then each list of words the pages "
                         "would show. Tick anything that must not be used and press **Done with this list**.")
        rev, ch = await asyncio.to_thread(den_debrief.review_channels, db, args)
        if not await flow.run([ch], rev):
            return False
        await flow._send("Working out what each stat would show under those rules… (about a minute)")
        secs = await asyncio.to_thread(den_debrief.review_words, db, args, rev)
        return await flow.run(secs, rev)

    return hook
