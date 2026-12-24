/* Studio shell: library sidebar, drag & drop, batch links, ⌘K palette, shortcuts.
   Sits on top of app.js / editor.js and only uses their public functions (showTab, openJob, pollRecap, api, …). */
(() => {
  const ICON = {
    plus: '<svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>',
    thumb: '<svg viewBox="0 0 24 24"><rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><circle cx="9" cy="10" r="1.8"/><path d="M20.5 15.5l-5-5-9 9"/></svg>',
    jobs: '<svg viewBox="0 0 24 24"><path d="M3.5 7.5a2 2 0 0 1 2-2h4l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/></svg>',
    settings: '<svg viewBox="0 0 24 24"><path d="M4 7h10M18 7h2M4 17h4M12 17h8"/><circle cx="16" cy="7" r="2"/><circle cx="10" cy="17" r="2"/></svg>',
    search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/></svg>',
    film: '<svg viewBox="0 0 24 24"><rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M7.5 4.5v15M16.5 4.5v15"/></svg>',
    moon: '<svg viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>',
    lang: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 2.5 14.4 0 17M12 3.5c-2.5 2.6-2.5 14.4 0 17"/></svg>',
    drop: '<svg viewBox="0 0 24 24"><path d="M12 4v11M7 10l5 5 5-5M4.5 19.5h15"/></svg>',
  };
  const isMac = /Mac/.test(navigator.platform);
  const KEY = isMac ? "⌘" : "Ctrl ";
  let jobsCache = [], query = "";

  // ---------------------------------------------------------------- sidebar
  const side = document.createElement("aside");
  side.className = "side"; side.id = "side";
  side.innerHTML = `
    <div class="side-brand">${$(".brand .dot").outerHTML}<span>ZatLann Studio</span></div>
    <button class="side-new" id="sideNew">${ICON.plus}<span>${L("Video အသစ်", "New video")}</span><kbd>${KEY}N</kbd></button>
    <label class="side-search">${ICON.search}<input id="sideFind" placeholder="${L("ရှာမယ်…", "Search…")}"><kbd>${KEY}K</kbd></label>
    <div class="side-h">${L("ကိုယ့် Video များ", "Library")}</div>
    <div class="side-list" id="sideList"><div class="side-sk"></div><div class="side-sk"></div><div class="side-sk"></div></div>
    <nav class="side-nav">
      <button data-go="thumb">${ICON.thumb}<span>Thumbnail</span></button>
      <button data-go="jobs">${ICON.jobs}<span>${L("အလုပ်အားလုံး", "All jobs")}</span></button>
      <button data-go="settings">${ICON.settings}<span>Settings</span></button>
    </nav>`;
  document.body.prepend(side);
  // the sidebar slides in over the page from a button in the header, and hides again (original layout stays)
  const sideBtn = document.createElement("button");
  sideBtn.type = "button"; sideBtn.className = "side-toggle"; sideBtn.id = "sideToggle";
  sideBtn.setAttribute("aria-label", "Library"); sideBtn.setAttribute("aria-controls", "side"); sideBtn.setAttribute("aria-expanded", "false");
  sideBtn.title = `${L("ကိုယ့် Video များ", "Library")} (${KEY}B)`;
  sideBtn.innerHTML = '<svg viewBox="0 0 24 24"><rect x="3.5" y="4.5" width="17" height="15" rx="3"/><path d="M9.5 4.5v15"/></svg>';
  $("header").prepend(sideBtn);
  const sideVeil = document.createElement("div"); sideVeil.className = "side-veil"; document.body.appendChild(sideVeil);
  const sideOpen = () => side.classList.contains("open");
  function setSide(on) {
    side.classList.toggle("open", on); sideVeil.classList.toggle("on", on); sideBtn.setAttribute("aria-expanded", String(on));
    if (on) { refresh && refresh(); setTimeout(() => $("#sideFind").focus({ preventScroll: true }), 220); }
  }
  sideBtn.onclick = () => setSide(!sideOpen());
  sideVeil.onclick = () => setSide(false);
  side.addEventListener("click", (e) => { if (e.target.closest("[data-open], .side-nav button, #sideNew")) setTimeout(() => setSide(false), 60); });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && sideOpen()) { setSide(false); return; }
    if ((e.metaKey || e.ctrlKey) && !e.shiftKey && e.key.toLowerCase() === "b") { e.preventDefault(); setSide(!sideOpen()); }
  });

  const statusDot = (j) => {
    if (["running", "queued"].includes(j.status)) {
      const p = j.progress == null ? 30 : Math.max(4, Math.min(100, j.progress));
      return `<i class="ring${j.progress == null ? " spin" : ""}" style="--p:${p}"></i>`;
    }
    return `<i class="sdot2 s-${j.status}"></i>`;
  };
  const when = (t) => {
    const d = (Date.now() / 1000 - t) / 60;
    if (d < 1) return L("အခုလေးတင်", "just now");
    if (d < 60) return Math.round(d) + L(" မိနစ်", " min");
    if (d < 1440) return Math.round(d / 60) + L(" နာရီ", " h");
    return new Date(t * 1000).toLocaleDateString(LANG === "en" ? "en-GB" : "my-MM", { day: "numeric", month: "short" });
  };
  function renderSide() {
    const q = query.trim().toLowerCase();
    const top = jobsCache.filter((j) => (j.kind === "recap" || j.kind === "movie") && !j.parent);
    const kids = jobsCache.filter((j) => j.parent);
    const rows = top.filter((j) => !q || (j.title || "").toLowerCase().includes(q)).slice(0, 60);
    const cur = state.recapJob;
    const html = rows.map((j) => {
      const parts = kids.filter((k) => k.parent === j.id);
      const done = parts.filter((k) => k.status === "done").length;
      const sub = j.kind === "movie" && parts.length ? `${done}/${parts.length} Part` : statusText(j.status).replace(" ✅", "");
      const thumb = j.thumb || (parts.find((k) => k.thumb) || {}).thumb;
      return `<button class="side-item${j.id === cur ? " on" : ""}" data-open="${esc(j.id)}" data-kind="${esc(j.kind)}">
        <span class="si-th">${thumb ? `<img src="${esc(thumb)}" alt="" loading="lazy">` : ICON.film}${j.kind === "movie" ? '<b class="si-k">Movie</b>' : ""}</span>
        <span class="si-tx"><b>${esc(j.title || "—")}</b><small>${statusDot(j)}${esc(sub)} · ${when(j.created)}</small></span></button>`;
    }).join("") || `<p class="side-empty">${q ? L("မတွေ့ပါ", "Nothing found") : L("Video မရှိသေး — ဘယ်ဘက်အပေါ်က New video နဲ့ စပါ", "No videos yet — start with New video")}</p>`;
    const list = $("#sideList");
    if (list.dataset.h !== html) { list.dataset.h = html; list.innerHTML = html; }
    syncHasJob();
  }
  async function refresh() {
    try { jobsCache = await api("/api/jobs"); renderSide(); } catch (e) { /* offline for a moment */ }
    const busy = jobsCache.some((j) => ["running", "queued"].includes(j.status));
    clearTimeout(refresh.t); refresh.t = setTimeout(refresh, document.hidden ? 8000 : busy ? 2000 : 6000);
  }
  function syncHasJob() {
    const has = !!state.recapJob && curTab === "recap";
    $("#tab-recap").classList.toggle("has-job", !!state.recapJob);
    $$(".side-item").forEach((b) => b.classList.toggle("on", has && b.dataset.open === state.recapJob));
    $$(".side-nav button").forEach((b) => b.classList.toggle("on", b.dataset.go === curTab));
    $("#sideNew").classList.toggle("on", curTab === "recap" && !state.recapJob);
  }
  $("#sideList").addEventListener("click", (e) => {
    const b = e.target.closest("[data-open]"); if (!b) return;
    openJob(b.dataset.open, b.dataset.kind); syncHasJob();
  });
  $$(".side-nav button").forEach((b) => b.onclick = () => { showTab(b.dataset.go); syncHasJob(); });
  $("#sideFind").oninput = (e) => { query = e.target.value; renderSide(); };

  function newVideo() {
    state.recapJob = null; store.set("recap", "");
    const v = $("#recapView"); v.innerHTML = ""; v.dataset.job = ""; v.dataset.sig = "";
    showTab("recap"); syncHasJob();
    setTimeout(() => $("#rUrl").focus(), 250);
  }
  $("#sideNew").onclick = newVideo;
  // the old tab bar's Recap button also counts as "new" when you are already looking at a project
  document.addEventListener("click", (e) => { if (e.target.closest("#tabbar, .side-nav, .side-list")) setTimeout(syncHasJob, 30); }, true);

  // ---------------------------------------------------------------- drag & drop a video anywhere
  const veil = document.createElement("div");
  veil.className = "drop-veil"; veil.innerHTML = `<div class="drop-card">${ICON.drop}<b>${L("ဒီမှာ ချလိုက်ပါ", "Drop it here")}</b><small>${L("Video ကို Recap လုပ်ဖို့ ချက်ချင်း စမယ်", "We'll start the recap right away")}</small></div>`;
  document.body.appendChild(veil);
  let depth = 0;
  const hasFile = (e) => [...(e.dataTransfer?.types || [])].includes("Files");
  window.addEventListener("dragenter", (e) => { if (!hasFile(e) || document.querySelector("#ed")) return; depth++; veil.classList.add("on"); e.preventDefault(); });
  window.addEventListener("dragover", (e) => { if (hasFile(e)) e.preventDefault(); });
  window.addEventListener("dragleave", () => { if (--depth <= 0) { depth = 0; veil.classList.remove("on"); } });
  window.addEventListener("drop", (e) => {
    if (!hasFile(e)) return;
    e.preventDefault(); depth = 0; veil.classList.remove("on");
    if (document.querySelector("#ed")) return;
    const f = [...e.dataTransfer.files].find((x) => /^video\//.test(x.type) || /\.(mp4|mov|mkv|webm|m4v|avi)$/i.test(x.name));
    if (!f) return toast(L("Video file ကို ချပါ", "Drop a video file"), true);
    newVideo();
    const dt = new DataTransfer(); dt.items.add(f); $("#rFile").files = dt.files; $("#rFile").onchange({ target: $("#rFile") });
    toast("🎬 " + f.name);
    setTimeout(() => $("#rStart").click(), 350);
  });

  // ---------------------------------------------------------------- batch: paste many links at once
  let batch = [];
  const chip = document.createElement("div"); chip.className = "batch-chip hide";
  $("#tab-recap .linkbox").after(chip);
  const showBatch = () => {
    chip.classList.toggle("hide", batch.length < 2);
    chip.innerHTML = batch.length < 2 ? "" : `<span>${L(`Link ${batch.length} ခု — တစ်ခုပြီး တစ်ခု လုပ်မယ်`, `${batch.length} links — they'll be made one after another`)}</span><button class="mini" id="batchX">✕</button>`;
    if ($("#batchX")) $("#batchX").onclick = () => { batch = []; showBatch(); };
  };
  $("#rUrl").addEventListener("paste", (e) => {
    const t = (e.clipboardData || window.clipboardData).getData("text") || "";
    const urls = [...new Set(t.match(/https?:\/\/[^\s"'<>]+/g) || [])];
    if (urls.length > 1) { e.preventDefault(); batch = urls; $("#rUrl").value = urls[0]; showBatch(); }
  });
  $("#rUrl").addEventListener("input", () => { if (batch.length && $("#rUrl").value !== batch[0]) { batch = []; showBatch(); } });
  let looping = false;
  document.addEventListener("click", async (e) => {
    if (looping || batch.length < 2 || !e.target.closest("#rStart")) return;
    e.preventDefault(); e.stopImmediatePropagation();
    looping = true; const list = batch.slice(); batch = []; showBatch();
    for (let i = 0; i < list.length; i++) {
      $("#rUrl").value = list[i];
      const btn = $("#rStart"); btn.click();
      await new Promise((r) => setTimeout(r, 400));
      for (let k = 0; k < 120 && (btn.disabled || btn.classList.contains("busy")); k++) await new Promise((r) => setTimeout(r, 250));
      toast(`✓ ${i + 1}/${list.length}`);
    }
    looping = false; refresh();
  }, true);

  // ---------------------------------------------------------------- ⌘K command palette
  const pal = document.createElement("div"); pal.className = "pal"; pal.innerHTML = `<div class="pal-card"><label>${ICON.search}<input id="palIn" placeholder="${L("ဘာလုပ်ချင်လဲ / Video ရှာ…", "Type a command or find a video…")}"></label><div class="pal-list" id="palList"></div></div>`;
  document.body.appendChild(pal);
  let palSel = 0, palItems = [];
  const commands = () => [
    { t: L("Video အသစ်", "New video"), k: `${KEY}N`, i: ICON.plus, run: newVideo },
    { t: "Thumbnail", k: `${KEY}2`, i: ICON.thumb, run: () => showTab("thumb") },
    { t: L("အလုပ်အားလုံး", "All jobs"), k: `${KEY}3`, i: ICON.jobs, run: () => showTab("jobs") },
    { t: "Settings", k: `${KEY},`, i: ICON.settings, run: () => showTab("settings") },
    { t: L("အလင်း / အမှောင် ပြောင်း", "Switch light / dark"), i: ICON.moon, run: () => $("#themeBtn").click() },
    { t: L("English ↔ မြန်မာ", "Switch language"), i: ICON.lang, run: () => $(`#langCtl button[data-lang="${LANG === "en" ? "my" : "en"}"]`).click() },
  ];
  function palRender() {
    const q = $("#palIn").value.trim().toLowerCase();
    const vids = jobsCache.filter((j) => (j.kind === "recap" || j.kind === "movie") && !j.parent && (!q || (j.title || "").toLowerCase().includes(q))).slice(0, 8)
      .map((j) => ({ t: j.title, sub: statusText(j.status), i: j.thumb ? `<img src="${esc(j.thumb)}" alt="">` : ICON.film, run: () => { openJob(j.id, j.kind); syncHasJob(); } }));
    palItems = [...commands().filter((c) => !q || c.t.toLowerCase().includes(q)), ...vids];
    palSel = Math.min(palSel, Math.max(0, palItems.length - 1));
    $("#palList").innerHTML = palItems.map((c, i) => `<button class="pal-item${i === palSel ? " on" : ""}" data-pi="${i}"><span class="pi-ic">${c.i}</span><span class="pi-t">${esc(c.t)}${c.sub ? `<small>${esc(c.sub)}</small>` : ""}</span>${c.k ? `<kbd>${c.k}</kbd>` : ""}</button>`).join("")
      || `<p class="side-empty">${L("မတွေ့ပါ", "Nothing found")}</p>`;
    $$(".pal-item").forEach((b) => { b.onclick = () => palRun(+b.dataset.pi); b.onmousemove = () => { if (palSel !== +b.dataset.pi) { palSel = +b.dataset.pi; palRender(); } }; });
  }
  function palOpen() { pal.classList.add("on"); $("#palIn").value = ""; palSel = 0; palRender(); setTimeout(() => $("#palIn").focus(), 30); }
  function palClose() { pal.classList.remove("on"); }
  function palRun(i) { const c = palItems[i]; palClose(); if (c) c.run(); }
  $("#palIn").oninput = () => { palSel = 0; palRender(); };
  $("#palIn").onkeydown = (e) => {
    if (e.key === "ArrowDown") { palSel = Math.min(palItems.length - 1, palSel + 1); palRender(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { palSel = Math.max(0, palSel - 1); palRender(); e.preventDefault(); }
    else if (e.key === "Enter") palRun(palSel);
    else if (e.key === "Escape") palClose();
  };
  pal.onclick = (e) => { if (e.target === pal) palClose(); };
  $("#sideFind").addEventListener("keydown", (e) => { if (e.key === "Enter") { const b = $(".side-item"); if (b) b.click(); } });

  // ---------------------------------------------------------------- shortcuts
  document.addEventListener("keydown", (e) => {
    const mod = isMac ? e.metaKey : e.ctrlKey;
    if (!mod || document.querySelector("#ed")) return;
    const k = e.key.toLowerCase();
    if (k === "k") { e.preventDefault(); pal.classList.contains("on") ? palClose() : palOpen(); }
    else if (k === "n") { e.preventDefault(); newVideo(); }
    else if (k === ",") { e.preventDefault(); showTab("settings"); syncHasJob(); }
    else if (["1", "2", "3", "4"].includes(k)) { e.preventDefault(); const t = ["recap", "thumb", "jobs", "settings"][+k - 1]; if (t === "recap") newVideo(); else { showTab(t); syncHasJob(); } }
  });

  document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
  refresh();
})();
