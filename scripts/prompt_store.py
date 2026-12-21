#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一套壁纸对应一个提示词 TXT，放在镜像目录里，和成品图同一层。

文件：<root>/壁纸分享/<套名>/<套名>.txt
  里面是这一套**每一张的最初生成指令**（1k 出稿时那段提示词），按张数顺序排。
  不放转 2k 的「保持参考图不变、只提升清晰度」，也不放适配 iPad/手表/电脑那轮的指令
  —— 那些换尺寸、换设备都要重发一遍，不算这张图的出处。

  内容来自 meta.json 的 wallpapers[].prompt，每次整份重写，所以想改提示词改 meta 再跑一遍。

命令：
  python3 prompt_store.py --id 晨光花事
"""
import argparse
import json
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SITE = json.loads((SCRIPT_DIR.parent / "config" / "site.json").read_text(encoding="utf-8"))


def item_dir(item_id):
    return Path(SITE["paths"]["root"]).expanduser() / "items" / item_id


def mirror_dir(meta, name=""):
    """镜像目录：<root>/壁纸分享/<套名>/，和成品图放一起。"""
    name = name or meta.get("name") or ""
    if not name:
        raise SystemExit("meta.json 里没有套名，用 --folder 指定 壁纸分享/ 下已有的目录名")
    path = Path(SITE["paths"]["root"]).expanduser() / SITE["pan"].get("local_mirror", "壁纸分享") / name
    if not path.is_dir():
        path.mkdir(parents=True)
    return path, name


def render(meta):
    blocks, missing = [], []
    for row in sorted(meta.get("wallpapers", []), key=lambda r: r.get("index", 0)):
        index = row.get("index")
        text = (row.get("prompt") or "").strip()
        if not text:
            missing.append(index)
            text = "（未记录）"
        blocks.append("第 %s 张\n%s" % (index, text))
    return "\n\n".join(blocks) + "\n", missing


def save(folder, *, meta=None, name=""):
    meta = meta if meta is not None else json.loads((Path(folder) / "meta.json").read_text(encoding="utf-8"))
    target, setname = mirror_dir(meta, name)
    text, missing = render(meta)
    path = target / (setname + ".txt")
    path.write_text(text, encoding="utf-8")
    return {"status": "saved", "path": str(path), "missing": missing}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--folder", default="", help="镜像目录名（默认取 meta 的套名），老条目没名字时指定")
    args = ap.parse_args()

    folder = item_dir(args.id)
    if not (folder / "meta.json").exists():
        raise SystemExit("这条还没有 meta.json：%s" % folder)
    result = save(folder, name=args.folder)
    print("%s %s" % (result["status"].upper(), result["path"]))
    if result["missing"]:
        print("WARN 这些张没有提示词，先补 meta 的 prompt：%s" % result["missing"])


if __name__ == "__main__":
    main()
