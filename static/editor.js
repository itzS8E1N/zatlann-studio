// ZatLann Studio — video editor: live preview, timeline, panels and the AI editing assistant.
// Works on finished Recap videos. Everything previews instantly in the browser; "Export" renders the real file.
(() => {
"use strict";
const OUT_W = 1080, OUT_H = 1920;
const DEF = { subtitles: true, font_size: 62, sub_style: "classic", sub_color: "", sub_animate: true, sub_margin: "auto",
  hook_title: false, hook_color: "", hook_seconds: 3, blur_text: true, voice: "nilar", orig_volume: 0.3, music: "",
  music_volume: 0.08, duck: true, logo: true, logo_pos: "tr", logo_width: 220, logo_opacity: 0.92, trim_start: 0, trim_end: 0 };
const COLORS = ["", "#FFFFFF", "#FFE600", "#FFB020", "#4DE1FF", "#7CFF9B", "#FF8FD8", "#FF5A5A"];
const fmt = (t) => { t = Math.max(0, t || 0); const m = Math.floor(t / 60), s = t - m * 60; return `${m}:${s.toFixed(1).padStart(4, "0")}`; };
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const sleep = (ms) => new Promise((r) => setTimeout(r, REDUCE.matches ? 0 : ms));

const E = { open: false };   // editor state

// ---------------------------------------------------------------- open / close
async function openEditor(jobId) {
  let s, meta;
  try { [s, meta] = await Promise.all([api("/api/jobs/" + jobId), api("/api/editor/meta")]); }
  catch (e) { return toast(e.message, true); }
  const r = s.result || {};
  if (!r.probe || !r.source_video) return toast(L("ဒီ video ကို ပြင်လို့ မရသေးပါ", "This video can't be edited yet"), true);
  Object.assign(E, {
    open: true, id: jobId, job: s, meta, probe: r.probe,
    segs: JSON.parse(JSON.stringify((r.script || {}).segments || [])),
    regs: JSON.parse(JSON.stringify(r.regions || [])),
    title: (r.script || {}).title_my || "",
    opts: { ...DEF, ...pick(meta.settings || {}, ["logo_pos", "logo_width", "logo_opacity"]), ...pick(s.options || {}, Object.keys(DEF)) },
    subs: r.subs || [], total: r.total || r.probe.duration, voiceDirty: !!r.voice_dirty,
    t: 0, playing: false, tab: "text", selSeg: -1, selReg: -1, undo: [], redo: [], chat: [], saved: true, mode: "live",
    final: r.final, finalStale: !!r.final_stale, busy: false, rec: new Set(r.rec_texts || []),
    caption: (r.script || {}).caption || "", thumbUrl: r.post_thumb || "", point: null, pointMode: false, sure: null,
  });
  if (E.opts.sub_margin === undefined || E.opts.sub_margin === null) E.opts.sub_margin = "auto";
  build();
  document.documentElement.classList.add("ed-on");
  history.pushState({ editor: jobId }, "");
}
function pick(o, keys) { const r = {}; keys.forEach((k) => { if (o[k] !== undefined && o[k] !== null && o[k] !== "") r[k] = o[k]; }); return r; }

function closeEditor(fromPop) {
  if (!E.open) return;
  pause();
  flushSave();
  E.open = false;
  const el = $("#ed");
  el.classList.add("closing");
  setTimeout(() => el.remove(), REDUCE.matches ? 0 : 260);
  document.documentElement.classList.remove("ed-on");
  cancelAnimationFrame(E.raf);
  clearTimeout(E.pollT);
  if (!fromPop) history.back();
  if (typeof pollRecap === "function") pollRecap(true);
}
window.addEventListener("popstate", () => { if (E.open) closeEditor(true); });

// ---------------------------------------------------------------- layout
const SVG = {
  steps: '<svg viewBox="0 0 24 24"><path d="M5 6.5h1.5M5 12h1.5M5 17.5h1.5M10 6.5h9M10 12h9M10 17.5h6"/></svg>',
  text: '<svg viewBox="0 0 24 24"><path d="M5 5.5h14v10H11l-4 3.5v-3.5H5z"/><path d="M8.5 9.5h7M8.5 12.5h4"/></svg>',
  style: '<svg viewBox="0 0 24 24"><rect x="3.5" y="5" width="17" height="14" rx="2.5"/><path d="M7 15h10M9 12h6"/></svg>',
  blur: '<svg viewBox="0 0 24 24"><circle cx="8" cy="9" r="1.2"/><circle cx="12" cy="9" r="1.2"/><circle cx="16" cy="9" r="1.2"/><circle cx="8" cy="13" r="1.2"/><circle cx="12" cy="13" r="1.2"/><circle cx="16" cy="13" r="1.2"/><rect x="3.5" y="5" width="17" height="12" rx="2.5"/></svg>',
  audio: '<svg viewBox="0 0 24 24"><path d="M4 10v4M8 7v10M12 4.5v15M16 8v8M20 10.5v3"/></svg>',
  logo: '<svg viewBox="0 0 24 24"><path d="M4 12.5V5.5A1.5 1.5 0 0 1 5.5 4h7l7.5 7.5-8.5 8.5z"/><circle cx="8.5" cy="8.5" r="1.4"/></svg>',
  trim: '<svg viewBox="0 0 24 24"><circle cx="6.5" cy="7" r="2.5"/><circle cx="6.5" cy="17" r="2.5"/><path d="M8.6 8.4L20 16M8.6 15.6L20 8"/></svg>',
  spark: '<svg viewBox="0 0 24 24"><path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9L12 17.5l-1.9-5.1-5.1-1.9 5.1-1.9z"/><path d="M18.5 15l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/></svg>',
};
const TABS = () => [
  ["steps", SVG.steps, L("အဆင့်", "Steps")], ["text", SVG.text, L("စာသား", "Text")], ["style", SVG.style, L("စာတန်း", "Captions")], ["blur", SVG.blur, "Blur"],
  ["audio", SVG.audio, L("အသံ", "Audio")], ["logo", SVG.logo, "Logo"], ["trim", SVG.trim, L("ဖြတ်", "Trim")],
];
function build() {
  $("#ed") && $("#ed").remove();
  const el = document.createElement("div");
  el.id = "ed";
  el.innerHTML = `
  <header class="ed-top glass">
    <button class="ed-icon" id="edBack" title="${L("ပြန်ထွက်", "Back")}">←</button>
    <div class="ed-name"><b>${esc(E.job.title || "Video")}</b><span id="edSaved" class="ed-saved"></span></div>
    <button class="ed-icon" id="edUndo" title="Undo (⌘Z)">↶</button><button class="ed-icon" id="edRedo" title="Redo (⇧⌘Z)">↷</button>
    <button class="ed-export" id="edExport"><span>${L("Export", "Export")}</span></button>
  </header>
  <div class="ed-main">
    <section class="ed-stagecol">
      <div class="ed-modes seg-ctl" id="edModes"><button data-m="live" class="on">${L("ပြင်နေတာ", "Live edit")}</button><button data-m="final">${L("ထုတ်ပြီးသား", "Exported")}</button></div>
      <div class="ed-stage" id="edStage">
        <img class="ed-bg" id="edBg" alt="">
        <video id="edVid" playsinline preload="auto" muted></video>
        <div class="ed-ov" id="edOv"></div>
        <video id="edFinal" playsinline controls preload="metadata" class="hide"></video>
        <div class="ed-busy hide" id="edBusy"><div><b id="edBusyMsg"></b><div class="prog on"><i id="edBusyBar"></i></div></div></div>
      </div>
      <div class="ed-transport">
        <button class="ed-play" id="edPlay" aria-label="play">▶</button>
        <span class="ed-time" id="edTime">0:00.0</span>
        <input type="range" id="edScrub" min="0" max="1000" value="0">
        <span class="ed-time" id="edDur"></span>
        <button class="ed-icon ed-pointbtn" id="edPoint" title="${L("ပုံပေါ်က တစ်နေရာကို ညွှန်ပြီး Assistant ကို ပြင်ခိုင်းမယ်", "Point at something in the picture for the Assistant")}"><svg viewBox="0 0 24 24"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></svg></button>
      </div>
      <p class="ed-pointhint hide" id="edPointHint">📍 ${L("ပြင်ချင်တဲ့နေရာကို ပုံပေါ်မှာ နှိပ်ပါ", "Click the spot you want changed")} · <a href="#" id="edPointX">${L("မလုပ်တော့", "Cancel")}</a></p>
    </section>
    <section class="ed-side glass">
      <nav class="ed-tabs" id="edTabs">${TABS().map(([k, i, n]) => `<button data-t="${k}"><i>${i}</i><span>${n}</span></button>`).join("")}<span class="ed-tabind"></span></nav>
      <div class="ed-panel" id="edPanel"></div>
    </section>
  </div>
  <section class="ed-timeline glass" id="edTL">
    <div class="tl-rows"><div class="tl-lane tl-subs" id="tlSubs"></div><div class="tl-lane tl-blur" id="tlBlur"></div>
      <div class="tl-trim l" id="tlTrimL"></div><div class="tl-trim r" id="tlTrimR"></div><div class="tl-head" id="tlHead"><i></i></div></div>
  </section>
  <button class="ed-ai-fab" id="edAIfab"><span class="spark">${SVG.spark}</span><span>Assistant</span></button>
  <aside class="ed-ai glass" id="edAI" aria-hidden="true">
    <header><b class="ai-ttl">${SVG.spark}Assistant</b><span class="small">${L("ပြင်ချင်တာ ရေးလိုက်ရုံပဲ", "Just type what to change")}</span><button class="ed-icon" id="edAIx">✕</button></header>
    <div class="ai-msgs" id="aiMsgs"></div>
    <div class="ai-chips" id="aiChips"></div>
    <div class="ai-point hide" id="aiPoint"></div>
    <form class="ai-input" id="aiForm"><textarea id="aiText" rows="1" placeholder="${L("ဥပမာ — စာတန်းကို ပိုကြီးပြီး အဝါရောင်ပြောင်းပေး", "e.g. make the captions bigger and yellow")}"></textarea><button class="ok" id="aiSend" aria-label="send">➤</button></form>
  </aside>`;
  document.body.appendChild(el);
  const r = E.job.result;
  const vid = $("#edVid"); vid.src = r.source_video;
  $("#edBg").src = r.thumb || "";
  E.nar = r.narration ? new Audio(r.narration) : null; if (E.nar) E.nar.preload = "auto";
  E.mus = null; setMusic();
  vid.addEventListener("loadedmetadata", () => { layout(); drawOverlay(); });
  vid.addEventListener("error", () => toast(L("Preview video ဖွင့်မရပါ", "Couldn't load the preview video"), true));
  E.logoImg = null; if (E.meta.has_logo) { E.logoImg = new Image(); E.logoImg.src = "/assets/logo.png"; }
  bindTop(); bindTabs(); bindStage(); bindTimeline(); bindAI();
  setTab("steps"); renderTimeline(); layout(); seek(0); updUndo(); setSaved(true);
  new ResizeObserver(() => { layout(); drawOverlay(); renderTimeline(); }).observe($("#edStage"));
  if (E.final) { $("#edFinal").src = E.final; }
  $("#edModes").classList.toggle("hide", !E.final);
  aiWelcome();
  requestAnimationFrame(() => el.classList.add("in"));
}

// ---------------------------------------------------------------- state changes (undo, save)
const snap = () => JSON.stringify({ segs: E.segs, regs: E.regs, opts: E.opts, title: E.title, caption: E.caption });
function restore(j) { const o = JSON.parse(j); E.segs = o.segs; E.regs = o.regs; E.opts = o.opts; E.title = o.title; if (o.caption !== undefined) E.caption = o.caption; afterChange(true); }
function change(fn, { coalesce = null, voice = false } = {}) {
  const before = snap();
  if (!(coalesce && E.lastCoalesce === coalesce && Date.now() - E.lastT < 1500)) { E.undo.push(before); if (E.undo.length > 80) E.undo.shift(); E.redo = []; }
  E.lastCoalesce = coalesce; E.lastT = Date.now();
  fn();
  if (voice) E.voiceDirty = true;
  afterChange(false);
}
function afterChange(full) {
  E.segs.sort((a, b) => a.start - b.start);
  setMusic(); renderTimeline(); drawOverlay(); updUndo(); scheduleSave();
  if (full) renderPanel();
  else refreshPanelBits();
}
function undo() { if (!E.undo.length) return; E.redo.push(snap()); restore(E.undo.pop()); }
function redo() { if (!E.redo.length) return; E.undo.push(snap()); restore(E.redo.pop()); }
function updUndo() { $("#edUndo").disabled = !E.undo.length; $("#edRedo").disabled = !E.redo.length; }
function setSaved(ok, txt) { const s = $("#edSaved"); if (!s) return; s.textContent = txt || (ok ? "✓ " + L("သိမ်းပြီး", "Saved") : L("သိမ်းနေ...", "Saving...")); s.classList.toggle("dim", !ok); }
function payload() { return { segments: E.segs, regions: E.regs, options: E.opts, title: E.title, caption: E.caption, thumb: E.thumbUrl }; }
function scheduleSave() { E.saved = false; setSaved(false); clearTimeout(E.saveT); E.saveT = setTimeout(save, 1100); }
async function save() {
  clearTimeout(E.saveT);
  if (E.busy) return;
  try {
    const s = await api(`/api/recap/${E.id}/edit`, { json: payload() });
    E.saved = true; setSaved(true);
    E.voiceDirty = !!s.result.voice_dirty; E.finalStale = !!s.result.final_stale;
    refreshPanelBits();
  } catch (e) { setSaved(false, "⚠️ " + tr(e.message)); }
}
function flushSave() { if (!E.saved) { const body = JSON.stringify(payload()); fetch(`/api/recap/${E.id}/edit`, { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive: true }).catch(() => {}); } }

// ---------------------------------------------------------------- top bar
function bindTop() {
  $("#edBack").onclick = () => closeEditor();
  $("#edUndo").onclick = undo; $("#edRedo").onclick = redo;
  $("#edExport").onclick = () => runJob("export");
  $$("#edModes button").forEach((b) => b.onclick = () => setMode(b.dataset.m));
  document.addEventListener("keydown", onKey);
}
function onKey(e) {
  if (!E.open) return;
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z" && !typing) { e.preventDefault(); e.shiftKey ? redo() : undo(); }
  else if (e.key === " " && !typing) { e.preventDefault(); toggle(); }
  else if (e.key === "Escape") { if ($("#edAI").classList.contains("open")) aiShow(false); }
  else if ((e.key === "Delete" || e.key === "Backspace") && !typing && E.selReg >= 0) { delReg(E.selReg); }
  else if (!typing && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { seek(E.t + (e.key === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? 5 : 0.5)); }
}
function setMode(m) {
  E.mode = m;
  $$("#edModes button").forEach((b) => b.classList.toggle("on", b.dataset.m === m));
  const fin = m === "final";
  pause();
  $("#edFinal").classList.toggle("hide", !fin);
  ["#edVid", "#edOv", "#edBg"].forEach((s) => $(s).classList.toggle("hide", fin));
  $(".ed-transport").classList.toggle("hide", fin);
}

// ---------------------------------------------------------------- jobs (update voice / export)
async function runJob(kind, extra) {
  if (E.busy) return;
  pause();
  await save();
  try { await api(`/api/recap/${E.id}/${kind}`, { json: kind === "rerun" ? extra : payload() }); }
  catch (e) { return toast(e.message, true); }
  E.busy = true; E.jobKind = kind;
  $("#edBusy").classList.remove("hide"); $("#edExport").disabled = true;
  setBusy(kind === "export" ? L("Video ထုတ်နေတယ်...", "Exporting...") : kind === "rerun" ? L("ပြန်လုပ်နေတယ်...", "Redoing...") : L("အသံ အသစ်သွင်းနေတယ်...", "Recording new voice..."), null);
  pollJob();
}
function setBusy(msg, pct) { $("#edBusyMsg").textContent = msg; const b = $("#edBusyBar"); b.parentElement.classList.toggle("indet", pct == null); b.style.width = (pct == null ? 30 : pct) + "%"; }
async function pollJob() {
  let s; try { s = await api("/api/jobs/" + E.id); } catch (e) { E.pollT = setTimeout(pollJob, 2500); return; }
  if (!E.open) return;
  if (["running", "queued"].includes(s.status)) {
    const lbl = { script: L("✍️ Script ရေးနေတယ်", "✍️ Writing the script"), voice: L("🎙️ အသံသွင်းနေတယ်", "🎙️ Recording voice"), detect_text: L("🔎 စာတွေ ရှာနေတယ်", "🔎 Finding text to blur") }[s.stage] || L("🎬 Video ထုတ်နေတယ်", "🎬 Exporting video");
    setBusy(`${lbl}${s.progress_label ? " · " + s.progress_label : ""}`, s.progress);
    E.pollT = setTimeout(pollJob, 1500); return;
  }
  E.busy = false; $("#edBusy").classList.add("hide"); $("#edExport").disabled = false;
  if (s.status === "error") return toast("❌ " + tr(s.error || ""), true);
  const r = s.result; E.job = s;
  E.subs = r.subs || []; E.total = r.total || E.total; E.voiceDirty = !!r.voice_dirty; E.finalStale = !!r.final_stale;
  if (r.narration) { const at = E.t; E.nar = new Audio(r.narration); E.nar.preload = "auto"; seek(at); }
  if (E.jobKind === "rerun") {   // the script / blur boxes were made again — load them
    E.segs = JSON.parse(JSON.stringify((r.script || {}).segments || [])); E.regs = JSON.parse(JSON.stringify(r.regions || []));
    E.title = (r.script || {}).title_my || ""; E.caption = (r.script || {}).caption || E.caption;
    E.undo = []; E.redo = []; updUndo();
    if (r.final) { E.final = r.final; $("#edFinal").src = r.final; $("#edModes").classList.remove("hide"); }
    toast("✅ " + L("ပြန်လုပ်ပြီးပါပြီ", "Redone")); renderTimeline(); renderPanel(); drawOverlay(); return;
  }
  if (E.jobKind === "export" && r.final) {
    E.final = r.final; $("#edFinal").src = r.final; $("#edModes").classList.remove("hide");
    setMode("final");
    toast("🎉 " + L("Export ပြီးပါပြီ — အောက်က Download နှိပ်ပါ", "Exported — use Download below"));
    showDone();
  } else toast("✅ " + L("အသံ အသစ် ရပြီ", "New voice ready"));
  renderTimeline(); renderPanel(); drawOverlay();
}
function showDone() {
  const sc = (E.job.result.script || {}), name = (sc.title_my || "video").slice(0, 40);
  let d = $("#edDone"); if (!d) { d = document.createElement("div"); d.id = "edDone"; d.className = "ed-done glass"; $(".ed-stagecol").appendChild(d); }
  d.innerHTML = `<a href="${E.final}" download="${esc(name)}.mp4"><button class="ok">⬇️ ${L("Video Download", "Download video")}</button></a>
    ${E.job.result.cover ? `<a href="${E.job.result.cover}" download="${esc(name)}-cover.jpg"><button>🖼️ Cover</button></a>` : ""}
    <button id="edDoneX" class="ed-icon">✕</button>`;
  $("#edDoneX").onclick = () => d.remove();
}

// ---------------------------------------------------------------- playback
function setMusic() {
  const name = E.opts.music || "";
  if (E.musName === name) return;
  if (E.mus) E.mus.pause();
  E.musName = name;
  E.mus = name ? new Audio("/assets/music/" + encodeURIComponent(name)) : null;
  if (E.mus) { E.mus.loop = true; if (E.playing) { E.mus.currentTime = E.t % 60; E.mus.play().catch(() => {}); } }
}
const range = () => [E.opts.trim_start || 0, E.opts.trim_end > (E.opts.trim_start || 0) + 0.5 ? E.opts.trim_end : E.total];
function play() {
  if (E.mode !== "live") setMode("live");
  const [a, b] = range();
  if (E.t >= b - 0.05 || E.t < a) E.t = a;
  E.playing = true; E.clock = performance.now() - E.t * 1000;
  $("#edPlay").textContent = "❚❚"; $("#edPlay").classList.add("on");
  syncMedia(true);
  const v = $("#edVid"); v.muted = !(E.opts.orig_volume > 0); v.volume = clamp(E.opts.orig_volume, 0, 1);
  if (!(E.t >= v.duration)) v.play().catch(() => {});
  if (E.nar && E.t < (E.nar.duration || 1e9)) E.nar.play().catch(() => {});
  if (E.mus) E.mus.play().catch(() => {});
  loop();
}
function pause() {
  E.playing = false;
  const p = $("#edPlay"); if (p) { p.textContent = "▶"; p.classList.remove("on"); }
  const v = $("#edVid"); if (v) v.pause();
  if (E.nar) E.nar.pause(); if (E.mus) E.mus.pause();
  cancelAnimationFrame(E.raf);
}
const toggle = () => (E.playing ? pause() : play());
function seek(t) {
  const [a, b] = range();
  E.t = clamp(t, 0, E.total);
  if (E.playing) E.clock = performance.now() - E.t * 1000;
  syncMedia(true); drawOverlay(); updClock();
  void a; void b;
}
function syncMedia(force) {
  const v = $("#edVid"); if (!v) return;
  const vd = v.duration || E.probe.duration;
  const vt = Math.min(E.t, vd - 0.04);
  if (force || Math.abs(v.currentTime - vt) > 0.3) { try { v.currentTime = Math.max(0, vt); } catch (e) {} }
  if (E.playing && E.t >= vd - 0.05 && !v.paused) v.pause();
  if (E.nar) {
    const nd = E.nar.duration || 1e9;
    if (E.t < nd && (force || Math.abs(E.nar.currentTime - E.t) > 0.3)) { try { E.nar.currentTime = E.t; } catch (e) {} }
    if (E.playing && E.t < nd && E.nar.paused) E.nar.play().catch(() => {});
  }
}
function loop() {
  if (!E.playing) return;
  E.t = (performance.now() - E.clock) / 1000;
  const [, b] = range();
  if (E.t >= b) { E.t = b; pause(); }
  syncMedia(false);
  const v = $("#edVid"); v.volume = clamp(E.opts.orig_volume, 0, 1); v.muted = !(E.opts.orig_volume > 0);
  if (E.mus) { const speaking = !!activeSub(E.t); E.mus.volume = clamp(E.opts.music_volume * 2.2 * (E.opts.duck && speaking ? 0.35 : 1), 0, 1); }
  drawOverlay(); updClock();
  E.raf = requestAnimationFrame(loop);
}
function updClock() {
  $("#edTime").textContent = fmt(E.t); $("#edDur").textContent = fmt(E.total);
  $("#edScrub").value = Math.round((E.t / Math.max(0.1, E.total)) * 1000);
  const h = $("#tlHead"); if (h) h.style.left = (E.t / E.total) * 100 + "%";
}

// ---------------------------------------------------------------- the stage (live preview of the export)
function geom() {
  const st = $("#edStage"); const W = st.clientWidth, H = st.clientHeight;
  const w = E.probe.width || 1080, h = E.probe.height || 1920;
  const near = Math.abs(w / h - 9 / 16) < 0.08;
  const sc = near ? Math.max(W / w, H / h) : Math.min(W / w, H / h);
  return { W, H, k: H / OUT_H, sc, vx: (W - w * sc) / 2, vy: (H - h * sc) / 2, vw: w * sc, vh: h * sc, near, w, h };
}
function layout() {
  const g = geom(), v = $("#edVid");
  Object.assign(v.style, { left: g.vx + "px", top: g.vy + "px", width: g.vw + "px", height: g.vh + "px" });
  $("#edBg").classList.toggle("hide", g.near || E.mode !== "live");
  E.g = g;
}
function activeSub(t) {
  // voiced timing when the voice is up to date, otherwise the script's own timing
  const useVoiced = !E.voiceDirty && E.subs.length === E.segs.length;
  for (let i = 0; i < E.segs.length; i++) {
    const s = useVoiced ? { start: E.subs[i].start, end: E.subs[i].end } : E.segs[i];
    if (t >= s.start && t < s.end) return { i, text: E.segs[i].text };
  }
  return null;
}
function autoMargin() {
  const g = E.g || geom(); const p = E.probe;
  if (!p.width || !p.height) return 300;
  let sc = Math.min(OUT_W / p.width, OUT_H / p.height);
  if (Math.abs(p.width / p.height - 9 / 16) < 0.08) sc = Math.max(OUT_W / p.width, OUT_H / p.height);
  const offY = (OUT_H - p.height * sc) / 2;
  const low = E.regs.filter((r) => r.y > 0.5);
  if (!low.length) return 300;
  const r = low.reduce((a, b) => (a.w * a.h > b.w * b.h ? a : b));
  const c = offY + (r.y + r.h / 2) * p.height * sc;
  void g;
  return Math.round(clamp(OUT_H - c - 60, 120, 900));
}
const marginPx = () => (E.opts.sub_margin === "auto" || E.opts.sub_margin === "" ? autoMargin() : +E.opts.sub_margin);
function drawOverlay() {
  if (!E.open) return;
  const g = E.g || geom(), o = E.opts, ov = $("#edOv"), t = E.t;
  if (!ov) return;
  // blur boxes
  let html = "";
  E.regs.forEach((r, i) => {
    const on = o.blur_text && t >= r.start && t <= r.end;
    const sel = i === E.selReg;
    if (!on && !sel) return;
    html += `<div class="ov-blur${on ? "" : " off"}${sel ? " sel" : ""}" data-r="${i}" style="left:${g.vx + r.x * g.vw}px;top:${g.vy + r.y * g.vh}px;width:${r.w * g.vw}px;height:${r.h * g.vh}px">${sel ? '<i class="h nw"></i><i class="h se"></i>' : ""}</div>`;
  });
  // logo
  if (o.logo && E.meta.has_logo) {
    const m = 40 * g.k, w = o.logo_width * g.k;
    const pos = { tl: `left:${m}px;top:${m + 60 * g.k}px`, tr: `right:${m}px;top:${m + 60 * g.k}px`, bl: `left:${m}px;bottom:${m + 260 * g.k}px`, br: `right:${m}px;bottom:${m + 260 * g.k}px` }[o.logo_pos] || "";
    html += `<img class="ov-logo" src="/assets/logo.png" style="${pos};width:${w}px;opacity:${o.logo_opacity}">`;
  }
  // hook title
  if (o.hook_title && E.title && t < (o.hook_seconds || 3)) {
    html += `<div class="ov-hook" style="top:${330 * g.k}px;font-size:${o.font_size * 1.15 * 0.86 * g.k}px;color:${o.hook_color || "#FFE500"}">${esc(E.title)}</div>`;
  }
  // subtitle
  const a = o.subtitles ? activeSub(t) : null;
  if (a) {
    const fs = o.font_size * 0.86 * g.k;
    const col = o.sub_color || (o.sub_style === "yellow" ? "#FFE600" : "#FFFFFF");
    html += `<div class="ov-sub st-${o.sub_style}${o.sub_animate ? " anim" : ""}${E.dragSub ? " drag" : ""}" data-sub="${a.i}" style="bottom:${marginPx() * g.k}px;left:${80 * g.k}px;right:${150 * g.k}px;font-size:${fs}px;--c:${col};--ow:${Math.max(1, (o.sub_style === "yellow" ? 6 : 5) * g.k * 0.9)}px"><span>${esc(a.text)}</span></div>`;
  }
  if (ov.dataset.h !== html) {
    const prevSub = ov.dataset.sub, curSub = a ? String(a.i) : "";
    ov.innerHTML = html; ov.dataset.h = html; ov.dataset.sub = curSub;
    if (prevSub === curSub) { const s = $(".ov-sub", ov); if (s) s.classList.remove("anim"); }
  }
  markActiveRow(a ? a.i : -1);
}
function markActiveRow(i) {
  if (E.activeRow === i) return; E.activeRow = i;
  $$(".sg-row").forEach((r) => r.classList.toggle("playing", +r.dataset.i === i));
  $$("#tlSubs .tl-block").forEach((b) => b.classList.toggle("playing", +b.dataset.i === i));
}

// drag blur boxes, subtitle height; click to select
function bindStage() {
  const st = $("#edStage");
  st.addEventListener("pointerdown", (e) => {
    if (E.mode !== "live") return;
    if (E.pointMode) { e.preventDefault(); return pointAt(e); }
    const g = E.g, rect = st.getBoundingClientRect();
    const box = e.target.closest(".ov-blur"), sub = e.target.closest(".ov-sub");
    if (box) {
      const i = +box.dataset.r, r0 = { ...E.regs[i] };
      const mode = e.target.classList.contains("h") ? (e.target.classList.contains("nw") ? "nw" : "se") : "move";
      selectReg(i, false);
      const x0 = e.clientX, y0 = e.clientY; let moved = false;
      const before = snap();
      st.setPointerCapture(e.pointerId);
      const mv = (ev) => {
        const dx = (ev.clientX - x0) / g.vw, dy = (ev.clientY - y0) / g.vh;
        if (!moved && Math.abs(ev.clientX - x0) + Math.abs(ev.clientY - y0) < 3) return;
        moved = true;
        const r = E.regs[i];
        if (mode === "move") { r.x = clamp(r0.x + dx, 0, 1 - r.w); r.y = clamp(r0.y + dy, 0, 1 - r.h); }
        else if (mode === "se") { r.w = clamp(r0.w + dx, 0.02, 1 - r.x); r.h = clamp(r0.h + dy, 0.02, 1 - r.y); }
        else { const nx = clamp(r0.x + dx, 0, r0.x + r0.w - 0.02), ny = clamp(r0.y + dy, 0, r0.y + r0.h - 0.02); r.w = r0.w + (r0.x - nx); r.h = r0.h + (r0.y - ny); r.x = nx; r.y = ny; }
        drawOverlay();
      };
      const up = () => { st.removeEventListener("pointermove", mv); st.removeEventListener("pointerup", up);
        if (moved) { E.undo.push(before); E.redo = []; afterChange(false); if (E.tab === "blur") renderPanel(); } };
      st.addEventListener("pointermove", mv); st.addEventListener("pointerup", up);
      e.preventDefault(); return;
    }
    if (sub) {
      const before = snap(); E.dragSub = true; st.setPointerCapture(e.pointerId);
      const mv = (ev) => { const fromBottom = rect.bottom - ev.clientY; E.opts.sub_margin = Math.round(clamp(fromBottom / g.k - 30, 60, 1500)); drawOverlay(); };
      const up = () => { E.dragSub = false; st.removeEventListener("pointermove", mv); st.removeEventListener("pointerup", up);
        if (snap() !== before) { E.undo.push(before); E.redo = []; afterChange(false); if (E.tab === "style") renderPanel(); } drawOverlay(); };
      st.addEventListener("pointermove", mv); st.addEventListener("pointerup", up);
      e.preventDefault(); return;
    }
    if (E.selReg >= 0) selectReg(-1); else toggle();
  });
  $("#edPlay").onclick = toggle;
  $("#edPoint").onclick = () => setPointMode(!E.pointMode);
  $("#edPointX").onclick = (e) => { e.preventDefault(); setPointMode(false); };
  $("#edScrub").oninput = (e) => seek((+e.target.value / 1000) * E.total);
}

// ---------------------------------------------------------------- timeline
function renderTimeline() {
  if (!$("#tlSubs")) return;
  const T = Math.max(0.1, E.total), pct = (x) => (x / T) * 100;
  $("#tlSubs").innerHTML = E.segs.map((s, i) => `<div class="tl-block${i === E.selSeg ? " sel" : ""}" data-i="${i}" style="left:${pct(s.start)}%;width:${Math.max(0.6, pct(s.end - s.start))}%" title="${esc(s.text)}"><span>${esc(s.text)}</span></div>`).join("");
  $("#tlBlur").innerHTML = E.regs.map((r, i) => `<div class="tl-bar${i === E.selReg ? " sel" : ""}${E.opts.blur_text ? "" : " off"}" data-r="${i}" style="left:${pct(r.start)}%;width:${Math.max(0.4, pct(Math.min(T, r.end) - r.start))}%"></div>`).join("");
  const [a, b] = range();
  $("#tlTrimL").style.width = pct(a) + "%";
  $("#tlTrimR").style.width = (100 - pct(b)) + "%";
  $("#edTL").classList.toggle("noblur", !E.regs.length);
  updClock();
}
function bindTimeline() {
  const tl = $("#edTL");
  tl.addEventListener("pointerdown", (e) => {
    const rect = $(".tl-rows", tl).getBoundingClientRect();
    const toT = (x) => clamp(((x - rect.left) / rect.width) * E.total, 0, E.total);
    const blk = e.target.closest(".tl-block"), bar = e.target.closest(".tl-bar");
    if (blk) { const i = +blk.dataset.i; selectSeg(i, true); seek(E.segs[i].start + 0.01); return; }
    if (bar) { const i = +bar.dataset.r; selectReg(i, true); seek(E.regs[i].start + 0.01); return; }
    tl.setPointerCapture(e.pointerId);
    const was = E.playing; pause(); seek(toT(e.clientX));
    const mv = (ev) => seek(toT(ev.clientX));
    const up = () => { tl.removeEventListener("pointermove", mv); tl.removeEventListener("pointerup", up); if (was) play(); };
    tl.addEventListener("pointermove", mv); tl.addEventListener("pointerup", up);
  });
}

// ---------------------------------------------------------------- side panels
function bindTabs() { $$("#edTabs button").forEach((b) => b.onclick = () => setTab(b.dataset.t)); }
function setTab(t) {
  E.tab = t;
  $$("#edTabs button").forEach((b) => b.classList.toggle("on", b.dataset.t === t));
  const on = $(`#edTabs button[data-t="${t}"]`), ind = $(".ed-tabind");
  if (on && ind) { ind.style.width = on.offsetWidth + "px"; ind.style.transform = `translateX(${on.offsetLeft}px)`; }
  renderPanel();
  const p = $("#edPanel"); p.classList.remove("swap"); void p.offsetWidth; p.classList.add("swap");
}
const sw = (key, label) => `<label class="ed-sw"><span>${label}</span><input type="checkbox" data-o="${key}" ${E.opts[key] ? "checked" : ""}></label>`;
const slider = (key, label, min, max, step, show) => `<label class="ed-sl"><span>${label}<b data-v="${key}">${show(E.opts[key])}</b></span><input type="range" data-o="${key}" min="${min}" max="${max}" step="${step}" value="${E.opts[key]}"></label>`;
const pctTxt = (v) => Math.round(v * 100) + "%";
function renderPanel() {
  const p = $("#edPanel"); if (!p) return;
  const o = E.opts;
  let h = "";
  if (E.tab === "steps") {
    h = stepsHTML();
  } else if (E.tab === "text") {
    h = `<div class="ed-voicebar${E.voiceDirty ? " show" : ""}" id="edVoiceBar"><span>🎙️ ${L("စာသား ပြောင်းထားလို့ အသံကို update လုပ်ရမယ်", "Text changed — update the voice")}</span><button class="mini ok" id="edRevoice">${L("အသံ Update", "Update voice")}</button></div>
      <button class="ed-recall" id="edRecAll"><i>🎙️</i><span><b>${L("ကိုယ့်အသံနဲ့ သွင်းမယ်", "Record with my own voice")}</b>
        <small>${L("အခမဲ့ · စာကြောင်းတွေ တစ်ကြောင်းချင်း ပေါ်လာမယ်၊ ဖတ်ပြီး Space နှိပ်ရုံပဲ", "Free · lines appear one by one — read, then press Space")} · ${E.segs.filter((x) => E.rec.has(x.text)).length}/${E.segs.length}</small></span></button>
      <label class="ed-field"><span>${L("Hook ခေါင်းစဉ် (အပေါ်ဆုံးမှာ ပြမယ်)", "Hook title (shown at the top)")}</span><input id="edTitle" value="${esc(E.title)}"></label>
      <div class="sg-list" id="sgList">${E.segs.map(segRow).join("")}</div>
      <button class="mini ed-add" id="sgAdd">＋ ${L("ဒီနေရာမှာ စာကြောင်းထည့်", "Add a line here")} (${fmt(E.t)})</button>`;
  } else if (E.tab === "style") {
    const sty = [["classic", L("အဖြူ + အနားသတ်", "White outline")], ["yellow", L("အဝါ", "Yellow")], ["box", L("အမည်းဘောက်စ်", "Dark box")]];
    h = `${sw("subtitles", L("စာတန်း ပြမယ်", "Show captions"))}
      <div class="ed-h">${L("ပုံစံ", "Look")}</div>
      <div class="ed-styles">${sty.map(([k, n]) => `<button class="ed-style st-${k}${o.sub_style === k ? " on" : ""}" data-style="${k}"><span>မင်္ဂလာပါ</span><small>${n}</small></button>`).join("")}</div>
      <div class="ed-h">${L("အရောင်", "Colour")}</div>
      <div class="ed-colors">${COLORS.map((c) => `<button class="ed-col${(o.sub_color || "") === c ? " on" : ""}" data-col="${c}" style="--c:${c || "transparent"}" title="${c || L("ပုံမှန်", "Default")}">${c ? "" : "A"}</button>`).join("")}<label class="ed-col custom" title="${L("ကြိုက်တဲ့အရောင်", "Any colour")}"><input type="color" id="edColPick" value="${o.sub_color || "#ffffff"}">🎨</label></div>
      ${slider("font_size", L("အရွယ်", "Size"), 36, 120, 1, (v) => v)}
      <label class="ed-sl"><span>${L("အမြင့်", "Height")}<b data-v="sub_margin">${o.sub_margin === "auto" ? L("အလိုအလျောက်", "Auto") : o.sub_margin}</b></span>
        <input type="range" data-o="sub_margin" min="60" max="1500" step="10" value="${marginPx()}"></label>
      <div class="ed-row"><button class="mini" id="edAutoPos" ${o.sub_margin === "auto" ? "disabled" : ""}>↺ ${L("အလိုအလျောက် နေရာ", "Auto position")}</button><span class="small">${L("Preview ပေါ်က စာတန်းကို ဆွဲပြီးလည်း ရွှေ့လို့ရတယ်", "Tip: drag the caption on the preview")}</span></div>
      ${sw("sub_animate", L("Pop-in animation", "Pop-in animation"))}
      <div class="ed-h">Hook ${L("ခေါင်းစဉ်", "title")}</div>
      ${sw("hook_title", L("အစ ပိုင်းမှာ ခေါင်းစဉ်ကြီး ပြမယ်", "Big title at the start"))}
      ${slider("hook_seconds", L("ပြမယ့်ကြာချိန်", "Show for"), 1, 10, 0.5, (v) => v + "s")}`;
  } else if (E.tab === "blur") {
    h = `${sw("blur_text", L("မူရင်း video က စာတွေကို blur လုပ်မယ်", "Blur the original video's text"))}
      <p class="small">${L("Preview ပေါ်က box ကို ဆွဲရွှေ့ပါ၊ ထောင့်ကနေ ချဲ့/ချုံ့ပါ။", "Drag a box on the preview to move it; drag a corner to resize.")}</p>
      <div class="bl-list">${E.regs.map(regRow).join("") || `<p class="small">${L("Blur box မရှိသေးပါ", "No blur boxes yet")}</p>`}</div>
      <div class="ed-row"><button class="mini ok" id="blAdd">＋ ${L("Blur box ထည့်", "Add blur box")}</button><button class="mini" id="blAddBottom">▁ ${L("အောက်ခြေ စာတန်းနေရာ", "Bottom caption area")}</button>
      ${E.regs.length ? `<button class="mini danger" id="blClear">${L("အကုန်ဖျက်", "Remove all")}</button>` : ""}</div>`;
  } else if (E.tab === "audio") {
    const voices = E.meta.voices.map((v) => `<option value="${v.id}" ${o.voice === v.id ? "selected" : ""}>${esc(LANG === "en" ? v.name_en : v.name)}</option>`).join("");
    const mus = [`<option value="">${L("မထည့်", "None")}</option>`].concat(E.meta.music.map((m) => `<option ${o.music === m ? "selected" : ""}>${esc(m)}</option>`)).join("");
    h = `<label class="ed-field"><span>${L("ပြောသံ", "Narrator voice")}</span><span class="voicebox"><select data-o="voice" id="edVoice">${voices}</select><button class="mini" data-preview="edVoice">▶</button></span></label>
      <div class="ed-voicebar${E.voiceDirty ? " show" : ""}"><span>🎙️ ${L("အသံ update လုပ်ရမယ်", "Voice needs an update")}</span><button class="mini ok" id="edRevoice">${L("အသံ Update", "Update voice")}</button></div>
      ${slider("orig_volume", L("မူရင်း video အသံ", "Original sound"), 0, 1, 0.01, pctTxt)}
      <label class="ed-field"><span>${L("နောက်ခံ သီချင်း", "Background music")}</span><select data-o="music">${mus}</select></label>
      ${E.meta.music.length ? "" : `<p class="small">${L("သီချင်း မရှိသေးပါ — Settings မှာ upload တင်ပါ", "No music yet — upload some in Settings")}</p>`}
      ${slider("music_volume", L("သီချင်း အသံ", "Music volume"), 0, 0.6, 0.01, pctTxt)}
      ${sw("duck", L("ပြောနေချိန် သီချင်း/မူရင်းအသံ လျှော့မယ်", "Lower music while the narrator talks"))}`;
  } else if (E.tab === "logo") {
    const corners = [["tl", "↖"], ["tr", "↗"], ["bl", "↙"], ["br", "↘"]];
    h = E.meta.has_logo ? `${sw("logo", L("Logo ပြမယ်", "Show logo"))}
      <div class="ed-h">${L("နေရာ", "Position")}</div>
      <div class="ed-corners">${corners.map(([k, a]) => `<button data-pos="${k}" class="${o.logo_pos === k ? "on" : ""}">${a}</button>`).join("")}</div>
      ${slider("logo_width", L("အရွယ်", "Size"), 80, 520, 4, (v) => v + "px")}
      ${slider("logo_opacity", L("ကြည်လင်မှု", "Opacity"), 0.2, 1, 0.01, pctTxt)}`
      : `<p>${L("Logo မတင်ရသေးပါ — Settings မှာ တင်ပါ", "No logo yet — upload one in Settings")}</p>`;
  } else if (E.tab === "trim") {
    const [a, b] = range();
    h = `<p class="small">${L("Export လုပ်တဲ့အခါ အစ/အဆုံးကို ဖြတ်မယ်။ Preview မှာလည်း ဒီအပိုင်းပဲ ဖွင့်မယ်။", "The export starts and ends here. The preview plays only this part.")}</p>
      <div class="ed-trim"><div><span>${L("အစ", "Start")}</span><b>${fmt(a)}</b><button class="mini" id="trA">⇤ ${L("ဒီနေရာ", "Here")}</button></div>
        <div><span>${L("အဆုံး", "End")}</span><b>${fmt(b)}</b><button class="mini" id="trB">${L("ဒီနေရာ", "Here")} ⇥</button></div></div>
      <button class="mini" id="trReset">↺ ${L("အစအဆုံး အပြည့်", "Full length")}</button>`;
  }
  p.innerHTML = h;
  if (E.tab === "steps") bindSteps(); else bindPanel();
}

// ---------------------------------------------------------------- Steps (the whole pipeline, each with Open / Redo)
function steps() {
  const r = E.job.result || {}, n = E.segs.length;
  const heard = ((r.transcript || {}).segments || []).length;
  return [
    { k: "download", n: L("Video ယူပြီး", "Video in"), st: r.source_video ? "ok" : "todo", d: r.probe ? `${fmt(r.probe.duration)} · ${r.probe.width}×${r.probe.height}` : "" },
    { k: "transcribe", n: L("စကား နားထောင်ပြီး", "Speech heard"), st: r.transcript ? "ok" : "todo", d: r.transcript ? (heard ? `${heard} ${L("ကြောင်း", "lines")}` : L("စကားသံ မပါ", "no speech")) : "" },
    { k: "check", n: L("TikTok မှာ စစ်ပြီး", "TikTok checked"), st: r.check ? "ok" : "skip", d: r.check ? ((r.check.matches || []).length ? `⚠️ ${(r.check.matches || []).length} ${L("ခု တူတာ တွေ့", "similar found")}` : L("မတွေ့ပါ", "none found")) : L("ကျော်ထား", "skipped") },
    { k: "script", n: L("Script ရေးပြီး", "Script written"), st: n ? "ok" : "todo", d: `${n} ${L("ကြောင်း", "lines")}`, acts: [["open:text", L("ဖွင့်", "Open")], ["redo:script", L("ပြန်ရေး", "Redo")]] },
    { k: "voice", n: L("အသံ ထည့်ပြီး", "Voiceover added"), st: !r.narration ? "todo" : E.voiceDirty ? "warn" : "ok",
      d: E.voiceDirty ? L("စာ ပြောင်းထားလို့ update လိုတယ်", "text changed — needs an update") : `${E.segs.filter((x) => E.rec.has(x.text)).length}/${n} ${L("ကိုယ့်အသံ", "own voice")}`, acts: [["revoice", E.voiceDirty ? L("Update", "Update") : L("ပြန်သွင်း", "Redo")]] },
    { k: "blur", n: L("မူရင်းစာ Blur ပြီး", "Original text blurred"), st: !E.opts.blur_text ? "skip" : E.regs.length ? "ok" : "todo", d: `${E.regs.length} box`, acts: [["open:blur", L("ဖွင့်", "Open")], ["redo:detect_text", L("ပြန်ရှာ", "Redo")]] },
    { k: "captions", n: L("စာတန်း", "Captions"), st: E.opts.subtitles ? "ok" : "skip", d: `${E.opts.sub_style} · ${E.opts.font_size}px`, acts: [["open:style", L("ဖွင့်", "Open")]] },
    { k: "export", n: L("Video ထုတ်ပြီး", "Video exported"), st: !E.final ? "todo" : E.finalStale ? "warn" : "ok", d: E.finalStale ? L("ပြင်ထားတာတွေ မပါသေး", "has older edits") : E.final ? "1080×1920" : "", acts: [["export", E.final ? L("ထပ်ထုတ်", "Again") : "Export"]].concat(E.final ? [["view", L("ကြည့်", "View")]] : []) },
    { k: "thumb", n: "Thumbnail", st: E.thumbUrl ? "ok" : E.thumbBusy ? "run" : "todo", d: E.thumbBusy ? L("လုပ်နေတယ်...", "making...") : "", acts: [["thumb", E.thumbUrl ? L("ပြန်လုပ်", "Again") : L("လုပ်မယ်", "Make")]].concat(E.thumbUrl ? [["thumbdl", "⬇️"]] : []) },
    { k: "post", n: L("Post စာ (caption)", "Post details"), st: E.caption.trim() ? "ok" : "todo", d: "", acts: [["post", L("ဖွင့်", "Open")]] },
  ];
}
const ICON = { ok: '<svg viewBox="0 0 16 16"><path d="M4 8.4l2.6 2.6L12 5.5"/></svg>', warn: "!", todo: "", skip: "–", run: "" };
function stepsHTML() {
  return `<ol class="st-list">${steps().map((x) => `<li class="st-${x.st}" data-k="${x.k}"><i class="st-dot">${ICON[x.st]}</i>
      <span class="st-name"><b>${esc(x.n)}</b>${x.d ? `<small>${esc(x.d)}</small>` : ""}</span>
      <span class="st-acts">${(x.acts || []).map(([a, t]) => `<button class="mini${a === "export" || a === "revoice" && x.st === "warn" ? " ok" : ""}" data-act="${a}">${esc(t)}</button>`).join("")}</span></li>`).join("")}</ol>
    <div class="st-post${E.showPost ? "" : " hide"}" id="stPost"><textarea id="stCaption" rows="4" placeholder="${L("TikTok caption + hashtag", "TikTok caption + hashtags")}">${esc(E.caption)}</textarea>
      <div class="ed-row"><button class="mini ok" id="stCopy">📋 ${L("Copy", "Copy")}</button><button class="mini" id="stAsk">✨ ${L("AI နဲ့ ပြန်ရေး", "Rewrite with AI")}</button></div></div>
    <p class="small">${L("အဆင့်တိုင်းကို ပြန်လုပ်လို့ရတယ်။ \"ပြန်ရေး/ပြန်ရှာ\" က ကိုယ်ပြင်ထားတာကို အစားထိုးမှာမို့ နှစ်ခါ နှိပ်ရမယ်။", "Any step can be redone. \"Redo\" on the script or blur replaces your edits, so it needs a second click.")}</p>`;
}
function bindSteps() {
  $$("#edPanel [data-act]").forEach((b) => b.onclick = () => stepAct(b.dataset.act, b));
  const ta = $("#stCaption");
  if (ta) ta.oninput = () => { E.caption = ta.value; scheduleSave(); };
  if ($("#stCopy")) $("#stCopy").onclick = async () => { try { await navigator.clipboard.writeText(E.caption); toast("📋 " + L("Copy ကူးပြီး", "Copied")); } catch (e) { ta.select(); } };
  if ($("#stAsk")) $("#stAsk").onclick = () => { aiShow(true); $("#aiText").value = L("TikTok caption ကို ပိုဆွဲဆောင်အောင် ပြန်ရေးပေး၊ hashtag ၅ ခု ထည့်ပေး", "Rewrite the TikTok caption to be more catchy, with 5 hashtags"); autoGrow($("#aiText")); };
}
async function stepAct(a, btn) {
  if (a.startsWith("open:")) return setTab(a.slice(5));
  if (a === "revoice") return runJob("revoice");
  if (a === "export") return runJob("export");
  if (a === "view") return setMode("final");
  if (a === "post") { E.showPost = !E.showPost; renderPanel(); if (E.showPost) $("#stCaption").focus(); return; }
  if (a === "thumbdl") { const l = document.createElement("a"); l.href = E.thumbUrl; l.download = (E.title || "thumbnail").slice(0, 40) + ".jpg"; l.click(); return; }
  if (a === "thumb") return makeThumb();
  if (a.startsWith("redo:")) {
    if (E.sure !== a) { E.sure = a; btn.textContent = L("သေချာလား? ထပ်နှိပ်", "Sure? Click again"); btn.classList.add("danger"); setTimeout(() => { if (E.sure === a) { E.sure = null; if (E.tab === "steps") renderPanel(); } }, 3500); return; }
    E.sure = null; return runJob("rerun", { from: a.slice(5) });
  }
}
async function makeThumb() {
  if (E.thumbBusy) return;
  const fd = new FormData();
  fd.append("options", JSON.stringify({ source_job: E.id, title: E.title || E.job.title || "Recap", style: "recap", count: 1, aspect: "9:16" }));
  let r; try { r = await api("/api/thumb", { method: "POST", body: fd }); } catch (e) { return toast(e.message, true); }
  E.thumbBusy = true; if (E.tab === "steps") renderPanel();
  const poll = async () => {
    let s; try { s = await api("/api/jobs/" + r.id); } catch (e) { return setTimeout(poll, 2500); }
    if (!E.open) return;
    if (["running", "queued"].includes(s.status)) return setTimeout(poll, 1500);
    E.thumbBusy = false;
    const u = ((s.result || {}).thumbs || [])[0];
    if (s.status === "error" || !u) toast("❌ Thumbnail: " + tr(s.error || ""), true);
    else { E.thumbUrl = u; save(); toast("🖼️ " + L("Thumbnail ရပြီ", "Thumbnail ready")); }
    if (E.tab === "steps") renderPanel();
  };
  poll();
}
const segRow = (s, i) => `<div class="sg-row${i === E.selSeg ? " sel" : ""}" data-i="${i}">
  <div class="sg-meta"><button class="sg-time" data-seek="${i}" title="${L("ဒီနေရာ ဖွင့်", "Play from here")}">▶ ${fmt(s.start)}</button>
    <span class="sg-dur">${(s.end - s.start).toFixed(1)}s</span>
    <span class="sg-tools"><button class="ed-icon sm" data-nudge="${i}:-0.2" title="-0.2s">⟨</button><button class="ed-icon sm" data-nudge="${i}:0.2" title="+0.2s">⟩</button>
    <button class="ed-icon sm rec-b${E.rec.has(s.text) ? " has" : ""}" data-rec="${i}" title="${E.rec.has(s.text) ? L("ကိုယ့်အသံ သွင်းပြီး — ပြန်သွင်းမယ်", "Recorded — record again") : L("ကိုယ့်အသံနဲ့ သွင်း", "Record my voice")}">🎙️</button>
    ${E.rec.has(s.text) ? `<button class="ed-icon sm" data-recdel="${i}" title="${L("ကိုယ့်အသံ ဖျက် (AI အသံ ပြန်သုံး)", "Remove my recording (use the AI voice)")}">↺</button>` : ""}
    <button class="ed-icon sm" data-split="${i}" title="${L("ခွဲ", "Split")}">✂</button><button class="ed-icon sm danger" data-del="${i}" title="${L("ဖျက်", "Delete")}">🗑</button></span></div>
  <textarea rows="2" data-text="${i}">${esc(s.text)}</textarea></div>`;
const regRow = (r, i) => `<div class="bl-row${i === E.selReg ? " sel" : ""}" data-sel="${i}"><b>#${i + 1}</b>
  <span>${fmt(r.start)} → ${r.end > E.total ? L("အဆုံး", "end") : fmt(r.end)}</span>
  <button class="mini" data-from="${i}" title="${L("ဒီနေရာကစ", "Start here")}">⇤</button><button class="mini" data-to="${i}" title="${L("ဒီနေရာမှာဆုံး", "End here")}">⇥</button>
  <button class="ed-icon sm danger" data-rdel="${i}">🗑</button></div>`;

function bindPanel() {
  const p = $("#edPanel");
  $$("[data-o]", p).forEach((inp) => {
    const k = inp.dataset.o;
    const ev = inp.type === "range" ? "input" : "change";
    inp.addEventListener(ev, () => {
      let v = inp.type === "checkbox" ? inp.checked : inp.type === "range" ? +inp.value : inp.value;
      change(() => { E.opts[k] = v; }, { coalesce: "o:" + k, voice: k === "voice" });
      const b = $(`[data-v="${k}"]`, p);
      if (b) b.textContent = k === "font_size" ? v : k === "sub_margin" ? v : k === "logo_width" ? v + "px" : k === "hook_seconds" ? v + "s" : pctTxt(v);
      if (k === "voice") refreshPanelBits();
    });
  });
  $$("[data-style]", p).forEach((b) => b.onclick = () => { change(() => { E.opts.sub_style = b.dataset.style; }); $$("[data-style]", p).forEach((x) => x.classList.toggle("on", x === b)); });
  $$("[data-col]", p).forEach((b) => b.onclick = () => { change(() => { E.opts.sub_color = b.dataset.col; }); $$(".ed-col", p).forEach((x) => x.classList.toggle("on", x === b)); });
  if ($("#edColPick")) $("#edColPick").oninput = (e) => change(() => { E.opts.sub_color = e.target.value.toUpperCase(); }, { coalesce: "col" });
  if ($("#edAutoPos")) $("#edAutoPos").onclick = () => { change(() => { E.opts.sub_margin = "auto"; }); renderPanel(); };
  $$("[data-pos]", p).forEach((b) => b.onclick = () => { change(() => { E.opts.logo_pos = b.dataset.pos; }); $$("[data-pos]", p).forEach((x) => x.classList.toggle("on", x === b)); });
  if ($("#edRevoice")) $$("#edRevoice", p).forEach((b) => b.onclick = () => runJob("revoice"));
  // text tab
  if ($("#edTitle")) $("#edTitle").oninput = (e) => change(() => { E.title = e.target.value; }, { coalesce: "title" });
  $$("[data-text]", p).forEach((ta) => {
    autoGrow(ta);
    ta.oninput = () => { const i = +ta.dataset.text; autoGrow(ta); change(() => { E.segs[i].text = ta.value; }, { coalesce: "t" + i, voice: true }); };
    ta.onfocus = () => { const i = +ta.dataset.text; selectSeg(i, false); if (!E.playing) seek(E.segs[i].start + 0.01); };
  });
  $$("[data-seek]", p).forEach((b) => b.onclick = () => { const i = +b.dataset.seek; seek(E.segs[i].start); play(); });
  $$("[data-del]", p).forEach((b) => b.onclick = () => { const i = +b.dataset.del; const row = b.closest(".sg-row"); row.classList.add("leave");
    setTimeout(() => { change(() => E.segs.splice(i, 1), { voice: true }); E.selSeg = -1; renderPanel(); }, REDUCE.matches ? 0 : 180); });
  $$("[data-split]", p).forEach((b) => b.onclick = () => splitSeg(+b.dataset.split));
  $$("[data-nudge]", p).forEach((b) => b.onclick = () => { const [i, d] = b.dataset.nudge.split(":"); change(() => { const s = E.segs[+i]; s.start = Math.max(0, +(s.start + +d).toFixed(2)); s.end = +(s.end + +d).toFixed(2); }, { voice: true }); renderPanel(); });
  if ($("#sgAdd")) $("#sgAdd").onclick = addSegAtPlayhead;
  if ($("#edRecAll")) $("#edRecAll").onclick = () => openPrompter(Math.max(0, E.selSeg));
  $$("[data-rec]", p).forEach((b) => b.onclick = () => recOne(+b.dataset.rec, b));
  $$("[data-recdel]", p).forEach((b) => b.onclick = () => busyBtn(b, async () => {
    const t = E.segs[+b.dataset.recdel].text;
    try { await api(`/api/recap/${E.id}/record/delete`, { json: { text: t } }); E.rec.delete(t); E.voiceDirty = true; renderPanel(); }
    catch (e) { toast(e.message, true); }
  }));
  // blur tab
  $$("[data-sel]", p).forEach((r) => r.onclick = (e) => { if (e.target.closest("button")) return; const i = +r.dataset.sel; selectReg(i, false); seek(E.regs[i].start + 0.01); });
  $$("[data-from]", p).forEach((b) => b.onclick = () => { const i = +b.dataset.from; change(() => { E.regs[i].start = +E.t.toFixed(2); if (E.regs[i].end <= E.regs[i].start) E.regs[i].end = E.total + 1; }); renderPanel(); });
  $$("[data-to]", p).forEach((b) => b.onclick = () => { const i = +b.dataset.to; change(() => { E.regs[i].end = Math.max(E.regs[i].start + 0.2, +E.t.toFixed(2)); }); renderPanel(); });
  $$("[data-rdel]", p).forEach((b) => b.onclick = () => delReg(+b.dataset.rdel));
  if ($("#blAdd")) $("#blAdd").onclick = () => addReg({ x: 0.2, y: 0.42, w: 0.6, h: 0.1 });
  if ($("#blAddBottom")) $("#blAddBottom").onclick = () => addReg({ x: 0.03, y: 0.70, w: 0.94, h: 0.17, start: 0 });
  if ($("#blClear")) $("#blClear").onclick = () => { change(() => { E.regs = []; }); E.selReg = -1; renderPanel(); };
  // trim tab
  if ($("#trA")) $("#trA").onclick = () => { change(() => { E.opts.trim_start = +E.t.toFixed(2); }); renderPanel(); };
  if ($("#trB")) $("#trB").onclick = () => { change(() => { E.opts.trim_end = +E.t.toFixed(2); }); renderPanel(); };
  if ($("#trReset")) $("#trReset").onclick = () => { change(() => { E.opts.trim_start = 0; E.opts.trim_end = 0; }); renderPanel(); };
}
function refreshPanelBits() { $$(".ed-voicebar").forEach((b) => b.classList.toggle("show", E.voiceDirty)); }
function autoGrow(ta) { ta.style.height = "auto"; ta.style.height = ta.scrollHeight + 2 + "px"; }
function selectSeg(i, scroll) {
  E.selSeg = i; E.selReg = -1;
  $$(".sg-row").forEach((r) => r.classList.toggle("sel", +r.dataset.i === i));
  $$("#tlSubs .tl-block").forEach((b) => b.classList.toggle("sel", +b.dataset.i === i));
  if (scroll) { if (E.tab !== "text") setTab("text"); const row = $(`.sg-row[data-i="${i}"]`); if (row) row.scrollIntoView({ block: "nearest", behavior: REDUCE.matches ? "auto" : "smooth" }); }
}
function selectReg(i, openTab) {
  E.selReg = i;
  if (openTab && E.tab !== "blur") setTab("blur");
  $$(".bl-row").forEach((r) => r.classList.toggle("sel", +r.dataset.sel === i));
  renderTimeline(); drawOverlay();
}
function addReg(r) {
  change(() => E.regs.push({ start: +E.t.toFixed(2), end: E.total + 1, kind: "manual", ...r }));
  E.selReg = E.regs.length - 1; if (E.tab !== "blur") setTab("blur"); else renderPanel(); drawOverlay();
}
function delReg(i) { change(() => E.regs.splice(i, 1)); E.selReg = -1; renderPanel(); }
function addSegAtPlayhead() {
  const t = +E.t.toFixed(2);
  const next = E.segs.find((s) => s.start > t);
  const end = next ? Math.min(t + 3, next.start - 0.05) : t + 3;
  change(() => E.segs.push({ start: t, end: Math.max(t + 0.8, end), text: L("စာကြောင်းအသစ်", "New line") }), { voice: true });
  const i = E.segs.findIndex((s) => s.start === t);
  E.selSeg = i; renderPanel();
  const ta = $(`[data-text="${i}"]`); if (ta) { ta.focus(); ta.select(); ta.closest(".sg-row").classList.add("enter"); }
}
function splitSeg(i) {
  const s = E.segs[i]; const words = s.text.split(/\s+/);
  const half = Math.max(1, Math.round(words.length / 2));
  const mid = +(s.start + (s.end - s.start) / 2).toFixed(2);
  change(() => {
    E.segs.splice(i, 1, { start: s.start, end: mid, text: words.slice(0, half).join(" ") || s.text }, { start: mid + 0.05, end: s.end, text: words.slice(half).join(" ") || "…" });
  }, { voice: true });
  renderPanel();
}

// ---------------------------------------------------------------- record my own voice (free)
const R = { stream: null, rec: null, chunks: [], t0: 0 };
async function mic() {
  if (R.stream && R.stream.active) return R.stream;
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw new Error(L("ဒီ browser မှာ mic သုံးလို့ မရပါ", "This browser can't use the microphone"));
  try { R.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
  catch (e) { throw new Error(L("Mic ခွင့်ပြုချက် လိုတယ် — browser ရဲ့ address bar က 🔒 ကနေ Microphone ကို Allow ပေးပါ", "Microphone permission is needed — allow it from the 🔒 in the address bar")); }
  return R.stream;
}
function recMime() { for (const m of ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg"]) if (window.MediaRecorder && MediaRecorder.isTypeSupported(m)) return m; return ""; }
async function recStart() {
  const st = await mic();
  R.chunks = []; const mime = recMime();
  R.rec = new MediaRecorder(st, mime ? { mimeType: mime } : undefined);
  R.rec.ondataavailable = (e) => e.data.size && R.chunks.push(e.data);
  R.rec.start(); R.t0 = performance.now();
}
function recStop() {
  return new Promise((res) => {
    if (!R.rec || R.rec.state === "inactive") return res(null);
    R.rec.onstop = () => res(new Blob(R.chunks, { type: R.rec.mimeType || "audio/webm" }));
    R.rec.stop();
  });
}
async function recUpload(i, blob) {
  const t = E.segs[i].text, fd = new FormData();
  fd.append("text", t); fd.append("file", blob, "line." + (blob.type.includes("mp4") ? "m4a" : blob.type.includes("ogg") ? "ogg" : "webm"));
  const r = await api(`/api/recap/${E.id}/record`, { method: "POST", body: fd });
  E.rec.add(t); E.voiceDirty = true;
  return r;
}
async function recOne(i, btn) {
  if (R.rec && R.rec.state === "recording") {
    btn.classList.remove("live");
    const blob = await recStop();
    try { await recUpload(i, blob); toast("🎙️ " + L(`စာကြောင်း ${i + 1} သွင်းပြီး`, `Line ${i + 1} recorded`)); }
    catch (e) { toast(e.message, true); }
    renderPanel(); refreshPanelBits(); return;
  }
  try { await recStart(); } catch (e) { return toast(e.message, true); }
  pause(); seek(E.segs[i].start + 0.01);
  btn.classList.add("live"); btn.title = L("ပြီးရင် ပြန်နှိပ်ပါ", "Click again to stop");
  toast("🔴 " + L("သွင်းနေတယ် — ဖတ်ပြီးရင် 🎙️ ကို ပြန်နှိပ်ပါ", "Recording — click 🎙️ again when done"));
}

// teleprompter: one line at a time, Space = next
function openPrompter(start) {
  pause();
  const el = document.createElement("div");
  el.id = "edRec"; el.className = "ed-rec";
  el.innerHTML = `<div class="rec-card glass">
    <header><b>🎙️ ${L("ကိုယ့်အသံနဲ့ သွင်းမယ်", "Record my voice")}</b><span id="recPos" class="small"></span><button class="ed-icon" id="recX">✕</button></header>
    <div class="rec-prev small" id="recPrev"></div>
    <div class="rec-line" id="recLine"></div>
    <div class="rec-next small" id="recNext"></div>
    <div class="rec-meter"><i id="recLvl"></i></div>
    <div class="rec-stat"><span id="recDot" class="dot"></span><span id="recTime">0.0s</span><span id="recHint" class="small"></span></div>
    <div class="rec-btns">
      <button id="recBack">⏮</button>
      <button id="recRedo">↺ ${L("ပြန်သွင်း", "Redo")}</button>
      <button class="ok big-rec" id="recGo"></button>
      <button id="recSkip">${L("ကျော်", "Skip")} ⏭</button>
    </div>
    <p class="small rec-tip">${L("Space = နောက်တစ်ကြောင်း · R = ပြန်သွင်း · Esc = ပိတ် · အသံတိတ်ရာ နေရာမှာ သွင်းပါ", "Space = next · R = redo · Esc = close · record somewhere quiet")}</p>
  </div>`;
  document.body.appendChild(el);
  requestAnimationFrame(() => el.classList.add("in"));
  const P = { i: clamp(start, 0, E.segs.length - 1), live: false, done: 0, raf: 0, pending: [] };
  const show = () => {
    const s = E.segs[P.i];
    $("#recPos").textContent = `${P.i + 1} / ${E.segs.length}`;
    $("#recPrev").textContent = P.i > 0 ? E.segs[P.i - 1].text : "";
    $("#recNext").textContent = P.i < E.segs.length - 1 ? E.segs[P.i + 1].text : "";
    const ln = $("#recLine"); ln.textContent = s.text; ln.classList.remove("swap"); void ln.offsetWidth; ln.classList.add("swap");
    $("#recHint").textContent = E.rec.has(s.text) ? "✓ " + L("သွင်းပြီးသား", "already recorded") : `~${(s.end - s.start).toFixed(1)}s`;
    $("#recGo").textContent = P.live ? "✓ " + L("ပြီး · နောက်တစ်ကြောင်း", "Done · next") : "⏺ " + L("စသွင်းမယ်", "Start");
    el.classList.toggle("live", P.live);
    seek(s.start + 0.01);
  };
  const meter = async () => {
    try {
      const st = await mic(); const ac = new (window.AudioContext || window.webkitAudioContext)();
      const an = ac.createAnalyser(); an.fftSize = 512; ac.createMediaStreamSource(st).connect(an);
      const buf = new Uint8Array(an.fftSize); P.ac = ac;
      const tick = () => { an.getByteTimeDomainData(buf); let m = 0; for (const v of buf) m = Math.max(m, Math.abs(v - 128)); $("#recLvl").style.width = Math.min(100, m * 1.6) + "%";
        if (P.live) $("#recTime").textContent = ((performance.now() - R.t0) / 1000).toFixed(1) + "s"; P.raf = requestAnimationFrame(tick); };
      tick();
    } catch (e) { toast(e.message, true); }
  };
  const begin = async () => { try { await recStart(); P.live = true; show(); } catch (e) { toast(e.message, true); } };
  const finishLine = async (advance) => {
    const i = P.i, blob = await recStop(); P.live = false;
    if (blob && blob.size > 500) {
      P.pending.push(recUpload(i, blob).then(() => { P.done++; if (E.tab === "text") renderPanel(); }).catch((e) => toast(`#${i + 1}: ` + e.message, true)));
    }
    if (advance) {
      if (P.i < E.segs.length - 1) { P.i++; await begin(); }
      else { show(); close(true); }
    } else show();
  };
  const close = (finished) => {
    if (P.live) recStop();
    cancelAnimationFrame(P.raf); if (P.ac) P.ac.close();
    if (R.stream) { R.stream.getTracks().forEach((t) => t.stop()); R.stream = null; }
    document.removeEventListener("keydown", key, true);
    el.classList.remove("in"); setTimeout(() => el.remove(), 250);
    Promise.allSettled(P.pending).then(() => { renderPanel(); refreshPanelBits();
      if (P.done && E.voiceDirty) { toast("🎙️ " + L("ကိုယ့်အသံတွေ ထည့်ပြီး narration ပြန်ပေါင်းနေတယ်...", "Putting your recordings into the narration...")); runJob("revoice"); } });
  };
  const key = (e) => {
    if (e.key === " " || e.key === "Enter") { e.preventDefault(); e.stopPropagation(); P.live ? finishLine(true) : begin(); }
    else if (e.key.toLowerCase() === "r") { e.preventDefault(); e.stopPropagation(); if (P.live) { recStop().then(begin); } else begin(); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(false); }
  };
  document.addEventListener("keydown", key, true);
  $("#recGo").onclick = () => (P.live ? finishLine(true) : begin());
  $("#recRedo").onclick = () => (P.live ? recStop().then(begin) : begin());
  $("#recSkip").onclick = async () => { if (P.live) { await recStop(); P.live = false; } if (P.i < E.segs.length - 1) { P.i++; show(); } };
  $("#recBack").onclick = async () => { if (P.live) { await recStop(); P.live = false; } if (P.i > 0) { P.i--; show(); } };
  $("#recX").onclick = () => close(false);
  show(); meter();
}

// ---------------------------------------------------------------- picture of the current frame (for Before/After and pointing)
function wrapLines(ctx, text, maxW) {
  const out = []; let line = "";
  for (const word of text.split(/(\s+)/)) {
    const tryL = line + word;
    if (ctx.measureText(tryL).width <= maxW || !line.trim()) { line = tryL; continue; }
    out.push(line.trim()); line = word.trimStart();
  }
  if (line.trim()) out.push(line.trim());
  // Burmese often has no spaces — break long lines by characters
  return out.flatMap((l) => { if (ctx.measureText(l).width <= maxW) return [l];
    const parts = []; let cur = ""; for (const ch of [...l]) { if (ctx.measureText(cur + ch).width > maxW && cur) { parts.push(cur); cur = ch; } else cur += ch; } if (cur) parts.push(cur); return parts; });
}
function renderFrame(st, W = 270) {
  const H = Math.round(W * 16 / 9), k = W / OUT_W, v = $("#edVid");
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const ctx = c.getContext("2d"), o = st.opts, t = E.t;
  ctx.fillStyle = "#000"; ctx.fillRect(0, 0, W, H);
  const w = E.probe.width || 1080, h = E.probe.height || 1920, near = Math.abs(w / h - 9 / 16) < 0.08;
  const sc = near ? Math.max(W / w, H / h) : Math.min(W / w, H / h), vw = w * sc, vh = h * sc, vx = (W - vw) / 2, vy = (H - vh) / 2;
  try {
    if (!near) { ctx.save(); ctx.filter = "blur(10px) brightness(0.55)"; const s2 = Math.max(W / w, H / h); ctx.drawImage(v, (W - w * s2) / 2, (H - h * s2) / 2, w * s2, h * s2); ctx.restore(); }
    ctx.drawImage(v, vx, vy, vw, vh);
    if (o.blur_text) st.regs.forEach((r) => { if (t < r.start || t > r.end) return;
      ctx.save(); ctx.beginPath(); ctx.rect(vx + r.x * vw, vy + r.y * vh, r.w * vw, r.h * vh); ctx.clip(); ctx.filter = "blur(7px)"; ctx.drawImage(v, vx, vy, vw, vh); ctx.restore(); });
  } catch (e) { /* video not ready */ }
  if (o.logo && E.logoImg && E.logoImg.complete && E.logoImg.naturalWidth) {
    const m = 40 * k, lw = o.logo_width * k, lh = lw * E.logoImg.naturalHeight / E.logoImg.naturalWidth;
    const x = o.logo_pos.endsWith("l") ? m : W - m - lw, y = o.logo_pos.startsWith("t") ? m + 60 * k : H - m - 260 * k - lh;
    ctx.globalAlpha = o.logo_opacity; ctx.drawImage(E.logoImg, x, y, lw, lh); ctx.globalAlpha = 1;
  }
  const font = (px) => `700 ${px}px "Noto Sans Myanmar", sans-serif`;
  ctx.textAlign = "center"; ctx.lineJoin = "round";
  if (o.hook_title && st.title && t < (o.hook_seconds || 3)) {
    const fs = o.font_size * 1.15 * 0.86 * k; ctx.font = font(fs);
    wrapLines(ctx, st.title, W * 0.86).forEach((l, i) => { const y = 330 * k + fs * (i + 1) * 1.3;
      ctx.lineWidth = Math.max(2, 6 * k); ctx.strokeStyle = "#000"; ctx.strokeText(l, W / 2, y); ctx.fillStyle = o.hook_color || "#FFE500"; ctx.fillText(l, W / 2, y); });
  }
  const sub = o.subtitles ? (() => { for (let i = 0; i < st.segs.length; i++) { const x = st.segs[i]; if (t >= x.start && t < x.end) return x.text; } return null; })() : null;
  if (sub) {
    const fs = o.font_size * 0.86 * k; ctx.font = font(fs);
    const lines = wrapLines(ctx, sub, W - 230 * k), lh = fs * 1.45, mp = (o.sub_margin === "auto" || o.sub_margin === "" ? autoMargin() : +o.sub_margin) * k;
    const cx = (80 * k + W - 150 * k) / 2, bottom = H - mp;
    lines.forEach((l, i) => { const y = bottom - (lines.length - 1 - i) * lh - fs * 0.35;
      if (o.sub_style === "box") { const tw = ctx.measureText(l).width; ctx.fillStyle = "rgba(0,0,0,.72)"; ctx.fillRect(cx - tw / 2 - 8 * k, y - fs * 1.05, tw + 16 * k, fs * 1.45); }
      else { ctx.lineWidth = Math.max(2, (o.sub_style === "yellow" ? 6 : 5) * k * 1.8); ctx.strokeStyle = "#000"; ctx.strokeText(l, cx, y); }
      ctx.fillStyle = o.sub_color || (o.sub_style === "yellow" ? "#FFE600" : "#FFFFFF"); ctx.fillText(l, cx, y); });
  }
  return c;
}
const curState = () => ({ segs: E.segs, regs: E.regs, opts: E.opts, title: E.title });
function seekWait(t) {
  return new Promise((res) => { const v = $("#edVid"); if (Math.abs(v.currentTime - t) < 0.05 && v.readyState >= 2) { seek(t); return res(); }
    const done = () => { v.removeEventListener("seeked", done); clearTimeout(tm); res(); }; const tm = setTimeout(done, 1500);
    v.addEventListener("seeked", done); seek(t); });
}

// ---------------------------------------------------------------- point at something on the preview
function setPointMode(on) {
  E.pointMode = on; pause();
  $("#edStage").classList.toggle("pointing", on); $("#edPoint").classList.toggle("on", on); $("#edPointHint").classList.toggle("hide", !on);
}
function pointAt(e) {
  const st = $("#edStage"), rect = st.getBoundingClientRect(), g = E.g || geom();
  const px = e.clientX - rect.left, py = e.clientY - rect.top;
  const x = clamp(px / rect.width, 0, 1), y = clamp(py / rect.height, 0, 1);
  const sx = (px - g.vx) / g.vw, sy = (py - g.vy) / g.vh;
  const under = document.elementsFromPoint(e.clientX, e.clientY);
  const hit = (sel) => under.find((el) => el.matches && el.matches(sel));
  let target = "", label = "";
  const sub = hit(".ov-sub"), box = hit(".ov-blur"), logo = hit(".ov-logo"), hook = hit(".ov-hook");
  if (sub) { const i = +sub.dataset.sub; target = `caption line i=${i}: "${E.segs[i].text}"`; label = L("စာတန်း", "caption") + " #" + (i + 1); }
  else if (box) { const i = +box.dataset.r; target = `blur box i=${i}`; label = "Blur #" + (i + 1); }
  else if (logo) { target = "the channel logo"; label = "Logo"; }
  else if (hook) { target = `the hook title "${E.title}"`; label = "Hook"; }
  else { const a = activeSub(E.t); target = "the video picture" + (a ? ` (caption line i=${a.i} is on screen: "${a.text}")` : ""); label = L("ပုံ", "picture"); }
  E.point = { t: +E.t.toFixed(2), x: +x.toFixed(3), y: +y.toFixed(3), target,
    src: sx >= 0 && sx <= 1 && sy >= 0 && sy <= 1 ? { x: +sx.toFixed(3), y: +sy.toFixed(3) } : null };
  const c = renderFrame(curState(), 360), ctx = c.getContext("2d");
  ctx.strokeStyle = "#ff2d2d"; ctx.lineWidth = 4; ctx.beginPath(); ctx.arc(x * c.width, y * c.height, 22, 0, Math.PI * 2); ctx.stroke();
  ctx.fillStyle = "#ff2d2d"; ctx.beginPath(); ctx.arc(x * c.width, y * c.height, 4, 0, Math.PI * 2); ctx.fill();
  try { E.pointFrame = c.toDataURL("image/jpeg", 0.8); } catch (er) { E.pointFrame = null; }
  setPointMode(false);
  $$(".ed-pin").forEach((p) => p.remove());
  const pin = document.createElement("div"); pin.className = "ed-pin"; pin.style.left = px + "px"; pin.style.top = py + "px"; st.appendChild(pin);
  $("#aiPoint").innerHTML = `<span>📍 ${fmt(E.t)} · ${esc(label)}</span><button class="ed-icon sm" id="aiPointX" title="${L("ဖယ်", "Remove")}">✕</button>`;
  $("#aiPoint").classList.remove("hide"); $("#aiPointX").onclick = clearPoint;
  aiShow(true);
  $("#aiText").placeholder = L("ဒီနေရာကို ဘာပြင်ရမလဲ — ဥပမာ \"ဒီစာကို အဝါရောင် ပြောင်း\"", "What should change here? e.g. \"make this yellow\"");
}
function clearPoint() { E.point = null; E.pointFrame = null; $("#aiPoint").classList.add("hide"); $$(".ed-pin").forEach((p) => p.remove());
  $("#aiText").placeholder = L("ဥပမာ — စာတန်းကို ပိုကြီးပြီး အဝါရောင်ပြောင်းပေး", "e.g. make the captions bigger and yellow"); }

// ---------------------------------------------------------------- AI assistant
const AI_IDEAS = () => [
  L("စာတန်းကို ပိုကြီးပြီး အဝါရောင် ပြောင်းပေး", "Make the captions bigger and yellow"),
  L("စာသားတွေကို ပိုစိတ်လှုပ်ရှားစရာ ကောင်းအောင် ပြန်ရေးပေး", "Rewrite the lines to be more exciting"),
  L("သီချင်းသံ နည်းနည်း တိုးပေး", "Turn the music up a little"),
  L("Logo ကို ဘယ်ဘက်အပေါ် ရွှေ့ပေး", "Move the logo to the top left"),
  L("အစ ၂ စက္ကန့် ဖြတ်ပေး", "Cut the first 2 seconds"),
  L("ပထမ စာကြောင်းကို hook ပိုကောင်းအောင် ပြင်ပေး", "Make the first line a stronger hook"),
];
function bindAI() {
  $("#edAIfab").onclick = () => aiShow(true);
  $("#edAIx").onclick = () => aiShow(false);
  const ta = $("#aiText");
  ta.oninput = () => autoGrow(ta);
  ta.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#aiForm").requestSubmit(); } };
  $("#aiForm").onsubmit = (e) => { e.preventDefault(); const t = ta.value.trim(); if (t) { ta.value = ""; autoGrow(ta); aiAsk(t); } };
}
function aiShow(on) {
  const a = $("#edAI"); a.classList.toggle("open", on); a.setAttribute("aria-hidden", on ? "false" : "true");
  $("#edAIfab").classList.toggle("hide", on);
  if (on) setTimeout(() => $("#aiText").focus(), 250);
}
function aiWelcome() {
  aiBubble("ai", L("မင်္ဂလာပါ 👋 ပြင်ချင်တာကို ရိုးရိုးလေး ရေးလိုက်ပါ — ကျွန်တော် ပြင်ပေးပြီး ဘာပြောင်းလဲ ပြပေးမယ်။", "Hi 👋 Tell me what to change in plain words — I'll edit it and show you what changed."));
  $("#aiChips").innerHTML = AI_IDEAS().map((t, i) => `<button style="--i:${i}">${esc(t)}</button>`).join("");
  $$("#aiChips button").forEach((b) => b.onclick = () => aiAsk(b.textContent));
}
function aiBubble(who, text, extra = "") {
  const box = $("#aiMsgs"); const d = document.createElement("div");
  d.className = "ai-msg " + who; d.innerHTML = `<div class="b">${esc(text)}</div>${extra}`;
  box.appendChild(d); box.scrollTo({ top: box.scrollHeight, behavior: REDUCE.matches ? "auto" : "smooth" });
  return d;
}
async function typeInto(el, text) {
  if (REDUCE.matches) { el.textContent = text; return; }
  el.textContent = ""; const chars = [...text]; const step = Math.max(1, Math.ceil(chars.length / 60));
  for (let i = 0; i < chars.length; i += step) { el.textContent = chars.slice(0, i + step).join(""); await sleep(16); }
}
async function aiAsk(text) {
  if (E.aiBusy) return;
  E.aiBusy = true; $("#aiSend").disabled = true; $("#aiChips").classList.add("hide");
  aiBubble("me", text);
  E.chat.push({ role: "user", text });
  const typing = aiBubble("ai typing", "", "");
  $(".b", typing).innerHTML = "<i></i><i></i><i></i>";
  const point = E.point, frame = E.pointFrame; clearPoint();
  const think = document.createElement("ul"); think.className = "ai-think"; typing.appendChild(think);
  const tSteps = [point ? L("ညွှန်ထားတဲ့ ပုံကို ကြည့်နေတယ်", "Looking at the spot you pointed at") : L("Project ကို ဖတ်နေတယ်", "Reading the project"),
    L("Script ကို ဖတ်နေတယ်", "Reading the script"), L("ဘာပြင်ရမလဲ စဉ်းစားနေတယ်", "Working out the changes"), L("စစ်နေတယ်", "Checking")];
  let ti = 0; const tick = () => { if (ti < tSteps.length) { const li = document.createElement("li"); li.textContent = tSteps[ti++]; think.appendChild(li); } };
  tick(); const tT = setInterval(tick, 2600);
  let res;
  try {
    res = await api("/api/assist", { json: { message: text, history: E.chat.slice(-8), point, frame,
      state: { segments: E.segs, regions: E.regs, options: E.opts, title: E.title, caption: E.caption, duration: E.total } } });
  } catch (e) {
    clearInterval(tT); typing.remove(); aiBubble("ai err", "⚠️ " + tr(e.message));
    E.aiBusy = false; $("#aiSend").disabled = false; return;
  }
  clearInterval(tT); think.classList.add("done");
  typing.classList.remove("typing");
  const b = $(".b", typing);
  await typeInto(b, res.reply || (res.ops.length ? L("ပြင်ပေးလိုက်ပြီ ✨", "Done ✨") : L("နားမလည်ဘူး — နည်းနည်း ထပ်ရှင်းပြပေးပါ", "I didn't get that — could you say it another way?")));
  E.chat.push({ role: "ai", text: b.textContent });
  if (res.ops && res.ops.length) {
    const before = snap();
    E.undo.push(before); E.redo = []; updUndo();
    // Before picture at the moment the change is about
    const at = point ? point.t : (() => { const o = res.ops.find((x) => x.i !== undefined && E.segs[x.i] && !String(x.op).startsWith("blur")); return o ? E.segs[o.i].start + 0.15 : E.t; })();
    pause(); await seekWait(at);
    let beforePic = null; try { beforePic = renderFrame(curState()).toDataURL("image/jpeg", 0.8); } catch (e) { /* ignore */ }
    const list = document.createElement("ul"); list.className = "ai-changes"; typing.appendChild(list);
    for (const op of res.ops) { await applyOp(op, list); await sleep(260); }
    if (res.ops.some((o) => ["text", "insert", "delete", "time"].includes(o.op) || (o.op === "set" && o.key === "voice"))) E.voiceDirty = true;
    afterChange(true);
    await seekWait(at);
    let afterPic = null; try { afterPic = renderFrame(curState()).toDataURL("image/jpeg", 0.8); } catch (e) { /* ignore */ }
    const sum = document.createElement("div"); sum.className = "ai-sum";
    sum.innerHTML = `<span class="ai-applied">● ${L("ပြင်ပြီး", "Applied")}</span> <span class="small">${res.ops.length} ${L("ခု ပြောင်းထား", res.ops.length > 1 ? "changes" : "change")}</span>`;
    typing.appendChild(sum);
    if (beforePic && afterPic) {
      const ba = document.createElement("div"); ba.className = "ai-ba";
      ba.innerHTML = `<figure><img src="${beforePic}" alt=""><figcaption>${L("အရင်", "Before")}</figcaption></figure><span>›</span><figure><img src="${afterPic}" alt=""><figcaption>${L("အခု", "After")}</figcaption></figure>`;
      typing.appendChild(ba);
      $$("img", ba).forEach((im) => im.onclick = () => seek(at));
    }
    const u = document.createElement("div"); u.className = "ai-acts";
    u.innerHTML = `<button class="mini">↺ Revert</button><button class="mini ok">▶ ${L("ကြည့်မယ်", "Play")}</button>`;
    typing.appendChild(u);
    const [ub, pb] = $$("button", u);
    ub.onclick = () => { E.redo.push(snap()); restore(before); ub.disabled = true; ub.textContent = "✓ " + L("မူလအတိုင်း ပြန်ထားပြီး", "Reverted"); typing.classList.add("undone"); };
    pb.onclick = () => { if (point) { seek(Math.max(range()[0], point.t - 1)); return play(); } const first = res.ops.find((o) => o.i !== undefined && o.op !== "delete" && !o.op.startsWith("blur")); seek(first && E.segs[first.i] ? E.segs[first.i].start : range()[0]); play(); };
  }
  $("#aiMsgs").scrollTo({ top: $("#aiMsgs").scrollHeight, behavior: REDUCE.matches ? "auto" : "smooth" });
  E.aiBusy = false; $("#aiSend").disabled = false;
}
const KEY_NAMES = () => ({ font_size: L("စာတန်း အရွယ်", "Caption size"), sub_style: L("စာတန်း ပုံစံ", "Caption look"), sub_color: L("စာတန်း အရောင်", "Caption colour"),
  sub_margin: L("စာတန်း အမြင့်", "Caption height"), subtitles: L("စာတန်း", "Captions"), sub_animate: "Animation", hook_title: "Hook title", hook_color: L("Hook အရောင်", "Hook colour"),
  hook_seconds: L("Hook ကြာချိန်", "Hook length"), blur_text: "Blur", voice: L("ပြောသံ", "Voice"), orig_volume: L("မူရင်းအသံ", "Original sound"), music: L("သီချင်း", "Music"),
  music_volume: L("သီချင်းအသံ", "Music volume"), duck: "Ducking", logo: "Logo", logo_pos: L("Logo နေရာ", "Logo position"), logo_width: L("Logo အရွယ်", "Logo size"),
  logo_opacity: L("Logo ကြည်လင်မှု", "Logo opacity"), trim_start: L("အစ ဖြတ်", "Trim start"), trim_end: L("အဆုံး", "Trim end") });
const TAB_OF = { font_size: "style", sub_style: "style", sub_color: "style", sub_margin: "style", subtitles: "style", sub_animate: "style", hook_title: "style", hook_color: "style",
  hook_seconds: "style", blur_text: "blur", voice: "audio", orig_volume: "audio", music: "audio", music_volume: "audio", duck: "audio", logo: "logo", logo_pos: "logo",
  logo_width: "logo", logo_opacity: "logo", trim_start: "trim", trim_end: "trim" };
const showV = (k, v) => (typeof v === "boolean" ? (v ? "ON" : "OFF") : k.includes("volume") || k === "logo_opacity" || k === "orig_volume" ? pctTxt(v) : k.startsWith("trim") ? fmt(v) : v === "" ? L("ပုံမှန်", "default") : String(v));
async function applyOp(op, list) {
  const li = document.createElement("li"); let target = null;
  if (op.op === "set") {
    const old = E.opts[op.key];
    if (TAB_OF[op.key] && E.tab !== TAB_OF[op.key]) setTab(TAB_OF[op.key]);
    E.opts[op.key] = op.value;
    li.innerHTML = `<b>${esc(KEY_NAMES()[op.key] || op.key)}</b> ${esc(showV(op.key, old))} → <em>${esc(showV(op.key, op.value))}</em>`;
    renderPanel(); target = $(`#edPanel [data-o="${op.key}"]`)?.closest("label") || $(`#edPanel [data-o="${op.key}"]`) || $("#edPanel .ed-styles") ;
    if (op.key === "sub_style") target = $(`#edPanel [data-style="${op.value}"]`);
    if (op.key === "sub_color") target = $("#edPanel .ed-colors");
    if (op.key === "logo_pos") target = $("#edPanel .ed-corners");
    if (op.key.startsWith("trim")) target = $("#edPanel .ed-trim");
  } else if (op.op === "text") {
    if (E.tab !== "text") setTab("text");
    const ta = $(`[data-text="${op.i}"]`); const old = E.segs[op.i].text;
    E.segs[op.i].text = op.text; selectSeg(op.i, true);
    li.innerHTML = `<b>#${op.i + 1}</b> <s>${esc(old.slice(0, 40))}</s> → <em>${esc(op.text.slice(0, 60))}</em>`;
    if (ta) { ta.classList.add("ai-writing"); ta.value = ""; for (const ch of chunks(op.text)) { ta.value += ch; autoGrow(ta); await sleep(14); } ta.classList.remove("ai-writing"); target = ta.closest(".sg-row"); }
  } else if (op.op === "time") {
    Object.assign(E.segs[op.i], { start: op.start, end: op.end });
    li.innerHTML = `<b>#${op.i + 1}</b> ${L("အချိန်", "time")} → ${fmt(op.start)}–${fmt(op.end)}`;
    if (E.tab === "text") renderPanel(); target = $(`.sg-row[data-i="${op.i}"]`);
  } else if (op.op === "delete") {
    li.innerHTML = `🗑 <b>#${op.i + 1}</b> <s>${esc((E.segs[op.i] || {}).text || "")}</s>`;
    E.segs.splice(op.i, 1); if (E.tab === "text") renderPanel();
  } else if (op.op === "insert") {
    E.segs.splice(op.after + 1, 0, { start: op.start, end: op.end, text: op.text }); E.segs.sort((a, b) => a.start - b.start);
    li.innerHTML = `＋ <em>${esc(op.text.slice(0, 60))}</em> (${fmt(op.start)})`;
    if (E.tab !== "text") setTab("text"); else renderPanel();
    target = $(`.sg-row[data-i="${E.segs.findIndex((s) => s.text === op.text)}"]`);
  } else if (op.op === "title") {
    const old = E.title; E.title = op.text; if (E.tab !== "text") setTab("text"); else renderPanel();
    li.innerHTML = `<b>Hook</b> <s>${esc(old)}</s> → <em>${esc(op.text)}</em>`; target = $("#edTitle")?.closest("label");
  } else if (op.op === "caption") {
    E.caption = op.text; E.showPost = true; if (E.tab !== "steps") setTab("steps"); else renderPanel();
    li.innerHTML = `📝 ${L("Post စာ", "Post caption")} → <em>${esc(op.text.slice(0, 60))}</em>`; target = $("#stPost");
  } else if (op.op === "blur_add") {
    E.regs.push({ kind: "manual", x: op.x, y: op.y, w: op.w, h: op.h, start: op.start, end: op.end }); E.selReg = E.regs.length - 1;
    li.innerHTML = `🌫️ ${L("Blur box အသစ်", "New blur box")}`; if (E.tab !== "blur") setTab("blur"); else renderPanel(); target = $(`.bl-row[data-sel="${E.selReg}"]`);
  } else if (op.op === "blur_set") {
    Object.assign(E.regs[op.i], Object.fromEntries(Object.entries(op).filter(([k]) => "x y w h start end".split(" ").includes(k))));
    E.selReg = op.i; li.innerHTML = `🌫️ Box #${op.i + 1} ${L("ပြင်ပြီး", "changed")}`; if (E.tab !== "blur") setTab("blur"); else renderPanel(); target = $(`.bl-row[data-sel="${op.i}"]`);
  } else if (op.op === "blur_delete") {
    E.regs.splice(op.i, 1); E.selReg = -1; li.innerHTML = `🗑 Blur box #${op.i + 1}`; if (E.tab === "blur") renderPanel();
  }
  list.appendChild(li);
  renderTimeline(); drawOverlay(); setMusic();
  if (target) { target.classList.remove("ai-flash"); void target.offsetWidth; target.classList.add("ai-flash"); target.scrollIntoView({ block: "nearest", behavior: REDUCE.matches ? "auto" : "smooth" }); }
  $("#edStage").classList.remove("ai-pulse"); void $("#edStage").offsetWidth; $("#edStage").classList.add("ai-pulse");
}
function chunks(t) { const a = [...t], n = Math.max(1, Math.ceil(a.length / 40)), out = []; for (let i = 0; i < a.length; i += n) out.push(a.slice(i, i + n).join("")); return out; }

window.openEditor = openEditor;
})();
