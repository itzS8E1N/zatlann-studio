// ZatLann Studio front-end (vanilla JS) — Burmese / English, light / dark, liquid tab bar
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };
let CFG = null;
const state = { recapJob: null, storyJob: null, timers: {} };

// ================= language =================
let LANG = document.documentElement.dataset.lang || "my";
const L = (my, en) => (LANG === "en" ? en : my);

// server log / error messages → English
const MSG = [
  [/^⏸️ App ပိတ်သွားလို့ ရပ်သွားတယ် — .*$/, "⏸️ Stopped because the app was closed — press Try again to continue from this step"],
  [/^App ပိတ်သွားလို့ ရပ်သွားတယ် — .*$/, "Stopped because the app was closed — press Try again to continue from where it stopped"],
  [/^🔎 TikTok မှာ ရှာနေတယ် \(၁ မိနစ်လောက်\)\.\.\.$/, "🔎 Searching TikTok (about a minute)..."],
  [/^⬇️ video ဒေါင်းနေတယ်\.\.\.$/, "⬇️ Downloading video..."],
  [/^✅ ဒေါင်းပြီး \((\d+) စက္ကန့်\)$/, "✅ Downloaded ($1 s)"],
  [/^📝 Transcript လုပ်ပြီး မြန်မာလို ပြန်နေတယ်\.\.\.$/, "📝 Transcribing and translating to Burmese..."],
  [/^✅ စကားပြော (\d+) ကြောင်း ရပြီ$/, "✅ Got $1 spoken lines"],
  [/^🔎 TikTok မှာ မြန်မာလို တင်ပြီးသားလား ရှာနေတယ်\.\.\.$/, "🔎 Checking TikTok for Burmese versions..."],
  [/^🔎 မူရင်း source \(YouTube\/Bilibili\) ရှာနေတယ်\.\.\.$/, "🔎 Looking for the original source (YouTube/Bilibili)..."],
  [/^⚠️ မြန်မာလို တင်ပြီးသား ဖြစ်နိုင်တဲ့ video (\d+) ခု တွေ့တယ် — ရွေးပေးပါ$/, "⚠️ Found $1 videos that may already be posted in Burmese — please choose"],
  [/^⚠️ TikTok ကို အလိုအလျောက် မစစ်နိုင်ပါ — link တွေနဲ့ စစ်ပြီး ရွေးပေးပါ$/, "⚠️ Couldn't check TikTok automatically — check with the links and choose"],
  [/^✅ မြန်မာလို တင်ထားတာ မတွေ့ဘူး — ဆက်လုပ်မယ်$/, "✅ No Burmese version found — continuing"],
  [/^✍️ မြန်မာ script ရေးနေတယ်\.\.\.$/, "✍️ Writing the Burmese script..."],
  [/^✅ script ရပြီ \((\d+) ပိုင်း\)$/, "✅ Script ready ($1 parts)"],
  [/^👀 script ကို စစ်ပြီး ပြင်ချင်တာပြင်၊ ပြီးရင် 'ဆက်လုပ်' နှိပ်ပါ$/, "👀 Check the script, edit what you want, then press Continue"],
  [/^🎙️ အသံသွင်းနေတယ် \((.+)\)\.\.\.$/, "🎙️ Recording voice ($1)..."],
  [/^✅ အသံ ရပြီ$/, "✅ Voice ready"],
  [/^🔤 video ထဲက စာတွေ ရှာနေတယ်\.\.\.$/, "🔤 Finding text in the video..."],
  [/^✅ blur လုပ်မယ့်နေရာ (\d+) ခု$/, "✅ $1 areas to blur"],
  [/^🎬 video ထုတ်နေတယ် \(blur \+ မြန်မာစာတန်း \+ logo\)\.\.\.$/, "🎬 Rendering (blur + Burmese subtitles + logo)..."],
  [/^🎉 ပြီးပါပြီ! Download လုပ်လို့ရပြီ$/, "🎉 Done! Ready to download"],
  [/^🎉 ပြီးပါပြီ! \((\d+) စက္ကန့်\)$/, "🎉 Done! ($1 s)"],
  [/^⏹️ ရပ်လိုက်ပြီ$/, "⏹️ Stopped"],
  [/^⬇️ မူရင်း source ကို ဒေါင်းနေတယ်: (.+)$/, "⬇️ Downloading the original source: $1"],
  [/^✍️ ဇာတ်လမ်း ရေးနေတယ်\.\.\.$/, "✍️ Writing the story..."],
  [/^✅ ဇာတ်လမ်း ရပြီ: (.*) — ဇာတ်ကောင် (\d+)၊ scene (\d+)$/, "✅ Story ready: $1 — $2 characters, $3 scenes"],
  [/^🎨 Character sheet: (.+)$/, "🎨 Character sheet: $1"],
  [/^✅ Character sheet တွေ ရပြီ — မကြိုက်တာ ပြန်ထုတ်လို့ရတယ်$/, "✅ Character sheets ready — regenerate any you don't like"],
  [/^🖼️ Scene (\d+) ပုံ ထုတ်နေတယ်\.\.\.$/, "🖼️ Making scene $1 image..."],
  [/^✅ Scene ပုံတွေ ရပြီ$/, "✅ Scene images ready"],
  [/^🎞️ Scene (\d+) animation လုပ်နေတယ်\.\.\.$/, "🎞️ Animating scene $1..."],
  [/^video ထုတ်နေဆဲ\.\.\. (\d+)s$/, "Still making video... $1s"],
  [/^✅ Animation တွေ ရပြီ$/, "✅ Animations ready"],
  [/^🎙️ Scene (\d+) အသံ သွင်းနေတယ်\.\.\.$/, "🎙️ Recording scene $1 voices..."],
  [/^✅ အသံတွေ ရပြီ$/, "✅ Voices ready"],
  [/^🎬 Scene (\d+) ပေါင်းနေတယ်\.\.\.$/, "🎬 Joining scene $1..."],
  [/^🎬 စာတန်း \+ logo \+ music ထည့်ပြီး ထုတ်နေတယ်\.\.\.$/, "🎬 Adding subtitles + logo + music and rendering..."],
  [/^❌ အမှား: /, "❌ Error: "],
  [/Gemini API key မထည့်ရသေးပါ/, "Gemini API key not set"],
  [/^video ဒေါင်းလို့ မရပါ/, "Couldn't download the video"],
  [/^Scene (\d+) ပုံ မရှိသေးပါ/, "Scene $1 has no image yet"],
  [/^Scene (\d+) video မရှိသေးပါ \(Animation လုပ်ပါ သို့ Flow clip upload တင်ပါ\)/, "Scene $1 has no video yet (animate it or upload a Flow clip)"],
  [/ပုံ မထွက်ပါ — prompt ကို policy လွတ်အောင် ပြင်ကြည့်ပါ/, "No image came out — edit the prompt to pass the policy"],
  [/video မထွက်ပါ:/, "No video came out:"],
  [/prompt ကို policy လွတ်အောင် ပြင်ပါ/, "edit the prompt to pass the policy"],
  [/limit ပြည့်သွားပြီ/, "hit its limit"],
  [/^Gemini key #(\d+) ရဲ့ quota ပြည့်နေတယ် — ခဏနေ ပြန်စမ်းပါ \(သို့\) Google AI Studio မှာ billing ဖွင့်ပါ$/, "Gemini key #$1 is out of quota — try again later, or turn on billing in Google AI Studio"],
  [/^job မရှိပါ$/, "Project not found"],
  [/^အလုပ်လုပ်နေဆဲ — ခဏစောင့်ပါ$/, "Still working — please wait"],
  [/^video link ထည့်ပါ$/, "Paste a video link"],
  [/^stage မရွေးရသေးပါ$/, "No step selected"],
  [/^login လိုတယ်$/, "Please log in"],
  [/^🌐 Google Vids ဆီ scene (\d+) ခု ပို့ပြီ — ကွန်ပျူတာ Chrome \(ZatLann extension\) က ထုတ်ပေးမယ်$/, "🌐 Sent $1 scenes to Google Vids — your computer's Chrome (ZatLann extension) will make them"],
  [/^🌐 Google Vids: Scene (\d+) ကို Chrome က ယူသွားပြီ$/, "🌐 Google Vids: Chrome picked up scene $1"],
  [/^✅ Google Vids: Scene (\d+) clip ရပြီ$/, "✅ Google Vids: scene $1 clip received"],
  [/^✅ Google Vids clip တွေ ရပြီ$/, "✅ All Google Vids clips received"],
  [/^⚠️ Google Vids: Scene (.+) မထွက်ပါ — prompt ပြင်ပြီး ပြန်လုပ်ပါ သို့ clip upload တင်ပါ$/, "⚠️ Google Vids: scene $1 failed — edit the prompt and retry, or upload a clip"],
  [/ \(ပြန်ကြိုးစားမယ်\)$/, " (will retry)"],
  [/^⏹️ Google Vids ရပ်လိုက်ပြီ$/, "⏹️ Google Vids stopped"],
  [/^ဇာတ်လမ်း မရှိသေးပါ$/, "No story yet"],
  [/^🎨 Thumbnail (\d+)\/(\d+) လုပ်နေတယ်\.\.\.$/, "🎨 Making thumbnail $1/$2..."],
  [/^✅ Thumbnail (\d+) ခု ရပြီ$/, "✅ $1 thumbnails ready"],
  [/^⚠️ AI ပုံ မရပါ \((.*)\) — template နဲ့ လုပ်မယ်$/, "⚠️ No AI picture ($1) — using a template"],
  [/^ပုံ မရှိပါ — video ရွေးပါ သို့ ပုံ upload တင်ပါ$/, "No pictures — pick a video or upload images"],
  [/^ခေါင်းစဉ် ရေးပါ$/, "Write a title"],
  [/^Gemini server အလုပ်များနေတယ် \((\d+)\)$/, "Gemini server is busy ($1)"],
  [/^📝 Whisper နဲ့ နားထောင်နေတယ် \(အခမဲ့\)\.\.\.$/, "📝 Listening with Whisper (free)..."],
  [/^📝 Whisper နဲ့ ဇာတ်ကား တစ်ကားလုံး နားထောင်နေတယ် \(အခမဲ့ — ကြာနိုင်တယ်\)\.\.\.$/, "📝 Whisper is listening to the whole movie (free — this can take a while)..."],
  [/^⚠️ Whisper မရပါ \((.*)\) — Gemini နဲ့ နားထောင်မယ်$/, "⚠️ Whisper failed ($1) — listening with Gemini instead"],
  [/^Claude API key မှားနေတယ် — Settings မှာ ပြန်ထည့်ပါ$/, "Claude API key is wrong — enter it again in Settings"],
  [/^Claude API credit ကုန်နေတယ် — platform\.claude\.com မှာ ဖြည့်ပါ$/, "Claude API credit is used up — top up at platform.claude.com"],
  [/^Claude API key က sk-ant- နဲ့ စရမယ်$/, "A Claude API key starts with sk-ant-"],
  [/^Claude API key မထည့်ရသေးပါ$/, "No Claude API key yet"],
  [/^AI key မရှိပါ — Settings မှာ Gemini သို့ Claude key ထည့်ပါ$/, "No AI key — add a Gemini or Claude key in Settings"],
  [/^🎙️ ကိုယ့်အသံ (\d+)\/(\d+) ကြောင်း သုံးထားတယ်$/, "🎙️ Using your own voice for $1/$2 lines"],
  [/^📝 ဇာတ်ကား တစ်ကားလုံးကို နားထောင်နေတယ် \((\d+) ပိုင်း\)\.\.\.$/, "📝 Listening to the whole movie ($1 chunks)..."],
  [/^🎬 ဇာတ်လမ်းကို နားလည်ပြီး Part (\d+) ပိုင်း ခွဲရေးနေတယ်\.\.\.$/, "🎬 Understanding the story and writing $1 parts..."],
  [/^✅ Part (\d+) ပိုင်း ရေးပြီး — တစ်ပိုင်းချင်း ထုတ်တော့မယ်$/, "✅ $1 parts written — making them one by one"],
  [/^🎬 Part (\d+)\/(\d+) ထုတ်နေတယ်\.\.\.$/, "🎬 Making part $1/$2..."],
  [/^✅ Part (\d+) ပြီးပြီ$/, "✅ Part $1 ready"],
  [/^⚠️ Part (\d+) မရပါ: /, "⚠️ Part $1 failed: "],
  [/^🎉 Part အားလုံး ပြီးပါပြီ!$/, "🎉 All parts are ready!"],
  [/^Part (.+) မထွက်ပါ — 'ပြန်စမ်း' နှိပ်ရင် အဲဒီ Part တွေကိုပဲ ပြန်လုပ်မယ်$/, "Part $1 failed — press Try again to redo only those parts"],
  [/^AI က Part မခွဲပေးနိုင်ပါ — ပြန်စမ်းပါ$/, "The AI couldn't split the parts — try again"],
  [/^🎞️ Part (\d+): ဇာတ်ကားထဲက အခန်း (\d+) ခန်း ဖြတ်ပြီး \((\d+) စက္ကန့်\)$/, "🎞️ Part $1: cut $2 scenes from the movie ($3 s)"],
  [/^⚠️ Gemini အသံ quota မရှိလို့ အခမဲ့ မြန်မာအသံ \(နီလာ\/သီဟ\) နဲ့ အစားထိုး သွင်းထားတယ်$/, "⚠️ No Gemini voice quota — used the free Burmese voice (Nilar/Thiha) instead"],
  [/^Gemini model တွေ အကုန် အလုပ်များနေတယ် — ခဏနေ 'ပြန်စမ်း' နှိပ်ပါ$/, "All Gemini models are busy — wait a bit, then press Try again"],
  [/^video ရွေးပါ သို့ ပုံ upload တင်ပါ$/, "Pick a video or upload pictures"],
  [/^video ရွေးပါ သို့ အကြောင်းအရာ ရေးပါ$/, "Pick a video or describe it"],
  [/^🖼️ Cover ပုံ လုပ်နေတယ်\.\.\.$/, "🖼️ Making the cover image..."],
  [/^⚠️ Cover မရပါ: /, "⚠️ Couldn't make the cover: "],
];
const tr = (s) => { if (LANG !== "en" || !s) return s ?? ""; let o = String(s); for (const [re, en] of MSG) o = o.replace(re, en); return o; };

function applyLang() {
  document.documentElement.dataset.lang = LANG;
  document.documentElement.lang = LANG === "en" ? "en" : "my";
  $$("[data-en]").forEach((el) => { if (el.dataset.my === undefined) el.dataset.my = el.textContent; el.textContent = LANG === "en" ? el.dataset.en : el.dataset.my; });
  $$("[data-en-ph]").forEach((el) => { if (el.dataset.myPh === undefined) el.dataset.myPh = el.placeholder; el.placeholder = LANG === "en" ? el.dataset.enPh : el.dataset.myPh; });
  $("#rFile").onchange({ target: $("#rFile") });
  $$("#langCtl button").forEach((b) => b.classList.toggle("on", b.dataset.lang === LANG));
  moveInd($("#langCtl"), $("#langCtl button.on"), false);
  moveInd($("#tabbar"), $("#tabbar button.on"), false);
}
$$("#langCtl button").forEach((b) => b.onclick = () => {
  if (LANG === b.dataset.lang) return;
  LANG = b.dataset.lang; store.set("lang", LANG);
  $$("#langCtl button").forEach((x) => x.classList.toggle("on", x === b));
  moveInd($("#langCtl"), b, true);
  // reload so every piece of text (also the parts drawn by code) comes back in the new language
  document.documentElement.classList.add("lang-switching");
  setTimeout(() => location.reload(), 120);
});

function toast(msg, bad) {
  const b = $("#banner");
  b.innerHTML = `<div class="${bad ? "bad" : ""}">${esc(tr(msg))}</div>`;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => { const d = b.firstElementChild; if (!d) return; d.classList.add("out"); setTimeout(() => { if (d.parentNode === b) b.innerHTML = ""; }, 320); }, 5000);
}
const REDUCE = matchMedia("(prefers-reduced-motion: reduce)");
// button shows a spinner while its action runs
async function busyBtn(btn, fn) {
  if (!btn) return fn();
  if (btn.classList.contains("busy")) return;
  btn.classList.add("busy"); btn.disabled = true;
  try { return await fn(); } finally { btn.classList.remove("busy"); btn.disabled = false; }
}

