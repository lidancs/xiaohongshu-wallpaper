---
name: xiaohongshu-wallpaper
description: 小红书壁纸号全流程运营：出图/挑稿/出片、写文案、定时发布、发布后立即备份并传百度网盘、上线后置顶评论。默认只用 1k，内置「欧陆少女梦」「吉卜力治愈」「Y2K 复古铬色」「暗黑学院」等风格流派，受众 20–40 岁、人物用少女少男。支持用 ego lite 的不同身份档位运营多个小红书账号，账号数据在初始化时自行配置。当用户提到小红书壁纸、壁纸号、出图/挑稿、发帖/定时发布、置顶评论、网盘存档/百度网盘、3D 景深壁纸、同类扩展、风格流派/欧陆少女梦、备份编号、多账号切换时使用；也用于续跑既有流程或排查发布/网盘卡点。
license: Proprietary
compatibility: 需要 macOS、Python 3、ego lite（ego-browser）登录态、小红书网页端与 omnidoc 网页端登录态。首次使用须按 references/setup.md 配置至少一个账号。
metadata:
  version: "1.0"
agent_created: true
---

# 小红书壁纸号

一套壁纸 = 出稿 → 确认 → 出片 → 笔记 → 发布 → 备份 → 网盘；网盘存的就是这批 1k。
卖的是壁纸，**默认全程只用 1k**（2026-12-10 用户定），转 2k 只在用户明确点名要高清时才做。

**每次只推进一格，等用户回话再走下一步。** 不要一口气出十张，不要自己发帖。

## 何时使用

- 出新的一套壁纸：写提示词、出 1k 稿、挑稿、转 2k、出片、写文案、发布。
- 帖子已上线：备份编号、上传百度网盘、上线后置顶评论。
- 排查卡点：笔记页 404/300031、话题没变 chip、发布页弹窗挂起。
- 账号身份、目录约定、脚本用法有疑问时，先读 `references/` 下对应文件。

## 红线速查

逐条全文见 [references/rules.md](references/rules.md)，违反任何一条都先停下来问用户。

| # | 红线 |
| --- | --- |
| 1 | 生图走 omnidoc **网页端登录态**，不走 API |
| 2 | **默认只用 1k**：出稿 → 用户点头 → 直接出片发帖，不转 2k（2026-12-10 定）。转 2k 只在用户明确点名要高清时才做，参考图一次只 1 张 |
| 3 | 发帖图**不垫边、只发纯壁纸**（2026-12-10 定）：不做 iPhone 实机图/多设备组合图、正文不写多设备那句；多机型等流量好再启用（见 creation.md §4） |
| 4 | **全程只用 1k**：1k 成品在 `壁纸分享/<套名>/<套名>/NN.jpg`（无水印），网盘也传这批 1k；一般不外发 2k |
| 6 | 发布「三不」：不许正文复制（脚本自动关并校验）、不许下载（发后去 App 关）、不 @点点 |
| 7 | 只做**定时发布**；每篇必须写台账，没写不许发。定时时间不用问（2026-12-15 定）：未过 17:00 → 当天 17:00 + 随机分钟（下午 5 点多）；已过 17:00 → 现在 + 1 小时。用 python 算，见 [publishing.md](references/publishing.md) §7 |
| 8 | **发布一提交（status=scheduled）就立刻备份 + 传网盘**，不等上线（2026-12-11 用户改）。只有置顶评论要等用户确认上线 |
| 9 | 一套只放**一个**提示词 TXT（`壁纸分享/<套名>/<套名>.txt`），只存最初生成指令 |
| 10 | 发布提交后立即跑 `backup_post.py`，**按帖子里的图片顺序编号**备份（默认只有 1k：顶层 `NN-draft-MM.jpg` + `<套名>/NN.jpg`；有 2k 时才是 `NN-wallpaper-MM.jpg`），不用等上线 |
| 10.1 | 备份完**紧接着必跑 `browser.py pan` 上传网盘**（§7.2）。顺序不能反：pan 依赖 `post-order.json`，没备份就没有这个文件 |
| 11 | 「同类」只锁风格、内容全换；只改构图/光线那是 `--variants` 挑稿 |
| 12 | 出图默认适配 iOS 3D 景深；每条提示词末尾固定加「构图适配 iPhone 锁屏的 3D 景深效果。」 |
| 12.1 | **看稿先拼图、别逐张读图**（2026-12-15 定）：一次出 ≥2 张先 `contact_sheet.py` 拼一张看，探索稿/临时目录用 `--src` 传绝对路径或目录 + `--out`；仅细节存疑或用户单问时才看原图（creation.md §0） |
| 13 | 提示词只写「主体 + 风格」，场景元素、构图机位交给模型；已沉淀的风格流派见 [creation.md](references/creation.md)：「欧陆少女梦」§2.7（**锁感觉不锁颜色**：主体/场景/色调/服饰妆容可换，梦幻油画质感+低饱和+柔光+希望感要一致）、吉卜力治愈 / Y2K 复古铬色 / 暗黑学院 §2.9 |
| 13.1 | **受众 20–40 岁，人物用少女/少男、不用小女孩**（2026-12-15 定）：画面有人就用年轻成年人，别做低龄儿童向，所有风格通用（全文见 rules.md 13.1） |
| 14 | 公开文案不写：免费、领取、微信、链接、二维码、网盘 |
| 14.1 | **正文按每张图配一句有意境的短句**（2026-12-15 定）：每张 `wallpapers[].poem` 写一句贴合画面的诗意短句，`caption.py` 按 `post_order` 用 ①②③ 拼进正文——好意境吸引用户购买和使用；poem 同样过违禁词扫描，见 [publishing.md](references/publishing.md) §6 |
| 15 | **1k 成品子目录与父文件夹同名**（2026-12-14 定）：`壁纸分享/<套名>/<套名>/NN.jpg`，不叫 `1k/`——方便把成品整夹上传到百度网盘。脚本取图/备份都按此路径，见 [publishing.md](references/publishing.md) §7.1 |
| 15.1 | **网盘整夹上传**（2026-12-14 定）：直接传整个成品文件夹到网盘的 `壁纸分享/` 父目录下（不在根目录、不散传文件），文件夹名 = 套名 → `壁纸分享/<套名>/NN.jpg`（红线 9.2.1、§7.2）。注：脚本尚未实现，未改前手动整夹传 |

