#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""发帖上线后备份最终图到 `壁纸分享/<套名>/`，**按帖子里的图片顺序编号**。

编号 = 用户在笔记里数到的第几张（`meta.post_order` 的位置，从 1 开始）：

    壁纸分享/<套名>/NN-wallpaper-MM.jpg   2k 成片（NN=帖子第几张，MM=素材原编号）
    壁纸分享/<套名>/<套名>/NN.jpg         1k 最终版（无水印；2026-12-14 起子目录与套同名，方便网盘整夹上传）
    壁纸分享/<套名>/post-order.json       位置 → 类型 / 2k / 1k / 网盘文件

**只有 1k、没转 2k 的套**（用户 2026-12-09 决定「穹顶芭蕾」不转 2k）：meta 行里没有 `file`、
只有 `draft` 时，顶层改放 `NN-draft-MM.jpg`，`post-order.json` 里该位置记 `pan`（给网盘传的
文件）和 `resolution: "1k"`，`2k` 为 null。`browser.py pan` 会认 `pan` 键，照样能传。

组合图、实机图（mockup-*.jpg）不是产品：只在 post-order.json 里占位置，不拷文件。
没进帖子的多机型成片（wallpaper-ipad-01.jpg 之类）按 `extra-<原名>` 拷，只给网盘。

只拷不删，源文件永远不动；同名且大小 + 修改时间一致就跳过，重复跑不会翻倍占空间。

  python3 scripts/backup_post.py --id <套名>
  python3 scripts/backup_post.py --all                 # 台账里所有 status=posted 的套
  python3 scripts/backup_post.py --id <套名> --dry-run # 只列计划，不拷
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from catalog import SITE, load  # noqa: E402

ROOT = Path(SITE["paths"]["root"]).expanduser()
MIRROR_ROOT = ROOT / SITE["pan"].get("local_mirror", "壁纸分享")
NUM_2K = re.compile(r"^\d{2}-wallpaper-.*\.jpg$")
NUM_1K = re.compile(r"^\d{2}\.jpg$")
EXTRA_2K = re.compile(r"^extra-.*\.jpg$")
# 只有 1k 的套：顶层放 NN-draft-MM.jpg（和 2k 的 NN-wallpaper-MM.jpg 同一个编号规则）
NUM_1K_TOP = re.compile(r"^\d{2}-draft-.*\.jpg$")


def same_file(src: Path, dst: Path) -> bool:
    if not dst.exists():
        return False
    s, d = src.stat(), dst.stat()
    return s.st_size == d.st_size and int(s.st_mtime) == int(d.st_mtime)


def copy(src: Path, dst: Path, dry: bool, log):
    if not src.exists():
        log("  缺源文件：%s" % src)
        return False
    if same_file(src, dst):
        log("  SKIP  %s（已是最新）" % dst.name)
        return True
    if dry:
        log("  [dry] 拷 %s → %s" % (src.name, dst))
        return True
    if not dst.parent.is_dir():
        dst.parent.mkdir(parents=True)
    shutil.copy2(src, dst)
    log("  OK    %s" % dst)
    return True


def resolve_draft(folder: Path, mirror: Path, row: dict):
    """这一行 meta 指向的 1k 最终版在哪；找不到返回 (None, 说明)。"""
    draft = row.get("draft")
    if not draft:
        return None, row.get("draft_note") or "meta 里没有 draft 字段"
    for cand in (folder / draft, mirror / mirror.name / draft):
        if cand.exists():
            return cand, ""
    return None, "meta 指向 %s，但 items/ 和 壁纸分享/<套名>/<套名>/ 里都找不到这个文件" % draft


