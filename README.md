> ## ZatLann Next (branch `next`) — စမ်းသပ် version
> ZatLann Studio (`main`) နဲ့ မရောအောင် သီးသန့် ထားတဲ့ version ပါ: app နာမည် **ZatLann Next**၊ folder `~/ZatLannNext`၊ port 8766၊ data နဲ့ သိမ်းတဲ့ folder (`~/Movies/ZatLann Next`) အကုန် သီးသန့်။
> ```bash
> curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/next/start-mac-next.sh | bash
> ```
> အသစ်ပါတာ: ဘယ်ဘက် Library sidebar (video တိုင်း thumbnail + live progress)၊ video ကို window ထဲ ဆွဲချရင် တန်းစ၊ link အများကြီး တစ်ခါတည်း paste (batch)၊ ⌘K command palette၊ ⌘N / ⌘, / ⌘1–4၊ video ပြီးရင် macOS notification၊ icon အဝါ။

# ZatLann Studio — TikTok AI Tool

Website တစ်ခုပါ။ Hetzner server ပေါ်မှာ run ပြီး ဖုန်း/ကွန်ပျူတာ browser ကနေ သုံးရမယ်။

## Function 1 — 🎬 Video Recap
1. Link ပို့ (TikTok / YouTube / Douyin / FB …) သို့ file တင် → **yt-dlp နဲ့ ဒေါင်း**
2. **TikTok မှာ မြန်မာလို တင်ပြီးသားလား ရှာ** (AI က မြန်မာ/English/တရုတ် keyword ထုတ် → TikTok ကို headless browser နဲ့ ရှာ → မြန်မာစာပါတဲ့ video တွေ့ရင် ရပ်ပြီး မေးမယ်)
   - ရွေးစရာ: ဒီ video နဲ့ ဆက်လုပ် / **မူရင်း source (YouTube/Bilibili မှာ AI ရှာပေးထားတာ) ရွေးပြီး အစအဆုံးလုပ်** / ရပ်
3. **Transcript** + **မြန်မာလို ဘာသာပြန်** (Gemini)
4. **Recap script** (ကိုယ်ပိုင်စကားနဲ့ ဇာတ်ကြောင်းပြော) သို့ **Dub** (ဘာသာပြန်အသံ) — script ကို ပြင်လို့ရ
5. **အသံ ၁၇ မျိုး** ရွေးလို့ရ (Edge free ၉ မျိုး + Gemini ၈ မျိုး) — ▶ နဲ့ နားထောင်ကြည့်လို့ရ
6. Video ထဲက **စာတွေကို AI က ရှာပြီး Blur** → အဲဒီနေရာပေါ်မှာ **မြန်မာစာတန်း ပြန်ထိုး**
7. **Logo** + music ထည့်ပြီး 1080×1920 MP4 ထုတ် + caption/hashtag + cover prompt
8. **Cover ပုံ (JPG)** — video ထဲက ပုံ + မြန်မာခေါင်းစဉ်ကြီး + logo ကို အလိုအလျောက် လုပ်ပေး

**Video အရည်အသွေး:** အသံပြောနေချိန် နောက်ခံအသံ/music အလိုလို တိုးသွား (ducking)၊ TikTok အသံစံ -14 LUFS ညှိ၊
စာတန်း ပုံစံ ၃ မျိုး (အဖြူ / အဝါ / TikTok box) + pop animation၊ TikTok ခလုတ်တွေ မဖုံးအောင် စာတန်းနေရာ ချန်ထား၊ ထုတ်နေတုန်း % ပြ

## Function 2 — 🍓 AI ဇာတ်လမ်း
1. အမျိုးအစား (အသီးဒရာမာ / ပုံပြင် / ဟင်းသီးဟင်းရွက် / စစ်သားဟာသ / သရဲ / အချစ် / ရာဇဝင်) + idea → **ဇာတ်လမ်း၊ ဇာတ်ကောင်၊ scene၊ dialogue** (Master prompt channel ရဲ့ Gem ပုံစံအတိုင်း)
2. **Character sheet** ထုတ် → **Scene ပုံ** (character sheet ကို reference ထားလို့ ရုပ်မပြောင်း)
3. **Animation** — Gemini Omni Flash (Google Flow နဲ့ အတူတူ Veo မျိုးဆက်) နဲ့ ပုံကနေ video, ဇာတ်ကောင်တွေ လှုပ်ရှား/တုံ့ပြန်
   - API credit မရှိရင်: scene တိုင်းမှာ "📋 Flow prompt" copy → Flow မှာ ထုတ် → **⬆️ Flow clip** နဲ့ ပြန်တင်