## 首次使用：先配置账号（必做）

**本 skill 不含任何预设账号数据。** 首次使用、换新设备、或要运营第二个账号时，先按
[references/setup.md](references/setup.md) 走初始化：

1. `profiles()` 列出 ego lite 身份档位，确认每个档位登录的小红书账号。
2. `python3 scripts/account.py add <key> --profile ... --name ... --data-root ...`
   把每个账号写进 `config/accounts.json`（ego 档位 ↔ 账号名/号/uid/数据根），不用手改 JSON。
3. `python3 scripts/account.py use <key>` 把选中账号渲染进 `config/site.json`；
   `python3 scripts/setup_root.py` 一键初始化数据根；`account.py check` 确认「已就绪」；
   `account.py map` 把映射表贴给用户确认。
4. 每开一套新套先 `catalog.py upsert` 登记台账，否则 `backup_post.py` 会中止。

之后所有业务命令不变；**换账号只需换一次 `account.py use <key>`**。
映射表用 `account.py map` 查看，记录 Egolite 身份 → 小红书账号对应关系。
**未配置会拦住**：`account.py check` 报「未就绪」并退出码 1，`browser.py` 的任何子命令在解析参数后
先检查 `_configured` / `account.name` / `account.profile` / `paths.root`，缺一项就打印初始化指引并退出。

## 环境速查

- 当前账号：读 `config/site.json` 或跑 `python3 scripts/account.py current`；`/account.py check` 确认就绪。
- 浏览器：业务脚本建 TaskSpace 时自动用 `account.profile`（当前账号的 ego 档位）传 `profileId`——
  **默认档不一定是目标账号**，所以切勿绕过脚本手写 profileId。详见 [references/account.md](references/account.md)。
- **操作 ego lite 只用 `ego-browser nodejs` 脚本**，不要用桌面操控（computer-use、坐标点击、键盘投递）。
- 发帖前先到 `creator.xiaohongshu.com/new/note-manager` 核对账号名与篇数。
- 脚本目录：本 skill 根目录下的 `scripts/`（下文命令均在该根目录执行）。
- 数据根：`config/site.json` 的 `paths.root`（每个账号独立）——其下 `items/<套名>/` 是工作区
  （目录名 = 帖子名 = `--id`），`壁纸分享/<套名>/` 是最终产品目录（网盘从这里取）。
- 用完浏览器视图及时清理：`task.finish({ keep: [] })`，只关 agent 自己创建的空间。

## 主流程

每一步的命令、参数与判断标准都在对应 reference 里，动手前先读那一份。

