#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把壁纸套进一台 iPhone，生成 3:4 的锁屏效果图（1080×1440）。

不调 AI：AI 出的手机 mockup 边框经常歪、灵动岛位置不对，一看就假。
这里用 PIL 画边框和锁屏元素，稳定、可批量、零成本。
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL = SCRIPT_DIR.parent
SITE = json.loads((SKILL / "config" / "site.json").read_text(encoding="utf-8"))

FONT_CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Songti.ttc",
    "/System/Library/Fonts/Supplemental/Songti.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]

CANVAS = (1080, 1440)
PHONE_H = 1158
BODY = (16, 16, 18)


def font(size, index=0):
    for path in FONT_CANDIDATES:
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


def background(wallpaper):
    bg = cover(wallpaper, CANVAS).filter(ImageFilter.GaussianBlur(radius=42))
    bg = bg.point(lambda v: int(v * 0.58))
    vignette = Image.new("L", CANVAS, 0)
    draw = ImageDraw.Draw(vignette)
    draw.ellipse((-320, -420, CANVAS[0] + 320, CANVAS[1] + 420), fill=70)
    vignette = vignette.filter(ImageFilter.GaussianBlur(radius=180))
    dark = Image.new("RGB", CANVAS, (0, 0, 0))
    bg = Image.composite(bg, dark, vignette.point(lambda v: 255 - v))
    return bg


def rounded_mask(size, radius):
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius=radius, fill=255)
    return mask


