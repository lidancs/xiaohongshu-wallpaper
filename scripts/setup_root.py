#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键初始化当前账号的数据根（AI 直接跑，不需要用户敲 mkdir）。

  python3 scripts/setup_root.py              # 用 config/site.json 的 paths.root
  python3 scripts/setup_root.py --root <路径>  # 临时指定（调试用，不改 site.json）

幂等：目录已存在就跳过，catalog.json 已存在不覆盖。跑完打印每个目录的状态。
"""
import argparse
import json
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
SITE = SKILL / "config" / "site.json"

DIRS = ["items", "壁纸分享", "data", "queue", "logs"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="", help="临时覆盖数据根（调试用；正常从 site.json 读）")
    args = ap.parse_args()

    site = json.loads(SITE.read_text(encoding="utf-8"))
    root = Path(args.root or site.get("paths", {}).get("root", "")).expanduser()
    if not root or not str(root).startswith("/"):
        sys.exit("没有数据根：先跑 python3 scripts/account.py use <key> 渲染 config/site.json，"
                "或用 --root /绝对路径")
    if not site.get("_configured"):
        print("注意：site.json 还是未配置状态，建议先跑 account.py use <key>")

    created, existing = [], []
    for name in DIRS:
        d = root / name
        if d.is_dir():
            existing.append(name)
        else:
            d.mkdir(parents=True)
            created.append(name)

    catalog = root / "catalog.json"
    if catalog.exists():
        existing.append("catalog.json")
    else:
        catalog.write_text(json.dumps({"version": 1, "items": {}}, ensure_ascii=False) + "\n",
                            encoding="utf-8")
        created.append("catalog.json")

    print("数据根：%s" % root)
    print("新建  ：%s" % ("、".join(created) or "（无，已是完整结构）"))
    print("已存在：%s" % ("、".join(existing) or "（无）"))
    print("数据根已就绪。开新套前记得：python3 scripts/catalog.py upsert --id <套名> --name <套名>")


if __name__ == "__main__":
    main()
