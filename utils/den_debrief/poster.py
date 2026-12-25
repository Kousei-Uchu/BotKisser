"""Render a member's Den Debrief share card with headless Chromium.

The card is drawn by shareImage() in the page itself, so this opens the page and asks for the PNG.
"""
import asyncio
import base64
import shutil

from playwright.async_api import async_playwright

_lock = asyncio.Lock()  # one browser at a time, to go easy on the Pi

_READY = "() => typeof U !== 'undefined' && !!U && typeof CARDS !== 'undefined' && !!CARDS[U.me]"

_GRAB = """async () => {
    await document.fonts.ready;
    const blob = await shareImage();
    return await new Promise(done => {
        const reader = new FileReader();
        reader.onload = () => done(reader.result.split(',')[1]);
        reader.readAsDataURL(blob);
    });
}"""


async def render(url: str) -> bytes:
    """Return the share card for the personal page at url as PNG bytes."""
    async with _lock, async_playwright() as pw:
        # Prefer the system Chromium; fall back to Playwright's own download
        browser = await pw.chromium.launch(executable_path=shutil.which("chromium") or shutil.which("chromium-browser"))
        try:
            page = await browser.new_page(timezone_id="Australia/Sydney", locale="en-AU")
            await page.goto(url, timeout=60_000)
            await page.wait_for_function(_READY, timeout=60_000)
            data = await asyncio.wait_for(page.evaluate(_GRAB), 90)
        finally:
            await browser.close()
    return base64.b64decode(data)
