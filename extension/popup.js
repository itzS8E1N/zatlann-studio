(async () => {
  const $ = (s) => document.querySelector(s);
  const c = await chrome.storage.local.get(["url", "key", "enabled", "busy", "lastError", "lastSeen"]);
  let email = "";
  try { email = (await chrome.identity.getProfileUserInfo({ accountStatus: "ANY" })).email; } catch (e) {}
  $("#studio").textContent = c.url ? new URL(c.url).host : "not connected";
  $("#studio").className = c.url ? "ok" : "bad mute";
  $("#acct").textContent = email || "not signed in to Chrome";
  $("#now").textContent = c.busy ? `making scene ${c.busy.scene}` : c.lastSeen ? "waiting for scenes" : "—";
  $("#on").checked = c.enabled !== false;
  $("#err").textContent = c.lastError || "";
  $("#on").onchange = async (e) => { await chrome.storage.local.set({ enabled: e.target.checked }); };
  $("#vids").onclick = () => chrome.tabs.create({ url: "https://docs.google.com/videos/create" });
  $("#studioBtn").onclick = () => c.url && chrome.tabs.create({ url: c.url });
})();