4. **ဇာတ်ကောင်တစ်ယောက်ချင်းစီ အသံရွေး** → dialogue အသံသွင်း
5. စာတန်း + screen text + logo + music နဲ့ ပေါင်းထုတ် — scene ကြား fade၊ ပြောသူတိုင်း စာတန်းအရောင်မတူ၊ cover ပုံပါ
- အဆင့်တိုင်း ပြင်လို့ရ / တစ်ခုချင်း ပြန်ထုတ်လို့ရ / ကိုယ့်ပုံ ကိုယ့် clip တင်လို့ရ

---

## 🌐 Google Vids နဲ့ AI ဇာတ်လမ်း animation (အခမဲ့ quota)
Google Vids မှာ API မရှိလို့ **ZatLann Vids** Chrome extension က မင်းကွန်ပျူတာ Chrome ထဲမှာ လူလို နှိပ်ပေးတယ်:
1. Website → Settings → **Google အကောင့် ချိတ်မယ်** (သို့ AI ဇာတ်လမ်းထဲက 🌐 ခလုတ်) → pop-up ပေါ်လာမယ်
2. Pop-up ထဲက link နဲ့ extension ဒေါင်း → zip ဖြည် → Chrome `chrome://extensions` → Developer mode → **Load unpacked** → `zatlann-vids` folder
3. Page refresh → **ခွင့်ပြုပြီး ချိတ်မယ်** → ချိတ်ထားတဲ့ Google အကောင့် ပေါ်လာမယ်
4. AI ဇာတ်လမ်းမှာ **🌐 Google Vids နဲ့ Animation** နှိပ် → Chrome က Vids ဖွင့်၊ scene တစ်ခုချင်း prompt ထည့်၊ ထုတ်၊ clip ကို Studio ဆီ ပြန်ပို့ → ပြီးရင် အသံ/ထုတ် ဆက်လုပ်

- ကွန်ပျူတာနဲ့ Chrome ဖွင့်ထားရမယ်။ Vids tab ကို အလုပ်လုပ်နေတုန်း မထိပါနဲ့။
- Vids သုံးဖို့ **သီးသန့် Gmail** တစ်ခုနဲ့ Chrome login ဝင်တာ ပိုလုံခြုံတယ် (Google က စက်နဲ့ အလိုအလျောက်သုံးတာကို မကြိုက်လို့)။
- ဖုန်းမှာ: scene တိုင်းက **📋 Vids prompt** ကို copy → Google Vids → AI video → Create ထဲ paste → clip ကို **⬆️ Flow clip** နဲ့ ပြန်တင်။
- Google က Vids page ကို ပြောင်းရင် extension ကို update လုပ်ရမယ် (error စာ scene ပေါ်မှာ ပြမယ်)။

## ကိုယ့် Mac ပေါ်မှာ သုံးနည်း (အကြံပြု — server ပိုက်ဆံ မကုန်၊ API ပိုက်ဆံ မကုန်)

Terminal မှာ တစ်ခါပဲ run ပါ:
```bash
curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/next/start-mac-next.sh | bash
```
- Homebrew၊ ffmpeg၊ Python နဲ့ package တွေကို ထည့်ပြီး **"ZatLann Studio" app** ကို `~/Applications` ထဲမှာ ဆောက်ပေးပါတယ် (ပထမဆုံးအကြိမ် ၅–၁၀ မိနစ်)။
- နောက်ပိုင်း Launchpad / Spotlight ကနေ **ZatLann Studio** ကို ဖွင့်ရုံပါပဲ။ App က server ကို အလိုလို စပြီး ပိတ်ရင် အလိုလို ရပ်ပါတယ်။ ဖွင့်တိုင်း code အသစ်ကို update လုပ်ပါတယ်။
- Dock မှာ ထားချင်ရင် icon ကို right-click → Options → Keep in Dock။
- **AI စာရေးတာ = Claude Code** (Claude subscription နဲ့)။ မထည့်ရသေးရင် `curl -fsSL https://claude.ai/install.sh | bash` ပြီးရင် `claude` ကို တစ်ခါ ဖွင့်ပြီး sign in ဝင်ပါ။
- Download လုပ်တဲ့ video တွေ `~/Downloads` ထဲ ရောက်ပါမယ်။ Log: View → Show Log (⌥⌘L)။
- Video ထုတ်နေတုန်း app ကို ပိတ်ရင် သတိပေးပါမယ်။

## Server မှာ တင်နည်း (Hetzner)

**GitHub ကနေ (command တစ်ကြောင်း):** Hetzner Console (သို့ SSH) မှာ:
```bash
curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/main/secure-setup.sh | sudo bash
```