async function api(path, opts = {}) {
  const o = { ...opts };
  if (o.json !== undefined) { o.method = o.method || "POST"; o.headers = { "Content-Type": "application/json" }; o.body = JSON.stringify(o.json); delete o.json; }
  const r = await fetch(path, o);
  if (r.status === 401 && !path.startsWith("/api/login")) { location.href = "/login"; throw new Error(L("Login ပြန်ဝင်ပါ", "Please log in again")); }
  if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (e) {} throw new Error(m); }
  const ct = r.headers.get("content-type") || "";
  return ct.includes("json") ? r.json() : r;
}

// ================= theme =================
function setTheme(t) {
  document.documentElement.dataset.theme = t;
  $("#themeBtn").setAttribute("aria-checked", t === "dark");
  store.set("theme", t);
}
setTheme(document.documentElement.dataset.theme || "light");
$("#themeBtn").onclick = () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  if (!document.startViewTransition || REDUCE.matches) return setTheme(next);
  const r = $("#themeBtn").getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
  const R = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  document.startViewTransition(() => setTheme(next)).ready.then(() => {
    document.documentElement.animate({ clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${R}px at ${x}px ${y}px)`] },
      { duration: 560, easing: "cubic-bezier(.4,0,.2,1)", pseudoElement: "::view-transition-new(root)" });
  }).catch(() => {});
};

// ================= liquid indicator (tab bar + language pill) =================
function moveInd(bar, btn, animate = true) {
  if (!bar || !btn) return;
  const ind = bar.querySelector(".tab-ind, .seg-ind");
  const x = btn.offsetLeft, w = btn.offsetWidth;
  if (!ind.dataset.x || !animate || matchMedia("(prefers-reduced-motion: reduce)").matches) {
    ind.style.transition = "none";
    ind.style.width = w + "px"; ind.style.transform = `translateX(${x}px)`;
    ind.dataset.x = x; ind.dataset.w = w;
    ind.offsetWidth; ind.style.transition = "";
    return;
  }
  if (ind.classList.contains("seg-ind")) { ind.style.width = w + "px"; ind.style.transform = `translateX(${x}px)`; ind.dataset.x = x; return; }
  // the lens stretches like a drop of liquid while it travels, then settles
  const fx = +ind.dataset.x, fw = +ind.dataset.w;
  const left = Math.min(fx, x), right = Math.max(fx + fw, x + w);
  ind.getAnimations().forEach((a) => a.cancel());
  ind.animate([
    { transform: `translateX(${fx}px) scaleY(1)`, width: fw + "px" },
    { transform: `translateX(${left}px) scaleY(.86)`, width: (right - left) + "px", offset: .45 },
    { transform: `translateX(${x - (x - fx) * -0.04}px) scaleY(1.04)`, width: w * 1.04 + "px", offset: .8 },
    { transform: `translateX(${x}px) scaleY(1)`, width: w + "px" },
  ], { duration: 560, easing: "cubic-bezier(.3,.8,.3,1)" });
  ind.style.width = w + "px"; ind.style.transform = `translateX(${x}px)`;
  ind.dataset.x = x; ind.dataset.w = w;
}
window.addEventListener("resize", () => { moveInd($("#tabbar"), $("#tabbar button.on"), false); moveInd($("#langCtl"), $("#langCtl button.on"), false); });

// ================= tabs =================
const TABS = ["recap", "story", "thumb", "jobs", "settings"];
let curTab = "recap";
$$("#tabbar button").forEach((b) => b.onclick = () => showTab(b.dataset.tab));
function showTab(t, animate = true) {
  const from = TABS.indexOf(curTab), to = TABS.indexOf(t);
  const btn = $(`#tabbar button[data-tab="${t}"]`);
  $$("#tabbar button").forEach((x) => x.classList.toggle("on", x === btn));
  moveInd($("#tabbar"), btn, animate);
  $$(".tab").forEach((x) => { x.classList.remove("on", "in-left", "in-right"); });
  const sec = $("#tab-" + t);
  sec.classList.add("on");
  if (animate && from !== to) { sec.offsetWidth; sec.classList.add(to > from ? "in-right" : "in-left"); }
  if (animate) window.scrollTo({ top: 0, behavior: "smooth" });
  curTab = t;
  if (t === "jobs") loadJobs();
  if (t === "settings") renderVidsCard();
  if (t === "thumb") loadThumbSources();
  if (t === "story" && animate && !store.get("vidsAsked") && CFG && !CFG.mock) {
    store.set("vidsAsked", "1");
    vidsState().then(({ ext }) => { if (!(ext && ext.connected)) setTimeout(showVidsModal, 500); });
  }
  store.set("tab", t);
}
$$("input[type=range]").forEach((r) => { const f = () => { const b = r.parentElement.querySelector(".rv"); if (b) b.textContent = r.value; }; r.oninput = f; f(); });
$("#rFile").onchange = (e) => { const f = e.target.files && e.target.files[0]; $("#rFileName").textContent = f ? "✓ " + f.name : L("သို့မဟုတ် ဖုန်း/ကွန်ပျူတာထဲက video တင်မယ်", "or upload a video from your device"); };
$("#rUrl").onkeydown = (e) => { if (e.key === "Enter") $("#rStart").click(); };

// ================= config / voices =================
const vname = (v) => (LANG === "en" ? v.name_en || v.name : v.name);
async function loadConfig() { CFG = await api("/api/config"); fillConfig(); }
// header chip: which AI will write right now (Creatory's "Claude connected")
function aiChip() {
  const st = CFG.settings, prov = st.ai_provider || "auto", model = (st.claude_model || "").replace("claude-", "").replace(/-(\d)-(\d)$/, " $1.$2").replace(/^./, (c) => c.toUpperCase());
  let who = "", ok = true;
  if (CFG.mock) who = "Test mode";
  else if (prov === "gemini") { who = "Gemini"; ok = !!CFG.gemini; }
  else if (prov === "claude" && CFG.claude) who = "Claude API · " + model;
  else if (prov === "agy" && CFG.agy) who = "Gemini · AI Pro";
  else if (CFG.claude_code) who = "Claude Code · " + model;
  else if (CFG.agy) who = "Gemini · AI Pro";
  else if (CFG.gemini) who = "Gemini";
  else if (CFG.claude) who = "Claude API · " + model;
  else { who = L("AI မချိတ်ရသေး", "No AI connected"); ok = false; }
  const c = $("#aiChip"); c.classList.toggle("off", !ok);
  const t = $("#aiChipT"); if (t.textContent !== who) swapText(t, who);
  c.title = ok ? L("AI ချိတ်ထားပြီ", "AI connected") + " — " + who : L("Settings မှာ AI ချိတ်ပါ", "Connect an AI in Settings");
}
// text state swap with a soft blur (from the 20-transitions video)
function swapText(el, txt) {
  if (REDUCE.matches || !el.textContent) { el.textContent = txt; return; }
  el.classList.add("swap-out");
  setTimeout(() => { el.textContent = txt; el.classList.remove("swap-out"); el.classList.add("swap-in"); setTimeout(() => el.classList.remove("swap-in"), 260); }, 140);
}
$("#aiChip").onclick = () => { showTab("settings"); setTimeout(() => { const c = $("#aiTrans"); if (c) c.closest(".card").scrollIntoView({ behavior: "smooth", block: "start" }); }, 250); };
$("#saveFolderGo").onclick = () => busyBtn($("#saveFolderGo"), async () => {
  try { await api("/api/settings", { json: { auto_save: $("#autoSave").checked, save_folder: $("#saveFolder").value.trim() } }); toast(L("သိမ်းပြီးပါပြီ", "Saved")); loadConfig(); }
  catch (e) { toast(e.message, true); }
});
function fillConfig() {
  if (!CFG) return;
  const opts = CFG.voices.map((v) => `<option value="${v.id}" ${v.ready ? "" : "disabled"}>${esc(vname(v))}${v.ready ? "" : L(" (Gemini key လို)", " (needs Gemini key)")}</option>`).join("");
  $$(".voiceSel").forEach((s) => { const cur = s.value; s.innerHTML = opts; s.value = cur || CFG.settings.default_voice; });
  const mus = `<option value="">${L("— မထည့် —", "— none —")}</option>` + CFG.music.map((m) => `<option>${esc(m)}</option>`).join("");
  $$(".musicSel").forEach((s) => { const cur = s.value; s.innerHTML = mus; s.value = cur; });
  $("#musicList").innerHTML = CFG.music.map((m) => `<li>${esc(m)}</li>`).join("") || `<li>${L("မရှိသေး", "None yet")}</li>`;
  const st = CFG.settings;
  aiChip();
  $("#saveCard").classList.toggle("hide", !CFG.local);
  if (CFG.local) { $("#autoSave").checked = st.auto_save !== false; $("#saveFolder").value = st.save_folder || ""; }
  $("#logoPos").value = st.logo_pos; $("#logoWidth").value = st.logo_width; $("#logoOpacity").value = st.logo_opacity; $("#logoOpacity").oninput();
  $("#defVoice").value = st.default_voice;
  if (CFG.has_logo) { const u = "/assets/logo.png?" + Date.now(); $("#logoImg").src = u; $("#hdrLogo").src = u; $("#hdrLogo").style.display = "block"; $("#hdrDot").style.display = "none"; }
  $("#voiceGrid").innerHTML = CFG.voices.map((v) => `<button ${v.ready ? "" : "disabled"} data-pv="${v.id}">▶ ${esc(vname(v))}</button>`).join("");
  $$("#voiceGrid button").forEach((b) => b.onclick = () => preview(b.dataset.pv, $("#pvText").value, b));
  $("#aiTrans").value = st.transcriber || "gemini"; $("#aiWModel").value = st.whisper_model || "small";
  $("#aiProv").value = st.ai_provider || "auto"; $("#aiCModel").value = st.claude_model || "claude-sonnet-5-5";
  $("#aiKeyNow").innerHTML = (CFG.claude_key ? `✅ Claude key: <b>${esc(CFG.claude_key)}</b> · <a href="#" id="aiKeyDel">${L("ဖျက်", "remove")}</a>` : "") +
    (CFG.whisper ? "" : `⚠️ ${L("Whisper မတင်ရသေးပါ — update.sh run ပါ", "Whisper not installed yet — run update.sh")}`);
  $("#ccNow").innerHTML = CFG.claude_code
    ? `<span class="dot-on"></span><b>Claude Code</b> ✓ ${qhelp("ရှိတယ် — Claude subscription နဲ့ ရေးမယ် (API ပိုက်ဆံ မကုန်)", "Found — writes with your Claude subscription (no API bill)")}`
    : `— Claude Code ${L("မရှိ", "not found")} ${qhelp("Mac မှာ start-mac.sh နဲ့ ဖွင့်ရင် သုံးလို့ရတယ်။", "Available when you run it on your Mac with start-mac.sh.")}`;
  $("#ccTest").classList.toggle("hide", !CFG.claude_code);
  $("#agyNow").innerHTML = CFG.agy
    ? `<span class="dot-on"></span><b>Gemini (agy)</b> ✓ ${qhelp("ရှိတယ် — Google AI Pro account နဲ့ script ရေးမယ်။ အသံအတွက်တော့ မဟုတ်ပါ (အသံက Gemini API key လို)။", "Found — writes scripts with your Google AI Pro account. Not for voices (voices need a Gemini API key).")}`
    : `— Gemini (agy) ${L("မရှိ", "not found")} ${qhelp("Terminal မှာ: curl -fsSL https://antigravity.google/cli/install.sh | bash ပြီးရင် agy ဖွင့်ပြီး login ဝင်ပါ။", "In Terminal: curl -fsSL https://antigravity.google/cli/install.sh | bash, then run agy and sign in.")}`;
  $("#agyTest").classList.toggle("hide", !CFG.agy);
  $("#agyModel").value = st.agy_model || "";
  $("#gKey").placeholder = CFG.gemini_key ? "✅ " + CFG.gemini_key : "AIza… / AQ.…";
  if ($("#aiKeyDel")) $("#aiKeyDel").onclick = async (e) => { e.preventDefault(); await api("/api/settings", { json: { claude_key: "-" } }); loadConfig(); };
  $("#sysInfo").textContent = `Gemini keys: ${CFG.gemini_keys}   Claude API: ${CFG.claude ? "✅" : "—"}   Claude Code: ${CFG.claude_code ? "✅" : "—"}   agy: ${CFG.agy ? "✅" : "—"}   ${L("စာရေး", "Writer")}: ${CFG.settings.ai_provider}   Whisper: ${CFG.whisper ? "✅" : "—"}\n` +
    `Models: ${JSON.stringify(CFG.models, null, 1)}\n` + (CFG.mock ? L("⚠️ MOCK_MODE — AI အစစ် မသုံးပါ (စမ်းသပ်ရန်)", "⚠️ MOCK_MODE — no real AI (testing)") : "");
  if (!CFG.gemini && !CFG.claude && !CFG.claude_code && !CFG.agy && !CFG.mock) toast(L("⚠️ Gemini API key မထည့်ရသေးဘူး — .env ထဲ GEMINI_API_KEYS ထည့်ပါ", "⚠️ Gemini API key not set — add GEMINI_API_KEYS to .env"), true);
}
async function preview(voice, text, btn) {
  const old = btn ? btn.innerHTML : ""; if (btn) btn.innerHTML = `<span class="spinner"></span>`;
  try {
    const r = await fetch("/api/voice-preview", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ voice, text }) });
    if (!r.ok) throw new Error((await r.json()).detail);
    const p = $("#player"); p.src = URL.createObjectURL(await r.blob()); p.play();
  } catch (e) { toast(L("အသံ နမူနာ မရပါ: ", "Couldn't play the sample: ") + tr(e.message), true); }
  if (btn) btn.innerHTML = old;
}
document.addEventListener("click", (e) => {
  const rv = e.target.closest("[data-reveal]");
  if (rv) { api(`/api/recap/${rv.dataset.reveal}/reveal`, { method: "POST" }).catch((er) => toast(er.message, true)); return; } const b = e.target.closest("[data-preview]"); if (b) preview($("#" + b.dataset.preview).value, null, b); });

