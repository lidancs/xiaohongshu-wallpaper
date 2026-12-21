#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""商品文案：标题、正文、自动发货内容、上架清单。

尺寸一律写我们实际导出的像素和比例，不套别人的说法。
电脑端不能建商品，所以这里只产出可复制文本；上架后把商品链接回填。

  python3 product.py --id 月落湖心 --price 2.98
  python3 product.py --id 月落湖心 --link https://www.xiaohongshu.com/goods-detail/xxx
"""
import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from catalog import SITE, load, save  # noqa: E402

ORDER = ["phone", "square", "pad_v", "pad_h", "desktop"]


def ratio_text(cfg):
    """比例以配置里的 ratio_label 为准，别用 gcd 算出 215:466 这种怪数。"""
    if cfg.get("ratio_label"):
        return cfg["ratio_label"]
    import math
    g = math.gcd(cfg["size"][0], cfg["size"][1])
    return "%d:%d" % (cfg["size"][0] // g, cfg["size"][1] // g)


def build(item_id, name, line, price, pan, devices, meta_title=""):
    # 商品标题跟笔记标题一致（中文 · 英文），没给英文就退回中文套名
    title = meta_title or name

    rows = []
    for key in ORDER:
        cfg = devices.get(key)
        if not cfg:
            continue
        w, h = cfg["size"]
        rows.append("◆ %s｜%d×%d | %s" % (ratio_text(cfg), w, h, cfg["label"]))

    body = [
        "◆ 一套壁纸，承包你的每一块屏幕。下单即得 %d 种尺寸的高清壁纸，"
        "iPhone、iPad、Apple Watch、Mac 都能用，按屏幕挑对应的那张即可。" % len(rows),
        "",
    ]
    body += rows
    body += [
        "",
        "💗 从手机到平板，再到电脑，让喜欢的画面一路相伴。",
        "",
        "◆ 发货方式：网盘链接，下单后自动发送，永久有效",
        "◆ 虚拟商品，发货后不支持退款，介意的勿拍",
        "◆ 仅限个人设备使用，请勿转售、二次分发、上传素材站或用于商业用途",
    ]

    if pan.get("url"):
        delivery = "网盘：%s\n提取码：%s\n永久有效，请先保存到自己网盘。" % (
            pan["url"], pan.get("code") or "无")
    else:
        delivery = "（还没有网盘链接：先跑 browser.py pan，再把链接填到台账）"

    return {
        "id": item_id,
        "title": title,
        "body": "\n".join(body),
        "delivery": delivery,
        "price": price,
        "checklist": [
            "手机端：店铺 → 商品管理 → 新建商品",
            "标题粘贴 title，正文粘贴 body",
            "类目选「虚拟商品 / 壁纸」，发货方式选「网盘 / 自动发货」",
            "自动发货内容粘贴 delivery（网盘链接 + 提取码）",
            "价格填 %s，库存建议 999" % (price or "按定价"),
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--price", default="")
    ap.add_argument("--link", default="", help="商品链接，创建后回填")
    args = ap.parse_args()

    folder = Path(SITE["paths"]["root"]).expanduser() / "items" / args.id
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    name = meta.get("name") or args.id

    line = (meta.get("line") or "").strip()
    if not line:
        body_lines = [x for x in (meta.get("body") or "").split("\n") if x.strip()]
        line = body_lines[1] if len(body_lines) > 1 else "把喜欢的画面设成屏幕"
    line = line.split("，")[0].rstrip("。")

    catalog = load()
    it = catalog["items"].get(args.id, {})
    pan = it.get("pan") or {}
    price = args.price or (it.get("product") or {}).get("price") or SITE.get("product", {}).get("price") or ""

    data = build(args.id, name, line, price, pan, SITE.get("devices", {}),
                 meta.get("title") or name)

    if args.link:
        data["link"] = args.link
        entry = catalog["items"].setdefault(args.id, {"id": args.id, "status": "draft",
                                                      "dm": {"sent": [], "pending": []}})
        entry["product"] = {"title": data["title"], "price": price, "link": args.link}
        save(catalog)
    elif it.get("product", {}).get("link"):
        data["link"] = it["product"]["link"]

    (folder / "product.txt").write_text(
        "\n".join(["[标题]", data["title"], "", "[正文]", data["body"], "",
                   "[自动发货内容]", data["delivery"], "",
                   "[上架清单]"] + ["- " + x for x in data["checklist"]] +
                  ["", "[商品链接] " + (data.get("link") or "（手机端创建后回填）")]),
        encoding="utf-8")

    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
