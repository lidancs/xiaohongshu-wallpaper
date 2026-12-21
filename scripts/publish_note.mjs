// 小红书图文笔记：上传图 + 标题 + 正文 + 话题 chip + AI 声明 + 发布/定时。
// 由 browser.py 把 __JOB__ 替换成实际 JSON 后交给 ego-browser 执行。
const JOB = __JOB__;

(async () => {
  const baseSpace = JOB.task_space || "xhs-wallpaper";
  const spaceName = JOB.profile ? `${baseSpace}-${String(JOB.profile).replace(/\s+/g, "")}` : baseSpace;
  let task;
  try {
    task = await taskSpace(spaceName, JOB.profile ? { profileId: JOB.profile } : undefined);
  } catch (err) {
    if (String(err.message || err).includes("already exists")) task = await taskSpace(spaceName);
    else throw err;
  }
  const page = task.page(JOB.page || "p1");
  const log = (...a) => console.log(...a);
  const expected = String(JOB.files.length);

  // 先核对账号，发错号比发错图严重
  if (JOB.require_account) {
    await page.goto("https://www.xiaohongshu.com/explore", { timeout: 60000 });
    await page.waitForTimeout(3000);
    const profile = await page.evaluate(() =>
      [...document.querySelectorAll("a")].map((a) => a.href).find((h) => h.includes("/user/profile/"))
    );
    if (!profile) throw new Error("ACCOUNT_MISMATCH 无法读取当前账号");
    await page.goto(profile);
    await page.waitForTimeout(2500);
    const name = await page.evaluate(() => document.querySelector(".user-name")?.textContent?.trim() || "");
    log("ACCOUNT " + name);
    if (name !== JOB.require_account) throw new Error(`ACCOUNT_MISMATCH 当前：${name}，需要：${JOB.require_account}`);
  }

  try {
    await page.goto("https://creator.xiaohongshu.com/publish/publish?source=official", { timeout: 60000 });
  } catch (err) {
    log("GOTO_WARN " + String(err.message || err).slice(0, 160));
  }
  await page.waitForTimeout(6000);

  const clickedTab = await page.evaluate(() => {
    const el = [...document.querySelectorAll("div,span,button")].find(
      (e) => e.children.length === 0 && (e.textContent || "").trim() === "上传图文"
    );
    if (el) { el.click(); return true; }
    return false;
  });
  log("UPLOAD_TAB " + clickedTab);
  await page.waitForTimeout(4000);

  if (!(await page.evaluate(() => !!document.querySelector("input[type=file][multiple]")))) {
    throw new Error("找不到图片上传 input");
  }
  await page.setInputFiles("input[type=file][multiple]", JOB.files);

  let uploaded = false;
  for (let i = 0; i < 50; i++) {
    await page.waitForTimeout(2500);
    const st = await page.evaluate((want) => {
      const body = document.body.innerText;
      const re = new RegExp("(?<!\\d)" + want + "\\s*/\\s*(?:" + want + "|18)(?!\\d)");
      const m = body.match(re);
      return { n: m ? m[0].split("/")[0].trim() : null,
               previews: document.querySelectorAll("img.preview").length,
               uploading: /上传中|处理中|待上传/.test(body) };
    }, expected);
    log("POLL_UPLOAD " + i + " " + JSON.stringify(st));
    if (st.n === expected && st.previews >= Number(expected) && !st.uploading) { uploaded = true; break; }
  }
  if (!uploaded) throw new Error(`图片上传未完成，期望 ${expected} 张`);

  await page.waitForSelector('input[placeholder="填写标题会有更多赞哦"]', { timeout: 60000 });
  await page.fill('input[placeholder="填写标题会有更多赞哦"]', JOB.title);

  await page.click("div.tiptap.ProseMirror");
  await page.waitForTimeout(400);
  await page.evaluate(() => {
    const el = document.querySelector("div.tiptap.ProseMirror");
    el.focus();
    const r = document.createRange();
    r.selectNodeContents(el);
    const s = window.getSelection();
    s.removeAllRanges(); s.addRange(r);
  });
  await page.keyboard.press("Backspace");
  await page.waitForTimeout(300);
  await page.keyboard.insertText(JOB.caption.replace(/\s+$/, "") + "\n\n");
  await page.waitForTimeout(800);

  const focusEnd = async () => {
    await page.evaluate(() => {
      const el = document.querySelector("div.tiptap.ProseMirror");
      el.focus();
      const r = document.createRange();
      r.selectNodeContents(el);
      r.collapse(false);
      const s = window.getSelection();
      s.removeAllRanges(); s.addRange(r);
    });
    await page.waitForTimeout(150);
  };
  await focusEnd();

  // 话题必须是下拉里点中的 chip，纯文本不算
  const tagResults = [];
  for (let i = 0; i < JOB.tags.length; i++) {
    const tag = JOB.tags[i].replace(/^#/, "");
    await page.keyboard.type("#" + tag, { delay: 45 });
    await page.waitForTimeout(1000);
    // 下拉里每个候选都标着浏览量，挑最大的那个（同名/近义都算候选）
    const items = await page.evaluate((want) => {
      const score = (txt) => {
        const m = String(txt).match(/([\d.]+)\s*(亿|万)?\s*(?:次)?(?:浏览|阅读|笔记)/);
        if (!m) return 0;
        const n = parseFloat(m[1]);
        if (m[2] === "亿") return n * 1e8;
        if (m[2] === "万") return n * 1e4;
        return n;
      };
      return [...document.querySelectorAll(".item")].map((e) => {
        const r = e.getBoundingClientRect();
        const name = e.querySelector(".name")?.innerText?.trim() || "";
        return {
          name,
          views: score(e.innerText || ""),
          rect: [r.x, r.y, r.width, r.height].map(Math.round),
        };
      }).filter((x) => x.rect[2] > 0 && x.rect[3] > 0 && x.name);
    }, tag);

    const needle = "#" + tag;
    const cands = items.filter((x) => x.name === needle || x.name.includes(tag));
    const pool = cands.length ? cands : items;
    pool.sort((a, b) => (b.views - a.views) || (a.name === needle ? -1 : 1));
    const chosen = pool[0];
    const exact = chosen && chosen.name === needle;
    tagResults.push({ tag, exact: !!exact, chosen: chosen?.name || null, views: chosen?.views || 0 });
    const chipCount = () => page.evaluate(() =>
      document.querySelectorAll("div.tiptap.ProseMirror a.tiptap-topic").length);
    const before = await chipCount();
    if (chosen) {
      await page.mouse.move(chosen.rect[0] + chosen.rect[2] / 2, chosen.rect[1] + chosen.rect[3] / 2);
      await page.waitForTimeout(120);
      await page.mouse.click(chosen.rect[0] + chosen.rect[2] / 2, chosen.rect[1] + chosen.rect[3] / 2);
      await page.waitForTimeout(700);
    }
    // 没插进去就再来一次：退格清掉输入、重打、只点同名项
    if ((await chipCount()) <= before) {
      for (let k = 0; k < 2; k++) {
        // 退格清掉上次输入的整串 #tag（中文一字一键），否则重打会叠成 #女生壁#女生壁纸 的乱码纯文本
        for (let b = 0; b < tag.length + 1; b++) await page.keyboard.press("Backspace");
        await page.waitForTimeout(120);
        await focusEnd();
        await page.keyboard.type("#" + tag, { delay: 45 });
        await page.waitForTimeout(900);
        const hit = await page.evaluate((name) => {
          const el = [...document.querySelectorAll(".item .name")]
            .find((e) => (e.innerText || "").trim() === name && e.getBoundingClientRect().width > 0);
          if (!el) return null;
          const item = el.closest(".item");
          const r = item.getBoundingClientRect();
          return { x: r.x + r.width / 2, y: r.y + r.height / 2 };
        }, needle);
        if (hit) {
          await page.mouse.click(hit.x, hit.y);
          await page.waitForTimeout(700);
        }
        if ((await chipCount()) > before) break;
      }
    }
    if ((await chipCount()) <= before) {
      tagResults[tagResults.length - 1].missed = true;
      log("TAG_MISS " + tag);
    }
    if (i < JOB.tags.length - 1) {
      await page.keyboard.type(" ", { delay: 30 });
      await page.waitForTimeout(150);
    }
    await focusEnd();
  }

  // AI 合成内容声明
  await page.evaluate(() => { const e = document.querySelector(".publish-page"); if (e) e.scrollTop = 520; });
  await page.waitForTimeout(600);
  const declText = await page.evaluate(() =>
    [...document.querySelectorAll(".d-select")].find((e) => /AI/.test(e.innerText || ""))?.innerText?.trim() || "");
  if (!declText.includes("AI")) {
    await page.evaluate(() => {
      const el = [...document.querySelectorAll("*")].find(
        (e) => e.children.length === 0 && (e.textContent || "").trim() === "添加内容类型声明");
      if (el) el.click();
    });
    await page.waitForTimeout(1000);
    await page.evaluate(() => {
      const el = [...document.querySelectorAll("*")].find(
        (e) => e.children.length === 0 && (e.textContent || "").trim() === "笔记含AI合成内容");
      if (el) el.click();
    });
    await page.waitForTimeout(1000);
  }

  // 不允许复制：这个开关默认是开的，每篇都要按下去
  const copyState = await page.evaluate(() => {
    const w = [...document.querySelectorAll(".custom-switch-wrapper")]
      .find((e) => (e.innerText || "").includes("允许正文复制"));
    if (!w) return { found: false, on: null };
    const input = w.querySelector("input[type=checkbox]");
    const on = input?.checked ?? null;
    if (input && input.checked) input.click();
    return { found: true, on };
  });
  log("ALLOW_COPY " + JSON.stringify(copyState) + "（关掉后应为 false）");
  await page.waitForTimeout(900);

  // 正文里不许出现 @点点（也不拿 @ 蹭流量）
  const mention = await page.evaluate(() => {
    const ed = document.querySelector("div.tiptap.ProseMirror");
    const text = ed ? ed.innerText : "";
    return { hasDianDian: text.includes("@点点"), ats: (text.match(/@[^\s#]{1,12}/g) || []).slice(0, 5) };
  });
  if (mention.hasDianDian) throw new Error("正文里有 @点点，删掉再发");
  log("MENTIONS " + JSON.stringify(mention));

  if (!JOB.immediate) {
    await page.evaluate(() => { const e = document.querySelector(".publish-page"); if (e) e.scrollTop = 900; });
    await page.waitForTimeout(600);
    let timerOn = await page.evaluate(() => {
      const w = [...document.querySelectorAll(".custom-switch-wrapper")].find((e) => (e.innerText || "").includes("定时发布"));
      return w?.querySelector("input[type=checkbox]")?.checked ?? null;
    });
    if (!timerOn) {
      await page.evaluate(() => {
        const w = [...document.querySelectorAll(".custom-switch-wrapper")].find((e) => (e.innerText || "").includes("定时发布"));
        const input = w?.querySelector("input[type=checkbox]");
        if (input && !input.checked) input.click();
      });
      await page.waitForTimeout(1200);
    }
    await page.click(".date-picker-container input");
    await page.waitForTimeout(500);
    await page.fill(".date-picker-container input", JOB.schedule);
    await page.waitForTimeout(400);
    await page.keyboard.press("Enter");
    await page.waitForTimeout(1000);
    await page.keyboard.press("Escape");
    await page.waitForTimeout(600);
  }

  const state = await page.evaluate((want) => {
    const editor = document.querySelector("div.tiptap.ProseMirror");
    const topics = editor ? [...editor.querySelectorAll("a.tiptap-topic")].map((a) => {
      try { return JSON.parse(a.getAttribute("data-topic") || "{}").name; } catch { return null; }
    }) : [];
    const timer = [...document.querySelectorAll(".custom-switch-wrapper")].find((e) => (e.innerText || "").includes("定时发布"));
    const body = document.body.innerText;
    return {
      title: document.querySelector('input[placeholder="填写标题会有更多赞哦"]')?.value || null,
      editorLen: editor ? editor.innerText.length : null,
      topics, topicCount: topics.length,
      timerOn: timer?.querySelector("input[type=checkbox]")?.checked ?? null,
      date: document.querySelector(".date-picker-container input")?.value || null,
      imageCount: (body.match(new RegExp("(?<!\\d)" + want + "\\s*/\\s*(?:" + want + "|18)(?!\\d)")) || [])[0]?.split("/")[0].trim() || null,
      aiLabel: [...document.querySelectorAll(".d-select")].some((e) => /AI/.test(e.innerText || "")),
      allowCopy: [...document.querySelectorAll(".custom-switch-wrapper")]
        .find((e) => (e.innerText || "").includes("允许正文复制"))?.querySelector("input[type=checkbox]")?.checked ?? null,
      submitText: document.querySelector("xhs-publish-btn")?.getAttribute("submit-text") || null,
    };
  }, expected);

  log("TAG_RESULTS\n" + JSON.stringify(tagResults, null, 2));
  log("PREFLIGHT\n" + JSON.stringify(state, null, 2));

  if (state.title !== JOB.title) throw new Error("标题不一致");
  const missed = tagResults.filter((t) => t.missed).map((t) => t.tag);
  if (missed.length) log("TAG_DROPPED " + JSON.stringify(missed));
  // 加固：任何一个话题没变成 chip 就拦下来，绝不静默发出带纯文本的笔记
  if (missed.length) throw new Error(`话题没点成 chip，会变纯文本，已拦下未发：${missed.join("、")}。换个能点中的词或重跑`);
  // 精确校验：chip 数量必须等于话题数（原来只要求 ≥5，漏掉的会被放过）
  if (state.topicCount !== JOB.tags.length) {
    throw new Error(`话题 chip 只有 ${state.topicCount}/${JOB.tags.length} 个，少点了，先别发`);
  }
  if (tagResults.some((t) => !t.chosen)) throw new Error("有话题没点中：" + JSON.stringify(tagResults.filter((t) => !t.chosen)));
  if (state.imageCount !== expected) throw new Error("图片数量不一致");
  if (!state.aiLabel) throw new Error("AI 声明未开启");
  if (state.allowCopy !== false) throw new Error("允许正文复制还开着，关掉再发");
  if (state.editorLen > 1000) throw new Error(`正文 ${state.editorLen} 字超过 1000`);
  if (JOB.immediate && state.timerOn) throw new Error("立即发布时定时开关应关闭");
  if (!JOB.immediate && state.date !== JOB.schedule) throw new Error(`定时时间不一致：${state.date}`);
  if (!JOB.immediate && !state.timerOn) throw new Error("定时开关未开启");

  await page.screenshot({ path: JOB.screenshot || "/tmp/xhs-wallpaper-preflight.png", fullPage: true });
  if (JOB.dry_run) { log("RESULT " + JSON.stringify({ status: "dry_run", state })); return; }

  const snap = String(await page.snapshot());
  const arr = snap.split("\n");
  let ref = null;
  const wantText = JOB.immediate ? 'text "发布"' : 'text "定时发布"';
  for (let i = 0; i < arr.length; i++) {
    if (arr[i].includes("button") && arr[i + 1] && arr[i + 1].includes(wantText)) {
      const m = arr[i].match(/ref=(\d+)/);
      if (m) ref = m[1];
    }
  }
  if (ref) await page.click(`@${ref}`);
  else await page.evaluate(() => document.querySelector("xhs-publish-btn")?.click());
  await page.waitForTimeout(9000);

  const result = await page.evaluate(() => ({ url: location.href, body: document.body.innerText.slice(-900) }));
  const ok = /发布成功|更新成功|定时发布成功|笔记管理/.test(result.url + "\n" + result.body);
  log("RESULT " + JSON.stringify({ status: ok ? (JOB.immediate ? "published" : "scheduled") : "unknown",
                                   state, url: result.url, body_tail: result.body.slice(-500) }));
  if (!ok) throw new Error("未检测到发布结果");
})();