def build(wallpaper, name="", show_name=True):
    phone_w = round(PHONE_H * wallpaper.width / wallpaper.height)
    screen_w = phone_w - 20
    screen_h = PHONE_H - 20

    canvas = background(wallpaper)
    draw = ImageDraw.Draw(canvas, "RGBA")

    x0 = (CANVAS[0] - phone_w) // 2
    y0 = (CANVAS[1] - PHONE_H) // 2

    # 机身 + 一圈极淡的边光，避免黑边糊在背景里
    shadow = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (x0 - 6, y0 - 6, x0 + phone_w + 6, y0 + PHONE_H + 6), radius=76, fill=(0, 0, 0, 150))
    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), shadow.filter(
        ImageFilter.GaussianBlur(26))).convert("RGB"), (0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")

    draw.rounded_rectangle((x0, y0, x0 + phone_w, y0 + PHONE_H), radius=70, fill=BODY,
                           outline=(90, 90, 96, 90), width=2)
    for side in (-1, 1):
        bx = x0 - 4 if side < 0 else x0 + phone_w + 4
        draw.rounded_rectangle((bx, y0 + 230, bx + 4, y0 + 320), radius=2, fill=(70, 70, 76))
        draw.rounded_rectangle((bx, y0 + 350, bx + 4, y0 + 470), radius=2, fill=(70, 70, 76))

    # 屏幕：壁纸按 cover 铺满，锁屏就是这张图
    screen = cover(wallpaper, (screen_w, screen_h))
    mask = rounded_mask((screen_w, screen_h), 56)
    canvas.paste(screen, (x0 + 10, y0 + 10), mask)

    # 锁屏上半部压暗一点，文字才读得出来
    shade = Image.new("RGBA", (screen_w, screen_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for i in range(150):
        alpha = int(70 * (1 - i / 150))
        sd.rectangle((0, i, screen_w, i + 1), fill=(0, 0, 0, alpha))
    canvas.paste(Image.alpha_composite(
        canvas.crop((x0 + 10, y0 + 10, x0 + 10 + screen_w, y0 + 10 + screen_h)).convert("RGBA"),
        shade).convert("RGB"), (x0 + 10, y0 + 10), mask)

    draw = ImageDraw.Draw(canvas, "RGBA")
    cx = x0 + phone_w // 2

    # 灵动岛
    island_w, island_h = 112, 32
    draw.rounded_rectangle((cx - island_w // 2, y0 + 26, cx + island_w // 2, y0 + 26 + island_h),
                           radius=16, fill=(0, 0, 0))

    # 锁屏时间与日期
    date_font = font(27)
    time_font = font(104, index=1)
    date_text = "12月5日 星期五"
    draw.text((cx, y0 + 300), date_text, font=date_font, fill=(255, 255, 255, 210), anchor="mm")
    draw.text((cx, y0 + 385), "9:41", font=time_font, fill=(255, 255, 255, 240), anchor="mm")

    # 底部手电/相机
    for bx in (x0 + 92, x0 + phone_w - 92):
        draw.ellipse((bx - 31, y0 + PHONE_H - 118, bx + 31, y0 + PHONE_H - 56),
                     fill=(255, 255, 255, 46))
        draw.ellipse((bx - 12, y0 + PHONE_H - 99, bx + 12, y0 + PHONE_H - 75),
                     outline=(255, 255, 255, 190), width=3)
    draw.rounded_rectangle((cx - 62, y0 + PHONE_H - 26, cx + 62, y0 + PHONE_H - 21),
                           radius=3, fill=(255, 255, 255, 190))

    # 角标名字（可选）
    if show_name and name:
        tag = font(30)
        tw = draw.textlength(name, font=tag)
        draw.rounded_rectangle((cx - tw / 2 - 22, CANVAS[1] - 92, cx + tw / 2 + 22, CANVAS[1] - 36),
                               radius=28, fill=(0, 0, 0, 92))
        draw.text((cx, CANVAS[1] - 64), name, font=tag, fill=(255, 255, 255, 232), anchor="mm")
    return canvas



def build_sheet(wallpaper, name=""):
    """截图风：浅底上放一块手机屏幕截图，右下角小缩略图，底部 Design By。

    参考「南瓜春饼」「芋圆壁纸」那种做法：不像渲染图，像有人真的在手机上截了图。
    """
    W, H = CANVAS
    canvas = Image.new("RGB", (W, H), (246, 244, 241))
    draw = ImageDraw.Draw(canvas, "RGBA")

    # 屏幕区域
    sw, sh = 960, 1010
    sx, sy = (W - sw) // 2, 56
    shot = cover(wallpaper, (sw, sh))
    mask = rounded_mask((sw, sh), 30)
    canvas.paste(shot, (sx, sy), mask)
    draw.rounded_rectangle((sx, sy, sx + sw, sy + sh), radius=30,
                           outline=(0, 0, 0, 26), width=2)

    # 状态栏
    bar = font(30)
    draw.text((sx + 34, sy + 26), "13:14", font=bar, fill=(255, 255, 255, 235))
    for i, wdt in enumerate((6, 10, 14, 18)):
        draw.rounded_rectangle((sx + sw - 150 + i * 22, sy + 40 - wdt, sx + sw - 144 + i * 22, sy + 44),
                               radius=2, fill=(255, 255, 255, 230))
    draw.rounded_rectangle((sx + sw - 66, sy + 26, sx + sw - 30, sy + 44), radius=4,
                           outline=(255, 255, 255, 230), width=2)
    draw.rounded_rectangle((sx + sw - 64, sy + 28, sx + sw - 38, sy + 42), radius=2,
                           fill=(255, 255, 255, 230))

    # 右下角小缩略图
    tw, th = 210, 250
    tx, ty = sx + sw - tw - 34, sy + sh - th - 40
    thumb = cover(wallpaper, (tw, th))
    shadow = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((tx - 4, ty - 2, tx + tw + 4, ty + th + 8),
                                             radius=22, fill=(0, 0, 0, 70))
    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"),
                                       shadow.filter(ImageFilter.GaussianBlur(8))).convert("RGB"), (0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")
    canvas.paste(thumb, (tx, ty), rounded_mask((tw, th), 18))
    draw.rounded_rectangle((tx, ty, tx + tw, ty + th), radius=18, outline=(255, 255, 255, 200), width=3)

    # Design By
    if name:
        by = font(34)
        text = "Design By " + name
        tw2 = draw.textlength(text, font=by)
        draw.text((sx + sw - tw2, sy + sh + 34), text, font=by, fill=(60, 56, 52, 220))

    # 底部一条浅色「相册」暗示，别太抢
    dy = sy + sh + 92
    draw.rounded_rectangle((sx, dy, sx + sw, dy + 150), radius=22, fill=(233, 231, 227, 255))
    draw.text((sx + 26, dy + 22), "今天", font=font(34), fill=(90, 86, 82, 235))
    draw.rounded_rectangle((sx + 140, dy + 18, sx + 200, dy + 78), radius=12, fill=(214, 212, 208, 255))
    draw.rounded_rectangle((sx + 152, dy + 34, sx + 188, dy + 56), radius=6, fill=(150, 148, 146, 255))
    draw.ellipse((sx + 160, dy + 40, sx + 172, dy + 52), fill=(190, 188, 186, 255))
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--index", type=int, default=1, help="一套里的第几张")
    ap.add_argument("--name", default="", help="角标上的壁纸名，留空则不显示")
    ap.add_argument("--out", default="")
    ap.add_argument("--style", default=SITE.get("mockup", {}).get("style", "sheet"),
                    choices=["bezel", "sheet"],
                    help="bezel=手机边框效果图；sheet=截图风（参考壁纸号常见做法）")
    args = ap.parse_args()

    folder = Path(SITE["paths"]["root"]).expanduser() / "items" / args.id
    wallpaper = folder / ("wallpaper-%02d.jpg" % args.index)
    if not wallpaper.exists():
        raise SystemExit("还没有这张壁纸：%s（先跑 gen_wallpaper.py --final）" % wallpaper)

    src = Image.open(wallpaper).convert("RGB")
    img = build_sheet(src, args.name) if args.style == "sheet" else build(src, args.name)
    out = folder / (args.out or ("mockup.jpg" if args.index == 1 else "mockup-%02d.jpg" % args.index))
    img.save(out, quality=93)

    meta_path = folder / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {"id": args.id}
    meta.setdefault("files", {})["mockup"] = out.name
    meta["mockup_style"] = args.style
    if args.name:
        meta["name"] = args.name
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK " + str(out))


if __name__ == "__main__":
    main()
