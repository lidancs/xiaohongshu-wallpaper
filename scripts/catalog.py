#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""壁纸台账：一套壁纸 = 一条记录，记清 网盘链接 ↔ 小红书笔记。

文件：<root>/catalog.json
命令：
  upsert     创建/更新基础信息
  set-pan    写入网盘文件夹和分享链接
  set-note   写入笔记 id、链接、发布时间
  lookup     按笔记 id 反查壁纸
  show/list  查看
"""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SITE = json.loads((SCRIPT_DIR.parent / "config" / "site.json").read_text(encoding="utf-8"))
CST = timezone(timedelta(hours=8))


def catalog_path():
    return Path(SITE["paths"]["root"]).expanduser() / "catalog.json"


def load():
    path = catalog_path()
    if not path.exists():
        return {"version": 1, "items": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def save(data):
    path = catalog_path()
    if not path.parent.is_dir():
        path.parent.mkdir(parents=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def item(data, item_id):
    return data["items"].setdefault(item_id, {"id": item_id, "status": "draft"})


def now():
    return datetime.now(CST)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("upsert")
    p.add_argument("--id", required=True)
    p.add_argument("--name", default=None)
    p.add_argument("--desc", default=None)
    p.add_argument("--preset", default=None)

    p = sub.add_parser("set-pan")
    p.add_argument("--id", required=True)
    p.add_argument("--folder", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--code", default="")
    p.add_argument("--local", default="", help="本地镜像目录")

    p = sub.add_parser("set-note")
    p.add_argument("--id", required=True)
    p.add_argument("--note-id", required=True)
    p.add_argument("--url", default="")
    p.add_argument("--title", default="")
    p.add_argument("--published-at", default="", help="2026-12-05T09:30:00+08:00，留空取当前")

    p = sub.add_parser("lookup")
    p.add_argument("--note-id", required=True)

    p = sub.add_parser("show")
    p.add_argument("--id", required=True)

    p = sub.add_parser("list")
    p.add_argument("--status", default="")

    p = sub.add_parser("due")

    args = ap.parse_args()
    data = load()

    if args.cmd == "upsert":
        it = item(data, args.id)
        for key in ("name", "desc", "preset"):
            value = getattr(args, key)
            if value:
                it[key] = value
        it.setdefault("created_at", now().isoformat(timespec="seconds"))
        save(data)
        print(json.dumps(it, ensure_ascii=False, indent=2))

    elif args.cmd == "set-pan":
        it = item(data, args.id)
        it["pan"] = {"folder": args.folder, "url": args.url, "code": args.code,
                     "local": args.local,
                     "created_at": now().isoformat(timespec="seconds")}
        save(data)
        print(json.dumps(it["pan"], ensure_ascii=False, indent=2))

    elif args.cmd == "set-note":
        it = item(data, args.id)
        published = (datetime.fromisoformat(args.published_at) if args.published_at
                     else now()).astimezone(CST)
        hours = float(SITE["free"]["hours"])
        it["note"] = {
            "id": args.note_id,
            "url": args.url,
            "title": args.title,
            "published_at": published.isoformat(timespec="seconds"),
            "free_until": (published + timedelta(hours=hours)).isoformat(timespec="seconds"),
        }
        it["status"] = "posted"
        save(data)
        print(json.dumps(it["note"], ensure_ascii=False, indent=2))

    elif args.cmd == "lookup":
        for item_id, it in data["items"].items():
            if (it.get("note") or {}).get("id") == args.note_id:
                print(json.dumps(dict(it, _item_id=item_id), ensure_ascii=False, indent=2))
                return
        raise SystemExit("没有这条笔记：" + args.note_id)

    elif args.cmd == "show":
        if args.id not in data["items"]:
            raise SystemExit("没有这条壁纸：" + args.id)
        print(json.dumps(data["items"][args.id], ensure_ascii=False, indent=2))

    elif args.cmd == "list":
        rows = []
        for item_id, it in data["items"].items():
            if args.status and it.get("status") != args.status:
                continue
            rows.append({
                "id": item_id, "name": it.get("name"), "status": it.get("status"),
                "note": (it.get("note") or {}).get("id"),
                "free_until": (it.get("note") or {}).get("free_until"),
            })
        print(json.dumps(rows, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
