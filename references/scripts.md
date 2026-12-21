# 目录结构与脚本清单

> 脚本用法细节分散在 creation / publishing 各文件，章节对照见 `SKILL.md` 参考文件索引。


## 目录

```text
<skill 根目录>/
  config/accounts.json 多账号注册表（唯一含个人数据的文件）：ego 身份 ↔ 小红书账号映射。首次配置见 setup.md
  config/site.json     运行时配置：当前账号（account.py 渲染）、水印样式、话题池、网盘
  scripts/
    account.py         多账号管理：list / map / current / use <key> / add <key> ... / check / template。add 写注册表，use 渲染 site.json
    setup_root.py      一键初始化当前账号数据根（幂等建目录 + catalog.json），替代手工 mkdir
    promptcraft.py     一句话 → 短提示词（preset 含 dream / ghibli / depth / eurodream 欧陆少女梦）
    gen_wallpaper.py   1k 出稿 / 2k 成片（调 browser.py gen）
    gen_web.mjs        omnidoc 网页端：选模型/分辨率/比例、传参考图、读 blob 存盘
    contact_sheet.py   多张拼成一张带序号的图（看稿先拼图，强制；--src 也收绝对路径，供探索稿用）
    compose.py         水印出片（原图直出，不垫边；按 post_order 排）
    mockup_iphone.py   双机 iPhone 实机图（默认不做，等流量再启用）
    mockup_multi.py    多设备组合图（默认不做，等流量再启用）
    prompt_store.py    一套一份提示词：壁纸分享/<套名>/<套名>.txt
    backup_post.py    发布提交后立即备份（不等上线）：按帖子顺序编号，1k → 壁纸分享/<套名>/<套名>/NN.jpg（子目录与套同名），2k → 壁纸分享/<套名>/NN-wallpaper-MM.jpg，并写 post-order.json
    caption.py         标题 / 正文 / 置顶评论 / 话题；正文按每张 wallpapers[].poem 用 ①②③ 配意境短句（按 post_order）
    catalog.py         台账（upsert / set-note / set-pan / lookup / show / list）
    browser.py         浏览器动作统一入口：gen / publish / pan
<data_root>（config/site.json 的 paths.root，由 account.py 渲染）
  items/<id>/          draft / final / wallpaper-NN.jpg / post/ / meta.json（提示词原文在这一层的 prompt 字段）
                       **目录名 = 帖子名（套名），直接用中文**，如 items/花间薄雾/、items/花映水光/。
                       <id> 就是这个目录名，所有脚本的 --id 都填它（例：--id 花间薄雾）。
                       不用 w20261205-NN 这类编号名——2026-12-05 用户要求目录名和帖子名保持一致，方便直接读。
                       新建一套时：先定套名 → mkdir items/<套名> → 之后 --id 全用套名。
                       改名要同步改：目录名、catalog.json 的 items key 与每条 id、各 meta.json 的 id。
  catalog.json         台账
  壁纸分享/<套名>/      **最终产品目录**：为网盘整夹上传准备，与网盘 1:1
                       <套名>.txt 是这一套的提示词
                       默认只有 1k：顶层 NN-draft-MM.jpg（pan 传这些），与套同名的子目录放按帖子顺序编号的 NN.jpg（2026-12-14 起不叫 1k/，方便整夹传网盘）；
                       转了 2k 的套顶层才是 NN-wallpaper-MM.jpg。发布提交后由 backup_post.py 拷进来，不等上线；
                       items/ 里怎么存不用管
```
