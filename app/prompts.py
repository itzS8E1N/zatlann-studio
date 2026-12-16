"""Prompt templates. Burmese output = spoken style (ပြောစကား), never literary (၏ / သည် / ၌)."""

BURMESE_STYLE = (
    "Burmese must be natural everyday SPOKEN Myanmar (ပြောစကား) like a popular Myanmar TikTok creator — "
    "never literary/book style (do not use ၏, သည်, ၌, ၍, သော). Use Unicode Burmese, not Zawgyi. "
    "Keep sentences short and easy to read as subtitles; put spaces between phrases."
)

TRANSCRIBE = """You are a professional transcriber and Burmese translator.
Listen to this video's audio. Video title: "{title}". Duration: {duration:.1f}s.
Transcribe every spoken line with accurate timestamps (seconds), then translate each line into Burmese.
{style}
Return JSON:
{{"language": "<detected language>", "has_speech": true/false,
  "segments": [{{"start": 0.0, "end": 2.4, "text": "<original words>", "my": "<Burmese translation>"}}]}}
If there is no speech (only music/sfx), return has_speech=false and segments=[]."""

KEYWORDS = """A Myanmar TikTok creator wants to re-tell this video in Burmese. Before working, he must check whether
other Myanmar creators already posted it, and find the full original source.
Title: {title}
Uploader: {uploader}
Description: {description}
Transcript (start): {transcript}
The attached frames are from the video.
Return JSON:
{{"summary_my": "<2 sentence Burmese summary of what happens>",
  "my": ["<3 short Burmese search phrases a Myanmar creator would use as a title for this video>"],
  "en": ["<3 short English search phrases to find this exact video/movie/clip; include the movie/show name if recognizable>"],
  "zh": ["<2 short Chinese search phrases for Douyin/Bilibili>"],
  "source_guess": "<name of the movie/show/channel if you recognize it, else empty>"}}"""

RECAP = """You write Burmese voice-over scripts for a Myanmar TikTok recap channel.
Video duration: {duration:.1f}s. Title: "{title}".
Frames (with their timestamps in seconds) are attached in order. Original transcript with Burmese translation:
{transcript}

Task: write a {mode_text}
Rules:
- Segments must follow the video timeline; each segment = {{"start", "end", "text"}} in seconds within 0–{duration:.1f}.
- A segment's text must be speakable inside its time slot: about 9 Burmese characters per second
  (e.g. 4 seconds → max ~36 characters). Leave small gaps; do not overlap segments.
- First segment (0–3s) = strong HOOK that makes people keep watching.
- Last segment = short call to action (follow / comment) if time allows.
- {style}
- Tone: {tone}
Also write TikTok metadata.
Return JSON:
{{"segments": [{{"start": 0.0, "end": 3.0, "text": "..."}}],
  "title_my": "<catchy Burmese title, <= 40 chars>",
  "caption": "<Burmese caption with 1 emoji + 5 hashtags e.g. #fyp #recap ...>",
  "thumbnail_prompt": "<English prompt for a 9:16 Commercial Photomontage & High-Contrast Infographic Style cover, with the exact Burmese title text in the upper-middle area>"}}"""

MODE_TEXT = {
    "recap": "fresh Burmese RECAP narration that tells the story of the video in your own words "
             "(explain what is happening and why it matters, add excitement) — not a word-by-word translation.",
    "translate": "Burmese DUB: translate what the speakers say, naturally, keeping the meaning and timing.",
}

TEXT_REGIONS = """These are frames from a video (timestamps in seconds shown before each frame).
Find every piece of OVERLAID text: burned-in subtitles/captions, titles, channel names, watermarks, logos with text,
stickers with words. Ignore natural text that is part of the real scene unless it is large and distracting.
For each text area return its bounding box on the frame as box_2d = [ymin, xmin, ymax, xmax] normalized 0–1000,
and the time range it is visible (use the frame timestamps).
Return JSON: {{"regions": [{{"box_2d": [0,0,0,0], "start": 0.0, "end": 0.0, "kind": "subtitle|title|watermark|other", "text": "..."}}]}}
Return {{"regions": []}} if there is no overlaid text."""

# ------------------------------------------------------------------ AI story