// ================= settings =================
$("#aiSave").onclick = (e) => busyBtn(e.currentTarget, async () => {
  try {
    const body = { transcriber: $("#aiTrans").value, whisper_model: $("#aiWModel").value, ai_provider: $("#aiProv").value, claude_model: $("#aiCModel").value, agy_model: $("#agyModel").value.trim() };
    if ($("#aiKey").value.trim()) body.claude_key = $("#aiKey").value.trim();
    if ($("#gKey").value.trim()) body.gemini_key = $("#gKey").value.trim();
    await api("/api/settings", { json: body });
    $("#aiKey").value = ""; $("#gKey").value = ""; toast(L("သိမ်းပြီး ✅", "Saved ✅")); loadConfig();
  } catch (er) { toast(er.message, true); }
});
$("#aiTest").onclick = (e) => busyBtn(e.currentTarget, async () => {
  try {
    if ($("#aiKey").value.trim()) { await api("/api/settings", { json: { claude_key: $("#aiKey").value.trim() } }); $("#aiKey").value = ""; loadConfig(); }
    const r = await api("/api/ai/test", { json: { provider: "claude" } });
    toast("✅ Claude: " + (r.reply || "OK"));
  } catch (er) { toast(er.message, true); }
});
$("#ccTest").onclick = (e) => busyBtn(e.currentTarget, async () => {
  try { const r = await api("/api/ai/test", { json: { provider: "claude_code" } }); toast("✅ Claude Code: " + (r.reply || "OK")); }
  catch (er) { toast(er.message, true); }
});
$("#agyTest").onclick = (e) => busyBtn(e.currentTarget, async () => {
  try { await api("/api/settings", { json: { agy_model: $("#agyModel").value.trim() } }); const r = await api("/api/ai/test", { json: { provider: "agy" } }); toast("✅ Gemini: " + (r.reply || "OK")); }
  catch (er) { toast(er.message, true); }
});
$("#gTest").onclick = (e) => busyBtn(e.currentTarget, async () => {
  try {
    if ($("#gKey").value.trim()) { await api("/api/settings", { json: { gemini_key: $("#gKey").value.trim() } }); $("#gKey").value = ""; loadConfig(); }
    const r = await api("/api/ai/test", { json: { provider: "gemini" } }); toast("✅ Gemini API: " + (r.reply || "OK"));
  } catch (er) { toast(er.message, true); }
});
$("#saveSettings").onclick = async () => {
  await api("/api/settings", { json: { logo_pos: $("#logoPos").value, logo_width: +$("#logoWidth").value, logo_opacity: +$("#logoOpacity").value, default_voice: $("#defVoice").value } }).catch((e) => toast(e.message, true));
  toast(L("သိမ်းပြီးပါပြီ ✅", "Saved ✅")); loadConfig();
};
$("#logoFile").onchange = async (e) => { const fd = new FormData(); fd.append("file", e.target.files[0]); try { await api("/api/settings/logo", { method: "POST", body: fd }); toast(L("Logo တင်ပြီး ✅", "Logo uploaded ✅")); loadConfig(); } catch (er) { toast(er.message, true); } };
$("#musicFile").onchange = async (e) => { const fd = new FormData(); fd.append("file", e.target.files[0]); try { await api("/api/settings/music", { method: "POST", body: fd }); toast(L("Music တင်ပြီး ✅", "Music uploaded ✅")); loadConfig(); } catch (er) { toast(er.message, true); } };

// ================= jobs list =================
async function loadJobs() {
  const list = await api("/api/jobs").catch(() => []);
  $("#jobList").innerHTML = `<div class="joblist">` + (list.map((j) => `<div class="j" data-id="${esc(j.id)}" data-kind="${esc(j.kind)}">
    <span>${{ recap: "📱", movie: "🎬", story: "🍓", thumb: "🖼️" }[j.kind] || "•"}</span><span class="t">${esc(j.title)}</span><span class="pill ${j.status}">${statusText(j.status)}</span>
    ${j.kind === "recap" && j.status === "done" ? `<button class="mini j-edit" data-edit="${esc(j.id)}">✏️ ${L("Editor", "Editor")}</button>` : ""}
    <span class="small">${new Date(j.created * 1000).toLocaleString(LANG === "en" ? "en-GB" : "my-MM")}</span></div>`).join("") || `<p class='small'>${L("မရှိသေး", "Nothing yet")}</p>`) + `</div>`;
  $$("#jobList [data-edit]").forEach((b) => b.onclick = (e) => { e.stopPropagation(); window.openEditor && window.openEditor(b.dataset.edit); });
  $$("#jobList .j").forEach((d, i) => {
    d.style.setProperty("--i", Math.min(i, 8)); d.classList.add("enter");
    d.addEventListener("animationend", () => d.classList.remove("enter"), { once: true });
    d.onclick = () => openJob(d.dataset.id, d.dataset.kind);
  });
}
function openJob(id, kind) {
  if (kind === "thumb") { state.thumbJob = id; showTab("thumb"); pollThumb(); store.set("thumb", id); return; }
  if (kind === "movie") kind = "recap";
  if (kind === "recap") { state.recapJob = id; showTab("recap"); pollRecap(); }
  else { state.storyJob = id; showTab("story"); pollStory(true); }
  store.set(kind, id);
}
const statusText = (s) => ({
  queued: L("စောင့်နေ", "Queued"), running: L("လုပ်နေတယ်", "Working"), done: L("ပြီးပြီ ✅", "Done ✅"), ready: L("အဆင်သင့်", "Ready"),
  waiting_vids: L("Google Vids စောင့်နေ", "Waiting for Google Vids"), error: L("အမှား", "Error"), need_choice: L("ရွေးပေးပါ", "Choose"), review_script: L("Script စစ်ပါ", "Check script"), stopped: L("ရပ်ထား", "Stopped"),
}[s] || s);
const STATUS_HTML = `<div class="status"><span class="pill"></span><span class="spinner"></span><b class="msg"></b><span class="pct"></span></div>
  <div class="prog"><i></i></div><div class="steps"></div><p class="errline"></p>
  <details class="logbox"><summary>Log</summary><div class="log"></div></details>`;
function patchStatus(root, s, stages, names) {
  if (!root) return;
  if (!root.dataset.built) { root.innerHTML = STATUS_HTML; root.dataset.built = "1"; }
  const busy = s.status === "running" || s.status === "queued" || s.status === "waiting_vids";
  const pill = $(".pill", root); pill.className = "pill " + s.status; pill.textContent = statusText(s.status);
  $(".spinner", root).style.display = busy ? "" : "none";
  const msg = tr(s.message || "") + (busy && s.progress_label ? ` · ${s.progress_label}` : "");
  const m = $(".msg", root); if (m.dataset.t !== msg) { m.dataset.t = msg; swapText(m, msg); }
  // number pop-in: only the digits that changed jump in, one after another
  const pc = $(".pct", root), pv = busy && s.progress != null ? Math.round(s.progress) + "%" : "";
  if (pc.dataset.v !== pv) {
    const old = pc.dataset.v || "";
    pc.innerHTML = [...pv].map((d, i) => `<i${old[i] !== d || old.length !== pv.length ? ` class="pop" style="animation-delay:${i * 45}ms"` : ""}>${d}</i>`).join("");
    pc.dataset.v = pv;
  }
  const prog = $(".prog", root);
  prog.classList.toggle("on", busy);
  prog.classList.toggle("indet", busy && (s.progress === null || s.progress === undefined));
  $("i", prog).style.width = (busy && s.progress != null ? s.progress : busy ? 30 : 0) + "%";
  const idx = stages.indexOf(s.stage), nm = names();
  const st = $(".steps", root);
  if (st.children.length !== stages.length) st.innerHTML = stages.map((x) => `<span data-s="${x}"></span>`).join("");
  [...st.children].forEach((el, i) => {
    const cls = i < idx || s.status === "done" ? "past" : i === idx && s.status !== "done" ? (busy ? "cur run" : "cur") : "";
    const key = cls + "|" + (nm[stages[i]] || stages[i]);
    if (el.dataset.k === key) return;
    el.dataset.k = key; el.className = cls;
    el.innerHTML = `<i class="sdot">${cls === "past" ? '<svg viewBox="0 0 16 16"><path d="M4 8.4l2.6 2.6L12 5.5"/></svg>' : ""}</i><b>${esc(nm[stages[i]] || stages[i])}</b>`;
  });
  const er = $(".errline", root), errTxt = s.status === "error" ? "❌ " + tr(s.error) : "";
  if (er.dataset.t !== errTxt + s.id) {
    er.dataset.t = errTxt + s.id;
    er.innerHTML = errTxt ? `<span>${esc(errTxt)}</span> <button class="mini retry" data-retry="${esc(s.id)}">🔄 ${L("ပြန်စမ်း", "Try again")}</button>` : "";
  }
  er.style.display = s.status === "error" ? "" : "none";
  const logHtml = (s.log || []).slice().reverse().map((l) => esc(tr(l.msg))).join("<br>");
  const lg = $(".log", root); if (lg.dataset.h !== logHtml) { lg.innerHTML = logHtml; lg.dataset.h = logHtml; }
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-retry]"); if (!b) return;
  busyBtn(b, async () => {
    try { await api(`/api/jobs/${b.dataset.retry}/retry`, { method: "POST" }); toast(L("ပြန်စနေပြီ", "Running again")); [pollRecap, pollStory, pollThumb].forEach((f) => { try { f(); } catch (_) {} }); }
    catch (er) { toast(er.message, true); }
  });
});
function poll(key, fn, ms = 2500) { clearTimeout(state.timers[key]); state.timers[key] = setTimeout(fn, ms); }

