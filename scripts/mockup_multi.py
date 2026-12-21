#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多设备组合示意图：MacBook + iPad + iPhone + Apple Watch，同一张壁纸。

一个帖子只放这一张，放第 2 张图。

  python3 mockup_multi.py --id 月落湖心
"""
import argparse
import json
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = Path(__file__).resolve().parent
SITE = json.loads((SCRIPT_DIR.parent / "config" / "site.json").read_text(encoding="utf-8"))

FONTS_CJK = ["/System/Library/Fonts/Hiragino Sans GB.ttc",
             "/System/Library/Fonts/Songti.ttc"]
FONTS_LATIN = ["/System/Library/Fonts/Helvetica.ttc",
               "/System/Library/Fonts/Avenir Next.ttc"]

CANVAS = (1080, 1440)
BG_TOP, BG_BOTTOM = (243, 236, 229), (226, 216, 208)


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


def rounded_mask(size, radius):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return mask


def gradient(size, top, bottom):
    img = Image.new("RGB", size, top)
    draw = ImageDraw.Draw(img)
    for y in range(size[1]):
        t = y / max(1, size[1] - 1)
        draw.line((0, y, size[0], y), fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return img


def lock_face(wallpaper, size, radius, clock="09:41", date_text="", island=False, indicator=False):
    """一台设备的锁屏画面。"""
    w, h = size
    screen = cover(wallpaper, (w, h))
    # 顶部压一点暗，时间才读得出来
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for i in range(int(h * 0.28)):
        sd.line((0, i, w, i), fill=(0, 0, 0, int(46 * (1 - i / (h * 0.28)))))
    screen = Image.alpha_composite(screen.convert("RGBA"), shade).convert("RGB")

    draw = ImageDraw.Draw(screen, "RGBA")
    cx = w // 2
    base = min(w, h)
    f_date = font(max(9, int(base * 0.05)))
    f_time = font(max(18, int(base * 0.22)), latin=True)
    if date_text:
        draw.text((cx, h * 0.17), date_text, font=f_date, fill=(255, 255, 255, 215), anchor="mm")
    draw.text((cx, h * 0.27), clock, font=f_time, fill=(255, 255, 255, 238), anchor="mm")

    if island:
        draw.rounded_rectangle((cx - w * 0.16, h * 0.018, cx + w * 0.16, h * 0.052),
                               radius=int(h * 0.017), fill=(0, 0, 0))
    if indicator:
        draw.rounded_rectangle((cx - w * 0.16, h - h * 0.028, cx + w * 0.16, h - h * 0.022),
                               radius=3, fill=(255, 255, 255, 200))
    return screen, rounded_mask((w, h), radius)


def place(canvas, wallpaper, box, radius, bezel=8, device="phone", clock="09:41", date_text=""):
    x, y, w, h = box
    draw = ImageDraw.Draw(canvas, "RGBA")
    # 机身边框
    draw.rounded_rectangle((x, y, x + w, y + h), radius=radius, fill=(24, 24, 26))
    sx, sy, sw, sh = x + bezel, y + bezel, w - bezel * 2, h - bezel * 2
    screen, mask = lock_face(wallpaper, (sw, sh), max(6, radius - bezel),
                             clock=clock, date_text=date_text,
                             island=(device == "phone"), indicator=(device == "phone"))
    canvas.paste(screen, (sx, sy), mask)
    return canvas


def macbook(canvas, wallpaper, x, y, w, h, clock="09:41"):
    """笔记本：屏幕 + 一条底座。"""
    draw = ImageDraw.Draw(canvas, "RGBA")
    bezel = 10
    draw.rounded_rectangle((x, y, x + w, y + h), radius=10, fill=(28, 28, 30))
    screen, mask = lock_face(wallpaper, (w - bezel * 2, h - bezel * 2), 6, clock=clock)
    canvas.paste(screen, (x + bezel, y + bezel), mask)

    base_h = 16
    by = y + h
    draw.rounded_rectangle((x - 34, by, x + w + 34, by + base_h), radius=8, fill=(214, 214, 218))
    draw.rounded_rectangle((x + w / 2 - 42, by, x + w / 2 + 42, by + 5), radius=3, fill=(178, 178, 184))
    draw.rounded_rectangle((x - 34, by + base_h - 4, x + w + 34, by + base_h),
                           radius=3, fill=(198, 198, 204))
    return canvas


def watch(canvas, wallpaper, x, y, w, h, clock="09:41"):
    draw = ImageDraw.Draw(canvas, "RGBA")
    # 表带
    draw.rounded_rectangle((x + w * 0.18, y - h * 0.16, x + w * 0.82, y + h * 1.16),
                           radius=int(w * 0.28), fill=(226, 226, 230))
    draw.rounded_rectangle((x, y, x + w, y + h), radius=int(w * 0.28), fill=(18, 18, 20))
    bezel = 5
    screen, mask = lock_face(wallpaper, (w - bezel * 2, h - bezel * 2),
                             int(w * 0.24), clock=clock, date_text="")
    canvas.paste(screen, (x + bezel, y + bezel), mask)
    draw.rounded_rectangle((x + w - 2, y + h * 0.28, x + w + 4, y + h * 0.46),
                           radius=3, fill=(160, 160, 166))
    return canvas


def build(wallpaper, handle="", footer="多设备组合", clock="09:41"):
    canvas = gradient(CANVAS, BG_TOP, BG_BOTTOM).convert("RGBA")
    date_text = time.strftime("%-m月%-d日")
    draw = ImageDraw.Draw(canvas, "RGBA")

    # 顶部账号
    if handle:
        draw.text((CANVAS[0] / 2, 96), "@" + handle, font=font(30), fill=(255, 255, 255, 235), anchor="mm")

    # MacBook（上）
    mac_w, mac_h = 660, 420
    macbook(canvas, wallpaper, (CANVAS[0] - mac_w) // 2, 300, mac_w, mac_h, clock=clock)

    # iPad（左下）
    ip_w, ip_h = 290, 396
    place(canvas, wallpaper, (92, 800, ip_w, ip_h), 24, bezel=9, device="pad", clock=clock, date_text=date_text)

    # iPhone（中右）
    ph_w, ph_h = 208, 428
    place(canvas, wallpaper, (470, 842, ph_w, ph_h), 34, bezel=8, device="phone", clock=clock)

    # Watch（右下）
    place(canvas, wallpaper, (812, 900, 142, 168), 40, bezel=6, device="watch", clock="09:41")

    if footer:
        draw.text((CANVAS[0] / 2, 1356), footer, font=font(34), fill=(255, 255, 255, 220), anchor="mm")
    return canvas.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--out", default="mockup-multi.jpg")
    ap.add_argument("--clock", default="09:41")
    args = ap.parse_args()

    folder = Path(SITE["paths"]["root"]).expanduser() / "items" / args.id
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    rows = [r for r in meta.get("wallpapers", []) if r.get("file")]
    if not rows:
        files = sorted(folder.glob("wallpaper-*.jpg"))
        if not files:
            raise SystemExit("还没有成片，先跑 gen_wallpaper.py --final")
        src = files[0]
    else:
        src = folder / rows[0]["file"]

    handle = SITE["watermark"].get("text") or SITE["account"].get("name") or ""
    img = build(Image.open(src).convert("RGB"), handle=handle, clock=args.clock)
    out = folder / args.out
    img.save(out, quality=94)

    meta.setdefault("post_images", [])
    if args.out not in meta["post_images"]:
        meta["post_images"].append(args.out)
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK " + str(out))


if __name__ == "__main__":
    main()