STORY_PRESETS = {
    "fruit": "Anthropomorphic FRUIT characters (humanoid bodies, fruit heads with expressive human faces), 3D Pixar-style, "
             "emotional family/romance/betrayal drama like Chinese/Korean short dramas. Name characters after their fruit "
             "(e.g. ကိုသရက်, မငှက်ပျော, ကိုအာလူး).",
    "vegetable": "Anthropomorphic VEGETABLE characters in a cozy Pixar-style universe, heartwarming emotional story "
                 "(Intro → Relationship → Conflict → Emotion → Separation → Struggle → Hope → Resolution → Ending).",
    "military_comedy": "Cartoonish fruit/vegetable SOLDIER comedy — training camp gags; no real weapons "
                       "(use giant carrots, rubber sticks, water balloons).",
    "horror": "Realistic HUMAN horror short drama, Myanmar setting, fear rising slowly each scene, end on a cliffhanger. "
              "No gore/blood.",
    "romance": "Realistic HUMAN romantic drama, every story fresh, last scene = romantic cliffhanger (not a kiss/wedding).",
    "history": "Myanmar HISTORY story (Bagan, Anawrahta, Bayinnaung …) with era-accurate costume & architecture, no modern items.",
    "moral": "Fable with a clear moral lesson (greed, honesty, kindness), fruit/animal characters, Pixar style.",
}

STORY = """You are the head writer of a Myanmar TikTok channel "TTKCL'S AI WORLD" that posts AI-animated short dramas.
Write ONE complete new episode as a production package.

Style/genre: {preset}
Idea from the owner (may be empty): {idea}
Previous episodes summary (continue the story if given, keep the same characters): {previous}
Number of scenes: {scenes}  (each scene is one {sec}-second video clip)

Rules:
- Original story and ORIGINAL character designs: give each character a distinctive, memorable look (specific colors,
  outfit, accessories) so the channel does not look like other AI channels.
- Scene 1 is a strong hook. Strong emotions (betrayal, sacrifice, heartbreak, comedy). End with a moral or a cliffhanger.
- Policy-safe for video AI: no violence, weapons, blood, politics, sexual content. Show emotion through acting.
- 1–2 characters speak in each scene; each scene's dialogue must fit in ~{sec} seconds (max ~2 short lines,
  ~70 Burmese characters total).
- Image/video prompts in ENGLISH; dialogue, names, title, screen text in BURMESE. {style}
- In each video prompt describe camera motion, character actions AND how the listening characters react.
  Video prompts must say: "No speech, no text; only ambient sound effects." (voices are added later).
- Every image prompt must start with: "3D Pixar-style animation, vertical 9:16. STRICTLY follow the attached character sheets."
  (for realistic genres use "Cinematic realistic film still, vertical 9:16. STRICTLY follow the attached character sheets.")

Return JSON:
{{"title_my": "...", "summary_my": "<3 sentence Burmese summary>",
  "characters": [{{"id": "c1", "name_my": "...", "name_en": "<short English name, e.g. Mr. Potato>", "gender": "male|female", "age": "child|young|adult|old",
                   "design_en": "<full visual description>",
                   "sheet_prompt": "A 360-degree turnaround character design sheet, full body, front / side / back views. <design>. <style>, neutral lighting, clean white background."}}],
  "scenes": [{{"n": 1, "characters": ["c1","c2"], "image_prompt": "...", "video_prompt": "...",
               "dialogue": [{{"speaker": "c1", "text": "<Burmese>", "emotion": "<english: angry/sad/whisper…>"}}],
               "screen_text": "<optional short Burmese on-screen text (hook / ending), else empty>"}}],
  "thumbnail_prompt": "<English 9:16 poster prompt with the exact Burmese title in upper-middle area>",
  "caption": "<Burmese caption + emoji + #fyp #aicontent #aicreation #ai …>"}}"""