// ================= Function 1: Recap =================
function recapOptions() {
  return {
    mode: $("#rMode").value, voice: $("#rVoice").value, tone: $("#rTone").value, music: $("#rMusic").value,
    check_duplicates: $("#rCheck").checked, remove_voice: $("#rNoVoice").checked, review_script: $("#rReview").checked, blur_text: $("#rBlur").checked,
    blur_bottom: $("#rBlurBottom").checked, subtitles: $("#rSubs").checked, hook_title: $("#rHook").checked, logo: $("#rLogo").checked,
    orig_volume: +$("#rOrig").value, music_volume: +$("#rMusicVol").value, font_size: +$("#rFont").value,
    sub_style: $("#rSubStyle").value, sub_animate: $("#rSubAnim").checked, duck: $("#rDuck").checked,
  };
}
// movie recap (series) vs short video recap
let KIND = store.get("kind") || "movie";
function setKind(k, animate = true) {
  KIND = k; store.set("kind", k); document.body.dataset.kind = k;
  const btn = $(`#rKind button[data-k="${k}"]`);
  $$("#rKind button").forEach((b) => b.classList.toggle("on", b === btn));
  moveInd($("#rKind"), btn, animate);
  $("#rUrl").placeholder = k === "movie" ? L("YouTube / Bilibili / Facebook ဇာတ်ကား link", "YouTube / Bilibili / Facebook movie link") : "TikTok / YouTube / Douyin / Facebook link";
}
$$("#rKind button").forEach((b) => b.onclick = () => setKind(b.dataset.k));
setKind(KIND, false);
window.addEventListener("load", () => setKind(KIND, false));
function movieOptions() { return { ...recapOptions(), parts: +$("#mParts").value, part_sec: +$("#mSec").value, review_script: false }; }
// input clear: the text dissolves piece by piece instead of vanishing
function dissolveInput(inp) {
  const txt = inp.value; inp.value = "";
  if (!txt || REDUCE.matches) return;
  const cs = getComputedStyle(inp), r = inp.getBoundingClientRect(), host = inp.parentElement.getBoundingClientRect();
  const ghost = document.createElement("div"); ghost.className = "dissolve";
  Object.assign(ghost.style, { left: r.left - host.left + "px", top: r.top - host.top + "px", width: r.width + "px", height: r.height + "px",
    font: cs.font, paddingLeft: cs.paddingLeft, letterSpacing: cs.letterSpacing });
  const parts = txt.match(/.{1,6}/g) || [txt];
  ghost.innerHTML = parts.map((p, i) => `<span style="animation-delay:${i * 22}ms">${esc(p)}</span>`).join("");
  inp.parentElement.style.position = "relative"; inp.parentElement.appendChild(ghost);
  setTimeout(() => ghost.remove(), parts.length * 22 + 500);
}
function shake(el) { el.classList.remove("shake"); void el.offsetWidth; el.classList.add("shake"); setTimeout(() => el.classList.remove("shake"), 520); }
// peak-end: a short confetti burst that lands on the button
function confetti(target) {
  if (!target || REDUCE.matches) return;
  const b = target.getBoundingClientRect(), cx = b.left + b.width / 2, cy = b.top + b.height / 2;
  const cols = ["#FFD43B", "#FFFFFF", "#FF6A5E", "#4CC98E", "#9DB1FF"];
  for (let i = 0; i < 34; i++) {
    const c = document.createElement("i"); c.className = "confetti";
    const a = Math.random() * Math.PI * 2, d = 120 + Math.random() * 160;
    c.style.cssText = `left:0;top:0;background:${cols[i % cols.length]};--x0:${cx + Math.cos(a) * d}px;--y0:${cy - 140 - Math.random() * 120}px;` +
      `--x1:${cx + (Math.random() - .5) * b.width}px;--y1:${cy + (Math.random() - .5) * b.height * .6}px;--r:${(Math.random() - .5) * 720}deg;--d:${700 + Math.random() * 350}ms`;
    document.body.appendChild(c); setTimeout(() => c.remove(), 1200);
  }
  target.classList.remove("land"); void target.offsetWidth; target.classList.add("land");
}
$("#rStart").onclick = () => busyBtn($("#rStart"), async () => {
  if (!$("#rFile").files[0] && !$("#rUrl").value.trim()) {
    shake($("#tab-recap .linkbox")); $("#rUrl").focus();
    return toast(L("Link ထည့်ပါ (သို့) video file ရွေးပါ", "Paste a link or choose a video file"), true);
  }
  try {
    let r;
    const f = $("#rFile").files[0];
    const base = KIND === "movie" ? "/api/movie" : "/api/recap", opts = KIND === "movie" ? movieOptions() : recapOptions();
    if (f) { const fd = new FormData(); fd.append("file", f); fd.append("options", JSON.stringify(opts)); r = await api(base + "/upload", { method: "POST", body: fd }); }
    else r = await api(base, { json: { url: $("#rUrl").value, options: opts } });
    if (!f) dissolveInput($("#rUrl"));
    state.recapJob = r.id; store.set("recap", r.id); $("#rFile").value = ""; $("#rFile").onchange({ target: $("#rFile") }); pollRecap();
    setTimeout(() => $("#recapView").scrollIntoView({ behavior: REDUCE.matches ? "auto" : "smooth", block: "start" }), 150);
  } catch (e) { toast(e.message, true); }
});
const RSTAGES = ["download", "transcribe", "check", "script", "voice", "detect_text", "render"];
const RNAMES = () => ({ download: L("ဒေါင်း", "Download"), transcribe: "Transcript", check: L("TikTok စစ်", "TikTok check"), script: L("မြန်မာ Script", "Burmese script"), voice: L("အသံ", "Voice"), detect_text: L("စာ blur", "Blur text"), render: L("ထုတ်", "Export") });
let recapDirty = false;
async function pollRecap(force) {
  if (!state.recapJob) return;
  let s; try { s = await api("/api/jobs/" + state.recapJob); } catch (e) { return; }
  const view = $("#recapView"), r = s.result || {};
  const fresh = view.dataset.job !== s.id;
  if (fresh) recapDirty = false;
  if (fresh || force === true) {
    view.innerHTML = `<div class="card glass enter"><h2 class="jt"></h2><div id="recapStatus"></div></div><div id="recapBody"></div>`;
    view.dataset.job = s.id; view.dataset.sig = "";
  }
  $(".jt", view).textContent = s.title;
  if (s.kind === "movie") return renderMovie(s, view);
  patchStatus($("#recapStatus"), s, RSTAGES, RNAMES);
  const sig = [s.status, LANG, r.final || "", r.cover || "", r.final_stale ? 1 : 0, r.check ? 1 : 0, r.script ? r.script.segments.length : 0].join("|");
  const editing = recapDirty && (s.status === "review_script" || s.status === "need_choice");
  if (view.dataset.sig !== sig && !editing) {
    const first = !view.dataset.sig;
    const sameStatus = (view.dataset.sig || "").split("|")[0] === s.status;
    view.dataset.sig = sig;
    let h = "";
    if (s.status === "need_choice" && r.check) h += choiceView(r);
    if (s.status === "review_script" && r.script) h += scriptView(s);
    if ((s.status === "done" || s.status === "error") && r.final) h += finalRecapView(s);
    const body = $("#recapBody");
    body.innerHTML = h;
    $$(".card", body).forEach((c, i) => { c.classList.add("enter"); c.style.setProperty("--i", i); });
    bindRecap(s);
    if (h && !first && !sameStatus) setTimeout(() => body.firstElementChild && body.firstElementChild.scrollIntoView({ behavior: REDUCE.matches ? "auto" : "smooth", block: "start" }), 120);
    if (s.status === "done" && r.final && !first && !sameStatus) setTimeout(() => confetti($("#recapBody .dl-main")), 700);
  }
  if (["running", "queued"].includes(s.status)) poll("recap", pollRecap, 2000);
}
const MSTAGES = ["download", "transcribe", "check", "plan", "parts"];
const MNAMES = () => ({ download: L("ဒေါင်း", "Download"), transcribe: L("နားထောင်", "Listen"), check: L("TikTok စစ်", "TikTok check"), plan: L("ဇာတ်ညွှန်း", "Write parts"), parts: L("Part တွေ ထုတ်", "Make parts") });
async function renderMovie(s, view) {
  patchStatus($("#recapStatus"), s, MSTAGES, MNAMES);
  const r = s.result || {}, plan = r.plan;
  const kids = await Promise.all((r.parts || []).map((p) => api("/api/jobs/" + p.id).catch(() => null)));
  const busyKid = kids.some((k) => k && ["running", "queued"].includes(k.status));
  const sig = [s.status, LANG, r.check ? 1 : 0, plan ? plan.parts.length : 0, ...kids.map((k) => k ? k.status + (k.result || {}).final + (k.result || {}).final_stale + k.stage : "x")].join("|");
  if (view.dataset.sig !== sig) {
    view.dataset.sig = sig;
    let h = "";
    if (s.status === "need_choice" && r.check) h += choiceView(r);
    if (plan) h += movieView(s, plan, kids);
    const body = $("#recapBody"); body.innerHTML = h;
    bindRecap(s);
    bindMovie(s);
  }
  if (["running", "queued"].includes(s.status) || busyKid) poll("recap", pollRecap, 2500);
}
function movieView(s, plan, kids) {
  const r = s.result, parts = plan.parts;
  const cards = parts.map((pt, i) => {
    const meta = (r.parts || []).find((p) => p.n === pt.n), k = meta ? kids[(r.parts || []).indexOf(meta)] : null, kr = (k && k.result) || {};
    const st = k ? k.status : "waiting";
    const busy = k && ["running", "queued"].includes(st);
    const name = `${(plan.title_my || s.title).slice(0, 36)} - Part ${pt.n}`;
    const pv = kr.final ? `<video src="${kr.final}" poster="${kr.final_thumb || ""}" controls playsinline preload="none"></video>`
      : kr.thumb ? `<img src="${kr.thumb}" alt="">` : "";
    const stTxt = { waiting: L("စောင့်နေ", "Waiting"), running: L("ထုတ်နေ...", "Making..."), queued: L("စောင့်နေ", "Waiting"), done: L("ပြီးပြီ", "Ready"), error: L("အမှား", "Error") }[st] || st;
    return `<div class="part glass" style="--i:${i}"><div class="pv${busy || st === "waiting" ? " ph loading" : ""}">${pv}<span class="badge">Part ${pt.n}</span></div>
      <h4>${esc(pt.title_my || "")}</h4>
      <p class="ps"><span class="pill ${st}">${stTxt}</span> ${pt.lines.length} ${L("ကြောင်း", "lines")}${kr.final_stale ? " · ⚠️ " + L("Export မလုပ်ရသေး", "not exported") : ""}</p>
      ${k && k.status === "error" ? `<p class="small" style="color:var(--bad)">${esc(tr(k.error || ""))}</p>` : ""}
      <div class="row2">${kr.final ? `<a href="${kr.final}" download="${esc(name)}.mp4"><button class="mini ok">⬇️ ${L("Download", "Download")}</button></a>` : ""}
        ${k && kr.source_video && !busy ? `<button class="mini" data-edit="${esc(k.id)}">✏️ Editor</button>` : ""}
        ${k && !busy && s.status !== "running" ? `<button class="mini" data-redo="${pt.n}">🔄 ${L("ပြန်ထုတ်", "Remake")}</button>` : ""}</div>
      <details><summary>${L("ဇာတ်ညွှန်း", "Script")}</summary><div class="plan-lines">${pt.lines.map((l) => `<p>${esc(l.text)}</p>`).join("")}</div></details></div>`;
  }).join("");
  return `<div class="card glass"><h2>🎬 ${esc(plan.title_my || s.title)}</h2>
    ${plan.source_guess ? `<p class="small">🎞️ ${esc(plan.source_guess)}</p>` : ""}
    <div class="parts">${cards}</div>
    <label style="margin-top:14px">Caption<textarea rows="2" id="mCap">${esc(plan.caption || "")}</textarea></label><button class="mini" id="mCopy">📋 Copy</button></div>`;
}
function bindMovie(s) {
  $$("#recapBody [data-edit]").forEach((b) => b.onclick = () => window.openEditor && window.openEditor(b.dataset.edit));
  $$("#recapBody [data-redo]").forEach((b) => b.onclick = () => busyBtn(b, async () => {
    try { await api(`/api/movie/${s.id}/redo`, { json: { parts: [+b.dataset.redo] } }); toast(L("ပြန်ထုတ်နေပြီ", "Remaking")); pollRecap(true); } catch (e) { toast(e.message, true); }
  }));
  if ($("#mCopy")) $("#mCopy").onclick = () => navigator.clipboard.writeText($("#mCap").value).then(() => toast(L("Copy ပြီး ✅", "Copied ✅")), () => {});
}
function choiceView(r) {
  const c = r.check, kw = c.keywords || {};
  const hits = (c.tiktok || []).slice(0, 18).map((t) => `<a href="${esc(t.url)}" target="_blank" class="${t.burmese ? "mm" : ""}">${t.burmese ? `<span class="badge">${L("မြန်မာ", "Burmese")}</span>` : ""}${esc((t.text || t.alt || t.url).slice(0, 140))}</a>`).join("");
  const links = (c.links || []).map((l) => `<a href="${esc(l.url)}" target="_blank">🔗 ${esc(l.site)}: ${esc(l.query)}</a>`).join("");
  const srcs = (c.sources || []).map((x) => `<div class="src">${x.thumb ? `<img src="${esc(x.thumb)}" referrerpolicy="no-referrer">` : ""}
      <div class="t"><b>${esc(x.site)}</b> · ${esc(x.title)}<br><span class="small">${esc(x.channel || "")} ${x.duration ? "· " + Math.round(x.duration / 60) + L(" မိနစ်", " min") : ""}</span>
      <br><a href="${esc(x.url)}" target="_blank" class="small">${L("ဖွင့်ကြည့်", "Open")}</a></div>
      <button class="mini" data-src="${esc(x.url)}">${L("ဒါကိုသုံးမယ်", "Use this")}</button></div>`).join("");
  return `<div class="card glass"><h2>🔎 ${L("TikTok စစ်ဆေးချက်", "TikTok check")}</h2>
    <p>${esc(kw.summary_my || "")}</p>
    ${c.burmese_hits ? `<p style="color:var(--warn)">⚠️ ${L(`မြန်မာလို တင်ပြီးသား ဖြစ်နိုင်တဲ့ video <b>${c.burmese_hits}</b> ခု တွေ့တယ်။`, `Found <b>${c.burmese_hits}</b> videos that may already be posted in Burmese.`)}</p>` : ""}
    ${c.tiktok_error ? `<p class="small">ℹ️ ${esc(tr(c.tiktok_error))}</p>` : ""}
    ${hits ? `<h3>${L("TikTok ရလဒ်", "TikTok results")}</h3><div class="tt">${hits}</div>` : ""}
    <h3>${L("ကိုယ်တိုင် စစ်ကြည့်ရန်", "Check it yourself")}</h3><div class="tt">${links}</div>
    ${kw.source_guess ? `<p>🎞️ ${L("မူရင်း ဖြစ်နိုင်တာ", "Possible source")}: <b>${esc(kw.source_guess)}</b></p>` : ""}
    <h3>${L("မူရင်း Source (အစအဆုံး) — ရွေးပြီး အဲဒီကနေ လုပ်လို့ရတယ်", "Original full source — pick one to work from it")}</h3>
    <div class="cards" style="grid-template-columns:1fr">${srcs || `<p class='small'>${L("မတွေ့ပါ — link ကိုယ်တိုင်ရှာပြီး အောက်မှာ ထည့်ပါ", "Nothing found — find the link yourself and paste it below")}</p>`}</div>
    <div class="row"><input id="srcUrl" placeholder="${L("မူရင်း video link (ကိုယ်တိုင်ရှာတွေ့ရင်)", "Original video link (if you found it)")}"></div>
    <div class="btns"><button class="ok" id="chContinue">▶ ${L("ဒီ video နဲ့ပဲ ဆက်လုပ်", "Continue with this video")}</button><button id="chSrc">⬇️ ${L("မူရင်း link နဲ့ လုပ်", "Use the original link")}</button><button class="danger" id="chStop">⏹ ${L("ရပ်", "Stop")}</button></div></div>`;
}
function scriptView(s) {
  const sc = s.result.script;
  return `<div class="card glass"><h2>✍️ ${L("မြန်မာ Script (ပြင်လို့ရ)", "Burmese script (editable)")}</h2>
    <label>${L("ခေါင်းစဉ်", "Title")}<input id="scTitle" value="${esc(sc.title_my || "")}"></label>
    <div class="seg head"><span>${L("စ (s)", "Start (s)")}</span><span>${L("ဆုံး (s)", "End (s)")}</span><span>${L("စာသား", "Text")}</span><span></span></div>
    <div id="segs">${sc.segments.map(segRow).join("")}</div>
    <button class="mini" id="addSeg">+ ${L("အပိုင်းထည့်", "Add part")}</button>
    <label style="margin-top:10px">Caption<textarea id="scCaption" rows="2">${esc(sc.caption || "")}</textarea></label>
    <div class="grid"><label>${L("အသံ", "Voice")} <span class="voicebox"><select id="scVoice" class="voiceSel">${$("#rVoice").innerHTML}</select><button class="mini" data-preview="scVoice">▶</button></span></label></div>
    <div class="btns"><button class="ok" id="scGo">🎙️ ${L("ဆက်လုပ် (အသံ → blur → ထုတ်)", "Continue (voice → blur → export)")}</button><button id="scRe">🔄 ${L("Script ပြန်ရေး", "Rewrite script")}</button></div></div>`;
}
const coverBlock = (r, name) => r.cover ? `<div class="coverbox"><div class="tilt tilt-img"><img src="${r.cover}" alt="cover"></div><a href="${r.cover}" download="${esc(name)}-cover.jpg"><button class="mini">🖼️ ${L("Cover ပုံ Download", "Download cover")}</button></a></div>` : "";
const segRow = (x) => `<div class="seg"><input type="number" step="0.1" value="${(+x.start).toFixed(1)}"><input type="number" step="0.1" value="${(+x.end).toFixed(1)}"><textarea rows="2">${esc(x.text)}</textarea><button class="mini danger" data-del>✕</button></div>`;
function finalRecapView(s) {
  const r = s.result, sc = r.script || {};
  return `<div class="card glass done-card"><h2>${L("Video ထွက်ပါပြီ", "Your video is ready")}</h2>
    <button class="edit-cta glass" data-edit="${esc(s.id)}"><i>✏️</i><span><b>${L("Editor ဖွင့်ပြီး ပြင်မယ်", "Open the editor")}</b>
      <small>${L("Preview ကြည့်ရင်း စာတန်း၊ blur၊ အသံ၊ logo ပြင် — ✨ Assistant ကိုလည်း ခိုင်းလို့ရတယ်", "Preview while you fix captions, blur, audio, logo — or ask ✨ Assistant")}</small></span><span class="go-arrow">→</span></button>
    ${r.final_stale ? `<p class="small" style="color:var(--warn)">⚠️ ${L("Editor မှာ ပြင်ထားတာတွေ ရှိတယ် — Editor ထဲက Export နှိပ်မှ video အသစ် ရမယ်", "You have edits that aren't exported yet — press Export in the editor")}</p>` : ""}
    <div class="final">
    <div class="media-col"><video src="${r.final}" controls playsinline poster="${r.final_thumb || ""}"></video>${coverBlock(r, (sc.title_my || "video").slice(0, 40))}</div>
    <div class="meta"><a href="${r.final}" download="${esc((sc.title_my || "video").slice(0, 40))}.mp4"><button class="go dl-main">${L("Video Download", "Download video")}</button></a>
      ${r.saved_to && CFG && CFG.local ? `<p class="saved-to"><span class="okcheck"><svg viewBox="0 0 16 16"><path d="M4 8.4l2.6 2.6L12 5.5"/></svg></span><span>${L("Folder ထဲ သိမ်းပြီး", "Saved to your folder")}<small>${esc(r.saved_to.replace(/^\/Users\/[^/]+/, "~"))}</small></span><button class="mini" data-reveal="${esc(s.id)}">${L("Finder မှာ ပြ", "Show in Finder")}</button></p>` : ""}
      <h3>${esc(sc.title_my || "")}</h3>
      <label>Caption<textarea rows="3" id="capText">${esc(sc.caption || "")}</textarea></label><button class="mini" id="copyCap">📋 Copy</button>
      <details><summary>${L("Cover prompt (Gemini/ChatGPT မှာ ပုံထုတ်ရန်)", "Cover prompt (make it in Gemini/ChatGPT)")}</summary><pre class="small">${esc(sc.thumbnail_prompt || "")}</pre></details>
      <h3 style="margin-top:14px">${L("ပြန်ပြင်မယ်", "Make changes")}</h3>
      <div class="grid"><label>${L("အသံ", "Voice")} <span class="voicebox"><select id="reVoice" class="voiceSel">${$("#rVoice").innerHTML}</select><button class="mini" data-preview="reVoice">▶</button></span></label></div>
      <div class="btns"><button id="reVoiceGo">🎙️ ${L("အသံပြောင်းပြီး ပြန်ထုတ်", "New voice, export again")}</button><button id="reScript">✍️ ${L("Script ပြန်ပြင်", "Edit script")}</button><button id="reRender">🎬 ${L("ပြန်ထုတ် (settings အသစ်)", "Export again (new settings)")}</button>
        <button id="toThumb">🖼️ ${L("Thumbnail လုပ်မယ်", "Make a thumbnail")}</button></div>
    </div></div></div>`;
}
function bindRecap(s) {
  const id = s.id;
  let clicked = null;
  $("#recapBody").onpointerdown = (e) => { clicked = e.target.closest("button"); };
  $("#recapBody").onkeydown = (e) => { clicked = e.target.closest("button"); };
  const go = (path, json) => busyBtn(clicked, async () => {
    try { await api(`/api/recap/${id}/${path}`, { json }); recapDirty = false; pollRecap(); } catch (e) { toast(e.message, true); }
  });
  if ($("#chContinue")) {
    $("#chContinue").onclick = () => go("choice", { action: "continue" });
    $("#chStop").onclick = () => go("choice", { action: "stop" });
    $("#chSrc").onclick = () => { const u = $("#srcUrl").value.trim(); if (!u) return toast(L("link ထည့်ပါ", "Paste a link"), true); go("choice", { action: "source", source_url: u }); };
    $$("[data-src]").forEach((b) => b.onclick = () => go("choice", { action: "source", source_url: b.dataset.src }));
  }
  if ($("#segs")) {
    $("#scVoice").value = s.options.voice;
    $("#recapView").oninput = () => (recapDirty = true);
    const bindDel = () => $$("#segs [data-del]").forEach((b) => b.onclick = () => { b.parentElement.remove(); recapDirty = true; });
    bindDel();
    $("#addSeg").onclick = () => { const last = $$("#segs .seg").pop(); const st = last ? +$$("input", last)[1].value + 0.2 : 0; $("#segs").insertAdjacentHTML("beforeend", segRow({ start: st, end: st + 3, text: "" })); bindDel(); };
    $("#scGo").onclick = () => {
      const segments = $$("#segs .seg").map((d) => { const i = $$("input", d); return { start: +i[0].value, end: +i[1].value, text: $("textarea", d).value }; });
      go("script", { segments, title_my: $("#scTitle").value, caption: $("#scCaption").value, options: { voice: $("#scVoice").value } });
    };
    $("#scRe").onclick = () => go("rerun", { from: "script", options: { review_script: true } });
  }
  if ($("#reVoiceGo")) {
    const rv = $("#reVoice"); if (rv && !rv.options.length && CFG) fillConfig();
    if (rv) rv.value = (s.options || {}).voice || (CFG && CFG.settings.default_voice) || rv.value;
    $("#reVoice").value = s.options.voice;
    $("#copyCap").onclick = () => { navigator.clipboard.writeText($("#capText").value).then(() => toast(L("Copy ပြီး ✅", "Copied ✅")), () => {}); };
    $("#reVoiceGo").onclick = () => go("rerun", { from: "voice", options: { voice: $("#reVoice").value } });
    $("#reScript").onclick = () => go("rerun", { from: "script", options: { review_script: true } });
    $("#reRender").onclick = () => go("rerun", { from: "detect_text", options: recapOptions() });
    $("#toThumb").onclick = () => thumbFrom(id);
    $$("[data-edit]").forEach((b) => b.onclick = () => window.openEditor && window.openEditor(b.dataset.edit));
  }
}

