# 初始化前置准备与多账号管理

> 首次使用本 skill、切换账号、或排查"发错号/取错数据"时读这一份。
> 账号数据只存在于 `config/accounts.json`，通过 `scripts/account.py` 渲染进 `config/site.json`，业务脚本不存任何账号信息。

## 为什么有这一步

本 skill 可以运营**多个小红书账号**，每个账号对应 ego lite 里的一个身份档位（profile）。所有业务脚本
（`browser.py` / `compose.py` / `backup_post.py` …）都只读 `config/site.json` 里的当前账号值，
不在脚本里写死任何账号名、uid 或路径。因此：

- **配置一次**：把账号填进 `config/accounts.json` → `account.py use <key>` → 写入 site.json → 全程生效。
- **切换账号**：换一个 `use <key>` 即可，其余流程命令完全不变。
- **上传/分享安全**：`config/accounts.json` 是唯一含个人数据的文件，清空它 + 复位 site.json 即可脱敏。

**动手前（发帖/生图/备份）先跑 `python3 scripts/account.py check`**，确认当前账号是你想操作的那个。

## 首次配置（三步）

### 第 1 步：列出 ego lite 里可用的身份档位

生图与小红书操作都走 ego-browser（ego lite）。先看清有哪些身份档位、各登录了哪个小红书账号：

```js
// ego-browser nodejs
const profiles = await profiles();
console.log(profiles);
```

> 注意：**ego 默认档不一定是你要运营的账号**。实测过默认档是另一个号，导致在笔记管理里搜不到目标笔记。
> 所以下面 `egolite_profile` 必须显式填目标账号所在的那个档位名，且必须与 `profiles()` 返回的字符串完全一致。

若要确认某个档位当前登录的账号，用那个 profile 建一个临时 TaskSpace，打开
`creator.xiaohongshu.com/new/note-manager`，看顶部账号名与篇数，然后 `task.finish({ keep: [] })` 关掉。

**一次拿全 `name` / `red_id` / `uid`**（2026-12-15 实测有效）：创作服务平台的
`localStorage.USER_INFO_FOR_BIZ` 是个 JSON 串，含 `userName` / `redId` / `userId`，正好对应注册表三个字段，
比翻页面找更快，也不用额外抓包：

```js
// ego-browser nodejs，逐档位跑；用完必须 finish({ keep: [] })
const t = await taskSpace("acct-detail", { profileId: "<档位名>" });
const page = t.page("p1");
await page.goto("https://creator.xiaohongshu.com/new/note-manager");
await page.waitForTimeout(2500);
const d = await page.evaluate(() => {
  const v = JSON.parse(localStorage.getItem("USER_INFO_FOR_BIZ") || "{}");
  return { name: v.userName, red_id: v.redId, uid: v.userId };
});
console.log(d);
await t.finish({ keep: [] });
```

> `name` 必须与笔记管理顶部显示的账号名**完全一致**（含 `^^` 这类后缀），否则发布时
> `publish_note.mjs` 的账号校验会抛 `ACCOUNT_MISMATCH`。

### 第 2 步：填 config/accounts.json

每个账号一个 key（英文名，自己起，如 `wallpaper-main` / `wallpaper-02`）。**推荐让 AI 用 `add` 一条命令写入**，
不要手改 JSON（容易漏字段、写错档位名）：

```bash
python3 scripts/account.py add wallpaper-main \
  --profile "Profile X" --name "小红书账号名" --data-root "/absolute/path/to/data-root" \
  --red-id "小红书号" --uid "小红书uid" --label "主号" --omnidoc-profile ""
```

`add` 会新增或覆盖同名 key，其余账号不受影响；参数与 `config/accounts.json` 字段一一对应。
也可以跑 `python3 scripts/account.py template` 看字段模板，手动填进 `accounts.accounts`。

```json
{
  "version": 1,
  "active": "",
  "accounts": {
    "wallpaper-main": {
      "label": "主壁纸号",
      "egolite_profile": "Profile X",
      "name": "小红书账号名（必须与笔记管理顶部一致）",
      "red_id": "小红书号",
      "uid": "小红书uid（备查）",
      "identity": "wallpaper",
      "watermark_text": "水印文字，留空则用 name",
      "data_root": "/absolute/path/to/data-root",
      "shop": "店铺名（可选）",
      "omnidoc_profile": "omnidoc 登录的 ego 档位（可与发图号不同，留空则默认档）"
    },
    "wallpaper-02": {
      "label": "第二个壁纸号",
      "egolite_profile": "Profile Y",
      "name": "另一个小红书账号名",
      "red_id": "",
      "uid": "",
      "identity": "wallpaper",
      "watermark_text": "",
      "data_root": "/absolute/path/to/another-data-root",
      "shop": "",
      "omnidoc_profile": ""
    }
  }
}
```

