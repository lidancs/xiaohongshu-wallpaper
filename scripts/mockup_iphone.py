#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双机效果图：左锁屏、右桌面，铺在虚化壁纸上。

参考壁纸号常见的展示方式（一张图里两台 iPhone），比单机更有"产品感"。

  python3 mockup_iphone.py --id 月落湖心
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = Path(__file__).resolve().parent
SITE = json.loads((SCRIPT_DIR.parent / "config" / "site.json").read_text(encoding="utf-8"))

FONTS_CJK = [
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/Songti.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]
FONTS_LATIN = [
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Avenir Next.ttc",
]
CANVAS = (1080, 1440)


def font(size, latin=False, index=0):
    for path in (FONTS_LATIN if latin else FONTS_CJK):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size, index=index)
            except Exception:
                continue
    return ImageFont.load_default()


def cover(img, size):
    ratio = max(size[0] / img.width, size[1] / img.height)
    resized = img.resize((round(img.width * ratio), round(img.height * ratio)), Image.LANCZOS)
    left = (resized.width - size[0]) // 2
    top = (resized.height - size[1]) // 2
    return resized.crop((left, top, left + size[0], top + size[1]))


def rounded(size, radius):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return mask


def bokeh_bg(wallpaper):
    bg = cover(wallpaper, CANVAS).filter(ImageFilter.GaussianBlur(radius=46))
    bg = bg.point(lambda v: int(v * 0.82 + 30))
    # 撒一些光斑，像镜头虚化
    light = Image.new("RGB", CANVAS, (0, 0, 0))
    draw = ImageDraw.Draw(light)
    spots = [(120, 210, 26), (300, 120, 18), (820, 190, 30), (960, 360, 20),
             (180, 1180, 34), (420, 1310, 22), (880, 1240, 28), (700, 90, 16)]
    for x, y, r in spots:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=(255, 238, 200))
    light = light.filter(ImageFilter.GaussianBlur(radius=18))
    return Image.blend(bg, Image.blend(bg, light, 0.35), 0.5)


def status_bar(draw, x, y, w, color=(255, 255, 255, 240)):
    # 信号四格
    for i, h in enumerate((6, 10, 14, 18)):
        draw.rounded_rectangle((x + i * 15, y + 18 - h, x + i * 15 + 7, y + 18), radius=2, fill=color)
    # wifi
    for i, r in enumerate((16, 11, 6)):
        draw.arc((x + 78 - r, y + 14 - r, x + 78 + r, y + 14 + r), 200, 340, fill=color, width=3)
    # 电池
    draw.rounded_rectangle((x + w - 40, y + 2, x + w, y + 18), radius=5, outline=color, width=3)
    draw.rounded_rectangle((x + w - 36, y + 5, x + w - 6, y + 15), radius=3, fill=color)


