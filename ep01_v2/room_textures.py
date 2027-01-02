"""Generate crisp procedural 2D room textures (Pillow) for bright @tsumazi-style Gate 1 backdrops.

Run from Colab Python (NOT inside Blender's bundled Python):
    python3 -m ep01_v2.room_textures
"""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from . import config


def _rooms_dir() -> Path:
    d = config.TEXTURES_DIR / "rooms"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _font(size: int) -> ImageFont.ImageFont:
    for p in (
        config.FONT_DIR / "Montserrat-Black.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
    ):
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def _make_light_oak_wood(out: Path) -> None:
    W = H = 512
    im = Image.new("RGB", (W, H), (218, 182, 138))
    d = ImageDraw.Draw(im)
    plank_h = 64
    tones = [(222, 186, 142), (210, 173, 128), (228, 194, 150), (204, 166, 122)]
    for row in range(H // plank_h):
        y0 = row * plank_h
        base = tones[row % len(tones)]
        d.rectangle((0, y0, W, y0 + plank_h - 1), fill=base)
        # Subtle horizontal wood grain streaks
        for g in range(6):
            gy = y0 + 8 + g * 9
            col = (max(0, base[0] - 12), max(0, base[1] - 12), max(0, base[2] - 10))
            d.line((0, gy, W, gy + (g % 2) * 2), fill=col, width=1)
        # Staggered vertical plank seams
        off = (row % 3) * 168 + 80
        d.line((off % W, y0, off % W, y0 + plank_h), fill=(170, 136, 98), width=2)
        d.line(((off + 256) % W, y0, (off + 256) % W, y0 + plank_h), fill=(170, 136, 98), width=2)
        # Crisp plank edge groove
        d.line((0, y0, W, y0), fill=(166, 132, 95), width=2)
    im.save(out)


def _make_kitchen_tile(out: Path) -> None:
    W = H = 512
    # Bright crisp grout with soft mint & warm cream subway tiles
    im = Image.new("RGB", (W, H), (206, 218, 214))
    d = ImageDraw.Draw(im)
    tw, th = 128, 64
    palette = [(248, 252, 250), (235, 248, 242), (252, 250, 244), (226, 244, 237)]
    for row in range(H // th):
        y0 = row * th
        x_off = (row % 2) * (tw // 2)
        for col_i in range(-1, W // tw + 2):
            x0 = col_i * tw + x_off
            c = palette[(row * 3 + col_i) % len(palette)]
            d.rounded_rectangle((x0 + 3, y0 + 3, x0 + tw - 4, y0 + th - 4), radius=6, fill=c)
            # Glossy top highlight strip
            d.line((x0 + 10, y0 + 9, x0 + tw - 12, y0 + 9), fill=(255, 255, 255), width=2)
    im.save(out)


def _make_wainscot_wall(out: Path) -> None:
    W = H = 512
    im = Image.new("RGB", (W, H), (248, 239, 222))
    d = ImageDraw.Draw(im)
    # Soft warm cream upper wall with delicate vertical stripe
    for x in range(0, W, 32):
        d.rectangle((x, 0, x + 15, int(H * 0.62)), fill=(252, 245, 232))
    # Lower wainscoting wood panel (soft sage-oat)
    y_rail = int(H * 0.60)
    d.rectangle((0, y_rail, W, H), fill=(216, 224, 206))
    for x in range(0, W, 128):
        d.rounded_rectangle((x + 12, y_rail + 24, x + 116, H - 38), radius=4, outline=(182, 192, 172), width=4)
    # Crisp white chair rail & baseboard
    d.rectangle((0, y_rail - 8, W, y_rail + 10), fill=(252, 250, 246))
    d.rectangle((0, H - 28, W, H), fill=(252, 250, 246))
    im.save(out)


def _make_bedroom_wall(out: Path) -> None:
    W = H = 512
    im = Image.new("RGB", (W, H), (250, 240, 226))
    d = ImageDraw.Draw(im)
    # Subtle warm pastel stripes + delicate dots
    for x in range(0, W, 64):
        d.rectangle((x, 0, x + 31, H), fill=(246, 234, 218))
    for y in range(24, H, 64):
        for x in range(16, W, 64):
            d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(235, 218, 202))
    d.rectangle((0, H - 30, W, H), fill=(252, 250, 246))
    im.save(out)


def _make_window_sky(out: Path) -> None:
    W = H = 512
    im = Image.new("RGB", (W, H), (145, 205, 252))
    d = ImageDraw.Draw(im)
    # Soft sunlit anime sky gradient (sky blue -> warm golden peach horizon)
    for y in range(H):
        t = y / max(1, H - 1)
        r = int(122 + (255 - 122) * (t ** 1.25))
        g = int(196 + (232 - 196) * (t ** 1.10))
        b = int(252 + (192 - 252) * (t ** 1.40))
        d.line((0, y, W, y), fill=(r, g, b))
    # Fluffy sunlit clouds
    for cx, cy, rx, ry in ((110, 150, 75, 28), (160, 136, 55, 34), (360, 210, 92, 32), (315, 198, 52, 28), (220, 320, 110, 34)):
        d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(255, 252, 246))
    # Bright soft sun disk near horizon
    d.ellipse((355, 290, 445, 380), fill=(255, 248, 210))
    # Distant pastel city rooftops silhouette
    for bx, bw, bh in ((0, 75, 95), (72, 68, 128), (138, 86, 82), (220, 74, 140), (292, 92, 108), (382, 72, 132), (450, 70, 92)):
        d.rectangle((bx, H - bh, bx + bw, H), fill=(192, 168, 186))
    im.save(out)


def _make_poster_city(out: Path) -> None:
    W, H = 384, 512
    im = Image.new("RGB", (W, H), (255, 214, 178))
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        r = int(112 + 143 * t)
        g = int(146 + 52 * (1 - abs(t - 0.55)))
        b = int(226 - 92 * t)
        d.line((0, y, W, y), fill=(r, g, b))
    # Big glowing sunset orb
    d.ellipse((122, 140, 262, 280), fill=(255, 242, 186))
    # Clouds
    d.ellipse((36, 115, 175, 152), fill=(255, 224, 218))
    d.ellipse((215, 195, 352, 232), fill=(255, 212, 200))
    # Stylized city blocks
    for bx, bw, bh in ((0, 62, 165), (58, 72, 215), (126, 58, 145), (180, 76, 230), (252, 68, 175), (316, 72, 195)):
        d.rectangle((bx, H - bh, bx + bw, H), fill=(68, 56, 98))
        for wy in range(H - bh + 18, H - 20, 24):
            for wx in range(bx + 10, bx + bw - 12, 18):
                if (wx + wy) % 3 != 0:
                    d.rectangle((wx, wy, wx + 8, wy + 12), fill=(255, 226, 148))
    # Frame mat border
    d.rectangle((0, 0, W - 1, H - 1), outline=(252, 248, 242), width=18)
    im.save(out)


def _make_poster_cat(out: Path) -> None:
    W, H = 384, 512
    im = Image.new("RGB", (W, H), (252, 232, 226))
    d = ImageDraw.Draw(im)
    d.ellipse((62, 92, 322, 352), fill=(255, 210, 148))
    # Cute minimal white cat silhouette
    d.ellipse((116, 215, 268, 360), fill=(255, 252, 248))
    d.polygon([(128, 240), (138, 182), (178, 224)], fill=(255, 252, 248))
    d.polygon([(256, 240), (246, 182), (206, 224)], fill=(255, 252, 248))
    d.ellipse((158, 262, 172, 276), fill=(62, 52, 58))
    d.ellipse((212, 262, 226, 276), fill=(62, 52, 58))
    d.ellipse((184, 278, 200, 290), fill=(242, 152, 162))
    # Coffee cup caption bar
    d.rounded_rectangle((72, 392, 312, 444), radius=14, fill=(116, 92, 88))
    f = _font(28)
    d.text((192, 418), "COZY DAY", fill=(255, 248, 236), anchor="mm", font=f)
    d.rectangle((0, 0, W - 1, H - 1), outline=(255, 252, 248), width=18)
    im.save(out)


def _make_poster_sunset(out: Path) -> None:
    W, H = 384, 512
    im = Image.new("RGB", (W, H), (255, 192, 170))
    d = ImageDraw.Draw(im)
    for y in range(int(H * 0.65)):
        t = y / (H * 0.65)
        d.line((0, y, W, y), fill=(int(98 + 157 * t), int(152 + 72 * t), int(238 - 68 * t)))
    d.ellipse((136, 196, 248, 308), fill=(255, 246, 204))
    # Ocean reflection band
    for y in range(int(H * 0.65), H):
        t = (y - H * 0.65) / (H * 0.35)
        d.line((0, y, W, y), fill=(int(104 - 28 * t), int(162 - 42 * t), int(218 - 32 * t)))
    for i in range(7):
        ry = int(H * 0.68) + i * 20
        rw = 82 - i * 8
        d.line((192 - rw, ry, 192 + rw, ry), fill=(255, 238, 192), width=4)
    d.rectangle((0, 0, W - 1, H - 1), outline=(255, 252, 248), width=18)
    im.save(out)


def _make_poster_botanical(out: Path) -> None:
    W, H = 384, 512
    im = Image.new("RGB", (W, H), (244, 248, 240))
    d = ImageDraw.Draw(im)
    d.ellipse((86, 118, 298, 330), fill=(212, 234, 214))
    # Stylized monstera-like leaves
    d.ellipse((118, 138, 242, 318), fill=(78, 146, 102))
    d.ellipse((168, 195, 286, 360), fill=(102, 170, 120))
    d.line((192, 420, 182, 205), fill=(48, 98, 66), width=8)
    d.line((192, 420, 228, 265), fill=(48, 98, 66), width=7)
    d.rectangle((0, 0, W - 1, H - 1), outline=(255, 252, 248), width=18)
    im.save(out)


def _make_calendar(out: Path) -> None:
    W, H = 320, 400
    im = Image.new("RGB", (W, H), (255, 252, 248))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 92), fill=(238, 104, 108))
    d.text((W // 2, 48), "JAN", fill=(255, 255, 255), anchor="mm", font=_font(44))
    # Binding rings
    for rx in (86, 234):
        d.ellipse((rx - 10, 12, rx + 10, 32), fill=(255, 252, 248))
    # Clean calendar grid
    gx0, gy0, cw, ch = 26, 122, 38, 42
    for r in range(5):
        for c in range(7):
            x = gx0 + c * cw
            y = gy0 + r * ch
            d.rectangle((x + 3, y + 3, x + cw - 3, y + ch - 3), outline=(228, 222, 218), width=2)
            num = r * 7 + c + 1
            if num <= 31:
                if num == 14:
                    d.ellipse((x + 4, y + 4, x + cw - 4, y + ch - 4), outline=(238, 86, 94), width=3)
                d.text((x + cw // 2, y + ch // 2), str(num), fill=(78, 72, 74), anchor="mm", font=_font(16))
    im.save(out)


def _make_plaque_4b(out: Path) -> None:
    W, H = 320, 160
    im = Image.new("RGB", (W, H), (54, 62, 74))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((10, 10, W - 10, H - 10), radius=18, outline=(242, 208, 134), width=6)
    d.text((W // 2, H // 2 + 2), "4B", fill=(252, 244, 224), anchor="mm", font=_font(84))
    im.save(out)


def _make_clock_face(out: Path) -> None:
    S = 256
    im = Image.new("RGB", (S, S), (255, 252, 246))
    d = ImageDraw.Draw(im)
    d.ellipse((8, 8, S - 8, S - 8), fill=(255, 252, 246), outline=(88, 76, 70), width=10)
    cx = cy = S // 2
    for i in range(12):
        ang = math.radians(i * 30 - 90)
        r0 = 84 if i % 3 == 0 else 92
        r1 = 104
        w = 6 if i % 3 == 0 else 3
        d.line((cx + math.cos(ang) * r0, cy + math.sin(ang) * r0, cx + math.cos(ang) * r1, cy + math.sin(ang) * r1), fill=(72, 62, 58), width=w)
    # 10:10 friendly clock hands
    d.line((cx, cy, cx - 42, cy - 34), fill=(52, 46, 44), width=9)
    d.line((cx, cy, cx + 58, cy - 42), fill=(52, 46, 44), width=6)
    d.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), fill=(238, 104, 108))
    im.save(out)


def _make_sticky_notes(out: Path) -> None:
    W = H = 512
    im = Image.new("RGB", (W, H), (218, 174, 128))
    d = ImageDraw.Draw(im)
    # Cork grain speckles
    for y in range(0, H, 12):
        for x in range(0, W, 16):
            if (x * 7 + y * 13) % 5 == 0:
                d.rectangle((x, y, x + 3, y + 3), fill=(196, 152, 106))
    notes = [
        (36, 42, 184, 194, (255, 242, 152), "MILK +"),
        (218, 36, 368, 184, (255, 206, 218), "HI! <3"),
        (392, 62, 488, 196, (192, 236, 255), "TODO"),
        (48, 224, 212, 386, (255, 252, 248), "RENT"),
        (246, 218, 456, 398, (208, 244, 202), "RAMEN!"),
    ]
    f = _font(26)
    for x0, y0, x1, y1, col, txt in notes:
        d.rectangle((x0 + 5, y0 + 6, x1 + 5, y1 + 6), fill=(162, 124, 86))
        d.rectangle((x0, y0, x1, y1), fill=col)
        d.ellipse(((x0 + x1) // 2 - 7, y0 + 6, (x0 + x1) // 2 + 7, y0 + 20), fill=(232, 92, 96))
        d.text(((x0 + x1) // 2, (y0 + y1) // 2 + 8), txt, fill=(72, 62, 58), anchor="mm", font=f)
    im.save(out)


def _make_sticky_dinner_7pm(out: Path) -> None:
    S = 256
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((14, 18, S - 10, S - 10), fill=(180, 150, 90, 90))
    d.rectangle((10, 10, S - 14, S - 14), fill=(255, 240, 128, 255), outline=(218, 192, 82, 255), width=3)
    # Red pushpin
    d.ellipse((S // 2 - 10, 20, S // 2 + 10, 40), fill=(232, 82, 88, 255))
    f_big = _font(32)
    f_sm = _font(22)
    d.text((S // 2 - 2, 108), "DINNER", fill=(64, 52, 46, 255), anchor="mm", font=f_big)
    d.text((S // 2 - 2, 146), "7PM!", fill=(214, 72, 78, 255), anchor="mm", font=f_big)
    d.text((S // 2 - 2, 198), "STILL SKINNY", fill=(78, 66, 58, 255), anchor="mm", font=f_sm)
    im.save(out)


def _make_fridge_drawings_panel(out: Path) -> None:
    W, H = 512, 512
    im = Image.new("RGB", (W, H), (255, 252, 244))
    d = ImageDraw.Draw(im)
    # Subtle tape strips at corners
    for tx, ty in ((24, 12), (W - 96, 12)):
        d.rectangle((tx, ty, tx + 72, ty + 24), fill=(246, 232, 196))
    # Hilariously goofy stick-figure grandma wearing a GIANT chef hat
    cx = 256
    # Giant puffy chef hat
    d.ellipse((cx - 88, 42, cx - 12, 118), fill=(255, 255, 255), outline=(44, 40, 42), width=6)
    d.ellipse((cx - 44, 24, cx + 44, 110), fill=(255, 255, 255), outline=(44, 40, 42), width=6)
    d.ellipse((cx + 12, 42, cx + 88, 118), fill=(255, 255, 255), outline=(44, 40, 42), width=6)
    d.rectangle((cx - 56, 98, cx + 56, 142), fill=(255, 255, 255), outline=(44, 40, 42), width=6)
    # Wobble stick-figure head & happy face
    d.ellipse((cx - 44, 142, cx + 44, 228), outline=(44, 40, 42), width=7)
    d.ellipse((cx - 22, 174, cx - 10, 186), fill=(44, 40, 42))
    d.ellipse((cx + 10, 174, cx + 22, 186), fill=(44, 40, 42))
    d.arc((cx - 20, 188, cx + 20, 214), start=15, end=165, fill=(44, 40, 42), width=6)
    # Stick body + waving arms + holding ladle
    d.line((cx, 228, cx, 336), fill=(44, 40, 42), width=8)
    d.line((cx, 260, cx - 72, 232), fill=(44, 40, 42), width=8)
    d.line((cx, 260, cx + 76, 220), fill=(44, 40, 42), width=8)
    d.line((cx, 336, cx - 44, 406), fill=(44, 40, 42), width=8)
    d.line((cx, 336, cx + 44, 406), fill=(44, 40, 42), width=8)
    # Ladle on right arm
    d.line((cx + 76, 220, cx + 126, 168), fill=(110, 96, 86), width=6)
    d.ellipse((cx + 114, 152, cx + 148, 182), fill=(185, 192, 200), outline=(44, 40, 42), width=4)
    # Crooked cute heart
    d.ellipse((78, 198, 114, 234), fill=(242, 108, 120))
    d.ellipse((106, 194, 142, 230), fill=(242, 108, 120))
    d.polygon([(80, 224), (140, 220), (114, 268)], fill=(242, 108, 120))
    # Bold readable caption for pause frames
    d.text((cx, 456), "BEST GRANDMA", fill=(224, 74, 82), anchor="mm", font=_font(42))
    im.save(out)


def _make_window_night_rain(out: Path) -> None:
    W = H = 512
    im = Image.new("RGB", (W, H), (22, 30, 58))
    d = ImageDraw.Draw(im)
    # Deep indigo-blue rainy night sky gradient
    for y in range(H):
        t = y / max(1, H - 1)
        r = int(18 + 26 * (t ** 1.3))
        g = int(26 + 34 * (t ** 1.2))
        b = int(58 + 46 * (t ** 1.1))
        d.line((0, y, W, y), fill=(r, g, b))
    # Soft pale moon glow through overcast night clouds
    d.ellipse((340, 62, 434, 156), fill=(216, 228, 250))
    d.ellipse((110, 128, 290, 174), fill=(36, 48, 82))
    d.ellipse((270, 180, 445, 222), fill=(32, 44, 78))
    # Distant silhouette apartment blocks with warm glowing windows
    for bx, bw, bh in ((0, 75, 118), (72, 68, 156), (138, 86, 108), (220, 74, 168), (292, 92, 134), (382, 72, 154), (450, 70, 112)):
        d.rectangle((bx, H - bh, bx + bw, H), fill=(16, 22, 44))
        for wy in range(H - bh + 18, H - 18, 26):
            for wx in range(bx + 12, bx + bw - 14, 20):
                if (wx * 3 + wy) % 5 == 0:
                    d.rectangle((wx, wy, wx + 9, wy + 13), fill=(255, 214, 138))
    # Diagonal rain streaks across glass
    for i in range(55):
        rx = (i * 37) % W
        ry = (i * 73) % H
        d.line((rx, ry, rx - 14, ry + 42), fill=(150, 184, 232), width=2)
    im.save(out)


def _make_laptop_bank_140(out: Path) -> None:
    """Dark-mode laptop banking UI displaying checking balance $1.40."""
    W, H = 512, 320
    im = Image.new("RGB", (W, H), (22, 27, 40))
    d = ImageDraw.Draw(im)
    # Top bar
    d.rectangle((0, 0, W, 42), fill=(32, 40, 58))
    d.ellipse((16, 14, 28, 26), fill=(255, 95, 86))
    d.ellipse((36, 14, 48, 26), fill=(255, 189, 46))
    d.ellipse((56, 14, 68, 26), fill=(39, 201, 63))
    d.text((190, 12), "MY BANK APP", fill=(200, 214, 240), font=_font(18))
    # Balance card
    d.rounded_rectangle((40, 68, W - 40, 242), radius=18, fill=(36, 46, 68), outline=(72, 110, 168), width=3)
    d.text((70, 90), "CHECKING BALANCE", fill=(168, 188, 220), font=_font(20))
    d.text((70, 128), "$1.40", fill=(255, 110, 110), font=_font(76))
    d.rounded_rectangle((70, 262, 220, 294), radius=8, fill=(214, 66, 66))
    d.text((88, 269), "LOW FUNDS", fill=(255, 245, 245), font=_font(18))
    d.text((255, 269), "RENT: DUE SOON", fill=(160, 174, 200), font=_font(16))
    im.save(out)


def _make_basket_note_heart(out: Path) -> None:
    """Cute yellow sticky note stuck to the descending rope basket with readable EAT! + heart."""
    S = 256
    im = Image.new("RGB", (S, S), (255, 232, 108))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, S - 6, S - 6), outline=(222, 186, 64), width=5)
    # Tape strip at top
    d.rectangle((S // 2 - 44, 0, S // 2 + 44, 24), fill=(246, 240, 210))
    d.text((S // 2, 102), "EAT!", fill=(58, 44, 38), anchor="mm", font=_font(64))
    # Cute simple red heart
    hx, hy = S // 2, 186
    d.ellipse((hx - 28, hy - 22, hx + 4, hy + 10), fill=(236, 76, 92))
    d.ellipse((hx - 4, hy - 22, hx + 28, hy + 10), fill=(236, 76, 92))
    d.polygon([(hx - 27, hy - 2), (hx + 27, hy - 2), (hx, hy + 34)], fill=(236, 76, 92))
    im.save(out)


def generate_room_textures() -> dict[str, Path]:
    rd = _rooms_dir()
    makers = {
        "wood_oak_light.png": _make_light_oak_wood,
        "kitchen_tile_mint.png": _make_kitchen_tile,
        "wall_cream_wainscot.png": _make_wainscot_wall,
        "wall_bedroom_pastel.png": _make_bedroom_wall,
        "window_sky.png": _make_window_sky,
        "window_night_rain.png": _make_window_night_rain,
        "poster_city.png": _make_poster_city,
        "poster_cat.png": _make_poster_cat,
        "poster_sunset.png": _make_poster_sunset,
        "poster_botanical.png": _make_poster_botanical,
        "calendar_wall.png": _make_calendar,
        "plaque_4b.png": _make_plaque_4b,
        "clock_face.png": _make_clock_face,
        "sticky_notes.png": _make_sticky_notes,
        "sticky_dinner_7pm.png": _make_sticky_dinner_7pm,
        "fridge_drawings_panel.png": _make_fridge_drawings_panel,
        "laptop_bank_140.png": _make_laptop_bank_140,
        "basket_note_heart.png": _make_basket_note_heart,
    }
    paths: dict[str, Path] = {}
    for fname, fn in makers.items():
        p = rd / fname
        fn(p)
        paths[fname] = p
    print(f"[ROOM_TEX] Generated {len(paths)} procedural 2D textures -> {rd}")
    return paths


if __name__ == "__main__":
    generate_room_textures()