// ================= Function 2: AI Story =================
$("#sStart").onclick = () => busyBtn($("#sStart"), async () => {
  try {
    const r = await api("/api/story", { json: { options: { preset: $("#sPreset").value, scenes: +$("#sScenes").value, sec: +$("#sSec").value, idea: $("#sIdea").value, previous: $("#sPrev").value } } });
    state.storyJob = r.id; store.set("story", r.id); await pollStory(true);
    setTimeout(() => $("#storyView").scrollIntoView({ behavior: REDUCE.matches ? "auto" : "smooth", block: "start" }), 150);
  } catch (e) { toast(e.message, true); }
});
const SSTAGES = ["write", "sheets", "images", "animate", "voices", "render"];
const SNAMES = () => ({ write: L("ဇာတ်လမ်း", "Story"), sheets: "Character sheet", images: L("Scene ပုံ", "Scene images"), animate: "Animation", voices: L("အသံ", "Voices"), render: L("ထုတ်", "Export") });
let storyDirty = false, lastStoryStatus = "";
async function pollStory(force) {
  if (!state.storyJob) return;
  let s; try { s = await api("/api/jobs/" + state.storyJob); } catch (e) { return; }
  const busy = ["running", "queued", "waiting_vids"].includes(s.status);
  const changed = lastStoryStatus !== s.status || $("#storyView").dataset.job !== s.id;
  // re-draw the editor only when a step starts/finishes; otherwise just update the status and new pictures
  if (force || (changed && !storyDirty) || (changed && !busy)) { renderStory(s); storyDirty = false; }
  else { patchStatus($("#storyStatus"), s, SSTAGES, SNAMES); refreshMedia(s); refreshVidsChips(s); }
  lastStoryStatus = s.status;
  if (busy) poll("story", () => pollStory(false), s.status === "waiting_vids" ? 4000 : 2000);
}
function refreshMedia(s) {
  const r = s.result || {};
  const busy = ["running", "queued"].includes(s.status);
  const kindOf = { sheets: "sheets", images: "images", animate: "clips" };
  $$("[data-media] .ph").forEach((ph) => ph.classList.toggle("loading", busy && kindOf[s.stage] === ph.parentElement.dataset.media.split(":")[0]));
  $$("[data-media]").forEach((el) => {
    const [kind, key] = el.dataset.media.split(":");
    const url = (r[kind] || {})[key]; if (!url || el.dataset.url === url) return;
    el.dataset.url = url;
    el.style.display = "";
    el.innerHTML = kind === "clips" ? `<video src="${url}" controls playsinline muted></video>` : `<img src="${url}">`;
    el.classList.remove("pop"); void el.offsetWidth; el.classList.add("pop");
  });
}
function renderStory(s) {
  const r = s.result || {}, st = r.story;
  const busy = ["running", "queued"].includes(s.status);
  const dis = busy ? "disabled" : "";
  const view = $("#storyView"), firstOfJob = view.dataset.job !== s.id;
  const loading = (stage) => (busy && s.stage === stage ? " loading" : "");
  let h = `<div class="card glass"><h2>${esc(s.title)}</h2><div id="storyStatus"></div>`;
  if (!st) { view.innerHTML = h + "</div>"; view.dataset.job = s.id; patchStatus($("#storyStatus"), s, SSTAGES, SNAMES); return; }
  const voiceOpts = $("#rVoice").innerHTML;
  const charOpts = st.characters.map((c) => `<option value="${c.id}">${esc(c.name_my)}</option>`).join("");
  h += `<p>${esc(st.summary_my || "")}</p>
    <div class="btns"><button class="ok" ${dis} data-run="sheets,images,animate,voices,render">⚡ ${L("အကုန် အစဉ်လိုက် လုပ်မယ်", "Do everything in order")}</button>
    <button ${dis} data-run="sheets">🎨 Character sheets</button><button ${dis} data-run="images">🖼️ ${L("Scene ပုံများ", "Scene images")}</button>
    <button ${dis} data-run="animate">🎞️ Animation (API)</button>
    ${s.status === "waiting_vids" ? `<button class="danger" id="vidsStop">⏹ ${L("Google Vids ရပ်", "Stop Google Vids")}</button>`
      : `<button class="ok" ${dis} id="vidsAll">🌐 ${L("Google Vids နဲ့ Animation", "Animate with Google Vids")}</button>`}<button ${dis} data-run="voices">🎙️ ${L("အသံ", "Voices")}</button>
    <button ${dis} data-run="render">🎬 ${L("Video ထုတ်", "Export video")}</button><button ${dis} id="saveStory">💾 ${L("ပြင်တာ သိမ်း", "Save edits")}</button>
    <button ${dis} data-run="write">🔄 ${L("ဇာတ်လမ်းအသစ် ပြန်ရေး", "Write a new story")}</button></div>
    <div class="checks" style="margin-top:10px">
      <label>${L("စာတန်း", "Subtitles")}<input type="checkbox" id="oSubs" ${s.options.subtitles !== false ? "checked" : ""}></label>
      <label>${L("စာတန်းမှာ ပြောသူနာမည်", "Speaker name in subtitles")}<input type="checkbox" id="oNames" ${s.options.speaker_names ? "checked" : ""}></label>
      <label>Logo<input type="checkbox" id="oLogo" ${s.options.logo !== false ? "checked" : ""}></label>
      <label>${L("ပြောသူတိုင်း စာတန်းအရောင် မတူ", "A colour per speaker")}<input type="checkbox" id="oColors" ${s.options.speaker_colors !== false ? "checked" : ""}></label>
      <label>${L("Scene ကြား ဖြည်းဖြည်းပြောင်း (fade)", "Smooth fade between scenes")}<input type="checkbox" id="oTrans" ${s.options.transitions !== false ? "checked" : ""}></label>
      <label>${L("စာတန်း animation", "Animated subtitles")}<input type="checkbox" id="oAnim" ${s.options.sub_animate !== false ? "checked" : ""}></label></div>
    <div class="grid"><label>${L("စာတန်း ပုံစံ", "Subtitle style")} <select id="oSubStyle">${$("#rSubStyle").innerHTML}</select></label>
    <label>Music <select id="oMusic" class="musicSel">${$("#rMusic").innerHTML}</select></label>
    <label>${L("Music အသံ", "Music volume")} <input type="range" id="oMusicVol" min="0" max="0.5" step="0.02" value="${s.options.music_volume ?? 0.1}"></label>
    <label>${L("Video ရဲ့ နောက်ခံအသံ", "Video background sound")} <input type="range" id="oAmb" min="0" max="1" step="0.05" value="${s.options.ambient_volume ?? 0.35}"></label></div></div>`;
  if (r.final && s.status !== "running") h += `<div class="card glass"><h2>🎉 ${L("Video ရပြီ", "Your video is ready")}</h2><div class="final"><div class="media-col"><video src="${r.final}" controls playsinline poster="${r.final_thumb || ""}"></video>${coverBlock(r, st.title_my)}</div>
    <div class="meta"><a href="${r.final}" download="${esc(st.title_my)}.mp4"><button class="ok">⬇️ Download</button></a>
    <label>Caption<textarea rows="3" id="stCap">${esc(st.caption || "")}</textarea></label><button class="mini" id="stCopy">📋 Copy</button>
    <button class="mini" id="stThumb">🖼️ ${L("Thumbnail လုပ်မယ်", "Make a thumbnail")}</button>
    <details><summary>Thumbnail prompt</summary><pre class="small">${esc(st.thumbnail_prompt || "")}</pre></details></div></div></div>`;
  h += `<div class="card glass"><h2>👥 ${L("ဇာတ်ကောင်များ", "Characters")}</h2><div class="cards">` + st.characters.map((c, i) => {
    const url = (r.sheets || {})[c.id];
    return `<div class="item" data-ci="${i}"><div data-media="sheets:${c.id}" data-url="${url || ""}">${url ? `<img src="${url}">` : `<div class="ph wide${loading("sheets")}">${L("Sheet မထုတ်ရသေး", "No sheet yet")}</div>`}</div>
      <label>${L("နာမည်", "Name")}<input data-f="name_my" value="${esc(c.name_my)}"></label>
      <label>${L("အသံ", "Voice")} <span class="voicebox"><select data-voice="${c.id}">${voiceOpts}</select><button class="mini" data-pvc="${c.id}">▶</button></span></label>
      <details><summary>${L("ဒီဇိုင်း prompt", "Design prompt")}</summary><textarea rows="5" data-f="sheet_prompt">${esc(c.sheet_prompt)}</textarea></details>
      <div class="btns"><button class="mini" ${dis} data-one="sheets:${c.id}">🔄 ${L("ပြန်ထုတ်", "Redo")}</button>
      <button class="mini" onclick="this.nextElementSibling.click()">⬆️ ${L("ကိုယ့်ပုံ", "My image")}</button><input type="file" hidden accept="image/*" data-up="sheet:${c.id}"></div></div>`;
  }).join("") + `</div></div>`;
  h += `<div class="card glass"><h2>🎬 ${L("Scene များ", "Scenes")}</h2><div class="cards">` + st.scenes.map((sc, i) => {
    const img = (r.images || {})[sc.n], clip = (r.clips || {})[sc.n];
    return `<div class="item" data-si="${i}"><h3>Scene ${sc.n}</h3>
      <div data-media="images:${sc.n}" data-url="${img || ""}" ${clip ? 'style="display:none"' : ""}>${img ? `<img src="${img}">` : `<div class="ph${loading("images")}">${L("ပုံ မထုတ်ရသေး", "No image yet")}</div>`}</div>
      <div style="margin-top:6px" data-media="clips:${sc.n}" data-url="${clip || ""}">${clip ? `<video src="${clip}" controls playsinline muted poster="${img || ""}"></video>` : `<div class="ph${loading("animate")}" style="aspect-ratio:auto;padding:14px">${L("Animation မရှိသေး", "No animation yet")}</div>`}</div>
      <div data-vchip="${sc.n}">${vidsChip((r.vids || {})[sc.n])}</div>
      <div class="btns"><button class="mini" ${dis} data-one="images:${sc.n}">🔄 ${L("ပုံ", "Image")}</button><button class="mini" ${dis} data-one="animate:${sc.n}">🔄 Animation</button>
        <button class="mini" ${dis} data-vone="${sc.n}">🌐 Vids</button><button class="mini" data-vcopy="${sc.n}">📋 ${L("Vids prompt", "Vids prompt")}</button>
        <button class="mini" ${dis} data-one="voices:${sc.n}">🔄 ${L("အသံ", "Voice")}</button>
        <button class="mini" onclick="this.nextElementSibling.click()">⬆️ Flow clip</button><input type="file" hidden accept="video/*" data-up="clip:${sc.n}">
        <button class="mini" onclick="this.nextElementSibling.click()">⬆️ ${L("ပုံ", "Image")}</button><input type="file" hidden accept="image/*" data-up="image:${sc.n}"></div>
      <h3 style="margin-top:12px">💬 Dialogue</h3><div data-dl>${(sc.dialogue || []).map((d) => dlRow(d, charOpts)).join("")}</div>
      <button class="mini" data-adddl>+ ${L("စကားပြော", "Line")}</button>
      <label style="margin-top:8px">Screen text<input data-sf="screen_text" value="${esc(sc.screen_text || "")}"></label>
      <details><summary>Image prompt</summary><textarea rows="5" data-sf="image_prompt">${esc(sc.image_prompt)}</textarea></details>
      <details><summary>Video prompt</summary><textarea rows="5" data-sf="video_prompt">${esc(sc.video_prompt)}</textarea></details>
      <details><summary>📋 ${L("Flow မှာ ကိုယ်တိုင်လုပ်ရန် prompt", "Prompt to use in Flow yourself")}</summary><pre class="small">${esc(sc.image_prompt + "\n\n---\n" + sc.video_prompt)}</pre></details></div>`;
  }).join("") + `</div></div>`;
  view.innerHTML = h;
  view.dataset.job = s.id;
  patchStatus($("#storyStatus"), s, SSTAGES, SNAMES);
  if (firstOfJob) $$(".card", view).forEach((c, i) => { c.classList.add("enter"); c.style.setProperty("--i", i); });
  st.characters.forEach((c) => { const sel = $(`[data-voice="${c.id}"]`); sel.value = (r.voices || {})[c.id] || "nilar"; });
  st.scenes.forEach((sc, i) => $$(`[data-si="${i}"] [data-dl] .dl`).forEach((row, j) => ($("select", row).value = sc.dialogue[j].speaker)));
  $("#oMusic").value = s.options.music || "";
  $("#oSubStyle").value = s.options.sub_style || "classic";
  bindStory(s, charOpts);
}
function vidsChip(t) {
  if (!t) return "";
  const name = { queued: L("Google Vids တန်းစီနေ", "Queued for Google Vids"), working: L("Google Vids ထုတ်နေတယ်", "Google Vids is making it"),
    done: L("Google Vids clip ရပြီ", "Google Vids clip ready"), failed: L("Google Vids မထွက်ပါ", "Google Vids failed"), cancelled: L("ရပ်ထား", "Stopped") }[t.status] || t.status;
  return `<span class="chip ${t.status}">${name}</span>${t.error && t.status !== "done" ? `<p class="vids-err">${esc(tr(t.error))}</p>` : ""}`;
}
function refreshVidsChips(s) {
  const v = (s.result || {}).vids || {};
  $$("[data-vchip]").forEach((el) => { const h = vidsChip(v[el.dataset.vchip]); if (el.dataset.h !== h) { el.innerHTML = h; el.dataset.h = h; } });
}
const dlRow = (d, charOpts) => `<div class="dl"><select>${charOpts}</select><input value="${esc(d.text)}"><button class="mini danger" data-deldl>✕</button><input type="hidden" value="${esc(d.emotion || "")}"></div>`;
function collectStory(s) {
  const st = JSON.parse(JSON.stringify(s.result.story));
  $$("[data-ci]").forEach((el) => { const c = st.characters[+el.dataset.ci]; $$("[data-f]", el).forEach((f) => (c[f.dataset.f] = f.value)); });
  $$("[data-si]").forEach((el) => {
    const sc = st.scenes[+el.dataset.si];
    $$("[data-sf]", el).forEach((f) => (sc[f.dataset.sf] = f.value));
    sc.dialogue = $$("[data-dl] .dl", el).map((row) => { const i = $$("input", row); return { speaker: $("select", row).value, text: i[0].value, emotion: i[1].value }; }).filter((d) => d.text.trim());
  });
  const voices = {}; $$("[data-voice]").forEach((sel) => (voices[sel.dataset.voice] = sel.value));
  const options = { subtitles: $("#oSubs").checked, speaker_names: $("#oNames").checked, logo: $("#oLogo").checked, music: $("#oMusic").value, music_volume: +$("#oMusicVol").value, ambient_volume: +$("#oAmb").value,
    speaker_colors: $("#oColors").checked, transitions: $("#oTrans").checked, sub_animate: $("#oAnim").checked, sub_style: $("#oSubStyle").value };
  return { story: st, voices, options };
}
function bindStory(s, charOpts) {
  const id = s.id;
  const save = async () => { await api(`/api/story/${id}/save`, { json: collectStory(s) }); storyDirty = false; };
  const run = (stages, only, btn) => busyBtn(btn, async () => {
    try {
      if (stages[0] !== "write") await save();
      await api(`/api/story/${id}/run`, { json: { stages, only, ...(stages[0] === "write" ? { options: {} } : {}) } }); await pollStory(true);
    } catch (e) { toast(e.message, true); }
  });
  $("#storyView").oninput = () => (storyDirty = true);
  $("#storyView").onchange = () => (storyDirty = true);
  $$("[data-run]").forEach((b) => b.onclick = () => {
    if (b.dataset.run === "write" && !confirm(L("ဇာတ်လမ်းအသစ် ပြန်ရေးမှာလား? (ပုံ/video တွေ အသစ်ပြန်လုပ်ရမယ်)", "Write a new story? (images/videos will need to be made again)"))) return;
    run(b.dataset.run.split(","), undefined, b);
  });
  $$("[data-one]").forEach((b) => b.onclick = () => { const [stg, key] = b.dataset.one.split(":"); run([stg], [stg === "sheets" ? key : +key], b); });
  const sendVids = (only, btn) => busyBtn(btn, async () => {
    const st = await vidsReady();
    if (!st) return;
    try {
      await save();
      await api(`/api/story/${id}/vids`, { json: { only } });
      extMsg({ type: "kick" });
      toast(L("Google Vids ဆီ ပို့ပြီ — ကွန်ပျူတာ Chrome ဖွင့်ထားပါ", "Sent to Google Vids — keep your computer's Chrome open"));
      await pollStory(true);
    } catch (e) { toast(e.message, true); }
  });
  if ($("#vidsAll")) $("#vidsAll").onclick = (e) => sendVids(undefined, e.currentTarget);
  if ($("#vidsStop")) $("#vidsStop").onclick = (e) => busyBtn(e.currentTarget, async () => { await api(`/api/story/${id}/vids/cancel`, { json: {} }); pollStory(true); });
  $$("[data-vone]").forEach((b) => b.onclick = () => sendVids([+b.dataset.vone], b));
  $$("[data-vcopy]").forEach((b) => b.onclick = () => busyBtn(b, async () => {
    try {
      await save();
      const ps = await api(`/api/story/${id}/vids/prompts`);
      await navigator.clipboard.writeText(ps[b.dataset.vcopy] || "");
      toast(L("Prompt copy ပြီး — Google Vids → AI video → Create ထဲ paste လုပ်ပါ", "Prompt copied — paste it in Google Vids → AI video → Create"));
    } catch (e) { toast(e.message, true); }
  }));
  $("#saveStory").onclick = async () => { try { await save(); toast(L("သိမ်းပြီး ✅", "Saved ✅")); } catch (e) { toast(e.message, true); } };
  $$("[data-pvc]").forEach((b) => b.onclick = () => preview($(`[data-voice="${b.dataset.pvc}"]`).value, null, b));
  $$("[data-up]").forEach((inp) => inp.onchange = async () => {
    const [kind, key] = inp.dataset.up.split(":"); const fd = new FormData(); fd.append("file", inp.files[0]);
    try { await save(); toast(L("တင်နေတယ်...", "Uploading...")); await api(`/api/story/${id}/upload/${kind}/${key}`, { method: "POST", body: fd }); toast(L("တင်ပြီး ✅", "Uploaded ✅")); pollStory(true); } catch (e) { toast(e.message, true); }
  });
  const bindDl = () => $$("[data-deldl]").forEach((b) => b.onclick = () => { b.parentElement.remove(); storyDirty = true; });
  bindDl();
  $$("[data-adddl]").forEach((b) => b.onclick = () => { b.previousElementSibling.insertAdjacentHTML("beforeend", dlRow({ text: "" }, charOpts)); bindDl(); storyDirty = true; });
  if ($("#stThumb")) $("#stThumb").onclick = () => thumbFrom(id);
  if ($("#stCopy")) $("#stCopy").onclick = () => { navigator.clipboard.writeText($("#stCap").value).then(() => toast(L("Copy ပြီး ✅", "Copied ✅")), () => {}); };
}

