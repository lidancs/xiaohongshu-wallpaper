# 账号、浏览器身份与笔记管理

> 章节对照见 `SKILL.md` 参考文件索引。首次配置与多账号切换见 [setup.md](setup.md)。
> **本文件不写死任何账号数据**——当前账号以 `config/site.json` 为准（`account.py use` 渲染而来）。


## 账号与浏览器身份

- **当前账号**：读 `config/site.json` 的 `account.*`，或跑 `python3 scripts/account.py current` 查看。
  账号名、小红书号、uid、ego 身份档位都从这里取，不要在任何地方写死。
- **浏览器身份**：ego lite 里每个小红书账号占一个身份档位（profile）。业务脚本建 TaskSpace 时会从
  `site.json` 的 `account.profile` 自动传入 `profileId`——**这正是多账号隔离的关键**：切到哪个账号，
  脚本就用哪个 profile 开页面。可用 `profiles()` 列出所有档位，用 `account.py map` 看映射表。
  - `profileId` **只在新空间创建时生效**。空间一旦存在，再 `taskSpace(name)` 拿到的还是创建时的 profile。
    所以动手前先确认目标空间的 profile 正确，不对就 `finish({keep:[]})` 后用新名字重建。详见 [pitfalls.md](pitfalls.md)。
  - 操作 ego lite **只用 `ego-browser nodejs` 脚本**，不要桌面操控（computer-use、坐标点击、键盘投递）。
- **生图身份**：omnidoc 网页端生图登录档位由 `config/site.json` 的 `image.profile` 决定（来自账号条目的
  `omnidoc_profile`），可能与发图账号不同；留空则用 ego 默认档。生图走网页登录态，不走 API。
- **动手前先核对**：打开 `creator.xiaohongshu.com/new/note-manager`，确认顶部账号名 == `account.name`、
  篇数和台账对得上。名字不对就停下来问，别接着发。**别信窗口标题。**

### 账号名是三处合一

`account.name`（= `watermark.text`，缺省回退）同时是：笔记管理核对名、成片水印（`@<name> | 小红书`）、
组合图顶部 `@账号名`。改名只改 `config/accounts.json` 对应条目再 `use` 一次即可；
**老成片的水印不会自动变**，重跑一遍本地出片（不花钱、不重新生成）：

```bash
python3 scripts/mockup_multi.py --id <id>
python3 scripts/compose.py --id <id>
```

## 笔记管理里的三个按钮（别再靠坐标猜）

卡片右侧三个图标，类名是固定的：

| 动作 | 选择器                           |
| -- | ----------------------------- |
| 置顶 | `.note-card__action-btn`（第一个） |
| 编辑 | `.note-card__action-btn`（第二个） |
| 删除 | `.note-card__action-btn--del` |

删除确认是页面内弹层，文案「删除后将无法恢复，确定要删除《标题》这篇笔记吗」，
点最后一个「确定」即可。**只删审核中且数据为 0 的帖子**，发出去有流量的只准编辑。

改图/加图之后如果不想在编辑器里补，就删掉重发——前提是还没发出、没有浏览。
