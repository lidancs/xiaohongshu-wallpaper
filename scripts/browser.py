#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""浏览器动作统一入口：把 mjs 模板里的 __JOB__ 换成参数，交给 ego-browser 跑。

  python3 browser.py pan --id w20261205-01 --folder 雾里看山
  python3 browser.py publish --id 盛夏漫游 --schedule "2026-12-15 17:26" --dry-run
  python3 browser.py gen --prompt-file ... --out ...
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SITE = json.loads((SCRIPT_DIR.parent / "config" / "site.json").read_text(encoding="utf-8"))


def root():
    return Path(SITE["paths"]["root"]).expanduser()


def run(template, job, timeout=600):
    path = SCRIPT_DIR / template
    script = path.read_text(encoding="utf-8")
    if "__JOB__" not in script:
        raise SystemExit("%s 缺少 __JOB__ 占位符" % template)
    script = script.replace("__JOB__", json.dumps(job, ensure_ascii=False))

    ego = shutil.which("ego-browser")
    if not ego:
        raise SystemExit("找不到 ego-browser")
    with tempfile.NamedTemporaryFile("w", suffix=".mjs", delete=False, encoding="utf-8") as fp:
        fp.write(script)
        temp = Path(fp.name)
    try:
        with temp.open("r", encoding="utf-8") as stdin:
            proc = subprocess.run([ego, "nodejs"], stdin=stdin, capture_output=True,
                                  text=True, timeout=timeout)
    finally:
        temp.unlink(missing_ok=True)

    output = (proc.stdout or "") + "\n" + (proc.stderr or "")
    tail = output[-3000:]
    if proc.returncode != 0:
        print(tail)
        raise SystemExit("浏览器动作失败")
    if "RESULT " in output:
        body = output.rsplit("RESULT ", 1)[1].strip()
        start = body.find("{")
        if start >= 0:
            try:
                return json.JSONDecoder().raw_decode(body[start:])[0]
            except json.JSONDecodeError:
                pass
    return {"raw": tail}


def cmd_pan(args):
    folder = root() / "items" / args.id
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    name = meta.get("name") or args.id
    if args.folder and args.folder != name:
        raise SystemExit("文件夹名必须等于套名（笔记标题/商品标题都用它）："
                         "套名=%s，你传的是=%s" % (name, args.folder))
    # 本地镜像：<root>/壁纸分享/<套名>/ 与网盘文件夹 1:1
    mirror = root() / SITE["pan"].get("local_mirror", "壁纸分享") / name
    order_file = mirror / "post-order.json"
    if not order_file.exists():
        raise SystemExit("壁纸分享/%s 里没有 post-order.json：先跑 "
                         "python3 scripts/backup_post.py --id %s（会按帖子顺序编号）" % (name, args.id))
    order = json.loads(order_file.read_text(encoding="utf-8"))
    # 传给网盘的文件：优先 entry["pan"]（新规则，2k 套和只有 1k 的套都写这个键），
    # 老 post-order.json 没这个键就退回 entry["2k"]。
    files = []
    for entry in order.get("entries", []):
        rel = entry.get("pan") or entry.get("2k")
        if not rel:
            continue
        path = mirror / rel
        if not path.exists():
            raise SystemExit("post-order.json 里有 %s，但文件不在：先重跑 backup_post.py" % rel)
        files.append(str(path))
    if not files:
        raise SystemExit("没有可传的成片，先跑 gen_wallpaper.py --final（或用 1k 草稿）再 backup_post.py")
    if order.get("only_1k"):
        print("注意：这一套没有 2k，传给网盘的是 1k 草稿（用户已确认）")

    job = {"folder": name,
           "files": files,
           "expire_days": SITE["pan"]["expire_days"],
           "task_space": "baidu-pan"}
    if args.dry_run:
        # 只校验 post-order.json 与源文件是否齐，不开浏览器、不上传、不写台账
        return {"status": "dry_run", "folder": name,
                "files": [str(Path(f).name) for f in files],
                "expire_days": job["expire_days"]}
    result = run("pan_share.mjs", job, timeout=900)
    if result.get("url"):
        subprocess.run([sys.executable, str(SCRIPT_DIR / "catalog.py"), "set-pan",
                        "--id", args.id, "--folder", job["folder"],
                        "--url", result["url"], "--code", result.get("code", ""),
                        "--local", str(mirror)], check=True)
    return result