// ================= motion helpers =================
document.addEventListener("animationend", (e) => { if (e.target.classList && e.target.classList.contains("enter") && e.animationName === "cardIn") e.target.classList.remove("enter"); });
document.addEventListener("click", (e) => {
  const sm = e.target.closest("summary");
  if (!sm || REDUCE.matches) return;
  const d = sm.parentElement;
  if (d.dataset.anim) { e.preventDefault(); return; }
  e.preventDefault();
  const ease = { duration: 300, easing: "cubic-bezier(.22,.9,.3,1)" };
  const start = d.offsetHeight;
  d.dataset.anim = "1"; d.style.overflow = "hidden";
  if (d.open) {
    const end = sm.offsetHeight + (parseFloat(getComputedStyle(d).paddingTop) || 0) + (parseFloat(getComputedStyle(d).borderTopWidth) || 0);
    d.animate([{ height: start + "px" }, { height: end + "px" }], ease).onfinish = () => { d.open = false; d.style.overflow = ""; delete d.dataset.anim; };
  } else {
    d.open = true;
    const end = d.offsetHeight;
    d.animate([{ height: start + "px" }, { height: end + "px" }], ease).onfinish = () => { d.style.overflow = ""; delete d.dataset.anim; };
  }
});
document.addEventListener("load", (e) => { if (e.target.tagName === "IMG") e.target.classList.add("ready"); }, true);
document.addEventListener("error", (e) => { if (e.target.tagName === "IMG") e.target.classList.add("ready"); }, true);