def icon(draw, box, kind, scale=1.0):
    """画一个 iOS 风格图标。够像就行，不追求像素级。"""
    x, y, s = box
    r = int(s * 0.22)
    palettes = {
        "mail": (30, 144, 255), "calendar": (255, 255, 255), "photos": (255, 255, 255),
        "camera": (72, 72, 76), "maps": (126, 211, 33), "clock": (255, 255, 255),
        "weather": (52, 152, 219), "news": (233, 74, 74), "home": (255, 204, 102),
        "notes": (255, 246, 214), "stocks": (26, 26, 28), "reminders": (255, 255, 255),
        "phone": (76, 217, 100), "safari": (0, 122, 255), "wechat": (7, 193, 96), "music": (250, 60, 110),
    }
    draw.rounded_rectangle((x, y, x + s, y + s), radius=r, fill=palettes.get(kind, (200, 200, 200)))
    cx, cy = x + s / 2, y + s / 2
    white = (255, 255, 255, 245)
    dark = (40, 40, 44, 245)

    if kind == "mail":
        draw.rectangle((cx - s * 0.28, cy - s * 0.18, cx + s * 0.28, cy + s * 0.18), outline=white, width=3)
        draw.line((cx - s * 0.28, cy - s * 0.18, cx, cy + s * 0.04), fill=white, width=3)
        draw.line((cx + s * 0.28, cy - s * 0.18, cx, cy + s * 0.04), fill=white, width=3)
    elif kind == "calendar":
        draw.text((cx, cy - s * 0.04), "12", font=font(int(s * 0.5)), fill=(230, 60, 60, 255), anchor="mm")
        draw.text((cx, cy + s * 0.30), "周二", font=font(int(s * 0.16)), fill=(120, 120, 120, 255), anchor="mm")
    elif kind == "photos":
        for i, col in enumerate(((255, 149, 0), (255, 204, 0), (52, 199, 89), (0, 122, 255),
                                 (175, 82, 222), (255, 45, 85))):
            ang = i * 60
            import math
            px = cx + math.cos(math.radians(ang)) * s * 0.16
            py = cy + math.sin(math.radians(ang)) * s * 0.16
            draw.ellipse((px - s * 0.13, py - s * 0.13, px + s * 0.13, py + s * 0.13), fill=col + (200,))
    elif kind == "camera":
        draw.rounded_rectangle((cx - s * 0.26, cy - s * 0.16, cx + s * 0.26, cy + s * 0.2), radius=6, outline=white, width=3)
        draw.ellipse((cx - s * 0.1, cy - s * 0.08, cx + s * 0.1, cy + s * 0.12), outline=white, width=3)
    elif kind == "maps":
        draw.polygon([(cx - s * 0.2, cy + s * 0.2), (cx - s * 0.02, cy - s * 0.22),
                      (cx + s * 0.1, cy + s * 0.02), (cx + s * 0.24, cy - s * 0.12),
                      (cx + s * 0.2, cy + s * 0.22)], fill=(255, 255, 255, 230))
    elif kind == "clock":
        draw.ellipse((cx - s * 0.26, cy - s * 0.26, cx + s * 0.26, cy + s * 0.26), outline=dark, width=3)
        draw.line((cx, cy, cx, cy - s * 0.17), fill=dark, width=3)
        draw.line((cx, cy, cx + s * 0.12, cy + s * 0.06), fill=dark, width=3)
    elif kind == "weather":
        draw.ellipse((cx - s * 0.2, cy - s * 0.24, cx + s * 0.06, cy + s * 0.02), fill=(255, 214, 10, 255))
        draw.ellipse((cx - s * 0.24, cy - s * 0.02, cx + s * 0.2, cy + s * 0.2), fill=white)
    elif kind == "news":
        draw.text((cx, cy), "N", font=font(int(s * 0.5)), fill=white, anchor="mm")
    elif kind == "home":
        draw.polygon([(cx, cy - s * 0.22), (cx + s * 0.24, cy - s * 0.02),
                      (cx + s * 0.15, cy - s * 0.02), (cx + s * 0.15, cy + s * 0.2),
                      (cx - s * 0.15, cy + s * 0.2), (cx - s * 0.15, cy - s * 0.02),
                      (cx - s * 0.24, cy - s * 0.02)], fill=(190, 140, 30, 255))
    elif kind == "notes":
        for i in range(3):
            draw.line((cx - s * 0.22, cy - s * 0.12 + i * s * 0.14,
                       cx + s * 0.22, cy - s * 0.12 + i * s * 0.14), fill=(150, 150, 150, 255), width=3)
    elif kind == "stocks":
        draw.line((cx - s * 0.22, cy + s * 0.1, cx - s * 0.06, cy - s * 0.1,
                   cx + s * 0.04, cy + s * 0.02, cx + s * 0.22, cy - s * 0.18), fill=(90, 220, 120, 255), width=4)
    elif kind == "reminders":
        for i, col in enumerate(((255, 59, 48), (255, 149, 0), (0, 122, 255))):
            draw.ellipse((cx - s * 0.2, cy - s * 0.16 + i * s * 0.14,
                          cx - s * 0.08, cy - s * 0.04 + i * s * 0.14), outline=col + (255,), width=3)
    elif kind == "phone":
        draw.rounded_rectangle((cx - s * 0.08, cy - s * 0.22, cx + s * 0.08, cy + s * 0.22),
                               radius=6, fill=white)
    elif kind == "safari":
        draw.ellipse((cx - s * 0.26, cy - s * 0.26, cx + s * 0.26, cy + s * 0.26), outline=white, width=3)
        draw.line((cx - s * 0.1, cy + s * 0.1, cx + s * 0.12, cy - s * 0.12), fill=white, width=3)
    elif kind == "wechat":
        draw.ellipse((cx - s * 0.24, cy - s * 0.2, cx + s * 0.02, cy + s * 0.06), fill=white)
        draw.ellipse((cx - s * 0.02, cy - s * 0.02, cx + s * 0.24, cy + s * 0.22), fill=white)
    elif kind == "music":
        draw.ellipse((cx - s * 0.06, cy + s * 0.02, cx + s * 0.06, cy + s * 0.14), fill=white)
        draw.line((cx + s * 0.04, cy + s * 0.08, cx + s * 0.04, cy - s * 0.18), fill=white, width=4)


