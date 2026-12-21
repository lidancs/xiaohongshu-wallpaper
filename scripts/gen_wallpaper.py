#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生图：先 1k 出稿给你看，确认后再拿稿子当参考图转 2k。

  # 1k 草稿
  python3 gen_wallpaper.py --id 月落湖心 --index 1 --desc "雾里的山谷" --preset soft --draft
  # 确认后转 2k
  python3 gen_wallpaper.py --id 月落湖心 --index 1 --final

一套多张就换 --index 2、3，各自独立确认。
1k 只用来确认，不进网盘；转 2k 的那张才是原图。
"""
import argparse
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageFilter

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from promptcraft import build as build_prompt, brief as brief_prompt  # noqa: E402

BROWSER = SCRIPT_DIR / "browser.py"

SKILL = SCRIPT_DIR.parent
SITE = json.loads((SKILL / "config" / "site.json").read_text(encoding="utf-8"))
CST = timezone(timedelta(hours=8))


def root():
    return Path(SITE["paths"]["root"]).expanduser()


def item_dir(item_id):
    path = root() / "items" / item_id
    if not path.is_dir():
        path.mkdir(parents=True)
    return path


def load_meta(folder):
    path = folder / "meta.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_meta(folder, meta):
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def slot(meta, index):
    for row in meta.setdefault("wallpapers", []):
        if row["index"] == index:
            return row
    row = {"index": index}
    meta["wallpapers"].append(row)
    meta["wallpapers"].sort(key=lambda x: x["index"])
    return row



def run_web(prompt, out, resolution, ref=None, ratio="9:16", dry_run=False, space=None):
    """走 omnidoc 网页端出图（不是 API）。"""
    import subprocess
    import tempfile
    # 传输用的提示词放临时目录；成品的那份由 prompt_store 写到 wallpaper-NN.prompt.txt
    prompt_file = Path(tempfile.gettempdir()) / ("omnidoc-" + Path(str(out)).stem + ".txt")
    prompt_file.write_text(prompt, encoding="utf-8")
    cmd = [sys.executable, str(BROWSER), "gen", "--prompt-file", str(prompt_file),
           "--out", str(out), "--resolution", resolution, "--ratio", ratio]
    if ref:
        cmd += ["--ref", str(ref)]
    if dry_run:
        cmd += ["--dry-run"]
    if space:
        cmd += ["--space", space]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    try:
        from PIL import Image as _Image
        if Path(out).exists() and str(out).lower().endswith((".jpg", ".jpeg")):
            with _Image.open(out) as im:
                if im.format != "JPEG":
                    im.convert("RGB").save(out, "JPEG", quality=95)
    except Exception:
        pass
    text = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        print(text[-1500:])
        raise SystemExit("网页生图失败")
    tail = text.rsplit("RESULT ", 1)[-1].strip()
    start = tail.find("{")
    if start >= 0:
        try:
            return json.JSONDecoder().raw_decode(tail[start:])[0]
        except json.JSONDecodeError:
            pass
    return {"status": "unknown"}


def fit_wallpaper(src, width=None, height=None, mode="pad"):
    """把 9:16 补成 9:19.5。

    pad：上下镜像+模糊补齐，保住构图（风景/天空/氛围图）。
    crop：居中裁两侧（纯色/渐变/纹理图）。
    """
    width = width or SITE["image"]["width"]
    height = height or SITE["image"]["height"]
    img = Image.open(src).convert("RGB")

    if mode == "crop":
        ratio = max(width / img.width, height / img.height)
        resized = img.resize((round(img.width * ratio), round(img.height * ratio)), Image.LANCZOS)
        left = (resized.width - width) // 2
        top = (resized.height - height) // 2
        return resized.crop((left, top, left + width, top + height))

    img = img.resize((width, max(1, round(img.height * width / img.width))), Image.LANCZOS)
    if img.height >= height:
        top = (img.height - height) // 2
        return img.crop((0, top, width, top + height))

    canvas = Image.new("RGB", (width, height))
    top_pad = (height - img.height) // 2
    bottom_pad = height - img.height - top_pad

    def strip(pad, top_side):
        if pad <= 0:
            return None
        h = min(img.height, max(pad, 80))
        box = (0, 0, width, h) if top_side else (0, img.height - h, width, img.height)
        piece = img.crop(box).transpose(Image.FLIP_TOP_BOTTOM)
        piece = piece.resize((width, pad), Image.LANCZOS)
        return piece.filter(ImageFilter.GaussianBlur(radius=max(6, pad // 12)))

    canvas.paste(img, (0, top_pad))
    if top_pad > 0:
        canvas.paste(strip(top_pad, True), (0, 0))
    if bottom_pad > 0:
        canvas.paste(strip(bottom_pad, False), (0, top_pad + img.height))

    seam = 48
    if top_pad > seam:
        canvas.paste(canvas.crop((0, top_pad, width, top_pad + seam))
                     .filter(ImageFilter.GaussianBlur(radius=10)), (0, top_pad))
    if bottom_pad > seam:
        y = top_pad + img.height - seam
        canvas.paste(canvas.crop((0, y, width, y + seam))
                     .filter(ImageFilter.GaussianBlur(radius=10)), (0, y))
    return canvas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--index", type=int, default=1, help="一套里的第几张，从 1 开始")
    ap.add_argument("--desc", help="一句话画面描述（--draft 必填）")
    ap.add_argument("--preset", default=SITE["style"]["preset"])
    ap.add_argument("--extra", default="")
    ap.add_argument("--device", default="phone",
                    choices=["phone", "pad_v", "pad_h", "desktop", "square", "all"])
    ap.add_argument("--variants", type=int, default=1, help="同类型一次出几张供挑选（只用于 --draft）")
    ap.add_argument("--space", default="", help="ego 任务空间名；旧空间卡住时换个新名字")
    ap.add_argument("--pick", default="", help="从变体里挑一张，如 --pick v2")
    ap.add_argument("--mode", default="crop", choices=["pad", "crop"],
                    help="crop=裁两侧（无补边，默认）；pad=上下补模糊，适合风景")
    ap.add_argument("--draft", action="store_true", help="出 1k 草稿")
    ap.add_argument("--brief", action="store_true",
                    help="短提示词：只写主体+风格，构图细节交给模型；颜色靠 --desc 自己写")
    ap.add_argument("--final", action="store_true", help="用草稿当参考图转 2k")
    ap.add_argument("--force", action="store_true", help="2k 成片已存在时仍然重做（默认跳过，省钱）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not (args.draft or args.final):
        raise SystemExit("要么 --draft（1k 草稿），要么 --final（转 2k）")

    device = SITE.get("devices", {}).get(args.device, {})
    ratio = device.get("ratio", "9:16")
    target = device.get("size", [SITE["image"]["width"], SITE["image"]["height"]])

    VARIATIONS = [
        "",
        "构图略微向左偏一点，主体更靠边，右边多留空。",
        "光线更暖一些，云和雾少一点，画面更干净。",
        "把地平线压低，天空占得更多，安静感更强。",
        "换成更近的视角，细节多一点，仍保持留白。",
    ]

    folder = item_dir(args.id)
    meta = load_meta(folder)
    meta.setdefault("id", args.id)
    row = slot(meta, args.index)
    tag = "%02d" % args.index

    if args.pick:
        n = args.pick.lstrip("v")
        src = folder / ("draft-%s-v%s.jpg" % (tag, n))
        if not src.exists():
            raise SystemExit("没有这个变体：%s" % src.name)
        dst = folder / ("draft-%s.jpg" % tag)
        shutil.copy2(src, dst)
        row["draft"] = dst.name
        row["picked"] = "v" + n
        save_meta(folder, meta)
        print("PICKED " + str(dst))
        return

    if args.draft:
        if not args.desc:
            raise SystemExit("--draft 需要 --desc")
        prompt = brief_prompt(args.desc, args.extra) if args.brief else build_prompt(args.desc, args.preset, args.extra)
        print(json.dumps({"id": args.id, "index": args.index, "resolution": "1k",
                          "variants": args.variants, "chars": len(prompt), "prompt": prompt},
                         ensure_ascii=False, indent=2))
        if args.dry_run:
            return

        variants = []
        for k in range(1, max(1, args.variants) + 1):
            extra = VARIATIONS[(k - 1) % len(VARIATIONS)]
            p_k = prompt if not extra else prompt.rstrip("。") + "。" + extra
            out = folder / ("draft-%s-v%d.jpg" % (tag, k))
            gen = run_web(p_k, out, SITE["image"]["draft_resolution"], ratio=ratio, space=args.space)
            if gen.get("status") != "saved":
                raise SystemExit("变体 %d 没下载成功：%s" % (k, gen))
            variants.append({"k": k, "file": out.name, "extra": extra})
            print("VARIANT v%d %s" % (k, out.name))

        # 默认先把 v1 当草稿，用户 --pick vN 再换
        shutil.copy2(folder / variants[0]["file"], folder / ("draft-%s.jpg" % tag))
        row.update({"index": args.index, "desc": args.desc, "preset": args.preset, "prompt": prompt,
                    "draft": "draft-%s.jpg" % tag, "variants": variants, "picked": "v1",
                    "draft_at": datetime.now(CST).isoformat(timespec="seconds"), "draft_via": "web"})
        save_meta(folder, meta)
        print("DRAFT " + str(folder / row["draft"]))
        return

    if not row.get("draft"):
        raise SystemExit("还没有 1k 草稿，先跑 --draft")
    if not (folder / row["draft"]).exists():
        raise SystemExit("草稿文件不见了：%s" % row["draft"])
    if args.dry_run:
        print(json.dumps({"id": args.id, "index": args.index, "ref": row["draft"],
                          "device": args.device,
                          "resolution": SITE["image"]["final_resolution"]}, ensure_ascii=False))
        return

    devices = list(SITE.get("devices", {}).keys()) if args.device == "all" else [args.device]
    # 一次任务只准带一张参考图：gen_web.mjs 每次会重开页面并校验 ref 数量
    base_prompt = "严格保持参考图的内容、构图、比例和颜色完全不变，只提升清晰度与细节，不要重画，不要新增或删减元素。"
    saved = {}
    for dev in devices:
        dev_cfg = SITE.get("devices", {}).get(dev, {})
        dev_ratio = dev_cfg.get("ratio", "9:16")
        dev_size = dev_cfg.get("size", [SITE["image"]["width"], SITE["image"]["height"]])
        out = folder / (("wallpaper-%s.jpg" % tag) if dev == "phone"
                        else ("wallpaper-%s-%s.jpg" % (dev, tag)))
        if out.exists() and out.stat().st_size > 1024 and not args.force:
            saved[dev] = out.name
            print("SKIP %s 已存在，不重复生成（要重做加 --force）" % out.name)
            continue

        raw = folder / ("final-%s-%s.png" % (dev, tag))
        gen = run_web(base_prompt, raw, SITE["image"]["final_resolution"],
                      ref=str(folder / row["draft"]), ratio=dev_ratio, space=args.space)
        if gen.get("status") != "saved":
            raise SystemExit("%s 成片没下载成功：%s" % (dev, gen))
        raw = Path(gen.get("out") or raw)   # 网页可能存成 .jpg，按实际路径走
        out = folder / (("wallpaper-%s.jpg" % tag) if dev == "phone"
                        else ("wallpaper-%s-%s.jpg" % (dev, tag)))
        fit_wallpaper(raw, width=dev_size[0], height=dev_size[1], mode="crop" if dev != "phone" else args.mode) \
            .save(out, quality=95)
        with Image.open(out) as check:
            if check.size != (dev_size[0], dev_size[1]):
                raise SystemExit("%s 尺寸不对：%s" % (dev, check.size))
        saved[dev] = out.name
        print("FINAL %s %s" % (dev, out.name))

    row.update({"files": saved, "raw": "final-phone-%s.png" % tag,
                "final_at": datetime.now(CST).isoformat(timespec="seconds"),
                "final_via": "web", "mode": args.mode,
                "size": SITE.get("devices", {}).get(devices[0], {}).get("size")})
    if saved.get("phone"):
        row["file"] = saved["phone"]
    # 一套一份提示词 TXT（最初生成指令），落镜像目录，不传网盘
    from prompt_store import save as save_prompt
    try:
        print("PROMPT " + Path(save_prompt(folder, meta=meta)["path"]).name)
    except SystemExit as exc:   # 钱已经花了，提示词写不出来也别把成片丢了
        print("WARN 提示词没写（%s）：用 prompt_store.py 补" % exc)
    save_meta(folder, meta)


if __name__ == "__main__":
    main()