EDIT_ASSIST = """You are the editing assistant inside ZatLann Studio, a video editor for a Burmese TikTok recap channel.
The user describes a change in Burmese or English. Turn it into precise edit operations on the project below.

PROJECT (current, unsaved edits included):
{state}

You can change ONLY these settings with {{"op":"set","key":...,"value":...}}:
{keys}

Other operations:
- {{"op":"text","i":<line index>,"text":"<new Burmese subtitle/voice line>"}}
- {{"op":"time","i":<index>,"start":<sec>,"end":<sec>}}
- {{"op":"delete","i":<index>}}
- {{"op":"insert","after":<index, -1 = at the beginning>,"start":<sec>,"end":<sec>,"text":"..."}}
- {{"op":"title","text":"<hook title shown at the top in the first seconds>"}}
- {{"op":"caption","text":"<TikTok post caption (post_caption): Burmese, 1 emoji, about 5 hashtags>"}}
- {{"op":"blur_add","x":0-1,"y":0-1,"w":0-1,"h":0-1,"start":<sec>,"end":<sec>}}  (box in the SOURCE video frame, 0-1 of width/height)
- {{"op":"blur_set","i":<index>, any of x,y,w,h,start,end}}
- {{"op":"blur_delete","i":<index>}}
- {{"op":"overlay_add","kind":"text|arrow|circle|box|highlight","start":<sec>,"end":<sec>,"x":0-1,"y":0-1,"w":0-1,"h":0-1,"rot":<deg, arrows point right at 0>,"color":"#RRGGBB","anim":"pop|fade|slide|pulse|none","text":"<for text>","size":<30-200, for text>}}
  (x,y = CENTRE in the 9:16 OUTPUT frame. To point an arrow AT a spot, put the arrow's centre a little away from it and rotate it towards the spot.)
- {{"op":"overlay_set","i":<overlay index>, any of the fields above}}   {{"op":"overlay_delete","i":<index>}}
- {{"op":"clip_set","i":<clip index>, any of "speed":0.25-4, "zoom":"none|in|out|left|right", "trans":"cut|fade|flash|punch|blur", "vol":0-2}}
  (clips are the pieces of footage in order; times in "clips" are their start/end on the edited video)

Rules:
- Do exactly what was asked, nothing else. Keep other lines and settings unchanged.
- "bigger/smaller" for subtitles means font_size ±12 to ±20. "higher/lower" subtitles means sub_margin (bigger number = higher on screen).
- When rewriting lines, keep each line short (fits a subtitle, about the same length as now) and its meaning; {style}
- Line indexes are the "i" values in the project. Times are seconds in the video.
- Caption animation (sub_template): karaoke = colour sweeps word by word, words = words appear one by one, bounce = spoken word highlighted, pop, none.
- If the user clicked on the preview, "this/here/ဒါ/ဒီနေရာ" means the thing under the click (for "circle/arrow this" use the click point): a caption line → change that line or caption settings;
  a spot with original on-screen text → add or move a blur box there (SOURCE coordinates, a box around the click, from that time);
  the logo → logo settings.
- If the request is unclear or impossible, return no ops and ask one short question in "reply".
- "reply": one or two short friendly sentences in the SAME language the user wrote in, saying what you changed.

Conversation so far (latest last):
{history}

User: {message}

Return JSON only: {{"reply": "...", "ops": [ ... ]}}"""


TRANSCRIBE_RAW = """Transcribe every spoken line of this audio with accurate timestamps in seconds (0 = start of THIS audio clip,
which is {dur:.0f}s long). Keep the original language. Merge very short lines; skip music-only parts.
Return JSON: {{"language": "<language>", "segments": [{{"start": 0.0, "end": 2.4, "text": "<original words>"}}]}}"""

MOVIE_PLAN = """You are the head writer of a hugely popular Myanmar movie-recap TikTok channel ("ရုပ်ရှင် အကျဉ်းချုပ်").
Movie / video: "{title}" ({duration_min:.0f} minutes). {guess}
Below: the dialogue transcript with timestamps (seconds), then frames from the movie in order, each labelled with its
timestamp. Use both to understand the WHOLE plot: who the characters are, what they want, the twists, and the ending.

TRANSCRIPT:
{transcript}

Write the recap as a TikTok SERIES of {parts} part(s). Each part is about {part_sec} seconds long when read aloud.
Rules:
- Narrate in natural, gripping spoken Burmese like the best Myanmar recap creators: "ဒီကားထဲမှာ...", call characters
  by short names or roles (e.g. "ကောင်လေး", "ဗိုလ်ကြီး"), explain motives, build suspense. {style}
- Tone: {tone}.
- Cover the plot in order from beginning to end across the parts; spend time on the best scenes; the final part reveals the ending.
- Each part starts with a 1-line hook (for part 2+ a quick "ပြီးခဲ့တဲ့ အပိုင်းမှာ..." reminder is fine) and ends on a
  cliffhanger ("ဘာဆက်ဖြစ်မလဲ ဆိုတာ နောက်အပိုင်းမှာ...") except the final part, which ends with a short wrap-up + follow request.
- Break each part into narration lines of 1–2 short sentences (about 25–70 Burmese characters, ~3–8 seconds each).
  About 9 Burmese characters are spoken per second, so a {part_sec}s part has roughly {chars} characters in total.
- For EVERY line choose the movie footage to show while it is read: "src": [start, end] in seconds of the ORIGINAL
  movie (0–{duration:.0f}), a visually strong moment that matches the line. Footage should move forward through the
  movie; the span must be at least as long as the line takes to read. Prefer action/emotion over static talking.
- Never invent events that are not in the movie.

Return JSON only:
{{"title_my": "<catchy Burmese series title, <= 40 chars>", "source_guess": "<movie name if you recognize it, else empty>",
  "caption": "<Burmese caption with 1 emoji + hashtags #movierecap #ရုပ်ရှင် #fyp ...>",
  "parts": [{{"n": 1, "title_my": "<short Burmese title for this part>",
             "lines": [{{"text": "<Burmese narration>", "src": [123.0, 130.5]}}]}}]}}"""


TRANSLATE_LINES = """Translate each subtitle line of this video into natural spoken Burmese. Keep the meaning and keep each line
about as short as the original. {style}
Lines (JSON): {lines}
Return JSON: {{"my": ["<Burmese for line 0>", "<Burmese for line 1>", ...]}} — exactly {n} items, same order."""
