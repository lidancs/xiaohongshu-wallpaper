// 百度网盘：建文件夹 → 上传（走系统文件选择框）→ 分享 → 读链接和提取码。
// 网盘 DOM 类名会变，这里一律按按钮文案找，找不到就截图报错。
const JOB = __JOB__;

(async () => {
  const task = await taskSpace(JOB.task_space || "baidu-pan");
  const page = task.page(JOB.page || "p1");
  const log = (...a) => console.log(...a);
  const out = { folder: JOB.folder, files: JOB.files.length };
  const shot = async (name) => page.screenshot({ path: "/tmp/pan-" + name + ".png" });

  await page.goto("https://pan.baidu.com/disk/main#/index?category=all", { timeout: 60000 });
  await page.waitForTimeout(6000);
  if (!(await page.evaluate(() => /我的文件|全部文件/.test(document.body.innerText)))) {
    await shot("not-logged");
    throw new Error("PAN_NOT_READY 网盘没登录或没加载出来");
  }

  // 等文件列表真正渲染出来再判断「文件夹在不在」。
  // 只等固定 6 秒会误判成「不存在」，然后多建一个「新建文件夹」出来（2026-12-05 踩过）。
  await page
    .waitForFunction(
      () => /全部文件/.test(document.body.innerText) && document.querySelectorAll("table tr").length > 1,
      undefined,
      { timeout: 30000 }
    )
    .catch(() => {});
  await page.waitForTimeout(1500);

  const findButton = async (texts) => page.evaluate((want) => {
    const el = [...document.querySelectorAll("button,a,[role=button],span,div")].find((e) => {
      const t = (e.innerText || "").trim();
      const r = e.getBoundingClientRect();
      return want.includes(t) && r.width > 0 && r.height > 0;
    });
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2, text: (el.innerText || "").trim() };
  }, texts);

  const click = async (texts, label) => {
    const box = await findButton(texts);
    if (!box) throw new Error("找不到按钮：" + label);
    await page.mouse.click(box.x, box.y, { label });
    await page.waitForTimeout(900);
    return box.text;
  };

  // 0) 先清空顶部搜索框，别让它过滤列表
  await page.evaluate(() => {
    const s = [...document.querySelectorAll("input")].find((i) => /搜索/.test(i.placeholder || ""));
    if (!s) return;
    const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    set.call(s, "");
    s.dispatchEvent(new Event("input", { bubbles: true }));
    s.blur();
  });
  await page.waitForTimeout(800);

  // 1) 建文件夹：名字就是套名，建不成就停，绝不退化成「新建文件夹_时间戳」
  const exists = await page.evaluate((n) => document.body.innerText.includes(n), JOB.folder);
  if (!exists) {
    const box = await findButton(["新建文件夹"]);
    if (!box) throw new Error("找不到「新建文件夹」");
    await page.mouse.click(box.x, box.y, { label: "新建文件夹" });

    // 内联重命名输入框：页面里有十几个零尺寸 input，按 CSS 选不中，
    // 用快照里那个 textbox「新建文件夹」的 ref 最稳（2026-12-05 实测）。
    const inlineRef = async () => {
      const snap = await page.snapshot();
      const m = snap.match(/textbox \[ref=(\d+)\]\s*\n\s*text "新建文件夹"/);
      return m ? m[1] : null;
    };

    // 轮询等输入框出现，别用固定等待：2026-12-06 网盘变慢，1600ms 时输入框还没渲染，
    // 脚本误判成「建文件夹失败」并中止（实际点一下就会出现，只是慢）。
    const waitInlineRef = async (ms = 15000) => {
      const t0 = Date.now();
      while (Date.now() - t0 < ms) {
        const ref = await inlineRef();
        if (ref) return ref;
        await page.waitForTimeout(700);
      }
      return null;
    };

    const setInline = async (name) => {
      const ref = await waitInlineRef();
      if (!ref) return false;
      try {
        await page.fill("@" + ref, name, { timeout: 8000 });
        return ref;
      } catch (e) {
        return false;
      }
    };

    let made = false;
    for (let attempt = 0; attempt < 2 && !made; attempt++) {
      const ref = await setInline(JOB.folder);
      if (!ref) break;
      await page.waitForTimeout(400);
      await page.press("@" + ref, "Enter");
      await page.waitForTimeout(2600);
      made = await page.evaluate((n) => document.body.innerText.includes(n), JOB.folder);
      log(`FOLDER_TRY${attempt + 1} ${made}`);
    }

    if (!made) {
      await shot("folder-fail");
      throw new Error(
        "建文件夹失败：请手动在网盘里新建名为「" + JOB.folder + "」的文件夹，再重跑本条命令（脚本会直接进去传）");
    }
  } else {
    log("FOLDER_EXISTS 复用已存在的「" + JOB.folder + "」");
  }

  // 2) 进文件夹：先双击，双击不生效就按路径 URL 直接进（2026-12-05 实测路径 URL 最稳）
  const wantPath = encodeURIComponent("/" + JOB.folder);
  await page.evaluate((name) => {
    const el = [...document.querySelectorAll("*")].find(
      (e) => e.children.length <= 2 && (e.innerText || "").trim() === name &&
             e.getBoundingClientRect().width > 0);
    if (el) el.dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
  }, JOB.folder);
  await page.waitForTimeout(2600);
  let curUrl = await page.url();
  let inside = curUrl.includes(wantPath);
  if (!inside) {
    await page.goto("https://pan.baidu.com/disk/main#/index?category=all&path=" + wantPath, { timeout: 60000 });
    await page.waitForTimeout(5000);
    curUrl = await page.url();
    inside = curUrl.includes(wantPath);
  }
  log("OPEN_FOLDER INSIDE " + inside + " " + curUrl);
  if (!inside) {
    await shot("not-inside");
    throw new Error("没能进入「" + JOB.folder + "」，停止上传");
  }

  // 3) 上传：点「上传」会弹系统文件框，先截获再投喂
  // 页面上有好几个 file input（上传文件 / 上传文件夹），挑「上传文件」那个
  const fileIdx = await page.evaluate(() => {
    const list = [...document.querySelectorAll("input[type=file]")];
    return list.findIndex((el) => !el.hasAttribute("webkitdirectory") &&
      !/文件夹|folder/i.test((el.getAttribute("aria-label") || "") + (el.title || "")));
  });
  if (fileIdx < 0) { await shot("no-input-upload"); throw new Error("页面上没有可用的 file input"); }
  await page.setInputFiles(`input[type=file] >> nth=${fileIdx}`, JOB.files);
  log("UPLOAD_START " + JOB.files.length);

  let done = false;
  for (let i = 0; i < 90; i++) {
    await page.waitForTimeout(3000);
    const busy = await page.evaluate(() => /上传中|传输中|秒传中|处理中|正在上传/.test(document.body.innerText));
    if (!busy) { done = true; break; }
  }
  await shot("uploaded");
  if (!done) throw new Error("上传超时，看 /tmp/pan-uploaded.png");
  log("UPLOADED");

  // 4) 回上级，选中文件夹分享
  await page.evaluate(() => {
    const el = [...document.querySelectorAll("a,span,div")].find(
      (e) => (e.innerText || "").trim() === "全部文件" && e.getBoundingClientRect().width > 0);
    if (el) el.click();
  });
  await page.waitForTimeout(2600);
  if ((await page.url()).includes("path=")) {
    await page.goto("https://pan.baidu.com/disk/main#/index?category=all", { timeout: 60000 });
    await page.waitForTimeout(5000);
  }
  // 选中这一行：优先用真实鼠标点行内复选框（合成 click 有时选不中，2026-12-05 实测），退而求其次点行本身
  const cbBox = await page.evaluate((name) => {
    const row = [...document.querySelectorAll("table tr")]
      .find((e) => (e.innerText || "").replace(/\s+/g, " ").trim().startsWith(name + " "));
    if (!row) return null;
    const cb = row.querySelector("input[type=checkbox], [class*=checkbox]");
    if (!cb) return "row";
    const r = cb.getBoundingClientRect();
    return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
  }, JOB.folder);
  if (cbBox && cbBox !== "row") {
    await page.mouse.click(cbBox.x, cbBox.y, { label: "勾选文件夹" });
    log("SELECT_ROW checkbox");
  } else {
    await page.evaluate((name) => {
      const row = [...document.querySelectorAll("table tr")]
        .find((e) => (e.innerText || "").replace(/\s+/g, " ").trim().startsWith(name + " "));
      if (row) row.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    }, JOB.folder);
    log("SELECT_ROW " + (cbBox === "row" ? "row" : "no-row"));
  }
  await page.waitForTimeout(2500);
  await click(["分享", "分享文件"], "分享");
  // 等分享弹层真的出来（按钮是异步渲染的，固定等 2.6 秒会找不到「复制链接」）
  await page
    .waitForFunction(
      () => /复制链接|创建链接|创建分享链接/.test(document.body.innerText),
      undefined,
      { timeout: 20000 }
    )
    .catch(() => {});
  await page.waitForTimeout(1200);
  await shot("share-dialog");

  // 5) 提取码用网盘自己的随机码；有效期选永久
  if (Number(JOB.expire_days) === 0) {
    await page.evaluate(() => {
      const el = [...document.querySelectorAll("*")].find((e) => (e.innerText || "").trim() === "永久有效");
      if (el) el.click();
    });
    await page.waitForTimeout(800);
  }
  // 2026-12-05 起分享弹层没有「创建链接」，点「复制链接」才真正建链并弹出链接+提取码
  await click(["复制链接", "创建链接", "创建分享链接", "创建"], "复制链接");
  await page.waitForTimeout(4000);
  await shot("shared");

  const link = await page.evaluate(() => {
    const text = document.body.innerText;
    const m = text.match(/https:\/\/pan\.baidu\.com\/s\/[A-Za-z0-9_-]+/);
    const c = text.match(/提取码[：:]?\s*([A-Za-z0-9]{4})/);
    return { url: m ? m[0] : null, code: c ? c[1] : "" };
  });
  out.url = link.url;
  out.code = link.code;
  log("RESULT " + JSON.stringify(out));
  if (!link.url) throw new Error("没拿到分享链接，看 /tmp/pan-shared.png");
})();