> **Server အသစ်ဆို ဒါကိုသုံးပါ။** `secure-setup.sh` က SSH ကို key နဲ့ပဲ ဝင်လို့ရအောင် (password ပိတ်)၊ firewall၊ fail2ban၊ auto security update တွေ လုပ်ပြီးမှ app ကို install လုပ်ပါတယ်။ Hetzner မှာ server ဆောက်တုန်းက SSH key ရွေးထားမှ run ပါမယ် (မဟုတ်ရင် ဘာမှမပြင်ဘဲ ရပ်ပါမယ်)။ App ကိုပဲ ထပ်တင်ချင်ရင်:
```
curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/main/install.sh | sudo bash
```
**Zip ကနေ:** zip ကို server ပေါ်တင် → `unzip zatlann-studio.zip && cd zatlann-studio && sudo bash install.sh`

Installer က မေးတာ ၃ ခု: password (Enter = auto ထုတ်ပေး)၊ Gemini key (Enter = နောက်မှထည့်)၊ domain (Enter = အခမဲ့ `IP.sslip.io`)။
Docker ထည့်၊ HTTPS (Caddy + Let's Encrypt) ချိတ်ပြီး website link နဲ့ password ကို ပြပေးမယ်။

- Update: `sudo bash /opt/zatlann-studio/update.sh`
- Settings ပြင်: `nano /opt/zatlann-studio/.env` ပြီးရင် update.sh ပြန် run
- Log: `docker compose -f /opt/zatlann-studio/docker-compose.yml logs --tail 50`
- Port 80/443 ကို တခြား program သုံးနေရင် installer က ရပ်ပြီး ပြောပြမယ်

## ဖုန်းမှာ App အဖြစ် ထည့်နည်း
- **iPhone:** Safari နဲ့ website ဖွင့် → Share (⬆️) → **Add to Home Screen**
- **Android:** Chrome နဲ့ဖွင့် → ⋮ → **Install app / Add to Home screen**
- Login တစ်ခါဝင်ရင် ရက် ၁၈၀ မှတ်ထားမယ်

## AI agent / bot ချိတ်ရန်
`.env` ထဲက `AGENT_API_KEY` ကို header `X-API-Key: <key>` နဲ့ ပို့ရင် `/api/...` အကုန် ခေါ်လို့ရ (password မလို)။

## API key ယူနည်း
- **Gemini**: https://aistudio.google.com/apikey → "Create API key" → `.env` ထဲ `GEMINI_API_KEYS=` မှာ ထည့်။
  Gmail အကောင့်တွေ အများကြီးရဲ့ key ကို `key1,key2,key3` ဆိုပြီး ထည့်ရင် limit ပြည့်တာနဲ့ နောက် key ကို auto ပြောင်းတယ်။
- Free key နဲ့ transcript / script / ဘာသာပြန် / စာရှာ ရတယ်။ **ပုံထုတ်၊ Gemini အသံ၊ Video (animation)** က Google ဘက်မှာ billing ဖွင့်မှ ရနိုင်တယ် (free limit နည်း/မရှိ)။
  Billing မဖွင့်ချင်ရင် — အသံကို Edge အသံ (free) သုံး၊ animation ကို Flow မှာလုပ်ပြီး clip upload တင်။
- Model နာမည် Google က ပြောင်းရင် `.env` ထဲမှာ ပြင်ရုံပဲ။

## TikTok ရှာတာ ပိုအလုပ်ဖြစ်အောင် (မထည့်လည်းရ)
TikTok က login မဝင်ရင် ရလဒ် တချို့ မပြတတ်ဘူး။ **TikTok အလုပ်မသုံးတဲ့ အကောင့်အပိုတစ်ခု**နဲ့ browser မှာ login ဝင် →
"Get cookies.txt LOCALLY" extension နဲ့ cookies export → server ရဲ့ `data/cookies.txt` မှာ ထား။
(Main monetized အကောင့်ရဲ့ cookies မသုံးပါနဲ့။) Auto ရှာလို့မရရင်လည်း search link တွေ ပြပေးလို့ ကိုယ်တိုင်စစ်လို့ရတယ်။

## စမ်းသပ် mode
`.env` ထဲ `MOCK_MODE=1` (local မှာ စမ်းရင် `COOKIE_SECURE=0` ပါ) ထားရင် AI မခေါ်ဘဲ pipeline တစ်ခုလုံး စမ်းလို့ရ (အသံ/ပုံ အတု)။

## Files
- `app/pipeline/recap.py` — Function 1 · `app/pipeline/story.py` — Function 2
- `app/prompts.py` — AI prompt တွေ (ဇာတ်လမ်းပုံစံ ပြင်ချင်ရင် ဒီမှာ)
- `app/providers/tts.py` — အသံစာရင်း (အသံအသစ်ထည့်ချင်ရင် ဒီမှာ)
- `data/` — job တွေ၊ logo၊ music (backup လုပ်ထား)
