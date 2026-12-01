// ZatLann Vids — background worker.
// Asks the Studio for the next scene, hands the prompt to the Google Vids tab, and uploads the finished clip.
const POLL_MIN = 0.5;           // check the Studio every 30 s
const TASK_TIMEOUT = 10 * 60e3; // give up on one clip after 10 minutes

const get = (k) => chrome.storage.local.get(k);
const set = (o) => chrome.storage.local.set(o);

async function cfg() {
  const c = await get(["url", "key", "enabled", "busy", "busySince", "lastError", "account"]);
  return { enabled: true, ...c };
}

async function account() {
  try {
    const u = await chrome.identity.getProfileUserInfo({ accountStatus: "ANY" });
    return u.email || "";
  } catch (e) { return ""; }
}

async function studio(path, opts = {}) {
  const c = await cfg();
  if (!c.url || !c.key) throw new Error("not connected");
  const headers = { "X-API-Key": c.key, "X-Vids-Account": c.account || "", ...(opts.headers || {}) };
  const r = await fetch(c.url + path, { ...opts, headers });
  if (r.status === 204) return null;
  if (!r.ok) throw new Error(`Studio ${r.status}: ${(await r.text()).slice(0, 200)}`);
  return r.json();
}

function badge(text, color = "#FF7A1A") {
  chrome.action.setBadgeText({ text });
  chrome.action.setBadgeBackgroundColor({ color });
}

async function findVidsTab() {
  const tabs = await chrome.tabs.query({ url: "https://docs.google.com/videos/*" });
  const doc = tabs.find((t) => /\/videos\/d\//.test(t.url || ""));
  if (doc) return doc;
  // open a fresh, empty Vids project in the background
  const t = await chrome.tabs.create({ url: "https://docs.google.com/videos/create", active: false });
  await new Promise((res) => {
    const done = (id, info) => { if (id === t.id && info.status === "complete") { chrome.tabs.onUpdated.removeListener(done); res(); } };
    chrome.tabs.onUpdated.addListener(done);
    setTimeout(res, 30000);
  });
  await new Promise((r) => setTimeout(r, 6000)); // let the editor finish loading
  return chrome.tabs.get(t.id);
}

// talk to the helper inside the Vids tab; if the tab was opened before the extension, put the helper in first
async function sendToTab(tabId, msg) {
  for (let i = 0; i < 3; i++) {
    try { return await chrome.tabs.sendMessage(tabId, msg); }
    catch (e) {
      try { await chrome.scripting.executeScript({ target: { tabId }, files: ["vids.js"] }); } catch (e2) {}
      await new Promise((r) => setTimeout(r, 1500));
    }
  }
  return chrome.tabs.sendMessage(tabId, msg);
}

let ticking = false; // only one check at a time, so two scenes are never taken at once
async function tick() {
  if (ticking) return;
  ticking = true;
  try { await tickInner(); } finally { ticking = false; }
}

async function tickInner() {
  const c = await cfg();
  if (!c.url || !c.key || c.enabled === false) { badge(c.url ? "off" : "", "#888"); return; }
  if (c.busy && Date.now() - (c.busySince || 0) < TASK_TIMEOUT) return;
  if (c.busy) { // timed out
    await studio(`/api/vids/${c.busy.task}/fail`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ error: "Google Vids took more than 10 minutes" }) }).catch(() => {});
    await set({ busy: null });
  }
  let task;
  try {
    await set({ account: await account() });
    task = await studio("/api/vids/next");
    await set({ lastSeen: Date.now(), lastError: "" });
  } catch (e) { await set({ lastError: String(e.message || e) }); badge("!", "#D63445"); return; }
  if (!task) { badge(""); return; }
  badge(String(task.scene));
  await set({ busy: task, busySince: Date.now() });
  try {
    const tab = await findVidsTab();
    await sendToTab(tab.id, { cmd: "make", task });
  } catch (e) {
    await fail(task, "Couldn't reach the Google Vids tab: " + (e.message || e));
  }
}

async function fail(task, error) {
  await studio(`/api/vids/${task.task}/fail`, { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ error }) }).catch(() => {});
  await set({ busy: null, lastError: error });
  badge("!", "#D63445");
  setTimeout(tick, 3000);
}

async function upload(task, dataUrl) {
  const blob = await (await fetch(dataUrl)).blob();
  const fd = new FormData();
  fd.append("file", blob, `scene-${task.scene}.mp4`);
  await studio(`/api/vids/${task.task}/result`, { method: "POST", body: fd });
  await set({ busy: null, lastError: "" });
  badge("✓", "#1E9A58");
  setTimeout(tick, 2000); // straight on to the next scene
}

// messages from the Google Vids tab
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  (async () => {
    const { busy } = await get("busy");
    if (msg.type === "fetch") { // the tab found the clip URL; fetch it here (no CORS limits for the extension)
      try {
        const r = await fetch(msg.url, { credentials: "include" });
        if (!r.ok) throw new Error("download " + r.status);
        const b = await r.blob();
        const fr = new FileReader();
        fr.onload = () => reply({ ok: true, dataUrl: fr.result });
        fr.readAsDataURL(b);
      } catch (e) { reply({ ok: false, error: String(e.message || e) }); }
      return;
    }
    if (!busy || msg.task !== busy.task) { reply({ ok: false }); return; }
    if (msg.type === "result") await upload(busy, msg.dataUrl).catch((e) => fail(busy, "Upload failed: " + e.message));
    if (msg.type === "fail") await fail(busy, msg.error);
    if (msg.type === "status") badge(String(busy.scene) + (msg.pct ? "" : ""));
    reply({ ok: true });
  })();
  return true;
});

// messages from the Studio website (the "Connect Google Vids" pop-up)
chrome.runtime.onMessageExternal.addListener((msg, sender, reply) => {
  (async () => {
    const origin = new URL(sender.url).origin;
    if (msg.type === "hello") {
      const c = await cfg();
      reply({ ok: true, version: chrome.runtime.getManifest().version, connected: c.url === origin && !!c.key,
              account: await account(), enabled: c.enabled !== false, lastError: c.lastError || "" });
    } else if (msg.type === "connect") {
      if (!msg.key) return reply({ ok: false, error: "missing key" });
      await set({ url: origin, key: msg.key, enabled: true, account: await account(), lastError: "" });
      chrome.alarms.create("poll", { periodInMinutes: POLL_MIN });
      tick();
      reply({ ok: true, account: await account() });
    } else if (msg.type === "disconnect") {
      await chrome.storage.local.remove(["url", "key", "busy"]);
      badge("");
      reply({ ok: true });
    } else if (msg.type === "kick") { // the Studio just queued scenes: start now instead of waiting for the alarm
      tick(); reply({ ok: true });
    } else reply({ ok: false });
  })();
  return true;
});

chrome.alarms.onAlarm.addListener((a) => { if (a.name === "poll") tick(); });
chrome.runtime.onInstalled.addListener(() => chrome.alarms.create("poll", { periodInMinutes: POLL_MIN }));
chrome.runtime.onStartup.addListener(() => chrome.alarms.create("poll", { periodInMinutes: POLL_MIN }));
