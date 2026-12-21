#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多账号身份管理：把 config/accounts.json 里选中的账号渲染进 config/site.json。

所有业务脚本（browser.py / compose.py / backup_post.py ...）只读 config/site.json，
所以「切换账号」= 改一次 site.json，不需要动任何脚本逻辑。

用法：
  python3 scripts/account.py list             列出所有已配置账号 + 当前 active
  python3 scripts/account.py map              打印 ego 身份 → 小红书账号映射表
  python3 scripts/account.py current          显示当前生效账号的关键字段
  python3 scripts/account.py use <key>        切换到 <key>，渲染写入 site.json
  python3 scripts/account.py add <key> ...     新增/更新一个账号（AI 直接写 accounts.json，不用手改 JSON）
  python3 scripts/account.py check            校验 site.json 是否需要配置；未配置则退出码 1
  python3 scripts/account.py template         打印一个可复制的账号条目模板（JSON）
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
ACCOUNTS = CFG / "accounts.json"
SITE = CFG / "site.json"

# accounts.json 条目 → site.json 目标字段。左边账号字段，右边 site.json 里的路径。
FIELD_MAP = {
    "name":            ("account", "name"),
    "uid":             ("account", "uid"),
    "red_id":          ("account", "red_id"),
    "identity":        ("account", "identity"),
    "egolite_profile": ("account", "profile"),
    "watermark_text":  ("watermark", "text"),
    "data_root":       ("paths", "root"),
    "shop":            ("product", "shop"),
    "omnidoc_profile": ("image", "profile"),
}


def load_accounts():
    if not ACCOUNTS.exists():
        sys.exit("找不到 config/accounts.json")
    return json.loads(ACCOUNTS.read_text(encoding="utf-8"))


def real_accounts(data):
    """排除下划线开头的说明键与示例键。"""
    return {k: v for k, v in data.get("accounts", {}).items()
            if not k.startswith("_") and isinstance(v, dict)}


def cmd_list():
    data = load_accounts()
    accs = real_accounts(data)
    active = data.get("active", "")
    if not accs:
        print("还没有配置任何账号。按 references/setup.md 填写 config/accounts.json。")
        return
    print("已配置账号（%d 个）：" % len(accs))
    for key, v in accs.items():
        mark = " <== 当前" if key == active else ""
        print("  %-16s %-14s profile=%s%s"
              % (key, v.get("label", ""), v.get("egolite_profile", "<未填>"), mark))
    if not active:
        print("\n尚未选择当前账号：python3 scripts/account.py use <key>")


def cmd_map():
    data = load_accounts()
    accs = real_accounts(data)
    active = data.get("active", "")
    if not accs:
        print("尚未配置账号，映射表为空。填好 config/accounts.json 后再看。")
        return
    print("| ego 身份档位 | 小红书账号名 | 小红书号 | uid | 数据根 | 状态 |")
    print("| --- | --- | --- | --- | --- | --- |")
    for key, v in accs.items():
        mark = "当前" if key == active else "—"
        print("| %s | %s | %s | %s | %s | %s |" % (
            v.get("egolite_profile", ""), v.get("name", ""), v.get("red_id", ""),
            v.get("uid", ""), v.get("data_root", ""), mark))


def cmd_current():
    data = load_accounts()
    site = json.loads(SITE.read_text(encoding="utf-8")) if SITE.exists() else {}
    key = data.get("active", "")
    if not key:
        print("当前未选择账号（active 为空）；site.json 仍是未配置模板。")
        print("先按 references/setup.md 填 config/accounts.json，"
              "再跑 python3 scripts/account.py use <key> 与 python3 scripts/account.py check")
        return
    acct = site.get("account", {})
    print("当前账号 key : %s" % key)
    print("账号名       : %s" % acct.get("name", ""))
    print("ego 身份档位  : %s" % acct.get("profile", ""))
    print("小红书号     : %s" % acct.get("red_id", ""))
    print("uid          : %s" % acct.get("uid", ""))
    print("数据根       : %s" % site.get("paths", {}).get("root", ""))
    print("水印文字     : %s" % site.get("watermark", {}).get("text", ""))
    print("site 已配置   : %s" % site.get("_configured", False))