def backup(item_id: str, it: dict, dry: bool, log):
    folder = ROOT / "items" / item_id
    meta_path = folder / "meta.json"
    if not meta_path.exists():
        log("跳过 %s：没有 meta.json" % item_id)
        return False
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    name = meta.get("name") or it.get("name") or item_id
    mirror = MIRROR_ROOT / name

    rows = sorted(meta.get("wallpapers") or [], key=lambda r: int(r.get("index") or 0))
    # 正常套：meta 行有 file（2k 成片）。只有 1k 的套：没有 file，只有 draft，源文件就是 draft 本身。
    by_file = {}
    for r in rows:
        src = r.get("file") or r.get("draft")
        if src:
            by_file[src] = r
    only_1k = not any(r.get("file") for r in rows)
    if only_1k:
        log("  注意  这一套没有 2k 成片（meta 里没有 file），按「只有 1k」备份：顶层放 NN-draft-MM.jpg")
    post_order = [f for f in (meta.get("post_order") or []) if f]
    if not post_order:
        post_order = list(by_file.keys())
        log("  WARN  meta 没有 post_order，退回按 wallpapers[].index 顺序编号")

    entries = []
    used = set()
    log("== %s（%s）→ %s" % (item_id, name, mirror))
    for pos, src_name in enumerate(post_order, 1):
        pos2 = "%02d" % pos
        if src_name in by_file:
            row = by_file[src_name]
            used.add(src_name)
            if only_1k:
                # 没有 2k：顶层就放这份 1k 给网盘传；与套同名的子目录照旧放一份成品
                top = "%s-%s" % (pos2, src_name)
                entry = {
                    "position": pos,
                    "type": "wallpaper",
                    "source": src_name,
                    "2k": None,
                    "pan": top,
                    "resolution": "1k",
                    "1k": None,
                    "1k_source": row.get("draft") or src_name,
                    "note": row.get("draft_note") or "未转 2k，顶层即 1k",
                }
                copy(folder / src_name, mirror / top, dry, log)
                draft, why = resolve_draft(folder, mirror, row)
                if draft:
                    entry["1k"] = "%s/%s.jpg" % (name, pos2)
                    copy(draft, mirror / name / ("%s.jpg" % pos2), dry, log)
                else:
                    entry["note"] = (entry["note"] + " ｜ " if entry["note"] else "") + \
                        "没有 1k 源：%s" % why
                    log("  注意  第 %d 张（%s）没有 1k：%s" % (pos, src_name, why))
                entries.append(entry)
                continue
            entry = {
                "position": pos,
                "type": "wallpaper",
                "source": src_name,
                "2k": "%s-%s" % (pos2, src_name),
                "pan": "%s-%s" % (pos2, src_name),
                "resolution": "2k",
                "1k": None,
                "1k_source": row.get("draft"),
                "note": row.get("draft_note") or "",
            }
            copy(folder / src_name, mirror / entry["2k"], dry, log)
            draft, why = resolve_draft(folder, mirror, row)
            if draft:
                entry["1k"] = "%s/%s.jpg" % (name, pos2)
                copy(draft, mirror / name / ("%s.jpg" % pos2), dry, log)
            else:
                entry["note"] = (entry["note"] + " ｜ " if entry["note"] else "") + \
                    "没有 1k 源：%s" % why
                log("  注意  第 %d 张（%s）没有 1k：%s" % (pos, src_name, why))
            entries.append(entry)
        else:
            entries.append({
                "position": pos,
                "type": "mockup",
                "source": src_name,
                "2k": None,
                "1k": None,
                "note": "组合图 / 实机图，不是产品，不拷文件",
            })
            log("  跳过  第 %d 张是 %s（组合图/实机图，不发）" % (pos, src_name))

    # 没进帖子的成片（多机型之类）：只给网盘，不参与帖子顺序编号
    for src in sorted(folder.glob("wallpaper-*.jpg")):
        if src.name in used:
            continue
        entries.append({
            "position": None,
            "type": "extra",
            "source": src.name,
            "2k": "extra-%s" % src.name,
            "pan": "extra-%s" % src.name,
            "resolution": "2k",
            "1k": None,
            "note": "没进帖子（多机型成片），只给网盘",
        })
        copy(src, mirror / ("extra-%s" % src.name), dry, log)

    if not dry:
        if not mirror.is_dir():
            mirror.mkdir(parents=True)
        (mirror / "post-order.json").write_text(
            json.dumps({"name": name, "note_id": (it.get("note") or {}).get("id"),
                        "only_1k": only_1k,
                        "post_order": post_order, "entries": entries},
                       ensure_ascii=False, indent=2),
            encoding="utf-8")
        # 提示词 TXT 兜底：原流程只在转 2k 时由 prompt_store 生成，1k-only 的套会漏。
        # 这里每次备份都确保 <套名>.txt 存在且每张都有 prompt（幂等，不覆盖已完整的）。
        try:
            from prompt_store import render
            txt_path = mirror / (name + ".txt")
            text, missing = render(meta)
            if not txt_path.exists() or missing:
                txt_path.write_text(text, encoding="utf-8")
                log("  提示词  %s（%s）" % (txt_path.name, "缺 %s 已按 meta 补写" % missing if missing else "新建"))
        except Exception as exc:
            log("  注意  提示词 TXT 没写成（%s）：手动跑 prompt_store.py --id %s" % (exc, item_id))

    # 只报不删：命名不符合新规则的历史文件
    if mirror.is_dir():
        stale = [p.name for p in sorted(mirror.iterdir())
                 if p.is_file() and p.suffix.lower() == ".jpg"
                 and not NUM_2K.match(p.name) and not EXTRA_2K.match(p.name)
                 and not NUM_1K_TOP.match(p.name)]
        if stale:
            log("  多余（不符合编号规则，脚本不删）：%s" % "、".join(stale))
        onek = mirror / name
        if onek.is_dir():
            stale1k = [p.name for p in sorted(onek.iterdir())
                       if p.is_file() and not NUM_1K.match(p.name)]
            if stale1k:
                log("  %s/ 多余（不符合编号规则，脚本不删）：%s" % (name, "、".join(stale1k)))

    sendable = [e for e in entries if e.get("1k")]
    pan_files = [e for e in entries if e.get("pan")]
    log("  小结：可发 1k %d 张 / 传给网盘 %d 个文件（%s）/ 组合图等不发 %d 个位置"
        % (len(sendable), len(pan_files),
           "只有 1k" if only_1k else "2k",
           sum(1 for e in entries if e["type"] == "mockup")))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", help="套名（items/ 下的目录名）")
    ap.add_argument("--all", action="store_true", help="台账里所有 status=posted 的套")
    ap.add_argument("--dry-run", action="store_true", help="只列计划，不拷")
    args = ap.parse_args()

    catalog = load()
    if not args.id and not args.all:
        ap.error("要么 --id <套名>，要么 --all")

    targets = []
    if args.id:
        if args.id not in catalog["items"]:
            raise SystemExit("台账里没有这一套：%s" % args.id)
        targets.append(args.id)
    if args.all:
        for item_id, it in catalog["items"].items():
            if it.get("status") == "posted" and item_id not in targets:
                targets.append(item_id)

    def log(msg):
        print(msg)

    for item_id in targets:
        backup(item_id, catalog["items"][item_id], args.dry_run, log)
    print("完成 %d 套%s" % (len(targets), "（dry-run，没拷）" if args.dry_run else ""))


if __name__ == "__main__":
    main()
