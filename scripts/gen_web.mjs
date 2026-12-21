// omnidoc 网页端生图：设模型/分辨率/比例 → （可选）传参考图 → 贴提示词 → 点生成 → 下载。
// 不走 API，用你自己的网页登录态和账号额度。
const JOB = __JOB__;

(async () => {
  const fs = await import("node:fs/promises");
  let task;
  try {
    task = await taskSpace(JOB.space || "omnidoc-gen", JOB.profile ? { profileId: JOB.profile } : undefined);
  } catch (err) {
    if (String(err.message || err).includes("already exists")) task = await taskSpace(JOB.space || "omnidoc-gen");
    else throw err;
  }
  const p = task.page("p1");
  const log = (...a) => console.log(...a);

  // 每次任务都重开页面：上传区会累积参考图，不重开就会把上一张带进这次任务
  await p.goto("https://omnidoc.com.cn/", { timeout: 90000 });
  await p.waitForTimeout(5000);
  await p.waitForSelector(".prompt-editor-input", { timeout: 60000 });

  // 掉登录时会弹登录框，点生成只会白等；直接报错，别烧时间
  const needLogin = await p.evaluate(() => /验证码登录|密码登录/.test(document.body.innerText));
  if (needLogin) {
    await p.screenshot({ path: "/tmp/omnidoc-login-needed.png" }).catch(() => {});
    throw new Error("OMNIDOC_LOGIN omnidoc 掉登录了：去 ego 里那个 omnidoc 标签登录后重跑");
  }

  const setSelect = async (idx, value, label) => {
    const opts = await p.evaluate((i) => {
      const s = document.querySelectorAll("select.form-control")[i];
      return s ? [...s.options].map((o) => ({ value: o.value, text: o.text.trim() })) : [];
    }, idx);
    const hit = opts.find((o) => o.value === value) || opts.find((o) => o.text.includes(label));
    if (!hit) throw new Error(`选项没有 ${value}/${label}：` + JSON.stringify(opts.map((o) => o.text)));
    await p.selectOption(`select.form-control >> nth=${idx}`, { value: hit.value });
    await p.waitForTimeout(300);
    return hit.text;
  };

  const ratio = await setSelect(2, JOB.ratio || "9:16", JOB.ratio || "9:16");
  const res = await setSelect(1, JOB.resolution || "1k", JOB.resolution === "2k" ? "2k" : "1k");
  const model = await setSelect(0, JOB.model || "apimart_gpt_image_2", "gpt-image-2");
  log(`SET model=${model} res=${res} ratio=${ratio}`);

  // 参考图：转 2k 时只准带一张（那次的 1k 稿）。
  // 上传区会累积——同一个 tab 里跑第二次、或上一轮任务的残留，都会叠成 图片1/图片2/图片3…
  // 多张参考图会让上游按多图参考去重画，转 2k 就变味了。所以：先清空，再传，最后校验。
  const refTiles = () => p.evaluate(() => document.querySelectorAll(".ref-tile").length);
  const clearRefs = async () => {
    let cleared = 0;
    // 一次点一个：Vue 重渲染会让同一批按钮失效，批量点只能删掉前几个
    for (let i = 0; i < 20; i++) {
      if ((await refTiles()) === 0) break;
      await p.evaluate(() => document.querySelector(".ref-tile-remove")?.click());
      cleared++;
      await p.waitForTimeout(500);
    }
    return { cleared, left: await refTiles() };
  };

  const { cleared, left } = await clearRefs();
  if (cleared) log("REF 清掉残留 " + cleared + " 张");
  if (left) {
    await p.screenshot({ path: "/tmp/omnidoc-refs.png" });
    throw new Error("参考图清不掉，还剩 " + left + " 张（没有点生成，不扣费）");
  }

  if (JOB.ref) {
    const has = await p.evaluate(() => !!document.querySelector("input[type=file]"));
    if (!has) throw new Error("页面上没有参考图上传框");
    await p.setInputFiles("input[type=file]", [JOB.ref]);   // 只传这一张
    await p.waitForTimeout(3000);
    const refCount = await refTiles();
    log("REF uploaded count=" + refCount);
    if (refCount !== 1) {
      await p.screenshot({ path: "/tmp/omnidoc-refs.png" });
      throw new Error("参考图应该是 1 张，现在是 " + refCount + " 张（没有点生成，不扣费）");
    }
  }

  const prompt = (await fs.readFile(JOB.prompt_file, "utf8")).trim();
  await p.click("loc=css:.prompt-editor-input");
  await p.keyboard.press("ControlOrMeta+a");
  await p.keyboard.press("Backspace");
  await p.keyboard.paste(prompt);
  await p.waitForTimeout(600);

  const blobs = () => p.evaluate(() => [...document.querySelectorAll("img")]
    .filter((i) => (i.currentSrc || i.src).startsWith("blob:") && i.naturalWidth >= 700)
    .map((i) => i.currentSrc || i.src));

  if (JOB.dry_run) {
    await p.screenshot({ path: JOB.screenshot || "/tmp/omnidoc-dry.png" });
    log("RESULT " + JSON.stringify({ status: "dry_run", model, res, ratio, ref: JOB.ref || null,
                                     chars: prompt.length }));
    return;
  }

  // 点生成前最后确认一次参考图数量，别带着多余参考图去花钱
  const wantRefs = JOB.ref ? 1 : 0;
  const refsNow = await refTiles();
  if (refsNow !== wantRefs) {
    await p.screenshot({ path: "/tmp/omnidoc-refs.png" });
    throw new Error("点生成前参考图是 " + refsNow + " 张，应该 " + wantRefs + " 张（没有点生成，不扣费）");
  }

  const before = await blobs().catch(() => []);
  const t0 = Date.now();
  if (!JOB.attach) {
    await p.click("xpath=//button[starts-with(normalize-space(.),'生成图片')]");
  } else {
    log("ATTACH 等已在跑的任务出图");
  }

  let fresh = null;
  while (Date.now() - t0 < (JOB.timeout_sec || 480) * 1000) {
    await p.waitForTimeout(4000);
    const now = await blobs().catch(() => []);
    fresh = now.find((u) => !before.includes(u));
    if (fresh) break;
    // 只认明确的失败文案，别把「余额：¥29」这种静态数字当报错
    const failed = await p.evaluate(() => /(生成失败|任务失败|额度不足|余额不足|请求失败|内容审核未通过)/.test(document.body.innerText));
    if (failed) {
      await p.screenshot({ path: "/tmp/omnidoc-fail.png" });
      throw new Error("页面报错，看截图 /tmp/omnidoc-fail.png");
    }
  }
  if (!fresh) {
    await p.screenshot({ path: "/tmp/omnidoc-fail.png" });
    throw new Error("等不到新图，见 /tmp/omnidoc-fail.png");
  }
  log("GEN " + Math.round((Date.now() - t0) / 1000) + "s");
  await p.waitForTimeout(1800);

  // 直接读 blob 存盘：点「下载」容易点到历史结果，blob 就是刚出的这张
  const b64 = await p.evaluate(async (url) => {
    const resp = await fetch(url);
    const buf = new Uint8Array(await resp.arrayBuffer());
    let out = "";
    const chunk = 0x8000;
    for (let i = 0; i < buf.length; i += chunk) {
      out += String.fromCharCode.apply(null, buf.subarray(i, i + chunk));
    }
    return btoa(out);
  }, fresh);

  const bytes = Buffer.from(b64, "base64");
  const isPng = bytes[0] === 0x89 && bytes[1] === 0x50;
  const outPath = JOB.out.replace(/\.(jpg|jpeg|png)$/i, isPng ? ".png" : ".jpg");
  await fs.mkdir(JOB.out_dir, { recursive: true });
  await fs.writeFile(outPath, bytes);
  const JOB_OUT = outPath;
  log("RESULT " + JSON.stringify({ status: "saved", out: JOB_OUT, model, res, ratio,
                                   bytes: bytes.length, png: isPng }));
})();
