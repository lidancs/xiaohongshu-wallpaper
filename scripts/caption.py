#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""标题、正文、置顶评论、话题 + 合规扫描。

正文只讲画面和规格：不写免费、不写私信、不写网盘、不写价格。
"""

import argparse
import json
import random
from pathlib import Path

from compliance import scan

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL = SCRIPT_DIR.parent
SITE = json.loads((SKILL / "config" / "site.json").read_text(encoding="utf-8"))

HOOKS = {
    "film": ["像随手拍的一帧", "把那天下午存下来", "光线刚好落在上面"],
    "soft": ["雾散之前", "清晨还没醒", "很轻的一组"],
    "night": ["夜里的一点光", "城市睡着以后", "关灯之前"],
    "ink": ["留白处最静", "像没画完", "一笔就够了"],
    "minimal": ["只有颜色和形状", "克制一点", "什么都少一点"],
    "warm": ["午后的三分钟", "屋里很静", "蜂蜜色的下午"],
    "dream": ["月亮还没走", "像一场没醒的梦", "夜刚好亮着"],
}

LINES = [
    "雾还没散，山谷先把声音收走了。",
    "海在最安静的那一段，只留下一道亮。",
    "傍晚把颜色调得很低，像谁轻轻叹了口气。",
    "光落在桌上，时间就慢下来了。",
    "远处的灯亮了一盏，夜就有了边。",
    "风经过的时候，什么都没有惊动。",
    "天空空着，刚好够放一颗心。",
    "雪停之后，世界只剩下呼吸声。",
]

def pick_tags(item_id, limit=8):
    pools = SITE["tags"]
    rng = random.Random(item_id)
    # 固定打底：iPhone 词（搜「iphone 壁纸」的人多）+ 3D 景深词（活跃搜索词，高赞帖标题常带）
    tags = ["手机壁纸", "壁纸", "iPhone壁纸", "3D景深壁纸"]
    for key in ("content", "crowd", "scene"):
        pool = [t for t in pools.get(key, []) if t not in tags]
        rng.shuffle(pool)
        tags.extend(pool[: max(1, limit // 3)])
    out = []
    for tag in tags:
        if tag not in out:
            out.append(tag)
    return out[:limit]


def build(item_id, name, line, preset, names=None, tags=None, en="", skip_multidevice=False, poems=None):
    """标题就是套名本身：网盘文件夹、笔记标题、商品标题三处一致。"""
    rng = random.Random(item_id)
    line = line or rng.choice(LINES)

    parts = [name, line, ""]
    # 每张图配一句有意境的短句（metas.wallpapers[].poem），用 ①②③ 按帖子顺序编号，
    # 好意境吸引用户购买和使用（2026-12-15 用户定）。没有 poem 就退回旧的「这一组 N 张」。
    if poems:
        circled = "①②③④⑤⑥⑦⑧⑨⑩"
        for i, poem in enumerate(poems):
            if not poem:      # 该位置没写 poem：跳过内容，但编号仍按帖子里的第几张走
                continue
            mark = circled[i] if i < len(circled) else "%d." % (i + 1)
            parts.append("%s %s" % (mark, poem))
    elif names and len(names) > 1:
        parts.append("这一组 %d 张：%s" % (len(names), " · ".join(names)))
    extra = (SITE.get("post") or {}).get("multidevice_line")
    if extra and not skip_multidevice:
        parts.append(extra)
    body = "\n".join(parts)

    return {
        "id": item_id, "name": name,
        "title": (name + " · " + en) if en else name,
        "en": en, "body": body, "line": line,
        "pinned_free": SITE["post"].get("pinned_comment") or "",
        "tags": tags or pick_tags(item_id, 8),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--name", required=True, help="这套的名字，2–6 字")
    ap.add_argument("--line", default="", help="一句诗意描述")
    ap.add_argument("--preset", default=SITE["style"]["preset"])
    ap.add_argument("--names", default="", help="每张的名字，用 | 分隔；留空读 meta")
    ap.add_argument("--en", default="", help="英文标题，诗意一点，如 A Morning of Blooms")
    ap.add_argument("--tags", default="", help="逗号分隔，覆盖自动话题")
    args = ap.parse_args()

    # 名字同时是笔记标题，所以按标题上限卡
    if len(args.name) > 20:
        raise SystemExit("名字超过 20 字，笔记标题会截断：%s" % args.name)

    folder = Path(SITE["paths"]["root"]).expanduser() / "items" / args.id
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    rows = meta.get("wallpapers", [])

    given = [x.strip() for x in args.names.split("|") if x.strip()] if args.names else []
    if given:
        for row, nm in zip(rows, given):
            row["name"] = nm
        (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    names = [r.get("name") for r in rows if r.get("name")] or given

    tags = [t.strip().lstrip("#") for t in args.tags.split(",") if t.strip()] or None
    skip_multi = bool(meta.get("no_multidevice_line") or meta.get("mockup_exempt"))
    # 每张图的意境短句，按 post_order（帖子顺序）取，没写 post_order 就按 wallpapers 顺序
    by_draft = {r.get("draft"): r.get("poem") for r in rows if r.get("poem")}
    order = meta.get("post_order") or [r.get("draft") for r in rows]
    poems = [by_draft.get(name) or "" for name in order] if any(by_draft.get(n) for n in order) else []
    data = build(args.id, args.name, args.line, args.preset, names, tags, args.en,
                 skip_multidevice=skip_multi, poems=poems)

    data["tags_line"] = " ".join("#" + t for t in data["tags"])
    checks = {
        "title": scan(data["title"], ""),
        "body": scan("", data["body"]),
        "pinned_free": scan("", "", data["pinned_free"]),
    }

    (folder / "caption.txt").write_text(
        "\n".join([data["title"], "", data["body"], "", data["tags_line"], "",
                   "[置顶评论] " + data["pinned_free"]]),
        encoding="utf-8")

    meta.update({"name": args.name, "line": data["line"], "title": data["title"], "body": data["body"],
                 "tags": data["tags"], "pinned_free": data["pinned_free"]})
    (folder / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    failed = [k for k, v in checks.items() if not v["ok"]]
    print(json.dumps(dict(data, compliance=checks), ensure_ascii=False, indent=2))
    if failed:
        raise SystemExit("合规不通过：%s" % ", ".join(failed))


if __name__ == "__main__":
    main()