// ================= Thumbnails =================
const T = { source: null, style: "drama" };
async function loadThumbSources(pick) {
  const box = $("#tSources");
  const list = await api("/api/thumb/sources").catch(() => []);
  if (pick) T.source = pick;
  box.innerHTML = list.length ? list.map((x) => `<button data-src="${esc(x.id)}" class="${T.source === x.id ? "on" : ""}" data-title="${esc(x.default_title || "")}">
      <img src="${esc(x.pic)}" alt=""><span>${x.kind === "story" ? "🍓" : "🎬"} ${esc(x.title)}</span></button>`).join("")
    : `<p class="empty">${L("ပြီးသား video မရှိသေး — ပုံ upload တင်လို့ရတယ်", "No finished videos yet — you can upload pictures")}</p>`;
  $$("button", box).forEach((b) => b.onclick = () => {
    T.source = T.source === b.dataset.src ? null : b.dataset.src;
    $$("button", box).forEach((x) => x.classList.toggle("on", x.dataset.src === T.source));
    if (T.source && !$("#tTitle").value && b.dataset.title) $("#tTitle").value = b.dataset.title;
  });
  const on = $("button.on", box); if (on) on.scrollIntoView({ block: "nearest", inline: "center" });
}
$("#tFiles").onchange = () => {
  const n = $("#tFiles").files.length;
  $("#tFilesName").textContent = "📁 " + (n ? L(`ပုံ ${n} ပုံ ရွေးထားတယ်`, `${n} picture${n > 1 ? "s" : ""} chosen`) : L("ကိုယ့်ပုံ upload တင်မယ် (၆ ပုံအထိ)", "Upload your own pictures (up to 6)"));
};
$$("#tStyles .tstyle").forEach((b) => b.onclick = () => { T.style = b.dataset.style; $$("#tStyles .tstyle").forEach((x) => x.classList.toggle("on", x === b)); });
$("#tSuggest").onclick = (e) => busyBtn(e.currentTarget, async () => {
  try {
    const r = await api("/api/thumb/titles", { json: { source_job: T.source, text: $("#tTitle").value } });
    $("#tChips").innerHTML = r.titles.map((t, i) => `<button style="--i:${i}" data-t="${esc(t)}">${esc(t)}</button>`).join("") +
      (r.subs || []).map((t, i) => `<button class="sub" style="--i:${i + r.titles.length}" data-s="${esc(t)}">${esc(t)}</button>`).join("");
    $$("#tChips button").forEach((b) => b.onclick = () => { if (b.dataset.t) $("#tTitle").value = b.dataset.t; else $("#tSub").value = b.dataset.s; });
  } catch (er) { toast(er.message, true); }
});
$("#tStart").onclick = (e) => busyBtn(e.currentTarget, async () => {
  try {
    const fd = new FormData();
    [...$("#tFiles").files].slice(0, 6).forEach((f) => fd.append("files", f));
    fd.append("options", JSON.stringify({ source_job: T.source, title: $("#tTitle").value, subtitle: $("#tSub").value, style: T.style,
      aspect: $("#tAspect").value, count: +$("#tCount").value, ai: $("#tAI").checked, logo: $("#tLogo").checked }));
    const r = await api("/api/thumb", { method: "POST", body: fd });
    state.thumbJob = r.id; store.set("thumb", r.id);
    await pollThumb();
    setTimeout(() => $("#thumbView").scrollIntoView({ behavior: REDUCE.matches ? "auto" : "smooth", block: "start" }), 120);
  } catch (er) { toast(er.message, true); }
});
async function pollThumb() {
  if (!state.thumbJob) return;
  let s; try { s = await api("/api/jobs/" + state.thumbJob); } catch (e) { return; }
  const view = $("#thumbView");
  if (view.dataset.job !== s.id) {
    view.innerHTML = `<div class="card glass enter"><h2 class="jt"></h2><div id="thumbStatus"></div><div class="tresults" id="tResults"></div></div>`;
    view.dataset.job = s.id;
  }
  $(".jt", view).textContent = s.title;
  patchStatus($("#thumbStatus"), s, [], () => ({}));
  const urls = (s.result || {}).thumbs || [];
  const want = (s.options || {}).count || urls.length;
  const busy = ["running", "queued"].includes(s.status);
  const box = $("#tResults");
  const sig = urls.join("|") + busy + LANG;
  if (box.dataset.sig !== sig) {
    box.dataset.sig = sig;
    box.innerHTML = urls.map((u, i) => `<div class="item pop tilt"><img src="${u}" alt="">
        <div class="btns"><a href="${u}" download="thumbnail-${i + 1}.jpg"><button class="mini ok">⬇️ ${L("Download", "Download")}</button></a></div></div>`).join("") +
      (busy ? Array.from({ length: Math.max(0, want - urls.length) }, () => `<div class="item"><div class="ph loading">${L("ထုတ်နေတယ်...", "Making...")}</div></div>`).join("") : "");
  }
  if (busy) poll("thumb", pollThumb, 1500);
}
function thumbFrom(jobId) { showTab("thumb"); loadThumbSources(jobId); $("#tTitle").value = ""; setTimeout(() => $("#tTitle").focus(), 400); }

