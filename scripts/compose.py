#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""水印 + 出片：把壁纸做成小红书能发的 3:4 图片，中下方压上小红书名字。

  python3 compose.py --id 月落湖心
  python3 compose.py --id 月落湖心 --watermark "你的名字"

产出 post/01.jpg（效果图封面）、post/02.jpg（第一张壁纸）、post/03.jpg…
网盘传的是 wallpaper-NN.jpg 原图（无水印），水印只加在发帖图上，防搬运。
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL = SCRIPT_DIR.parent
SITE = json.loads((SKILL / "config" / "site.json").read_text(encoding="utf-8"))

FONTS = [
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Songti.ttc",
    "/Library/Fonts/Arial Unicode.ttf",
]
CANVAS = (1080, 1440)


def font(size):
    for path in FONTS:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def cover(img, size):
    ratio = max(size[0] / img.width, size[1] / img.height)
    resized = img.resize((round(img.width * ratio), round(img.height * ratio)), Image.LANCZOS)
    left = (resized.width - size[0]) // 2
    top = (resized.height - size[1]) // 2
    return resized.crop((left, top, left + size[0], top + size[1]))


def watermark(img, text, opacity=0.58, y_ratio=0.78, right_limit=None,
              size_ratio=None, min_size=None):
    """中下方居中压一行字，带一点投影，压在浅色和深色底上都能读。"""
    if not text:
        return img
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    wm_cfg = SITE.get("watermark", {})
    ratio = size_ratio if size_ratio is not None else wm_cfg.get("size_ratio", 0.032)
    floor = min_size if min_size is not None else wm_cfg.get("min_size", 26)
    size = max(floor, int(img.width * ratio))
    font_ = font(size)
    # 有 right_limit 时在「左边距 ~ right_limit」之间居中，避开右下角缩略图
    left_mar = int(img.width * 0.06)
    right = right_limit if right_limit else img.width - left_mar
    cx, cy = (left_mar + right) // 2, int(img.height * y_ratio)
    # 字距拉开一点，像版式不像水印
    gap = max(2, size // 12)
    total = sum(draw.textlength(ch, font=font_) for ch in text) + gap * (len(text) - 1)
    x = cx - total / 2
    shadow = int(255 * opacity * 0.22)
    for i, ch in enumerate(text):
        w = draw.textlength(ch, font=font_)
        draw.text((x + 1, cy + 2), ch, font=font_, fill=(0, 0, 0, shadow))
        draw.text((x, cy), ch, font=font_, fill=(255, 255, 255, int(255 * opacity)))
        x += w + gap
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


def fmt_text(text):
    """水印文字套模板：默认 @名字 | 小红书，跟参考账号一个写法。"""
    pattern = SITE["watermark"].get("format") or "{text}"
    return pattern.format(text=text) if text else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--watermark", default=SITE["watermark"].get("text") or SITE["account"].get("name") or "")
    args = ap.parse_args()

    folder = Path(SITE["paths"]["root"]).expanduser() / "items" / args.id
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    # 正常套用 meta 的 file（2k 成片）；只有 1k 的套（没转 2k）用 draft。
    rows = [r for r in meta.get("wallpapers", []) if r.get("file") or r.get("draft")]
    if not rows:
        rows = [{"index": i + 1, "file": f.name}
                for i, f in enumerate(sorted(folder.glob("wallpaper-*.jpg")))]
    if not rows:
        raise SystemExit("还没有成片：先跑 gen_wallpaper.py --draft（或 --final）")
    if not any(r.get("file") for r in rows):
        print("注意：这一套没有 2k 成片，发帖图用 1k 草稿（用户已确认）")

    def src_of(row):
        return row.get("file") or row.get("draft")

    args.watermark = fmt_text(args.watermark)
    if SITE["watermark"].get("enabled") and not args.watermark:
        print("WARN 没有水印文字：先在 config/site.json 填 watermark.text（小红书名字）")

    post = folder / "post"
    if not post.is_dir():
        post.mkdir(parents=True)

    # 决定发哪些图：壁纸原图 + 双机示意图（首页仍是壁纸）
    mock_cfg = SITE.get("mockup") or {}
    mock_path = folder / (mock_cfg.get("file") or "mockup-2up.jpg")

    # 实机图 / 组合图都不再压水印（各自已带账号名或苹果元素），只有纯壁纸压
    is_mock = lambda name: name.startswith("mockup-") or name == mock_path.name
    if meta.get("post_order"):
        # 手动改过发帖顺序（比如把第 4 张提到首图）：照 meta 里的顺序来
        plan = [("mockup" if is_mock(name) else "wallpaper", folder / name)
                for name in meta["post_order"] if (folder / name).exists()]
    else:
        plan = [("wallpaper", folder / src_of(row)) for row in rows]
        if mock_cfg.get("in_post", True) and mock_path.exists():
            pos = int(mock_cfg.get("position", -1))
            if pos < 0:
                plan.append(("mockup", mock_path))   # -1 = 最后一张
            else:
                plan.insert(max(0, min(pos, len(plan))), ("mockup", mock_path))

    made = []
    for i, (kind, path) in enumerate(plan, 1):
        img = Image.open(path).convert("RGB")
        if kind == "wallpaper":
            img = watermark(img, args.watermark, SITE["watermark"].get("opacity", 0.58),
                            SITE["watermark"].get("y", 0.78))
        out = "%02d.jpg" % i
        img.save(post / out, quality=95)
        made.append(out)

    meta["post_images"] = made
    meta["watermark"] = args.watermark
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"post_dir": str(post), "images": made}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
