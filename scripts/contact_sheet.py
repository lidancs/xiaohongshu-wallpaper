#!/usr/bin/env python3
"""把一套里的多张 1k 草稿拼成一张带序号的 contact sheet，挑稿时一次看完。

替代逐张 ViewImage：4-5 张图合成一张看，省掉 3-4 次多模态图片编码。
只做缩略拼图，不改动原图；输出 JPG 到 items/<套名>/contact-sheet.jpg。
"""
import argparse
import json
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# 数据根从运行时配置读（多账号：account.py use <key> 切换后自动指向该账号的目录）
SITE = json.loads((Path(__file__).resolve().parent.parent / "config" / "site.json").read_text(encoding="utf-8"))
ROOT = Path(SITE["paths"]["root"]).expanduser()
FONT_PATH = "/System/Library/Fonts/STHeiti Medium.ttc"
TILE_W = 320          # 每格缩略图宽度
LABEL_H = 34          # 序号条高度
GAP = 12
PAD = 16
MAX_COLS = 4          # 最多几列，超过就换行


def font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except Exception:
        return ImageFont.load_default()


def natural_key(p):
    nums = re.findall(r"\d+", p.name)
    return (int(nums[-1]) if nums else 0, p.name)


def collect(item_dir, src):
    """src=all 收 draft-*.jpg；src=post 收 post/NN.jpg；也可传逗号分隔的明确文件。"""
    if src == "draft":
        files = sorted(item_dir.glob("draft-*.jpg"), key=natural_key)
        files = [f for f in files if "-v" not in f.stem]  # 排除挑稿版本
    elif src == "post":
        files = sorted((item_dir / "post").glob("*.jpg"), key=natural_key)
    else:  # 逗号分隔的绝对路径，或临时探索目录（自动收里面的图片）
        files = []
        for x in src.split(","):
            p = Path(x.strip()).expanduser()
            if p.is_dir():
                files += sorted([q for q in p.iterdir()
                                 if q.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")],
                                key=natural_key)
            elif p.exists():
                files.append(p)
    return [f for f in files if f.is_file()]


def build(item_id, src, cols, out):
    item_dir = ROOT / "items" / item_id
    files = collect(item_dir, src)
    if not files:
        raise SystemExit(f"没有找到图片：{item_id} / {src}")

    if cols <= 0:
        cols = min(MAX_COLS, len(files)) if len(files) <= 4 else math.ceil(len(files) / 2)
    rows = math.ceil(len(files) / cols)

    # 先量出每格缩放后的统一高度（按第一张比例，取各图最大高度对齐）
    opened = []
    for f in files:
        im = Image.open(f).convert("RGB")
        h = round(TILE_W * im.height / im.width)
        opened.append((f, im, h))
    tile_h = max(h for _, _, h in opened)

    W = PAD * 2 + cols * TILE_W + (cols - 1) * GAP
    H = PAD * 2 + rows * (tile_h + LABEL_H) + (rows - 1) * GAP
    canvas = Image.new("RGB", (W, H), (245, 245, 245))
    d = ImageDraw.Draw(canvas)
    fnt = font(22)
    small = font(15)

    for i, (f, im, h) in enumerate(opened):
        r, c = divmod(i, cols)
        x = PAD + c * (TILE_W + GAP)
        y = PAD + r * (tile_h + LABEL_H + GAP)
        thumb = im.resize((TILE_W, h), Image.LANCZOS)
        # 垂直居中放进统一格子
        canvas.paste(thumb, (x, y + (tile_h - h) // 2))
        d.rectangle([x, y + tile_h, x + TILE_W, y + tile_h + LABEL_H], fill=(32, 32, 32))
        label = f"{i + 1:02d}"
        d.text((x + 8, y + tile_h + 5), label, font=fnt, fill=(255, 255, 255))
        d.text((x + 46, y + tile_h + 8), f.name, font=small, fill=(200, 200, 200))

    out = Path(out) if out else item_dir / "contact-sheet.jpg"
    if not out.parent.is_dir():
        out.parent.mkdir(parents=True)
    canvas.save(out, "JPEG", quality=88)
    print(f"SHEET {out}  {len(files)} 张 → {cols}列×{rows}行  {W}×{H}")
    for i, (f, _, _) in enumerate(opened):
        print(f"  {i + 1:02d}  {f.name}")
    return out


def main():
    ap = argparse.ArgumentParser(description="多张草稿拼成一张带序号的 contact sheet")
    ap.add_argument("--id", help="套名（= items 下的目录名）")
    ap.add_argument("--src", default="draft", help="draft / post / 逗号分隔的绝对路径 / 临时目录")
    ap.add_argument("--cols", type=int, default=0, help="列数，0=自动")
    ap.add_argument("--out", help="输出路径，默认 items/<套名>/contact-sheet.jpg")
    a = ap.parse_args()
    if not a.id and not (a.src and (a.src.startswith("/") or "," in a.src)):
        raise SystemExit("需要 --id，或 --src 传绝对路径（单张/逗号分隔多张/临时目录）")
    build(a.id or "sheet", a.src, a.cols, a.out)


if __name__ == "__main__":
    main()