def cmd_publish(args):
    folder = root() / "items" / args.id
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    for key in ("title", "body", "tags"):
        if not meta.get(key):
            raise SystemExit("meta.json 缺 %s，先跑 caption.py" % key)

    images = meta.get("post_images") or []
    files = [str((folder / "post" / name).resolve()) for name in images]
    if not files:
        raise SystemExit("没有发帖图，先跑 compose.py")
    for path in files:
        if not Path(path).exists():
            raise SystemExit("缺图：%s" % path)
    if len(files) > 18:
        raise SystemExit("小红书图文最多 18 张")

    if not args.now and not args.schedule:
        raise SystemExit("要么 --now，要么 --schedule \"2026-12-05 17:30\"；先跑 --dry-run 预检")

    job = {
        "files": files,
        "title": meta["title"],
        "caption": meta["body"],
        "tags": meta["tags"],
        "immediate": bool(args.now),
        "schedule": args.schedule or "",
        "dry_run": args.dry_run,
        "require_account": SITE["account"].get("name") or "",
        "profile": SITE["account"].get("profile"),
        "task_space": args.space or "xhs-wallpaper-publish",
        "screenshot": str(folder / "preflight.png"),
    }
    return run("publish_note.mjs", job, timeout=900)


def cmd_gen(args):
    out = Path(args.out).expanduser().resolve()
    if not out.parent.is_dir():
        out.parent.mkdir(parents=True)
    job = {
        "prompt_file": str(Path(args.prompt_file).expanduser().resolve()),
        "out": str(out),
        "out_dir": str(out.parent),
        "resolution": args.resolution,
        "ratio": args.ratio,
        "model": args.model,
        "ref": str(Path(args.ref).expanduser().resolve()) if args.ref else None,
        "attach": args.attach,
        "dry_run": args.dry_run,
        "screenshot": "/tmp/omnidoc-gen-dry.png",
        "space": args.space or "omnidoc-gen",
        "profile": SITE.get("image", {}).get("profile") or "",   # omnidoc 登录在哪个身份里
    }
    return run("gen_web.mjs", job, timeout=1200)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("pan")
    p.add_argument("--id", required=True)
    p.add_argument("--folder", default="")
    p.add_argument("--code", default="")
    p.add_argument("--dry-run", action="store_true", help="只校验 post-order.json 与源文件，不上传")

    p = sub.add_parser("publish")
    p.add_argument("--id", required=True)
    p.add_argument("--schedule")
    p.add_argument("--now", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--space", default="", help="任务空间名，冲突时换一个")

    p = sub.add_parser("gen")
    p.add_argument("--prompt-file", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--resolution", default="1k", choices=["1k", "2k", "4k"])
    p.add_argument("--ratio", default="9:16")
    p.add_argument("--model", default="apimart_gpt_image_2")
    p.add_argument("--ref", default="")
    p.add_argument("--attach", action="store_true", help="不点生成，捞正在跑的那张")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--space", default="", help="任务空间名，冲突时换一个")

    args = ap.parse_args()
    # 首次使用未配置账号时拦住并给初始化指引（2026-12-15 全新用户试跑加固）。
    # 放在 parse_args 之后，--help 不受影响。
    if (not SITE.get("_configured")
            or not SITE.get("account", {}).get("name")
            or not SITE.get("account", {}).get("profile")
            or not SITE.get("paths", {}).get("root")):
        sys.exit("账号未配置：先按 references/setup.md 填 config/accounts.json，"
                 "再跑 python3 scripts/account.py use <key> 与 python3 scripts/account.py check")
    handler = {"gen": cmd_gen, "pan": cmd_pan, "publish": cmd_publish}[args.cmd]
    print(json.dumps(handler(args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