def cmd_use(key):
    data = load_accounts()
    accs = real_accounts(data)
    if key not in accs:
        sys.exit("账号 key 不存在：%s。现有：%s" % (key, ", ".join(accs) or "(空)"))
    v = accs[key]
    if not v.get("name") or not v.get("egolite_profile") or not v.get("data_root"):
        sys.exit("账号 %s 必填项缺失（name / egolite_profile / data_root），先补全 accounts.json" % key)

    site = json.loads(SITE.read_text(encoding="utf-8"))
    # 每个字段都强制写入（留空就写空串）：不能跳过，否则切号时会残留上一个账号的值
    # （实测 2026-12-15：watermark_text 留空 → 切到第二个账号后水印仍是上一个账号名）
    for src, (section, field) in FIELD_MAP.items():
        site.setdefault(section, {})[field] = v.get(src) or ""
    # 水印文字缺省回退账号名
    if not site.get("watermark", {}).get("text"):
        site.setdefault("watermark", {})["text"] = v.get("name", "")
    site["_configured"] = True
    data["active"] = key
    SITE.write_text(json.dumps(site, ensure_ascii=False, indent=2), encoding="utf-8")
    ACCOUNTS.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("已切换到账号：%s（%s）" % (key, v.get("name", "")))
    print("ego 身份档位：%s" % v.get("egolite_profile", ""))
    print("数据根      ：%s" % v.get("data_root", ""))
    print("已写入 config/site.json。动手前请先核对笔记管理顶部账号名是否与上面一致（见 references/setup.md）。")


def cmd_check():
    if not SITE.exists():
        sys.exit("site.json 不存在")
    site = json.loads(SITE.read_text(encoding="utf-8"))
    missing = []
    if not site.get("_configured"):
        missing.append("site.json 未配置（_configured=false）")
    if not site.get("account", {}).get("name"):
        missing.append("account.name")
    if not site.get("account", {}).get("profile"):
        missing.append("account.profile（ego 身份档位）")
    if not site.get("paths", {}).get("root"):
        missing.append("paths.root（数据根）")
    if missing:
        print("未就绪：" + "、".join(missing))
        print("请先填 config/accounts.json，再跑 python3 scripts/account.py use <key>")
        sys.exit(1)
    print("已就绪：当前账号 %s（%s）" % (
        site["account"].get("name", ""), site["account"].get("profile", "")))


def cmd_add(argv):
    """新增或更新一个账号条目：把 AI 从 ego lite 读到的身份/账号信息直接写进注册表。"""
    ap = argparse.ArgumentParser(prog="account.py add")
    ap.add_argument("key", help="账号 key（英文，如 wallpaper-main）")
    ap.add_argument("--profile", required=True, help="ego lite 身份档位名，与 profiles() 完全一致")
    ap.add_argument("--name", required=True, help="小红书账号名，与笔记管理顶部完全一致（含 ^^ 后缀）")
    ap.add_argument("--data-root", required=True, help="该账号数据根的绝对路径")
    ap.add_argument("--label", default="")
    ap.add_argument("--red-id", default="")
    ap.add_argument("--uid", default="")
    ap.add_argument("--identity", default="wallpaper")
    ap.add_argument("--watermark-text", default="")
    ap.add_argument("--shop", default="")
    ap.add_argument("--omnidoc-profile", default="")
    a = ap.parse_args(argv)

    root = Path(a.data_root).expanduser()
    if not str(root).startswith("/"):
        sys.exit("data-root 必须是绝对路径：" + a.data_root)

    data = load_accounts()
    accs = data.setdefault("accounts", {})
    existed = a.key in accs
    accs[a.key] = {
        "label": a.label or a.name,
        "egolite_profile": a.profile,
        "name": a.name,
        "red_id": a.red_id,
        "uid": a.uid,
        "identity": a.identity,
        "watermark_text": a.watermark_text,
        "data_root": str(root),
        "shop": a.shop,
        "omnidoc_profile": a.omnidoc_profile,
    }
    ACCOUNTS.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("已%s账号 %s：%s（%s）" % ("更新" if existed else "新增", a.key, a.name, a.profile))
    print("数据根：%s" % root)
    print("下一步：python3 scripts/account.py use %s && python3 scripts/setup_root.py" % a.key)


def cmd_template():
    tpl = {
        "label": "账号显示名",
        "egolite_profile": "Profile X",
        "name": "小红书账号名",
        "red_id": "小红书号",
        "uid": "小红书uid",
        "identity": "wallpaper",
        "watermark_text": "水印文字（留空则用账号名）",
        "data_root": "/absolute/path/to/data-root",
        "shop": "店铺名（可选）",
        "omnidoc_profile": "omnidoc 登录的 ego 档位（可与发图账号不同，留空默认档）"
    }
    print(json.dumps(tpl, ensure_ascii=False, indent=2))


def main():
    if len(sys.argv) < 2:
        sys.exit("用法：account.py {list|map|current|use <key>|add <key> ...|check|template}")
    cmd = sys.argv[1]
    if cmd == "list":
        cmd_list()
    elif cmd == "map":
        cmd_map()
    elif cmd == "current":
        cmd_current()
    elif cmd == "use":
        if len(sys.argv) < 3:
            sys.exit("use 需要账号 key：python3 scripts/account.py use <key>")
        cmd_use(sys.argv[2])
    elif cmd == "add":
        cmd_add(sys.argv[2:])
    elif cmd == "check":
        cmd_check()
    elif cmd == "template":
        cmd_template()
    else:
        sys.exit("未知命令：%s" % cmd)


if __name__ == "__main__":
    main()