// ================= Google Vids connection =================
const VIDS = { status: null };
function extMsg(msg, timeout = 1500) {
  return new Promise((res) => {
    const id = CFG && CFG.vids_ext;
    if (!id || !(window.chrome && chrome.runtime && chrome.runtime.sendMessage)) return res(null);
    let done = false;
    setTimeout(() => { if (!done) res(null); }, timeout);
    try { chrome.runtime.sendMessage(id, msg, (r) => { done = true; void (chrome.runtime.lastError); res(r || null); }); }
    catch (e) { res(null); }
  });
}
async function vidsState() {
  const [srv, ext] = await Promise.all([api("/api/vids/status").catch(() => ({})), extMsg({ type: "hello" })]);
  if (CFG) CFG.vids_ext = srv.extension_id || CFG.vids_ext;
  return { srv, ext: ext && ext.ok ? ext : null };
}
const initial = (e) => (e || "?").trim()[0].toUpperCase();
function acctRow(email, online, sub) {
  return `<div class="vm-acct"><span class="av">${esc(initial(email))}</span><div><b>${esc(email || L("Chrome မှာ Google login မဝင်ရသေး", "No Google account in Chrome"))}</b>
    <small>${online ? '<span class="dot-on"></span>' : '<span class="dot-off"></span>'}${esc(sub)}</small></div></div>`;
}
function openModal() {
  const m = $("#vidsModal");
  m.classList.add("open"); m.setAttribute("aria-hidden", "false");
  m.querySelectorAll("[data-close]").forEach((x) => x.onclick = closeModal);
  document.addEventListener("keydown", escClose);
}
function closeModal() { const m = $("#vidsModal"); m.classList.remove("open"); m.setAttribute("aria-hidden", "true"); document.removeEventListener("keydown", escClose); }
function escClose(e) { if (e.key === "Escape") closeModal(); }

async function showVidsModal() {
  openModal();
  $("#vmTitle").textContent = L("Google အကောင့် ချိတ်မယ်", "Connect your Google account");
  $("#vmBody").innerHTML = `<p class="small">${L("စစ်နေတယ်...", "Checking...")}</p>`;
  const { srv, ext } = await vidsState();
  $(".vm-link").classList.toggle("on", !!(ext && ext.connected));
  if (!ext) {
    const isChrome = !!(window.chrome && navigator.userAgent.includes("Chrome") && !/Mobile|Android|iPhone/.test(navigator.userAgent));
    $("#vmBody").innerHTML = `<p class="small">${L("Google Vids က video ထုတ်ဖို့ မင်းကွန်ပျူတာ Chrome ထဲက Google အကောင့်ကို သုံးမယ်။ ZatLann Vids extension အရင်ထည့်ပါ:", "Google Vids makes the videos with the Google account in your computer's Chrome. First add the ZatLann Vids extension:")}</p>
      ${isChrome ? "" : `<p class="vids-err">${L("ဒါကို ကွန်ပျူတာ (Mac/Windows) Chrome မှာ ဖွင့်ပါ — ဖုန်းမှာ extension မရပါ။ ဖုန်းမှာတော့ scene တစ်ခုချင်း '📋 Vids prompt' ကို copy ကူးပြီး Google Vids မှာ ကိုယ်တိုင် paste လုပ်လို့ရတယ်။", "Open this page in Chrome on a computer (Mac/Windows) — phones can't run extensions. On a phone you can copy each scene's '📋 Vids prompt' and paste it in Google Vids yourself.")}</p>`}
      <ol class="vm-steps">
        <li><a href="/extension.zip" download>${L("Extension ကို ဒေါင်းပါ", "Download the extension")}</a> ${L("ပြီး zip ကို ဖြည်ပါ", "and unzip it")}</li>
        <li>${L("Chrome မှာ", "In Chrome open")} <code>chrome://extensions</code> ${L("ဖွင့်ပြီး ညာဘက်အပေါ်က Developer mode ဖွင့်ပါ", "and turn on Developer mode (top right)")}</li>
        <li><b>Load unpacked</b> ${L("နှိပ်ပြီး ဖြည်ထားတဲ့", "and choose the unzipped")} <code>zatlann-vids</code> ${L("folder ကို ရွေးပါ", "folder")}</li>
        <li>${L("ဒီ page ကို refresh လုပ်ပြီး Connect ပြန်နှိပ်ပါ", "Refresh this page and press Connect again")}</li>
      </ol>
      <div class="btns" style="justify-content:center"><button class="big" id="vmRetry">${L("ထည့်ပြီးပြီ — ပြန်စစ်မယ်", "Done — check again")}</button></div>`;
    $("#vmRetry").onclick = () => location.reload();
    return;
  }
  if (ext.connected) {
    $("#vmTitle").textContent = L("Google Vids ချိတ်ထားပြီ", "Google Vids is connected");
    const online = srv.online;
    $("#vmBody").innerHTML = acctRow(ext.account, online, online ? L("Chrome အလုပ်လုပ်နေတယ်", "Chrome is online") : L("Chrome ကို ခုမှ မတွေ့ရသေး — ခဏနေ ပေါ်လာမယ်", "Chrome hasn't checked in yet — give it a moment")) +
      (ext.lastError ? `<p class="vids-err">${esc(ext.lastError)}</p>` : "") +
      `<p class="small" style="margin-top:12px">${L("Google Vids မှာ AI video သုံးလို့ရတဲ့ Google အကောင့်နဲ့ Chrome မှာ login ဝင်ထားပါ။ Vids သုံးဖို့ သီးသန့် Gmail တစ်ခု သုံးတာ ပိုလုံခြုံတယ်။", "Stay signed in to Chrome with a Google account that has AI video in Google Vids. A separate Gmail just for Vids is safest.")}</p>
      <div class="btns" style="justify-content:center"><button class="big" data-close>${L("ပြီးပြီ", "Done")}</button><button class="danger" id="vmOff">${L("ဖြုတ်မယ်", "Disconnect")}</button></div>`;
    $$("#vmBody [data-close]").forEach((x) => x.onclick = closeModal);
    $("#vmOff").onclick = async () => { await extMsg({ type: "disconnect" }); toast(L("ဖြုတ်ပြီး", "Disconnected")); closeModal(); renderVidsCard(); };
    return;
  }
  // installed, not connected yet: the permission screen
  $("#vmTitle").textContent = L("ZatLann Studio ကို ခွင့်ပြုမလား?", "Allow ZatLann Studio?");
  $("#vmBody").innerHTML = acctRow(ext.account, true, L("ဒီ Chrome ထဲက Google အကောင့်", "Google account in this Chrome")) +
    `<ul class="perm">
      <li><span>🎬</span><span>${L("Google Vids ကို ဖွင့်ပြီး scene prompt တွေ ထည့်၊ AI video ထုတ်ခွင့်", "Open Google Vids, type the scene prompts and make AI videos")}</span></li>
      <li><span>⬇️</span><span>${L("ထွက်လာတဲ့ video clip တွေကို ဒေါင်းခွင့်", "Download the clips it makes")}</span></li>
      <li><span>🔒</span><span>${L("Clip တွေကို ဒီ Studio ဆီပဲ ပို့ခွင့် (တခြားနေရာ မပို့)", "Send the clips only to this Studio — nowhere else")}</span></li>
      <li><span>👤</span><span>${L("ချိတ်ထားတဲ့ Google အကောင့် email ကို ပြခွင့်", "Show which Google account is connected")}</span></li>
    </ul>
    <p class="small">${L("Password နဲ့ တခြား Google data တွေကို မယူပါ။ ဘယ်အချိန်မဆို ဖြုတ်လို့ရတယ်။", "It never sees your password or other Google data. You can disconnect any time.")}</p>
    <div class="btns" style="justify-content:center"><button class="big" id="vmAllow">${L("ခွင့်ပြုပြီး ချိတ်မယ်", "Allow & Connect")}</button><button data-close>${L("နောက်မှ", "Not now")}</button></div>`;
  $$("#vmBody [data-close]").forEach((x) => x.onclick = closeModal);
  $("#vmAllow").onclick = (e) => busyBtn(e.currentTarget, async () => {
    try {
      const c = await api("/api/vids/connect");
      const r = await extMsg({ type: "connect", key: c.key }, 4000);
      if (!r || !r.ok) throw new Error(L("Extension က မဖြေပါ — page ကို refresh လုပ်ပြီး ပြန်ကြိုးစားပါ", "The extension didn't answer — refresh the page and try again"));
      $(".vm-link").classList.add("on");
      toast(L("ချိတ်ပြီးပါပြီ ✅ ", "Connected ✅ ") + (r.account || ""));
      setTimeout(showVidsModal, 600); renderVidsCard();
    } catch (er) { toast(er.message, true); }
  });
}
async function vidsReady() {
  const { ext } = await vidsState();
  if (ext && ext.connected) return true;
  await showVidsModal();
  return false;
}
async function renderVidsCard() {
  const box = $("#vidsCard"); if (!box) return;
  const { srv, ext } = await vidsState();
  const connected = ext ? ext.connected : srv.connected;
  box.innerHTML = connected
    ? acctRow((ext && ext.account) || srv.account, srv.online, srv.online ? L("ချိတ်ထားတယ် · Chrome အလုပ်လုပ်နေတယ်", "Connected · Chrome online") : L("ချိတ်ထားတယ် · Chrome offline", "Connected · Chrome offline")) +
      `<div class="btns"><button id="vcManage">${L("စီမံမယ်", "Manage")}</button></div>`
    : `<button class="big" id="vcManage">${L("Google အကောင့် ချိတ်မယ်", "Connect Google account")}</button>`;
  $("#vcManage").onclick = showVidsModal;
}

// ================= installable app =================
if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register("/sw.js").catch(() => {});
$("#logoutBtn").onclick = async () => { await fetch("/api/logout", { method: "POST" }).catch(() => {}); location.href = "/login"; };

// ================= boot =================
(async () => {
  applyLang();
  const storyOn = store.get("showStory") === "1";
  document.body.classList.toggle("no-story", !storyOn);
  $("#showStory").checked = storyOn;
  $("#showStory").onchange = () => {
    store.set("showStory", $("#showStory").checked ? "1" : "0");
    document.body.classList.toggle("no-story", !$("#showStory").checked);
    moveInd($("#tabbar"), $("#tabbar button.on"), false);
  };
  let t = store.get("tab") || "recap";
  if (t === "story" && !storyOn) t = "recap";
  showTab(TABS.includes(t) ? t : "recap", false);
  await loadConfig().catch((e) => toast(e.message, true));
  state.recapJob = store.get("recap"); state.storyJob = store.get("story"); state.thumbJob = store.get("thumb");
  $("#tFiles").onchange(); pollThumb();
  if (curTab === "thumb") loadThumbSources();
  pollRecap(); pollStory(true);
  // fonts can shift button widths — re-measure the indicators once they load
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(() => { moveInd($("#tabbar"), $("#tabbar button.on"), false); moveInd($("#langCtl"), $("#langCtl button.on"), false); moveInd($("#rKind"), $("#rKind button.on"), false); });
})();

// 3D tilt with a glare that follows the cursor (finished thumbnails, the done video's cover)
document.addEventListener("pointermove", (e) => {
  if (REDUCE.matches || e.pointerType !== "mouse") return;
  const el = e.target.closest && e.target.closest(".tilt");
  document.querySelectorAll(".tilt.tilting").forEach((x) => { if (x !== el) { x.classList.remove("tilting"); x.style.removeProperty("--rx"); x.style.removeProperty("--ry"); } });
  if (!el) return;
  const r = el.getBoundingClientRect(), px = (e.clientX - r.left) / r.width, py = (e.clientY - r.top) / r.height;
  el.classList.add("tilting");
  el.style.setProperty("--rx", ((0.5 - py) * 9).toFixed(2) + "deg"); el.style.setProperty("--ry", ((px - 0.5) * 11).toFixed(2) + "deg");
  el.style.setProperty("--gx", (px * 100).toFixed(1) + "%"); el.style.setProperty("--gy", (py * 100).toFixed(1) + "%");
}, { passive: true });


// ================= "?" help bubbles (long explanations hidden until you tap ?) =================
function qhelp(my, en) { return `<button type="button" class="qhelp" data-help-my="${esc(my)}" data-help-en="${esc(en)}">?</button>`; }
(function initHelp() {
  let pop = null, owner = null;
  const close = () => { if (pop) { pop.classList.add("out"); const q = pop; setTimeout(() => q.remove(), 140); } if (owner) owner.setAttribute("aria-expanded", "false"); pop = owner = null; };
  document.addEventListener("click", (e) => {
    const b = e.target.closest(".qhelp");
    if (!b) { if (pop && !e.target.closest(".qpop")) close(); return; }
    e.preventDefault(); e.stopPropagation();
    if (owner === b) return close();
    close();
    pop = document.createElement("div"); pop.className = "qpop"; pop.setAttribute("role", "tooltip");
    pop.textContent = LANG === "en" ? b.dataset.helpEn : b.dataset.helpMy;
    document.body.appendChild(pop); owner = b; b.setAttribute("aria-expanded", "true");
    const r = b.getBoundingClientRect(), w = Math.min(320, innerWidth - 24);
    pop.style.maxWidth = w + "px";
    const pw = pop.offsetWidth, left = Math.max(12, Math.min(innerWidth - pw - 12, r.left + r.width / 2 - pw / 2));
    const below = r.bottom + 10 + pop.offsetHeight < innerHeight;
    pop.style.left = left + "px"; pop.style.top = (below ? r.bottom + 8 : r.top - pop.offsetHeight - 8) + "px";
    pop.style.setProperty("--ax", (r.left + r.width / 2 - left) + "px"); pop.classList.toggle("up", !below);
  }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
  addEventListener("scroll", close, true); addEventListener("resize", close);
})();
