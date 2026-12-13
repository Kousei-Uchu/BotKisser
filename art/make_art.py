import base64, io, math, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
CREAM, INK, GOLD = "#fff7ec", "#031018", "#ffcf5c"
G, Y, X = "#1fae91", "#f2b93b", "#3f5d72"

def font(n):
    return ImageFont.truetype("DejaVuSans-Bold.ttf", int(n))

def box(d, xy, r, fill, **k):
    d.rounded_rectangle(xy, r, fill=fill, **k)

def label(d, x, y, text, size, fill=CREAM):
    d.text((x, y), text, font=font(size), fill=fill, anchor="mm")

def words(d, t):
    rows = [("CRANE", "xygxy"), ("TEARS", "ygggx"), ("HEART", "ggggg")]
    shown = min(15, int(t * 22))  # tiles reveal one by one
    for r, (word, marks) in enumerate(rows):
        for i, (c, m) in enumerate(zip(word, marks)):
            x, y = 22 + i * 52, 70 + r * 62
            on = r * 5 + i < shown or t == 0
            box(d, (x, y, x + 46, y + 54), 9, {"g": G, "y": Y, "x": X}[m] if on else "#16445c")
            label(d, x + 23, y + 27, c, 28)

def dive(d, t):
    for i in range(6):
        box(d, (20, 60 + i * 38, 270, 98 + i * 38), 0, ["#2ba8c4", "#1f87ad", "#186791", "#124b74", "#0c3358", "#07203d"][i])
    depth = 0.85 if t == 0 else 0.1 + 0.75 * (1 - abs(1 - 2 * t))
    y = 72 + depth * 190
    d.line((145, 56, 145, y), fill=CREAM, width=3)
    d.ellipse((124, y - 4, 166, y + 30), fill=GOLD)
    d.ellipse((137, y + 5, 153, y + 21), fill="#124b74")
    for i in range(5):
        d.line((30, 80 + i * 45, 54, 80 + i * 45), fill=CREAM, width=3)
    label(d, 220, y + 13, f"{int(depth * 70) * 10} m", 24)

def shoals(d, t):
    lit = 3 if t == 0 else int(t * 5)
    for r, c in enumerate(["#e0679a", "#7a8cff", "#23a99a", "#e58a45"]):
        if r < lit:
            box(d, (20, 62 + r * 56, 270, 112 + r * 56), 12, c)
            label(d, 145, 87 + r * 56, ["BIRDS", "METALS", "RIVERS", "DANCES"][r], 24)
        else:
            for i in range(4):
                box(d, (20 + i * 64, 62 + r * 56, 78 + i * 64, 112 + r * 56), 12, "#16445c")

def ladder(d, t):
    steps = ["COLD", "CORD", "CARD", "WARD", "WARM"]
    at = 4 if t == 0 else min(4, int(t * 6))
    for x in (46, 238):
        box(d, (x, 58, x + 10, 292), 5, "#ffd9a8")
    for i, w in enumerate(steps):
        y = 258 - i * 48
        box(d, (66, y, 228, y + 38), 9, "#e8763f" if i <= at else "#16445c")
        label(d, 147, y + 19, " ".join(w), 22)

CARDS = [("WORDS", words), ("DEEP DIVE", dive), ("SHOALS", shoals), ("LADDER", ladder)]

def card(i, t):
    name, draw = CARDS[i]
    img = Image.new("RGBA", (290, 312))
    d = ImageDraw.Draw(img)
    box(d, (0, 0, 289, 311), 26, "#08293b", outline="#d387ca", width=3)
    label(d, 145, 31, name, 23, GOLD)
    draw(d, t)
    return img

def backdrop():
    g = Image.new("RGB", (1, 2))
    g.putpixel((0, 0), (4, 156, 205))
    g.putpixel((0, 1), (5, 24, 38))
    img = g.resize((1920, 1080), Image.BILINEAR).convert("RGBA")
    over = Image.new("RGBA", img.size)
    d = ImageDraw.Draw(over)
    for i in range(-12, 13):  # arcade floor
        d.line((960 + i * 40, 790, 960 + i * 260, 1080), fill=(40, 203, 170, 70), width=3)
    for y in (790, 830, 890, 970, 1070):
        d.line((0, y, 1920, y), fill=(40, 203, 170, 70), width=3)
    return Image.alpha_composite(img, over)

def paste(img, c, x, y, angle):
    c = c.rotate(angle, expand=True, resample=Image.BICUBIC)
    shadow = Image.new("RGBA", c.size, (8, 3, 20, 0))
    shadow.putalpha(c.getchannel("A").point(lambda a: a * 110 // 255))
    img.alpha_composite(shadow, (int(x - c.width / 2) + 8, int(y - c.height / 2) + 16))
    img.alpha_composite(c, (int(x - c.width / 2), int(y - c.height / 2)))

MASCOT = Path("art/mascot.png")  # drop your image here, then run this script again

def mascot(img, t):
    if MASCOT.exists():
        m = Image.open(MASCOT).convert("RGBA")
        m.thumbnail((240, 210), Image.LANCZOS)
        bob = math.sin(t * math.tau) * 8 if t else 0
        img.alpha_composite(m, (960 - m.width // 2, int(955 - m.height / 2 + bob)))
    else:
        d = ImageDraw.Draw(img)
        box(d, (840, 855, 1080, 1055), 28, "#08293b", outline="#28cbaa", width=4)
        label(d, 960, 955, "MASCOT", 34, "#28cbaa")

def cover(t=0.0):
    img = backdrop()
    d = ImageDraw.Draw(img)
    for dy, col in ((16, INK), (8, "#d387ca"), (0, CREAM)):
        label(d, 960, 190 + dy, "BOTKISSER", 168, col)
        label(d, 960, 325 + dy // 2, "ARCADE", 100, col)
    label(d, 960, 420, "NEW PUZZLES EVERY DAY", 46, GOLD)
    for i, angle in enumerate((5, 2, -2, -5)):
        bob = math.sin(t * math.tau + i * 1.4) * 12 if t else 0
        paste(img, card(i, t), 495 + i * 310, 670 + abs(i - 1.5) * 18 + bob, angle)
    mascot(img, t)
    return img.convert("RGB")

def background():
    img = backdrop()
    for i, (x, y, a) in enumerate([(150, 230, 12), (1770, 230, -12), (150, 850, -10), (1770, 850, 10)]):
        paste(img, card(i, 0), x, y, a)
    return img.convert("RGB")

if MASCOT.exists():  # a text copy for the lobby, because the deploy only sends text files
    small = Image.open(MASCOT).convert("RGBA")
    small.thumbnail((320, 320), Image.LANCZOS)
    buf = io.BytesIO()
    small.save(buf, "PNG")
    Path("games/mascot.b64").write_text(base64.b64encode(buf.getvalue()).decode())

cover().save("art/cover-1920x1080.png")
background().save("art/background-1920x1080.png")
with tempfile.TemporaryDirectory() as tmp:
    for i in range(120):
        cover(i / 120 or 0.001).resize((640, 360), Image.LANCZOS).save(f"{tmp}/{i:03}.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "20", "-i", f"{tmp}/%03d.png",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "28", "art/preview-640x360.mp4"], check=True)
