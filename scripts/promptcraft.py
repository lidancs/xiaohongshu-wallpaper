#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把一句人话描述，变成一条短提示词。

原则：只说三件事——主体在哪、什么光、什么色。不堆形容词，不写镜头参数，
写太满模型反而给你一张"什么都有"的图，壁纸最怕这个。
"""
import argparse
import json
import re
import sys

# preset -> (氛围, 光线, 颜色, 构图)
PRESETS = {
    "film": ("像随手拍的一帧胶片", "自然侧光，没有硬阴影", "低饱和，冷暖轻轻过渡", "主体偏上，下面留大片安静的空"),
    "soft": ("清晨的雾还没散", "极柔的散射光", "奶白、灰蓝、一点点暖", "留白占一半，越空越好"),
    "night": ("夜里只剩一点灯", "暗处的暖光，边缘沉下去", "深蓝压底，光斑很小", "光源偏上，下半部留黑"),
    "ink": ("像一张没画完的水墨", "没有明显光源，靠浓淡", "墨黑、宣纸白、极淡赭石", "留白占三分之二"),
    "minimal": ("几乎只有颜色和形状", "均匀的柔光", "两三个同色阶慢慢过渡", "极简，不要细节，不要纹理"),
    "warm": ("午后三点，屋里很静", "斜射的暖光打在一小块地方", "蜂蜜色、米白、旧木色", "光在中间，四周暗下去"),
    "sunlit": ("一幅被阳光晒透的古典静物", "明亮的侧逆光，看得见光柱和空气里的浮尘", "奶油白、淡金、浅橄榄绿", "主体在下方三分之一，上方是发亮的墙面，飘着细小的金色光点"),
    "oil": ("一幅古典植物油画，像荷兰静物画", "午后阳光从左侧斜射进来，光柱里浮着细小的金色光点，暗部不死黑", "灰绿、米白、暖褐，比通常的静物画稍亮一点", "主体摆在画面下方的旧木桌上，上方留大片带肌理的灰绿空墙"),
    "photo": ("一张真实的微距摄影", "柔和的自然光，浅景深，花瓣纹理清晰", "本色，不夸张不滤镜感", "主体占画面六成，背景完全虚化"),
    "dream": ("像一场还没醒的梦", "柔光晕开，边缘微微发亮", "奶油粉、雾紫、淡金", "云和光占大半，主体若隐若现"),
    # 欧陆少女梦（少女心事 / 花窗旧梦流派）：梦幻油画 + 奶油白雾粉低饱和 + 柔光 + 前景花卉虚化。
    # build 模式用这个；brief 模式把风格句写进 desc 即可，见 creation.md §2.7。
    "eurodream": ("一幅中世纪欧洲的梦幻油画，笔触柔和，像旧时光里的一场梦",
                  "梦幻柔光，边缘微微发亮，没有硬阴影",
                  "奶油白与雾粉的低饱和色调，柔和不刺眼",
                  "主体（少女或花）占画面下部，前景有虚化的花，背景是雾中的花园或城堡，上方留白"),
    "fairytale": ("一张像用老胶片拍下来的童话照片，颗粒感明显，边缘有点发虚",
                  "逆光从背后的林间漏下来，动物毛边被照成一圈亮边，暗部压下去但不死黑",
                  "暖棕、蜜色和粉，背景是压暗的墨绿，亮部微微发粉",
                  "一只小动物占画面下部一半，头顶伸进画面上方三分之一，背景是虚化的森林"),
    "depth": ("一幅有前后层次的插画，前景主体清楚，背景像被长焦压柔了",
              "侧逆光，主体边缘被光勾出一条亮边，背景是发亮的雾",
              "主体偏暖偏实，背景偏冷偏淡，两者色相分得开",
              "一个主体占画面下部三分之一到一半，顶端伸到画面上方的空白里，背景大面积柔焦"),
    "ghibli": ("像宫崎骏动画里的一帧手绘风景，水彩的天空，云有体积感",
               "午后明净的自然光，云的边缘是透亮的",
               "通透的天蓝、干净的草绿、奶油白，颜色纯不脏",
               "极广的视野，地平线压低，天空和云占大半，远山一层层退到天边"),
}

NEGATIVE = "画面里不要有任何文字、字母、数字、水印、logo、签名、边框。"

# 这些词会让模型往"AI 精修图"跑，壁纸反而变脏
BANNED = re.compile(r"(超写实|超高清|8K|4K|极致细节|大师作品|杰作|最佳质量|电影级画质|HDR|虚幻引擎)")

FILLER = re.compile(r"[，,。;；\s]+$")


def clean(desc):
    text = BANNED.sub("", desc or "")
    text = re.sub(r"[，,]{2,}", "，", text).strip()
    return FILLER.sub("", text)


def build(desc, preset="film", extra=""):
    if preset not in PRESETS:
        raise SystemExit("未知 preset：%s（可选 %s）" % (preset, "/".join(PRESETS)))
    mood, light, color, compose = PRESETS[preset]
    body = clean(desc)
    if not body:
        raise SystemExit("描述不能为空：先说一句这张壁纸要什么画面")
    parts = [
        "一张手机壁纸，画面是%s。" % body,
        "%s，%s，%s。" % (mood, light, color),
        compose + "。",
        "竖构图，画面干净、安静，适合当锁屏，不要抢文字的位置。",
    ]
    if preset in ("depth", "fairytale", "eurodream"):
        parts.insert(3, "画面要有明确的景深层次：主体和背景能一眼分开，背景干净、不要满屏碎细节。")
    if extra:
        parts.insert(2, clean(extra) + "。")
    parts.append(NEGATIVE)
    return "".join(parts)


def brief(desc, extra=""):
    """短提示词：只说想要什么感觉，构图和细节留给模型自己发挥。"""
    body = clean(desc)
    if not body:
        raise SystemExit("描述不能为空：先说一句这张壁纸要什么画面")
    parts = ["一张手机壁纸：%s。" % body]
    if extra:
        parts.append(clean(extra) + "。")
    parts.append("画面明亮通透、有希望感，构图适配 iPhone 锁屏的 3D 景深效果，适合当手机壁纸。")
    return "".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desc", required=True)
    ap.add_argument("--preset", default="film", choices=sorted(PRESETS))
    ap.add_argument("--brief", action="store_true", help="短提示词：只给意图，构图交给模型")
    ap.add_argument("--extra", default="", help="额外一句可选的补充")
    args = ap.parse_args()
    prompt = brief(args.desc, args.extra) if args.brief else build(args.desc, args.preset, args.extra)
    print(json.dumps({"preset": args.preset, "chars": len(prompt), "prompt": prompt},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