**关键约定**

- `egolite_profile` 与 `name` 必填。`data_root` 必填且**每个账号用不同目录**——`items/` 与 `壁纸分享/`
  都在其下，混用会串台账和成片。
- `name` 同时是：笔记管理核对名、成片水印（`@name | 小红书`）、商品标题里的账号名。改名就改这里再 `use` 一次，
  旧成片需重跑 `compose.py` / `mockup_multi.py` 才会换新水印（本地出片，不花钱）。
- `omnidoc_profile` 可以和目标小红书号不同（生图登录态可能在另一个档位），单独指定；留空则用 ego 默认档。

### 第 3 步：选择当前账号并校验

```bash
python3 scripts/account.py list                 # 看有哪些账号
python3 scripts/account.py use wallpaper-main   # 渲染写入 config/site.json
python3 scripts/setup_root.py                  # 一键初始化数据根（目录 + catalog.json）
python3 scripts/account.py check                # 应输出「已就绪」
python3 scripts/account.py map                  # 看 ego 身份 → 账号映射表
```

`use` 会把该账号的 `name/uid/red_id/identity/egolite_profile` → `site.json` 的 `account.*`，
`egolite_profile` → `account.profile`（业务脚本建 TaskSpace 时传的 profileId），
`watermark_text` → `watermark.text`（缺省回退 name），`data_root` → `paths.root`，
`shop` → `product.shop`，`omnidoc_profile` → `image.profile`。

渲染完成后，按 [account.md](account.md) 的流程到笔记管理**核对账号名**，确认无误才开始发帖。

## 初始化数据根（配置完必做，一条命令）

`account.py use` 只把路径写进 `site.json`，**不会创建目录**。直接跑：

```bash
python3 scripts/setup_root.py
```

脚本读 `config/site.json` 的 `paths.root`，幂等建好 `items/ 壁纸分享/ data/ queue/ logs/` 和
`catalog.json`，打印新建/已存在清单；重复跑不会覆盖已有文件。

- `items/<套名>/` 工作区、`壁纸分享/<套名>/` 最终产品目录；`data/`、`queue/`、`logs/` 是预留目录。
- **每开一套新套，先登记台账再备份**：`python3 scripts/catalog.py upsert --id <套名> --name <套名>`。
  `backup_post.py` 会查台账，未登记直接报「台账里没有这一套」并中止。
- **预检网盘不上传**：`python3 scripts/browser.py pan --id <套名> --folder "<套名>" --dry-run`
  只校验 `post-order.json` 与源文件是否齐，不开浏览器、不写台账；去掉 `--dry-run` 才真传。

## 多账号切换（日常）

```bash
python3 scripts/account.py list      # 选目标账号 key
python3 scripts/account.py use <key> # 切换（改 site.json，秒级）
python3 scripts/account.py check     # 确认就绪 + 当前是谁
# 之后所有命令不变：browser.py publish / backup_post.py / browser.py pan ...
# 换新账号的数据根还没建过：python3 scripts/setup_root.py
```

**切换后必做**：建 TaskSpace 时用新账号的 `egolite_profile`（脚本已自动从 `site.json` 传入，一般无需手动），
并到笔记管理核对账号名。切号后第一件事若是发帖，务必先核对，别凭窗口标题判断。

**映射记录**：`python3 scripts/account.py map` 输出当前"ego 身份档位 ↔ 小红书账号名/号/uid"的完整表格，
每次配置或新增账号后跑一次，把它贴给用户确认，确认后的映射即记录在 `config/accounts.json` 中。

## 上传 / 分享前脱敏（重要）

`config/accounts.json` 是唯一含个人数据的文件。打包或分享本 skill 前必须：

1. 清空 `accounts.json` 的 `accounts` 对象与 `active`（保留 `_readme` 说明）。
2. 复位 `config/site.json`：把 `account.*`、`watermark.text`、`paths.root`、`product.shop`、`image.profile`
   置空，`_configured` 置 `false`（或直接用随包附带的干净模板）。
3. 再跑 `python3 scripts/account.py check`，应输出"未就绪"。
4. 确认 `logs/` 若存在也不含账号数据（本规范版默认不带 logs）。
