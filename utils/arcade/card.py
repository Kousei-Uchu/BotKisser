"""Score image for chat. Runs on the Pi only (needs Pillow)."""
import io
from PIL import Image, ImageDraw, ImageFont

TILES = {"🟩": "#3fb27f", "🟨": "#f2c14e", "🟦": "#4a90d9", "⬜": "#d8dce6", "⬛": "#454b5c", "🟥": "#e05a5a", "🟧": "#ee9445", "🟪": "#9b72cf"}

def font(size, bold=False):
    try:
        return ImageFont.truetype(f"DejaVuSans{'-Bold' if bold else ''}.ttf", size)
    except OSError:
        return ImageFont.load_default(size)

def render(title, day, rows):
    """rows: (name, score, grid), best first."""
    parsed = []
    for name, score, grid in rows:
        words = grid.split()  # Words separates its rows with spaces: "3/6 row row row"
        lines = [[TILES[c] for c in w if c in TILES] for w in words]
        lines = [l for l in lines if l] or [[]]
        label = words[0] if words and "/6" in words[0] else ""
        note = "" if label or any(lines) else "".join(c for c in grid if c.isascii())
        parsed.append((name, score, label, note, lines, max(64, 24 + 24 * len(lines))))
    wide = max([len(l) for p in parsed for l in p[4]] + [7])
    width = 460 + 24 * wide
    img = Image.new("RGB", (width, 116 + sum(p[5] + 8 for p in parsed)), "#06202f")
    d = ImageDraw.Draw(img)
    d.text((28, 22), title, font=font(36, True), fill="#ffffff")
    d.text((28, 70), day, font=font(20), fill="#9aa3bd")
    y = 108
    for i, (name, score, label, note, lines, h) in enumerate(parsed):
        mid = y + h / 2
        d.rounded_rectangle((16, y, width - 16, y + h), 14, fill="#3a3320" if i == 0 else "#0d3449")
        d.text((34, mid), str(i + 1), font=font(22, True), fill="#f2c14e" if i == 0 else "#9aa3bd", anchor="lm")
        while len(name) > 1 and d.textlength(name, font=font(22)) > 240:
            name = name[:-2] + "…"
        d.text((82, mid), name, font=font(22), fill="#ffffff", anchor="lm")
        d.text((400, mid), label or str(score), font=font(24, True), fill="#ffffff", anchor="rm")
        d.text((424, mid), note, font=font(20), fill="#9aa3bd", anchor="lm")
        top = mid - 12 * len(lines)
        for row, line in enumerate(lines):
            for col, colour in enumerate(line):
                x, ty = 424 + 24 * col, top + 24 * row
                d.rounded_rectangle((x, ty + 2, x + 20, ty + 22), 4, fill=colour)
        y += h + 8
    out = io.BytesIO()
    img.save(out, "PNG")
    out.seek(0)
    return out

def stack(images):
    """Join several score images into one, top to bottom."""
    parts = [Image.open(i) for i in images]
    img = Image.new("RGB", (max(p.width for p in parts), sum(p.height for p in parts)), "#06202f")
    y = 0
    for p in parts:
        img.paste(p, (0, y))
        y += p.height
    out = io.BytesIO()
    img.save(out, "PNG")
    out.seek(0)
    return out
