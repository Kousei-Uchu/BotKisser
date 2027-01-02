"""Score images for chat, themed like each game. Runs on the Pi only (needs Pillow).

Cards never show words, guesses or answers, since others may still be playing.
"""
import io
from PIL import Image, ImageDraw, ImageFont

WIDTH, CREAM, INK = 720, "#fff7ec", "#0b1426"
# title, gradient top and bottom, accent and panel, taken from each game's own stylesheet
THEMES = {
    "words": ("Words", "#049ccd", "#06202f", "#1fae91", "#0a3247"),
    "deepdive": ("Deep Dive", "#1c86a8", "#04101c", "#ffcf5c", "#06172a"),
    "shoals": ("Shoals", "#167d8c", "#0b1c2c", "#5fe0d0", "#0b3446"),
    "anchor": ("Anchor", "#2e5c9e", "#0b0e18", "#ffcf5c", "#16294c"),
    "ladder": ("Pressure Ladder", "#9a4a32", "#1c0f16", "#ff9d66", "#43201f"),
    "echo": ("Echo", "#43206b", "#1c0d38", "#e69bff", "#2c144d"),
    "fathom": ("Fathom", "#0f5575", "#020a12", "#7ff0df", "#08283d"),
}
PLAIN = ("", "#233a66", "#0b1426", "#ffbd59", "#15233d")
TILE = {"🟩": "#1fae91", "🟨": "#e9a93c", "⬛": "#3f5d72"}
ZONES = [(6000, "Hadal trench"), (4000, "The abyss"), (2500, "Midnight zone"), (1000, "Twilight zone"), (0, "Sunlight zone")]

def theme(game):
    return THEMES.get(game, PLAIN)

def accent(game):
    return theme(game)[3]

def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"

def result(game, run, par=None):
    """How a finished run reads in its own game: (headline, note, drawing)."""
    score, moves, grid = sum(run.get("scores", [])), run.get("moves", []), run.get("grid", "")
    if game == "words":
        parts = grid.split()
        rows = [[TILE[c] for c in row if c in TILE] for row in parts[1:]]
        return parts[0] if parts else str(score), "", ("tiles", rows)
    if game == "deepdive":
        depth = score * 10
        return f"{depth:,} m", next(name for floor, name in ZONES if depth >= floor), ("bars", run.get("scores", []))
    if game == "shoals":
        found, missed = grid.count("🟩"), run.get("bad", 0)
        return f"{found}/4", "Perfect" if found == 4 and not missed else plural(missed, "mistake"), ("shoals", (found, missed))
    if game == "anchor":
        note = plural(len(moves), "word") + (f", longest {max(map(len, moves))}" if moves else "")
        return plural(score, "point"), note, ("rings", [len(w) for w in moves])
    if game == "ladder":
        if grid == "gave up":
            return "Gave up", "", None
        steps = len(moves)
        over = None if par is None else steps - par
        note = "" if over is None else "On par" if over == 0 else f"{abs(over)} {'over' if over > 0 else 'under'} par"
        return plural(steps, "step"), note, ("rungs", (steps, par))
    if game == "echo":
        return plural(score, "match").replace("matchs", "matches"), "" if score else "One of a kind so far", ("echoes", score)
    if game == "fathom":
        return f"{score}%", "close to the answer", ("gauge", score)
    return str(score), "", None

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

# ------------------------------------------------------------------ each game's drawing

