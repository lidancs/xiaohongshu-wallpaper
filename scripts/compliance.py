#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公开文案合规扫描（壁纸号版）。

站外链接、网盘字眼、诱导私信/评论这些在小红书属于导流风险，公开文案里一个字都不能提。
这里只拦硬伤，不替你判断平台会不会限流。
"""
import re

RULES_VERSION = "wallpaper-2026-12"

ERRORS = [
    (re.compile(r"1[3-9]\d{9}"), "疑似手机号"),
    (re.compile(r"(微信|wechat|vx|v信|加V|加v|QQ)\s*[:：]?\s*[A-Za-z0-9_-]{4,}", re.I), "联系方式"),
    (re.compile(r"(二维码|扫码|扫一扫)"), "二维码引导"),
    (re.compile(r"(淘宝|微店|闲鱼|拼多多|抖音|快手|B站|微博)\s*(店|店铺|账号|主页)?"), "站外平台"),
    (re.compile(r"(https?://|www\.|\.com\b|\.cn\b|pan\.baidu|百度网盘|网盘链接)"), "链接/网盘明示"),
    (re.compile(r"(私信领取|私信发|私信我|加群领取|免费领取|评论区扣1|扣一|打1)"), "诱导私信/评论"),
    (re.compile(r"(点赞关注|关注点赞|点赞收藏|关注抽奖)"), "诱导互动"),
    (re.compile(r"(最好|最强|全网最|史上最|顶级|100%|永久|保证)"), "绝对化用语"),
    (re.compile(r"(根治|炒股|稳赚|月入过万|包过)"), "医疗/金融/收益保证"),
]

WARNINGS = [
    (re.compile(r"(免费|限免|白嫖|福利)"), "免费/限免表述"),
    (re.compile(r"(评论区|留言|说一声)"), "引导评论"),
    (re.compile(r"(购买|下单|原价|售价|¥|元)"), "交易表述"),
    (re.compile(r"(发货|秒发|自动发货)"), "发货表述"),
]

# 壁纸号正文里允许出现的，不算广告信号
SAFE = re.compile(r"(壁纸|锁屏|桌面|iPhone|苹果|手机)")


def scan(title, body, pinned=""):
    full = "\n".join(x for x in (title, body, pinned) if x)
    errors, warnings = [], []
    for pattern, label in ERRORS:
        m = pattern.search(full)
        if m:
            errors.append({"label": label, "match": m.group(0)[:40]})
    for pattern, label in WARNINGS:
        m = pattern.search(full)
        if m:
            warnings.append({"label": label, "match": m.group(0)[:40]})
    return {"rules": RULES_VERSION, "errors": errors, "warnings": warnings,
            "ok": not errors}


def require_pass(title, body, pinned=""):
    result = scan(title, body, pinned)
    if result["errors"]:
        raise SystemExit("合规不通过：" + "; ".join(e["label"] for e in result["errors"]))
    return result


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default="")
    ap.add_argument("--body", default="")
    ap.add_argument("--pinned", default="")
    args = ap.parse_args()
    print(json.dumps(scan(args.title, args.body, args.pinned), ensure_ascii=False, indent=2))
