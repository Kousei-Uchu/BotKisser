"""Score images for chat. Runs on the Pi only (needs Pillow).

The card is kept narrow, with each player's tiles under their name, so it stays readable on a phone.
"""
import io
from PIL import Image, ImageDraw, ImageFont

TILES = {"🟩": "#3fb27f", "🟨": "#f2c14e", "🟦": "#4a90d9", "⬜": "#d8dce6", "⬛": "#454b5c", "🟥": "#e05a5a", "🟧": "#ee9445", "🟪": "#9b72cf"}
# the same colour each game has in the lobby
ACCENTS = {"anchor": "#7fb2ff", "deepdive": "#ffcf5c", "echo": "#e69bff", "fathom": "#7ff0df",
           "ladder": "#ff9d66", "shoals": "#5fe0d0", "words": "#12b886"}
LAMP, INK, PANEL, CREAM, DIM = "#ffbd59", "#0b1426", "#15233d", "#fff3df", "#a9b7d4"
WIDTH = 720

def accent(name):
    return ACCENTS.get(name.lower(), LAMP)

def font(size, bold=False):
    try:
        return ImageFont.truetype(f"DejaVuSans{'-Bold' if bold else ''}.ttf", size)
    except OSError:
        return ImageFont.load_default(size)

def fit(d, text, face, width):
    if d.textlength(text, font=face) <= width:
        return text
    while text and d.textlength(text + "…", font=face) > width:
        text = text[:-1]
    return text + "…"

def save(img):
    out = io.BytesIO()
    img.save(out, "PNG")
    out.seek(0)
    return out

def render(title, subtitle, rows, limit=10, ranked=True):
    """rows: (name, score, grid), best first. Anyone past the limit is counted in a footer."""
    parsed = []
    for name, score, grid in rows[:limit]:
        words = grid.split()  # Words separates its rows with spaces: "3/6 row row row"
        lines = [[TILES[c] for c in w if c in TILES] for w in words]
        lines = [line for line in lines if line]
        label = words[0] if words and "/6" in words[0] else ""
        note = "" if label or lines else "".join(c for c in grid if c.isascii())
        height = 30 + 40 + (26 * len(lines) if lines else 28 if note else 0)
        parsed.append((name, label or str(score), note, lines, height))
    hidden = len(rows) - len(parsed)
    colour = accent(title)
    img = Image.new("RGB", (WIDTH, 152 + sum(p[4] + 10 for p in parsed) + (44 if hidden else 10)), INK)
    d = ImageDraw.Draw(img)
    # the sign over the door, in the game's colour
    d.rounded_rectangle((16, 16, WIDTH - 16, 132), 22, fill=colour)
    d.text((40, 32), fit(d, title, font(48, True), 520), font=font(48, True), fill=INK)
    d.text((42, 92), subtitle, font=font(22), fill=INK)
    d.pieslice((WIDTH - 124, 46, WIDTH - 44, 166), 180, 360, fill=INK)  # the den's arch
    d.pieslice((WIDTH - 102, 80, WIDTH - 66, 132), 180, 360, fill=colour)
    y = 148
    for i, (name, score, note, lines, height) in enumerate(parsed):
        first = ranked and i == 0
        d.rounded_rectangle((16, y, WIDTH - 16, y + height), 18, fill=PANEL, outline=colour if first else None, width=3)
        left = 40
        if ranked:
            d.ellipse((32, y + 15, 72, y + 55), fill=colour if first else INK)
            d.text((52, y + 35), str(i + 1), font=font(22, True), fill=INK if first else DIM, anchor="mm")
            left = 90
        face = font(30, True)
        d.text((left, y + 35), fit(d, name, face, 450), font=face, fill=CREAM, anchor="lm")
        d.text((WIDTH - 40, y + 35), score, font=font(36, True), fill=colour if first else CREAM, anchor="rm")
        if note:
            d.text((left, y + 70), fit(d, note, font(22), 500), font=font(22), fill=DIM, anchor="lm")
        for row, line in enumerate(lines):
            for col, tile in enumerate(line[:20]):
                x, top = left + 26 * col, y + 62 + 26 * row
                d.rounded_rectangle((x, top, x + 22, top + 22), 5, fill=tile)
        y += height + 10
    if hidden:
        d.text((WIDTH / 2, y + 14), f"and {hidden} more", font=font(22), fill=DIM, anchor="mm")
    return save(img)

def stack(images):
    """Join several score images into one, top to bottom."""
    parts = [Image.open(i) for i in images]
    img = Image.new("RGB", (max(p.width for p in parts), sum(p.height for p in parts)), INK)
    y = 0
    for p in parts:
        img.paste(p, (0, y))
        y += p.height
    return save(img)