def drawing_height(drawing):
    if not drawing:
        return 0
    kind, data = drawing
    if kind == "tiles":
        return 38 * len(data)
    if kind == "rings":
        return 40 * ((len(data) + 11) // 12)
    return {"bars": 72, "shoals": 34, "rungs": 42, "echoes": 40 if data else 0, "gauge": 26}[kind]

def draw(d, drawing, x, y, colour):
    kind, data = drawing
    if kind == "tiles":  # the raised tiles from the board
        for row, line in enumerate(data):
            for col, fill in enumerate(line):
                left, top = x + 38 * col, y + 38 * row
                d.rounded_rectangle((left, top + 3, left + 32, top + 35), 8, fill="#04141f")
                d.rounded_rectangle((left, top, left + 32, top + 32), 8, fill=fill)
    elif kind == "bars":  # one column per prompt, as at the end of a dive
        for i, value in enumerate(data[:7]):
            left = x + 40 * i
            d.rounded_rectangle((left, y, left + 30, y + 64), 7, fill="#0d2b42")
            d.rounded_rectangle((left, y + 58 - round(value * .56), left + 30, y + 64), 7, fill=colour)
    elif kind == "shoals":  # four groups, then the mistakes used
        found, missed = data
        for i in range(4):
            d.rounded_rectangle((x + 74 * i, y, x + 74 * i + 66, y + 24), 12, fill=colour if i < found else "#1d5566")
        for i in range(4):
            left = x + 326 + 28 * i
            d.ellipse((left, y + 3, left + 18, y + 21), fill="#e05a5a" if i < missed else None, outline=CREAM, width=2)
    elif kind == "rings":  # a letter button for each word, showing its length
        for i, length in enumerate(data[:48]):
            left, top = x + 40 * (i % 12), y + 40 * (i // 12)
            d.ellipse((left, top, left + 34, top + 34), fill=colour if length >= 5 else CREAM)
            d.text((left + 17, top + 17), str(length), font=font(18, True), fill=INK, anchor="mm")
    elif kind == "rungs":
        steps, par = data
        shown = min(max(steps, par or 0), 18)
        gap = min(34, 520 // max(shown, 1))
        for rail in (6, 28):
            d.line((x, y + rail, x + gap * shown, y + rail), fill="#ffd9a8", width=4)
        for i in range(shown):
            left = x + gap * i + gap // 2
            fill = "#6d3a30" if i >= steps else "#e05a5a" if par is not None and i >= par else "#ffd9a8"
            d.line((left, y, left, y + 34), fill=fill, width=7)
    elif kind == "echoes":
        for i in range(min(data, 12)):
            cx = x + 40 * i + 17
            for radius, width in ((17, 2), (10, 3), (3, 3)):
                d.ellipse((cx - radius, y + 17 - radius, cx + radius, y + 17 + radius), outline=colour, width=width)
    elif kind == "gauge":
        d.rounded_rectangle((x, y, x + 520, y + 18), 9, fill="#0d3b52")
        d.rounded_rectangle((x, y, x + max(18, 520 * data // 100), y + 18), 9, fill=colour)

# ------------------------------------------------------------------ backdrop and sign

def backdrop(game, height):
    _, top, bottom, colour, _ = theme(game)
    ramp = Image.linear_gradient("L").resize((WIDTH, height))
    img = Image.composite(Image.new("RGB", (WIDTH, height), bottom), Image.new("RGB", (WIDTH, height), top), ramp)
    d = ImageDraw.Draw(img, "RGBA")
    if game == "words":
        for x in range(13, WIDTH, 26):
            for y in range(13, height, 26):
                d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=(255, 255, 255, 28))
    elif game == "echo":
        for radius in range(40, 900, 70):
            d.ellipse((360 - radius, 70 - radius, 360 + radius, 70 + radius), outline=(255, 255, 255, 16), width=30)
    elif game == "ladder":
        for x in (7, WIDTH - 13):
            d.rectangle((x, 0, x + 6, height), fill=(255, 217, 168, 90))
    elif game == "shoals":
        for x, y, s in ((560, 34, 16), (610, 62, 12), (540, 84, 10), (650, 30, 9), (630, 100, 14)):
            d.ellipse((x - s, y - s // 2, x + s, y + s // 2), fill=(255, 255, 255, 70))
            d.polygon((x - s, y, x - s * 2, y - s // 2, x - s * 2, y + s // 2), fill=(255, 255, 255, 70))
    elif game in ("fathom", "deepdive"):
        for i in range(60):  # bubbles
            x, y, r = (i * 211) % WIDTH, (i * 137) % height, 1 + i % 4
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 40))
    if game == "deepdive":  # the submersible
        d.rectangle((616, 24, 636, 40), fill="#d89b2b")
        for radius, fill in ((36, colour), (20, "#b9772a"), (15, "#bdf4ff")):
            d.ellipse((626 - radius, 68 - radius, 626 + radius, 68 + radius), fill=fill)
    return img

def tilted(img, letter, x, y, fill, angle):
    tile = Image.new("RGBA", (64, 68), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    d.rounded_rectangle((2, 8, 58, 64), 12, fill=(0, 0, 0, 100))
    d.rounded_rectangle((2, 2, 58, 58), 12, fill=fill)
    d.text((30, 30), letter, font=font(34, True), fill="#06202f", anchor="mm")
    tile = tile.rotate(angle, expand=True, resample=Image.BICUBIC)
    img.paste(tile, (x, y), tile)

def sign(img, d, game, title, subtitle):
    colour = accent(game)
    if game == "words":  # the tile logo from the top of the game
        for i, (letter, fill) in enumerate(zip("WORDS", (CREAM, "#e9a93c", "#1fae91", "#e9a93c", CREAM))):
            tilted(img, letter, 24 + 66 * i, 16, fill, 5 if i % 2 else -6)
    elif game == "anchor":  # round letter buttons
        for i, letter in enumerate("ANCHOR"):
            left = 30 + 66 * i
            d.ellipse((left, 30, left + 56, 86), fill="#b9a58c")
            d.ellipse((left, 25, left + 56, 81), fill=colour if letter == "C" else CREAM)
            d.text((left + 28, 53), letter, font=font(28, True), fill=INK, anchor="mm")
    else:
        face = font(46, True)
        d.text((32, 30), fit(d, title, face, 490), font=face, fill=colour, stroke_width=2, stroke_fill="#06101f")
    d.text((32, 100), subtitle, font=font(22), fill=CREAM)

def save(img):
    out = io.BytesIO()
    img.save(out, "PNG")
    out.seek(0)
    return out

def card(game, title, subtitle, rows, limit, ranked):
    """rows: (name, headline, note, drawing), best first."""
    shown, hidden = rows[:limit], max(0, len(rows) - limit)
    heights = [68 + (30 if note else 0) + (drawing_height(picture) + 12 if drawing_height(picture) else 0)
               for _, _, note, picture in shown]
    img = backdrop(game, 148 + sum(h + 10 for h in heights) + (44 if hidden else 12))
    d = ImageDraw.Draw(img)
    sign(img, d, game, title, subtitle)
    colour, panel, y = accent(game), theme(game)[4], 140
    for i, ((name, headline, note, picture), height) in enumerate(zip(shown, heights)):
        first = ranked and i == 0
        d.rounded_rectangle((20, y, WIDTH - 20, y + height), 20, fill=panel, outline=colour if first else None, width=3)
        left = 40
        if ranked:
            d.ellipse((34, y + 14, 72, y + 52), fill=colour if first else "#00000000")
            d.text((53, y + 33), str(i + 1), font=font(22, True), fill=INK if first else CREAM, anchor="mm")
            left = 88
        value = font(34, True)
        d.text((WIDTH - 40, y + 33), headline, font=value, fill=colour, anchor="rm")
        face = font(28, True)
        d.text((left, y + 33), fit(d, name, face, WIDTH - 70 - left - d.textlength(headline, font=value)),
               font=face, fill=CREAM, anchor="lm")
        below = y + 62
        if note:
            d.text((left, below + 10), note, font=font(21), fill="#c4d2e8", anchor="lm")
            below += 30
        if drawing_height(picture):
            draw(d, picture, left, below + 2, colour)
        y += height + 10
    if hidden:
        d.text((WIDTH / 2, y + 14), f"and {hidden} more", font=font(22), fill=CREAM, anchor="mm")
    return save(img)

def render(game, subtitle, runs, limit=10, ranked=True, par=None):
    """runs: (name, run), best first. par is the ladder's, for a single day."""
    rows = [(name, *result(game, run, par)) for name, run in runs]
    return card(game, theme(game)[0] or game.title(), subtitle, rows, limit, ranked)

def render_list(title, subtitle, rows):
    """A plain table across games. rows: (name, value, note), best first."""
    return card("", title, subtitle, [(name, str(value), note, None) for name, value, note in rows], 10, True)

def stack(images):
    """Join several score images into one, top to bottom."""
    parts = [Image.open(i) for i in images]
    img = Image.new("RGB", (max(p.width for p in parts), sum(p.height for p in parts)), INK)
    y = 0
    for p in parts:
        img.paste(p, (0, y))
        y += p.height
    return save(img)