def phone(canvas, wallpaper, x, y, w, h, mode, date_text="12月5日 周五", clock="09:41"):
    body = (18, 18, 20)
    draw = ImageDraw.Draw(canvas, "RGBA")
    # 阴影
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((x - 4, y - 2, x + w + 4, y + h + 10), radius=70,
                                             fill=(0, 0, 0, 120))
    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"),
                                       shadow.filter(ImageFilter.GaussianBlur(24))).convert("RGBA"), (0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")
    draw.rounded_rectangle((x, y, x + w, y + h), radius=64, fill=body, outline=(120, 120, 128, 120), width=2)

    inset = 9
    sx, sy, sw, sh = x + inset, y + inset, w - inset * 2, h - inset * 2
    screen = cover(wallpaper, (sw, sh))
    canvas.paste(screen, (sx, sy), rounded((sw, sh), 56))

    draw = ImageDraw.Draw(canvas, "RGBA")
    # 灵动岛
    draw.rounded_rectangle((x + w / 2 - 52, y + 20, x + w / 2 + 52, y + 52), radius=16, fill=(0, 0, 0))
    # 状态栏
    status_bar(draw, sx + 30, sy + 8, sw - 60)

    if mode == "lock":
        f_date = font(int(w * 0.055))
        f_time = font(int(w * 0.215), latin=True)
        draw.text((x + w / 2, y + h * 0.20), date_text, font=f_date, fill=(255, 255, 255, 230), anchor="mm")
        draw.text((x + w / 2, y + h * 0.29), clock, font=f_time, fill=(255, 255, 255, 245), anchor="mm")
        for bx in (x + 62, x + w - 62):
            draw.ellipse((bx - 26, y + h - 96, bx + 26, y + h - 44), fill=(255, 255, 255, 40))
        draw.rounded_rectangle((x + w / 2 - 55, y + h - 26, x + w / 2 + 55, y + h - 21), radius=3,
                               fill=(255, 255, 255, 200))
    else:
        names = ["mail", "calendar", "photos", "camera",
                 "maps", "clock", "weather", "news",
                 "home", "notes", "stocks", "reminders"]
        cols, rows = 4, 3
        pad = int(sw * 0.05)
        size = int((sw - pad * (cols + 1)) / cols)
        top = sy + int(sh * 0.10)
        f_label = font(int(size * 0.20), latin=True)
        row_h = size + pad * 2.4
        for i, kind in enumerate(names):
            r_, c_ = divmod(i, cols)
            ix = sx + pad + c_ * (size + pad)
            iy = top + r_ * row_h
            icon(draw, (ix, iy, size), kind)   # iOS 桌面本来就不显示名字，省得挤在一起
        dock = ["phone", "safari", "wechat", "music"]
        ds = int(size * 0.84)
        dy = y + h - int(sh * 0.155)
        bar_w = ds * 4 + pad * 4
        bx = sx + (sw - bar_w) / 2
        draw.rounded_rectangle((bx, dy - pad * 0.8, bx + bar_w, dy + ds + pad * 0.8),
                               radius=int(ds * 0.32), fill=(255, 255, 255, 46))
        for i, kind in enumerate(dock):
            ix = bx + pad + i * (ds + pad)
            icon(draw, (ix, dy, ds), kind)
        draw.rounded_rectangle((x + w / 2 - 55, y + h - 26, x + w / 2 + 55, y + h - 21), radius=3,
                               fill=(255, 255, 255, 200))


def build(wallpaper, date_text=None):
    canvas = bokeh_bg(wallpaper).convert("RGBA")
    import time
    date_text = date_text or time.strftime("%-m月%-d日")
    ph, gap = 1000, 34
    pw = round(ph * wallpaper.width / wallpaper.height)
    total = pw * 2 + gap
    x0 = (CANVAS[0] - total) // 2
    y0 = (CANVAS[1] - ph) // 2
    phone(canvas, wallpaper, x0, y0, pw, ph, "lock", date_text)
    phone(canvas, wallpaper, x0 + pw + gap, y0, pw, ph, "home", date_text)
    return canvas.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--out", default="mockup-2up.jpg")
    ap.add_argument("--date", default="")
    args = ap.parse_args()

    folder = Path(SITE["paths"]["root"]).expanduser() / "items" / args.id
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    rows = [r for r in meta.get("wallpapers", []) if r.get("file")]
    if not rows:
        raise SystemExit("还没有成片，先跑 gen_wallpaper.py --final")
    wallpaper = Image.open(folder / rows[0]["file"]).convert("RGB")

    img = build(wallpaper, args.date or None)
    out = folder / args.out
    img.save(out, quality=94)

    meta.setdefault("post_images", [])
    if args.out not in meta["post_images"]:
        meta["post_images"].append(args.out)
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK " + str(out))


if __name__ == "__main__":
    main()
