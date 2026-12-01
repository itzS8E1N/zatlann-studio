// ZatLann Vids — runs inside Google Vids (docs.google.com/videos/...).
// Does what a person would: AI video → Create → type the prompt → generate → wait → take the clip.
// Google can change this page at any time; the finders below look for visible words and labels, not fixed ids.
(() => {
  if (window.__zatlannVids) return;
  window.__zatlannVids = true;

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const visible = (el) => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== "hidden";
  const label = (el) => [el.getAttribute("aria-label"), el.getAttribute("data-tooltip"), el.getAttribute("title"), el.innerText]
    .filter(Boolean).join(" ").replace(/\s+/g, " ").trim();

  function findClickable(re, root = document) {
    const els = [...root.querySelectorAll('button, [role="button"], [role="tab"], [role="menuitem"], [aria-label], [data-tooltip]')];
    return els.filter(visible).find((el) => re.test(label(el)));
  }
  function findPromptBox() {
    const boxes = [...document.querySelectorAll('textarea, [contenteditable="true"], input[type="text"]')].filter(visible);
    return boxes.find((b) => /describe your video|describe the video|prompt|ingredients/i.test(
      [b.getAttribute("placeholder"), b.getAttribute("aria-label"), b.closest("[aria-label]")?.getAttribute("aria-label"), b.innerText].join(" ")));
  }
  async function waitFor(fn, ms = 20000, step = 400) {
    const t0 = Date.now();
    while (Date.now() - t0 < ms) { const v = fn(); if (v) return v; await sleep(step); }
    return null;
  }
  function click(el) {
    el.scrollIntoView({ block: "center" });
    for (const t of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"])
      el.dispatchEvent(new MouseEvent(t, { bubbles: true, cancelable: true, view: window }));
  }
  function typeInto(box, text) {
    box.focus();
    if (box.tagName === "TEXTAREA" || box.tagName === "INPUT") {
      const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(box), "value").set;
      setter.call(box, text);
      box.dispatchEvent(new Event("input", { bubbles: true }));
      box.dispatchEvent(new Event("change", { bubbles: true }));
    } else {
      document.getSelection().selectAllChildren(box);
      document.execCommand("insertText", false, text);
    }
  }

  // small status card so you know not to touch this tab while it works
  let card;
  function status(text, bad) {
    if (!card) {
      card = document.createElement("div");
      card.style.cssText = "position:fixed;z-index:2147483647;left:16px;bottom:16px;max-width:340px;padding:12px 14px;border-radius:14px;" +
        "font:600 13px/1.45 system-ui,sans-serif;color:#fff;background:rgba(20,20,28,.88);box-shadow:0 10px 30px rgba(0,0,0,.35);" +
        "backdrop-filter:blur(12px);border:1px solid rgba(255,255,255,.15)";
      document.documentElement.appendChild(card);
    }
    card.style.borderColor = bad ? "#FF6B78" : "rgba(255,255,255,.15)";
    card.innerHTML = "";
    const b = document.createElement("div"); b.textContent = "ZatLann Vids"; b.style.cssText = "color:#FF8A33;margin-bottom:2px";
    const t = document.createElement("div"); t.textContent = text;
    card.append(b, t);
  }

  async function grabClip(url) {
    if (!url.startsWith("blob:")) {
      // try from the page first (works when Google allows it), otherwise let the extension fetch it
      try {
        const r = await fetch(url, { credentials: "include" });
        if (r.ok) { const blob = await r.blob(); if (blob.size > 10000)
          return await new Promise((res) => { const fr = new FileReader(); fr.onload = () => res(fr.result); fr.readAsDataURL(blob); }); }
      } catch (e) { /* fall through */ }
    }
    if (url.startsWith("blob:")) {
      const blob = await (await fetch(url)).blob();
      return await new Promise((res) => { const fr = new FileReader(); fr.onload = () => res(fr.result); fr.readAsDataURL(blob); });
    }
    const r = await chrome.runtime.sendMessage({ type: "fetch", url });
    if (!r || !r.ok) throw new Error("Couldn't download the clip: " + (r && r.error));
    return r.dataUrl;
  }

  async function make(task) {
    status(`Scene ${task.scene}: AI video panel ဖွင့်နေတယ်…`);
    // 1) open the AI video panel
    let box = findPromptBox();
    if (!box) {
      const btn = await waitFor(() => findClickable(/^ai video$|ai video clip|generate video|ai video/i), 25000);
      if (!btn) throw new Error("Couldn't find the 'AI video' button. Is this a Google Vids project and is AI video available on this account?");
      click(btn);
      box = await waitFor(findPromptBox, 15000);
    }
    // 2) make sure we are on "Create"
    const createTab = findClickable(/^create$/i);
    if (createTab && createTab.getAttribute("aria-selected") !== "true") { click(createTab); await sleep(800); box = findPromptBox() || box; }
    if (!box) throw new Error("Couldn't find the 'Describe your video' box.");

    // 3) remember clips already on the page so we can spot the new one
    const srcOf = (v) => v.currentSrc || v.src || (v.querySelector("source") || {}).src || "";
    const before = new Map([...document.querySelectorAll("video")].map((v) => [v, srcOf(v)]));
    const baseText = document.body.innerText;

    // 4) type the prompt and press generate
    typeInto(box, task.prompt);
    await sleep(700);
    const panel = box.closest('[role="dialog"], [role="complementary"], aside, section') || box.parentElement?.parentElement?.parentElement || document;
    // the generate (send ↑) button: never a tab like "Create", prefer one labelled generate/send, else the last button next to the box
    const isBtn = (b) => visible(b) && !b.disabled && b.getAttribute("role") !== "tab" && !b.closest('[role="tablist"]');
    const labelled = [...panel.querySelectorAll('button, [role="button"]')].filter(isBtn)
      .filter((b) => /generate|send|submit|create video/i.test(label(b)) && !/avatar|ingredient|clear|close/i.test(label(b)));
    let near = null;
    for (let el = box.parentElement; el && el !== panel.parentElement && !near; el = el.parentElement) {
      near = [...el.querySelectorAll('button, [role="button"]')].filter(isBtn).filter((b) => !/avatar|ingredient|clear|close/i.test(label(b))).pop();
    }
    const send = labelled.pop() || near;
    if (!send) throw new Error("Couldn't find the generate button.");
    click(send);
    status(`Scene ${task.scene}: Google Vids က video ထုတ်နေတယ်… (၁–၃ မိနစ်)  ဒီ tab ကို မထိပါနဲ့`);

    // 5) wait for a new clip, or an error message
    const t0 = Date.now();
    while (Date.now() - t0 < 9 * 60e3) {
      await sleep(4000);
      // a new <video>, or an old one now showing a different clip
      const fresh = [...document.querySelectorAll("video")].filter(visible)
        .map((v) => ({ v, src: srcOf(v) })).find(({ v, src }) => src && (!before.has(v) || before.get(v) !== src))?.src;
      if (fresh) {
        status(`Scene ${task.scene}: clip ရပြီ — Studio ဆီ ပို့နေတယ်…`);
        await sleep(1500);
        const dataUrl = await grabClip(fresh);
        await chrome.runtime.sendMessage({ type: "result", task: task.task, dataUrl });
        status(`Scene ${task.scene}: ✅ ပို့ပြီးပြီ`);
        return;
      }
      const newText = document.body.innerText.slice(0, 20000);
      const err = /(couldn['’]t (generate|create)[^.\n]*|can['’]t generate[^.\n]*|violat[^.\n]*polic[^.\n]*|try a different prompt[^.\n]*|you['’]ve reached[^.\n]*limit[^.\n]*|daily limit[^.\n]*|something went wrong[^.\n]*)/i.exec(newText);
      if (err && !baseText.includes(err[0])) throw new Error("Google Vids: " + err[0]);
      const pct = /(\d{1,3})%/.exec(newText);
      if (pct) status(`Scene ${task.scene}: Google Vids ${pct[1]}%  — ဒီ tab ကို မထိပါနဲ့`);
    }
    throw new Error("No clip appeared in 9 minutes");
  }

  let working = null;
  chrome.runtime.onMessage.addListener((msg, sender, reply) => {
    if (msg.cmd !== "make") return;
    if (working && working !== msg.task.task) { reply({ ok: false, busy: true }); return; }
    if (working === msg.task.task) { reply({ ok: true }); return; } // already on it
    working = msg.task.task;
    reply({ ok: true });
    make(msg.task).finally(() => { working = null; }).catch(async (e) => {
      status(`Scene ${msg.task.scene}: ${e.message}`, true);
      await chrome.runtime.sendMessage({ type: "fail", task: msg.task.task, error: e.message });
    });
  });
})();