| 步骤 | 做什么 | 详细 |
| --- | --- | --- |
| 0 | 写提示词（主体 + 风格）+ 出 1 张 1k 示例；用户点名已有风格流派时直接套模板；多张挑稿**先拼图再看**（红线 12.1） | [creation.md](references/creation.md) §0、§2.7 |
| 1 | 用户点头并报数量：同类扩展 or 微调挑稿 | [creation.md](references/creation.md) §1、§2.5 |
| 2 | 用户挑一张（`--pick`），没挑不转高清 | [creation.md](references/creation.md) §2 |
| 3 | 转 2k（**默认跳过**，仅用户点名要高清时做；参考图只 1 张） | [creation.md](references/creation.md) §3 |
| 4 | 存档到 `壁纸分享/<套名>/`（**只拷本地，网盘上传在 7.2**）/ 多设备组合图 / iPhone 实机图 | [creation.md](references/creation.md) §4–§4.7 |
| 5 | 水印出片（按 `post_order` 排，不垫边；水印字号读 `watermark.size_ratio`，现已翻倍为 0.064） | [publishing.md](references/publishing.md) §5 |
| 6 | 标题、正文（每张图配一句 `poem` 意境短句，①②③ 编号）、8 个话题（必须带 iPhone 词，全变 chip） | [publishing.md](references/publishing.md) §6 |
| 7 | 定时发布（`--dry-run` 先校验，再发） | [publishing.md](references/publishing.md) §7 |
| 7.1 | **发布一提交就立刻跑** `backup_post.py` 按帖子顺序备份，**不等上线** | [publishing.md](references/publishing.md) §7.1 |
| 7.2 | **紧接 7.1 立刻跑** `browser.py pan`：建文件夹 → 上传 → 分享 → 写台账，**不等上线** | [publishing.md](references/publishing.md) §7.2 |
| 7.3 | 上线后（问用户确认）才发并置顶评论（置顶只能在 App 做） | [publishing.md](references/publishing.md) §7.3 |
| 收尾 | 商品文案（手机端粘贴上架） | [publishing.md](references/publishing.md) 商品文案 |
| 验收 | 逐项打勾，缺一项不发 | [checklist.md](references/checklist.md) |

## 参考文件索引

原 SKILL.md 的章节编号在 reference 里保留，交叉引用（§2.5、§7.1 等）按此表定位。§7.1/§7.2=发布后立即备份/传网盘，§7.3=上线后置顶评论。

| 文件 | 内容 | 原章节 |
| --- | --- | --- |
| [references/setup.md](references/setup.md) | **首次配置必读**：列 ego 身份、填 accounts.json、多账号切换、上传前脱敏 | 新增 |
| [references/rules.md](references/rules.md) | 硬约束 1–14 全文、合规与风险、待填项 | 硬约束、合规与风险、待填 |
| [references/account.md](references/account.md) | 账号/ego 身份（数据从 config 读）、核对账号、笔记管理三个按钮 | 账号与浏览器身份、笔记管理按钮 |
| [references/scripts.md](references/scripts.md) | 目录结构、脚本清单、数据与台账 | 目录 |
| [references/creation.md](references/creation.md) | 命名、提示词、1k 出稿、**contact sheet 拼图看稿**、同类扩展、3D 景深、风格流派（欧陆少女梦 §2.7；吉卜力治愈/Y2K 复古铬色/暗黑学院 §2.9）、**从 omnidoc 历史记录批量取图+取完整提示词（§2.8）**、转 2k；多机型/组合图/实机图暂不做（§4） | 命名、§0–§4 |
| [references/publishing.md](references/publishing.md) | 水印出片、文案话题、定时发布、发布后立即备份编号与**上传网盘分享**、上线后置顶评论、商品文案 | §5–§7.3、商品文案 |
| [references/pitfalls.md](references/pitfalls.md) | 常见坑与修法 | 常见坑 |
| [references/checklist.md](references/checklist.md) | 发帖验收清单 | 验收清单 |

## 配置与运行时文件

- `config/accounts.json`：**唯一含个人数据的文件**——多账号注册表（ego 身份 ↔ 小红书账号）。
  首次使用前为空；由用户自行填写，填完用 `account.py use` 生效。上传/分享前必须清空。
- `config/site.json`：运行时配置——当前账号字段由 `account.py` 渲染写入；水印样式、话题池、网盘、
  设备表是全局运营规则，不含个人数据。
- `scripts/`：全部可执行脚本（含 `account.py`）；`__pycache__` 是缓存，可随时删。
- 数据根、台账、成片、日志都在 `config/site.json` 的 `paths.root` 下（账号隔离，不放在 skill 内）。
