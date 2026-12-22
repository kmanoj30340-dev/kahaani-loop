import os
import re
import json
import math
import time
import wave
import base64
import random
import asyncio
import datetime
import subprocess
import urllib.parse
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"].strip()
POLLINATIONS_API_KEY = os.environ.get("POLLINATIONS_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()

WORKDIR = Path("work")
WORKDIR.mkdir(exist_ok=True)
HISTORY_FILE = Path("history.json")

TEXT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-helium",
]
TTS_MODELS = [
    "gemini-3.8-flash-lite-tts",
    "gemini-2.5-flash-preview-tts",
]

W, H, FPS = 1080, 1920, 30
IMG_W, IMG_H = 768, 1344

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
NOW_IST = datetime.datetime.now(IST)

WEEK1_PREMISES = [
    {
        "title": "Block",
        "card_type": "chat",
        "hook": "Papa ne mujhe block kar diya.",
        "twist": "No DP, single tick: Papa sold his phone to pay her hostel fee.",
        "loop_hint": "Ab chhupke unke phone ke paise jod rahi hoon, sabko yeh bolke ki…",
        "narrator_gender": "female",
        "setting": "Kota hostel room + WhatsApp chat",
    },
    {
        "title": "Alarm",
        "card_type": "lockscreen",
        "hook": "Roommate mera alarm band karti hai.",
        "twist": "It's her job-interview alarm. The 'company' took 15,000 from the roommate last year.",
        "loop_hint": "Uski purani receipt dekhi, tab samajh aaya kyun meri…",
        "narrator_gender": "female",
        "setting": "PG bedroom morning + Phone lockscreen",
    },
    {
        "title": "Ulta Chor",
        "card_type": "cctv",
        "hook": "Chor humari dukaan mein paise rakhta hai.",
        "twist": "It's her older brother secretly returning money a fired worker was blamed for stealing.",
        "loop_hint": "Aur bhai sabke saamne hairan hoke kehta hai ki…",
        "narrator_gender": "female",
        "setting": "Small town family shop night + CCTV footage",
    },
    {
        "title": "Cancelled",
        "card_type": "ticket",
        "hook": "Dost ne meri ticket cancel kar di.",
        "twist": "Her parents are secretly already on their way to surprise her in Kota.",
        "loop_hint": "Darwaze pe Mummy dikhi, tab samjha kyun mere…",
        "narrator_gender": "female",
        "setting": "Hostel packing evening + Train ticket",
    },
    {
        "title": "2 AM",
        "card_type": "chat",
        "hook": "Raat do baje Mummy online kyun hain?",
        "twist": "She's secretly studying for her Class 10 open-school exam.",
        "loop_hint": "Jis din result aaya, us din pata chala ki…",
        "narrator_gender": "male",
        "setting": "Late-night home bedroom + WhatsApp chat",
    },
    {
        "title": "Topper",
        "card_type": "chat",
        "hook": "Topper ne mujhe galat answers bheje.",
        "twist": "She found out he was selling her 'sirf tujhe' answers for 50 rupees each.",
        "loop_hint": "Ab pachaas log refund maang rahe hain, kis muh se bolun ki…",
        "narrator_gender": "male",
        "setting": "College exam hall corridor + WhatsApp chat",
    },
    {
        "title": "Priya",
        "card_type": "cctv",
        "hook": "Watchman mujhe galat naam se bulata hai.",
        "twist": "'Priya didi' is his secret warning that a stalker asking her real name is at the gate.",
        "loop_hint": "Par bahar walon se main aaj bhi yahi kehti hoon ki…",
        "narrator_gender": "female",
        "setting": "Girls PG main gate + CCTV feed",
    },
]


def load_json(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def save_json(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def find_font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if mono:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ]
    elif bold:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    for fp in candidates:
        if os.path.exists(fp):
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def gemini_json(prompt: str, temperature: float = 0.75) -> dict:
    last_err = None
    for attempt in range(1, 4):
        for model in TEXT_MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
            payload = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
            }
            try:
                r = requests.post(url, json=payload, timeout=90)
                if r.status_code != 200:
                    print(f"[warn] try {attempt} {model}: HTTP {r.status_code}")
                    last_err = f"{model} HTTP {r.status_code}"
                    continue
                data = r.json()
                txt = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                txt = re.sub(r"^```json\s*|\s*```$", "", txt, flags=re.I | re.S)
                parsed = json.loads(txt)
                print(f"[ok] JSON via {model}")
                return parsed
            except Exception as e:
                print(f"[warn] try {attempt} {model} err: {e}")
                last_err = str(e)
        time.sleep(attempt * 4)
    raise RuntimeError(f"All Gemini text models failed: {last_err}")


def pick_next_premise():
    history = load_json(HISTORY_FILE, [])
    done_titles = {h.get("title", "").lower() for h in history}
    for p in WEEK1_PREMISES:
        if p["title"].lower() not in done_titles:
            return p, history
    return None, history


def build_story() -> dict:
    premise, history = pick_next_premise()
    if premise:
        print(f"[ok] Using Week-1 curated premise: {premise['title']} ({premise['card_type']})")
        seed_block = f"""Use THIS EXACT curated premise:
- Title: {premise['title']}
- Setting: {premise['setting']}
- Narrator gender: {premise['narrator_gender']}
- Beat 1 hook concept: {premise['hook']}
- Beat 7 twist concept: {premise['twist']}
- Beat 8 loop connector concept: {premise['loop_hint']}
- UI Clue Card type: {premise['card_type']} (MUST appear in beats 2 and 5!)"""
    else:
        recent = [h.get("title", "") for h in history[-20:]]
        seed_block = f"""Write one fresh, everyday Indian psychological/emotional twist Reel (30-34s).
Zero ghosts, corpses, gore, or dreams. Avoid: {recent}.
Pick ONE UI Clue Card type from: chat, ticket, cctv, lockscreen."""

    prompt = f"""You are a master Hinglish micro-drama writer for @kahaaniloop (2D anime Reels, Indian Gen Z).
{seed_block}

RULES:
1. Exactly 8 short beats (id 1..8), total 65 to 85 spoken words (for crisp 28-34s pacing).
2. Beat 1: Startling 0:00 hook line, ZERO weather/setup/greetings.
3. Beat 7: Emotional or mind-bending logical reveal that flips Beat 1's meaning completely.
4. Beat 8: End mid-sentence on a dangling connector flowing straight INTO Beat 1 WITHOUT repeating Beat 1's opening words.
5. `hindi_line`: 100% accurate Devanagari Hindi (exact gender verbs matching `narrator_gender`, zero typos).
6. `hinglish_sub`: Exact matching Roman Hinglish words.
7. Visual variety:
   - Mark `visual_kind` as `"UI_CARD"` for 2 beats (Beat 2 & Beat 5).
   - Mark the other 6 beats as `"ANIME"` (mix wide room shot, over-the-shoulder, side profile, back view, object close-up — NEVER two identical front portraits in a row).
8. `ui_data`: Realistic Indian UI content (NO real phone numbers, NO IRCTC logo):
   - chat: `{{"contact": "Papa", "status": "last seen 3 days ago", "messages": [{{"side": "out", "text": "Papa fee bhej di?", "time": "9:14 PM", "tick": "single"}}, {{"side": "out", "text": "Call kyu nahi lag raha", "time": "11:02 PM", "tick": "single"}}], "battery": "23%"}}`
   - ticket: `{{"from": "PNBE", "to": "KOTA", "date": "22 DEC", "train": "EXP 12948", "coach": "B4 · 31", "stamp": "CANCELLED"}}`
   - cctv: `{{"cam": "CAM-02 SHOP COUNTER", "time_a": "02:14:08", "time_b": "02:14:52", "clue_label": "CASH KEPT BACK"}}`
   - lockscreen: `{{"clock": "05:30", "date": "Tue, 22 Dec", "title": "Alarm Dismissed", "body": "05:30 Interview Alarm turned off", "battery": "23%"}}`
9. `top_hook`: 3-5 punchy Roman Hinglish words (max 26 chars) for Frame 0 banner.
10. `caption`: 1-line curiosity hook (<=105 chars) + newline + 4 niche hashtags (MAX 4).
11. `pinned_comment`: Short natural Hinglish debate question (NEVER mention "Beat" or "scene").

Return ONLY valid JSON:
{{
  "title": "Block",
  "setting": "...",
  "card_type": "chat",
  "narrator_gender": "female",
  "top_hook": "PAPA NE BLOCK KIYA?",
  "character_bible": "19yo Indian college girl, dark ponytail, dark brown eyes, charcoal hoodie",
  "clues": ["Clue 1", "Clue 2"],
  "ui_data": {{}},
  "caption": "Hook\\n\\n#KahaaniLoop #HindiStories #AnimeReels #PlotTwist",
  "pinned_comment": "Natural debate question",
  "beats": [
    {{
      "id": 1,
      "visual_kind": "ANIME",
      "hindi_line": "Pure Devanagari Hindi line",
      "hinglish_sub": "Exact Roman Hinglish line",
      "visual_prompt": "Concrete 2D anime scene <=180 chars"
    }}
  ]
}}"""

    story = gemini_json(prompt, temperature=0.72)
    beats = story.get("beats", [])
    if len(beats) != 8:
        raise RuntimeError(f"Expected 8 beats, got {len(beats)}")
    if sum(1 for b in beats if b.get("visual_kind") == "UI_CARD") < 1:
        beats[1]["visual_kind"] = "UI_CARD"
        beats[4]["visual_kind"] = "UI_CARD"
    pc = story.get("pinned_comment", "")
    if re.search(r"\bbeat\s*\d+|\bscene\s*\d+", pc, flags=re.I):
        story["pinned_comment"] = "Shuru ke 10 second dobara dekho — clue screen pe hi tha. Kisne notice kiya?"
    return story


def render_ui_card_frames(story: dict, base_bg: Path | None, step: int, out_jpg: Path):
    S = 2
    CW, CH = W * S, H * S
    ctype = str(story.get("card_type", "chat")).lower()
    ui = story.get("ui_data", {}) or {}

    if ctype == "chat":
        im = Image.new("RGB", (CW, CH), "#0B141A")
        draw = ImageDraw.Draw(im)
        draw.text((70 * S, 60 * S), "11:47 PM", font=find_font(28 * S, mono=True), fill="#8696A0")
        draw.text((CW - 180 * S, 60 * S), str(ui.get("battery", "23%")), font=find_font(28 * S, mono=True), fill="#E9EDEF")
        draw.rectangle([0, 120 * S, CW, 270 * S], fill="#202C33")
        draw.ellipse([70 * S, 150 * S, 160 * S, 240 * S], fill="#3B4A54")
        initials = str(ui.get("contact", "P"))[:1].upper()
        draw.text((100 * S, 170 * S), initials, font=find_font(44 * S, bold=True), fill="#E9EDEF")
        draw.text((185 * S, 155 * S), str(ui.get("contact", "Papa")), font=find_font(42 * S, bold=True), fill="#E9EDEF")
        status_txt = str(ui.get("status", "typing..." if step == 1 else "last seen recently"))
        draw.text((185 * S, 210 * S), status_txt, font=find_font(28 * S), fill="#8696A0")

        msgs = ui.get("messages", [])
        if not msgs:
            msgs = [
                {"side": "out", "text": "Papa fee pahunch gayi?", "time": "9:14 PM", "tick": "single"},
                {"side": "out", "text": "Call kyu nahi lag raha?", "time": "11:02 PM", "tick": "single"},
            ]
        visible_msgs = msgs[:1] if step == 1 else msgs[:3]
        y = 350 * S
        f_msg = find_font(42 * S)
        f_tm = find_font(24 * S, mono=True)
        for m in visible_msgs:
            side = m.get("side", "out")
            text = str(m.get("text", ""))[:65]
            tm = str(m.get("time", "9:14 PM"))
            tick = "✓" if m.get("tick") == "single" else "✓✓"
            bbox = draw.textbbox((0, 0), text, font=f_msg)
            tw = min(700 * S, bbox[2] - bbox[0])
            bw = max(280 * S, tw + 90 * S)
            bh = 128 * S
            if side == "out":
                bx, fill = CW - 70 * S - bw, "#005C4B"
            else:
                bx, fill = 70 * S, "#202C33"
            draw.rounded_rectangle([bx, y, bx + bw, y + bh], radius=24 * S, fill=fill)
            draw.text((bx + 32 * S, y + 26 * S), text, font=f_msg, fill="#E9EDEF")
            draw.text((bx + bw - 165 * S, y + 84 * S), f"{tm}  {tick}", font=f_tm, fill="#AEB8BE")
            y += bh + 34 * S
        if step >= 2:
            draw.rounded_rectangle([60 * S, 1280 * S, CW - 60 * S, 1380 * S], radius=48 * S, fill="#202C33")
            draw.text((110 * S, 1310 * S), "Message", font=find_font(36 * S), fill="#8696A0")
        im = im.resize((W, H), Image.Resampling.LANCZOS)
        if step >= 2:
            cw, ch = int(W / 1.12), int(H / 1.12)
            cx, cy = (W - cw) // 2, int((H - ch) * 0.25)
            im = im.crop((cx, cy, cx + cw, cy + ch)).resize((W, H), Image.Resampling.LANCZOS)

    elif ctype == "ticket":
        im = Image.new("RGB", (CW, CH), "#101418")
        draw = ImageDraw.Draw(im)
        cx0, cy0, cx1, cy1 = 110 * S, 360 * S, 970 * S, 1260 * S
        draw.rounded_rectangle([cx0, cy0, cx1, cy1], radius=28 * S, fill="#F7F5EF")
        draw.rectangle([cx0, cy0, cx1, cy0 + 110 * S], fill="#1F4E99")
        draw.text((cx0 + 44 * S, cy0 + 32 * S), "BOARDING E-TICKET", font=find_font(38 * S, bold=True), fill="#FFFFFF")
        draw.text((cx0 + 50 * S, cy0 + 170 * S), f"{ui.get('from', 'PNBE')}  →  {ui.get('to', 'KOTA')}", font=find_font(64 * S, bold=True), fill="#1C1C1C")
        draw.line([cx0 + 44 * S, cy0 + 280 * S, cx1 - 44 * S, cy0 + 280 * S], fill="#C9C5B9", width=3 * S)
        f_lbl, f_val = find_font(28 * S), find_font(44 * S, bold=True)
        draw.rounded_rectangle([cx0 + 42 * S, cy0 + 350 * S, cx0 + 380 * S, cy0 + 430 * S], radius=12 * S, fill="#FFD54A")
        draw.text((cx0 + 50 * S, cy0 + 315 * S), "TRAVEL DATE", font=f_lbl, fill="#555555")
        draw.text((cx0 + 50 * S, cy0 + 362 * S), str(ui.get("date", "22 DEC")), font=f_val, fill="#1C1C1C")
        draw.text((cx0 + 460 * S, cy0 + 315 * S), "TRAIN / COACH", font=f_lbl, fill="#555555")
        draw.text((cx0 + 460 * S, cy0 + 362 * S), str(ui.get("coach", "B4 · 31")), font=f_val, fill="#1C1C1C")
        draw.text((cx0 + 50 * S, cy0 + 500 * S), "SERVICE", font=f_lbl, fill="#555555")
        draw.text((cx0 + 50 * S, cy0 + 548 * S), str(ui.get("train", "EXP 12948")), font=f_val, fill="#1C1C1C")
        if step >= 2:
            stamp = Image.new("RGBA", (620 * S, 180 * S), (0, 0, 0, 0))
            sd = ImageDraw.Draw(stamp)
            sd.rounded_rectangle([10 * S, 10 * S, 610 * S, 170 * S], radius=18 * S, outline="#C62828", width=12 * S)
            sd.text((54 * S, 48 * S), str(ui.get("stamp", "CANCELLED")).upper(), font=find_font(68 * S, bold=True), fill="#C62828")
            stamp = stamp.rotate(12, expand=True, resample=Image.Resampling.BICUBIC)
            im.paste(stamp, (cx0 + 110 * S, cy0 + 610 * S), stamp)
        im = im.resize((W, H), Image.Resampling.LANCZOS)

    elif ctype == "cctv":
        bg = Image.open(base_bg).convert("RGB").resize((CW, CH), Image.Resampling.LANCZOS) if (base_bg and base_bg.exists()) else Image.new("RGB", (CW, CH), "#1E2623")
        bg = ImageEnhance.Color(bg).enhance(0.22)
        im = Image.blend(bg, Image.new("RGB", (CW, CH), "#1A2B22"), 0.25)
        draw = ImageDraw.Draw(im)
        for yy in range(0, CH, 8 * S):
            draw.line([0, yy, CW, yy], fill=(0, 0, 0), width=1)
        draw.ellipse([72 * S, 248 * S, 104 * S, 280 * S], fill="#FF3B30")
        f_mono = find_font(34 * S, bold=True, mono=True)
        draw.text((120 * S, 244 * S), f"REC  {ui.get('cam', 'CAM-02')}", font=f_mono, fill="#F2F2F2")
        ts = ui.get("time_b", "02:14:52") if step >= 2 else ui.get("time_a", "02:14:08")
        draw.text((72 * S, 1340 * S), f"22-12-2026  {ts}", font=f_mono, fill="#F2F2F2")
        if step >= 2:
            draw.rectangle([280 * S, 560 * S, 800 * S, 1080 * S], outline="#FF3B30", width=6 * S)
            draw.rectangle([280 * S, 505 * S, 640 * S, 558 * S], fill="#FF3B30")
            draw.text((296 * S, 514 * S), str(ui.get("clue_label", "CHECK HERE"))[:24].upper(), font=find_font(28 * S, bold=True, mono=True), fill="#FFFFFF")
        im = im.resize((W, H), Image.Resampling.LANCZOS)

    else:
        if base_bg and base_bg.exists():
            bg = Image.open(base_bg).convert("RGB").resize((CW, CH), Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(radius=22 * S))
            im = ImageEnhance.Brightness(bg).enhance(0.42)
        else:
            im = Image.new("RGB", (CW, CH), "#12151C")
        draw = ImageDraw.Draw(im)
        draw.text((CW - 180 * S, 68 * S), str(ui.get("battery", "23%")), font=find_font(28 * S, mono=True), fill="#FFFFFF")
        clk, dt = str(ui.get("clock", "05:30")), str(ui.get("date", "Tue, 22 Dec"))
        cb = draw.textbbox((0, 0), clk, font=find_font(196 * S))
        draw.text(((CW - (cb[2] - cb[0])) // 2, 260 * S), clk, font=find_font(196 * S), fill="#FFFFFF")
        db = draw.textbbox((0, 0), dt, font=find_font(40 * S))
        draw.text(((CW - (db[2] - db[0])) // 2, 480 * S), dt, font=find_font(40 * S), fill="#D0D5DD")
        ny0 = 760 * S if step == 1 else 690 * S
        card = Image.new("RGBA", (920 * S, 230 * S), (30, 30, 30, 225))
        cd = ImageDraw.Draw(card)
        cd.rounded_rectangle([0, 0, 920 * S, 230 * S], radius=40 * S, fill=(30, 30, 30, 228))
        cd.text((48 * S, 42 * S), str(ui.get("title", "Alarm Dismissed"))[:32], font=find_font(38 * S, bold=True), fill="#FFFFFF")
        cd.text((48 * S, 112 * S), str(ui.get("body", "05:30 Alarm turned off"))[:44], font=find_font(34 * S), fill="#D0D5DD")
        if step >= 2:
            cd.rounded_rectangle([720 * S, 40 * S, 875 * S, 100 * S], radius=28 * S, fill="#C62828")
            cd.text((758 * S, 50 * S), "OFF", font=find_font(32 * S, bold=True), fill="#FFFFFF")
        im.paste(card, (80 * S, ny0), card)
        im = im.resize((W, H), Image.Resampling.LANCZOS)

    im.save(out_jpg, "JPEG", quality=93)


def ffprobe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            text=True,
        ).strip()
    )


def synth_full_voice(story: dict) -> tuple[Path, list[tuple[float, float]], float]:
    beats = story["beats"]
    gender = str(story.get("narrator_gender", "female")).lower()
    voice_name = "Kore" if gender == "female" else "Charon"
    full_script = "\n\n".join(b["hindi_line"].strip() for b in beats)
    total_words = sum(len(b["hindi_line"].split()) for b in beats)
    max_sane = max(25.0, total_words * 0.90 + 12.0)

    raw_full = WORKDIR / "voice_one_call.raw.wav"
    clean_full = WORKDIR / "voice_one_call.wav"
    ok = False

    for model in TTS_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"role": "user", "parts": [{"text": full_script}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}},
            },
        }
        for attempt in range(1, 3):
            try:
                r = requests.post(url, json=payload, timeout=120)
                if r.status_code == 429:
                    print(f"[warn] 1-call TTS {model} 429, sleeping 10s...")
                    time.sleep(10)
                    continue
                if r.status_code != 200:
                    print(f"[warn] 1-call TTS {model} HTTP {r.status_code}: {r.text[:160]}")
                    break
                data = r.json()
                parts = data["candidates"][0]["content"]["parts"]
                inline = next((p["inlineData"] for p in parts if "inlineData" in p), None)
                if not inline:
                    break
                pcm = base64.b64decode(inline["data"])
                with wave.open(str(raw_full), "wb") as wf:
                    wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(24000)
                    wf.writeframes(pcm)
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-i", str(raw_full),
                        "-af", "silenceremove=start_periods=1:start_duration=0.04:start_threshold=-40dB,"
                               "areverse,silenceremove=start_periods=1:start_duration=0.04:start_threshold=-40dB,areverse,"
                               "aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo",
                        str(clean_full),
                    ],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                dur = ffprobe_duration(clean_full)
                if 10.0 <= dur <= max_sane:
                    print(f"[ok] 1-CALL Gemini TTS via {model}/{voice_name} ({dur:.2f}s for {total_words}w)")
                    ok = True
                    break
            except Exception as e:
                print(f"[warn] 1-call TTS err: {e}")
                time.sleep(3)
        if ok:
            break

    if not ok:
        print("[fallback] Using 1-call edge-tts")
        import edge_tts
        mp3 = WORKDIR / "voice_one_call.mp3"
        v = "hi-IN-SwaraNeural" if gender == "female" else "hi-IN-MadhurNeural"
        async def _run():
            await edge_tts.Communicate(full_script.replace("\n\n", ". ... "), voice=v, rate="+3%").save(str(mp3))
        asyncio.run(_run())
        subprocess.run(["ffmpeg", "-y", "-i", str(mp3), "-ar", "48000", "-ac", "2", str(clean_full)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    total_dur = ffprobe_duration(clean_full)
    weights = [max(1, len(b["hinglish_sub"])) for b in beats]
    tot_w = sum(weights)
    spans, cur = [], 0.0
    for i, cw in enumerate(weights):
        nxt = total_dur if i == len(beats) - 1 else cur + total_dur * (cw / tot_w)
        spans.append((cur, nxt))
        cur = nxt
    return clean_full, spans, total_dur


def generate_anime_image(prompt_desc: str, char_bible: str, seed: int, out_jpg: Path, idx: int):
    full_prompt = (
        f"{prompt_desc[:190]}. Character if visible: {char_bible}. "
        f"Modern theatrical 2D Japanese anime drama still, Erased and Makoto Shinkai moody lighting, "
        f"realistic Indian urban night colors, crisp cel-shading, no text, no subtitles, no watermarks, "
        f"no hearts, no sparkles, no glowing particles, no romance effects"
    )
    encoded = urllib.parse.quote(full_prompt[:460], safe="")
    headers = {"Authorization": f"Bearer {POLLINATIONS_API_KEY}"} if POLLINATIONS_API_KEY else {}
    for model in ["flux", "zimage", "klein"]:
        for attempt in range(1, 4):
            url = f"https://gen.pollinations.ai/image/{encoded}?model={model}&width={IMG_W}&height={IMG_H}&nologo=true&seed={seed + idx * 13 + attempt}"
            try:
                r = requests.get(url, headers=headers, timeout=90)
                if r.status_code == 200 and len(r.content) > 12000:
                    raw = WORKDIR / f"anime_{idx:02d}.raw"
                    raw.write_bytes(r.content)
                    Image.open(raw).convert("RGB").resize((W, H), Image.Resampling.LANCZOS).save(out_jpg, "JPEG", quality=92)
                    print(f"[ok] Anime frame {idx} via {model}")
                    return
                print(f"[warn] img {idx} {model} HTTP {r.status_code}")
            except Exception as e:
                print(f"[warn] img {idx} {model} err: {e}")
            time.sleep(attempt * 3)
    Image.new("RGB", (W, H), (18, 22, 32)).save(out_jpg, "JPEG")


def fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h, m, s = int(sec // 3600), int((sec % 3600) // 60), int(sec % 60)
    cs = int(round((sec - math.floor(sec)) * 100))
    if cs >= 100:
        s += 1; cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass_subtitles(story: dict, spans: list[tuple[float, float]], ass_path: Path):
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,DejaVu Sans,54,&H001CD2FF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,1.2,0,1,4.5,2,8,70,70,245,1
Style: Body,DejaVu Sans,60,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0.4,0,1,4.5,2,2,80,140,440,1
Style: Twist,DejaVu Sans,66,&H001CD2FF,&H000000FF,&H00000000,&H90000000,1,0,0,0,100,100,0.8,0,1,5,2,2,80,140,440,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    top_hook = story.get("top_hook", "").strip().upper()
    if top_hook:
        lines.append(f"Dialogue: 1,0:00:00.00,{fmt_ass_time(min(3.4, spans[0][1]))},Hook,,0,0,0,,{top_hook}")
    for i, beat in enumerate(story["beats"]):
        s, e = spans[i]
        words = beat["hinglish_sub"].split()
        if not words:
            continue
        chunks = [" ".join(words[k : k + 3]) for k in range(0, len(words), 3)]
        tot_c = sum(len(c) for c in chunks) or 1
        cur = s
        style = "Twist" if (i + 1) == 7 else "Body"
        for idx_c, chunk in enumerate(chunks):
            nxt = e if idx_c == len(chunks) - 1 else cur + (e - s) * (len(chunk) / tot_c)
            lines.append(f"Dialogue: 0,{fmt_ass_time(cur)},{fmt_ass_time(nxt)},{style},,0,0,0,,{chunk}")
            cur = nxt
    ass_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_motion_clip(img_path: Path, dur: float, mode: str, out_mp4: Path):
    frames = max(10, int(round(dur * FPS)))
    if mode == "twist":
        zp = f"scale=2160:-1,zoompan=z='min(1.22,1.04+0.18*(on/{frames}))':x='iw/2-(iw/zoom/2)+if(lt(on,14),sin(on*2)*12,0)':y='ih/2-(ih/zoom/2)+if(lt(on,14),cos(on*2.3)*8,0)':d={frames}:s={W}x{H}:fps={FPS}"
    elif mode == "out":
        zp = f"scale=2160:-1,zoompan=z='1.13-0.11*(on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}"
    elif mode == "ui":
        zp = f"scale={W}:{H}"
    else:
        zp = f"scale=2160:-1,zoompan=z='1.0+0.13*(on/{frames})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}"
    subprocess.run(
        ["ffmpeg", "-y", "-loop", "1", "-i", str(img_path), "-vf", f"{zp},vignette=PI/5,format=yuv420p", "-t", f"{dur:.3f}", "-r", str(FPS), "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-an", str(out_mp4)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def render_video(story: dict) -> tuple[Path, Path, float]:
    seed = random.randint(10000, 999999)
    voice_wav, spans, total_dur = synth_full_voice(story)
    char_bible = story.get("character_bible", "19yo Indian student, dark brown eyes, hoodie")
    ui_step, first_anime_jpg, clips = 1, None, []

    for i, beat in enumerate(story["beats"], start=1):
        beat_dur = max(1.2, spans[i - 1][1] - spans[i - 1][0])
        if beat.get("visual_kind", "ANIME").upper() == "UI_CARD":
            card_a = WORKDIR / f"ui_{i:02d}_a.jpg"
            render_ui_card_frames(story, first_anime_jpg, ui_step, card_a)
            ui_step += 1
            clip_p = WORKDIR / f"clip_{i:02d}.mp4"
            make_motion_clip(card_a, beat_dur, "ui", clip_p)
            clips.append(clip_p)
        else:
            jpg = WORKDIR / f"anime_{i:02d}.jpg"
            generate_anime_image(beat.get("visual_prompt", "Indian hostel night"), char_bible, seed, jpg, i)
            if first_anime_jpg is None:
                first_anime_jpg = jpg
            clip_p = WORKDIR / f"clip_{i:02d}.mp4"
            make_motion_clip(jpg, beat_dur, "twist" if i == 7 else ("out" if i % 2 == 0 else "in"), clip_p)
            clips.append(clip_p)

    vlist = WORKDIR / "vlist.txt"
    vlist.write_text("\n".join(f"file '{c.resolve()}'" for c in clips), encoding="utf-8")
    raw_v = WORKDIR / "raw_v.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(vlist), "-c", "copy", str(raw_v)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    twist_t = spans[6][0] if len(spans) >= 7 else total_dur * 0.78
    drop_s = max(0.0, twist_t - 0.30)
    mix_wav = WORKDIR / "final_audio.wav"
    fc = (
        f"aevalsrc='0.11*sin(2*PI*52*t)+0.06*sin(2*PI*78*t)':s=48000:d={total_dur:.3f},"
        f"lowpass=f=140,volume='if(between(t,{drop_s:.3f},{twist_t:.3f}),0,0.45)':eval=frame[dr];"
        f"aevalsrc='0.65*sin(2*PI*46*t)*exp(-3.6*t)':s=48000:d=1.2,"
        f"lowpass=f=110,adelay={int(round(twist_t*1000))}|{int(round(twist_t*1000))},"
        f"apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f}[bm];"
        f"[dr][bm]amix=inputs=2:normalize=0,aformat=channel_layouts=stereo[bg];"
        f"[0:a]loudnorm=I=-15:TP=-1.5:LRA=9,asplit=2[vs][vm];"
        f"[bg][vs]sidechaincompress=threshold=0.04:ratio=5:attack=15:release=220[bgd];"
        f"[vm][bgd]amix=inputs=2:normalize=0,afade=t=out:st={max(0.0,total_dur-0.10):.3f}:d=0.09,alimiter=limit=0.95[outa]"
    )
    subprocess.run(["ffmpeg", "-y", "-i", str(voice_wav), "-filter_complex", fc, "-map", "[outa]", "-ar", "48000", "-ac", "2", str(mix_wav)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    ass_p = WORKDIR / "subs.ass"
    build_ass_subtitles(story, spans, ass_p)

    final_mp4 = WORKDIR / "kahaani_loop_v6.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(raw_v), "-i", str(mix_wav), "-vf", f"ass={ass_p}", "-map", "0:v:0", "-map", "1:a:0", "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(final_mp4)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    cover_jpg = WORKDIR / "cover.jpg"
    src_cover = first_anime_jpg if first_anime_jpg and first_anime_jpg.exists() else (WORKDIR / "ui_02_a.jpg")
    im = Image.open(src_cover).convert("RGB") if src_cover.exists() else Image.new("RGB", (W, H), (20, 24, 34))
    draw = ImageDraw.Draw(im)
    font = find_font(66, bold=True)
    txt = story.get("top_hook", story["title"]).upper()
    bb = draw.textbbox((0, 0), txt, font=font)
    tx, ty = max(40, (W - (bb[2] - bb[0])) // 2), 310
    for ox in (-4, 0, 4):
        for oy in (-4, 0, 4):
            draw.text((tx + ox, ty + oy), txt, font=font, fill=(0, 0, 0))
    draw.text((tx, ty), txt, font=font, fill=(255, 220, 60))
    im.save(cover_jpg, "JPEG", quality=92)
    return final_mp4, cover_jpg, total_dur


def _tg_post(url, data, file_tuple=None, timeout=180):
    for attempt in range(1, 5):
        try:
            if file_tuple:
                field, fpath = file_tuple
                with open(fpath, "rb") as f:
                    r = requests.post(url, data=data, files={field: f}, timeout=timeout)
            else:
                r = requests.post(url, data=data, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:
            print(f"[warn] Telegram try {attempt} err: {e}")
            if attempt == 4:
                raise
            time.sleep(attempt * 5)


def send_telegram(mp4_path: Path, cover_path: Path, story: dict, dur: float):
    base = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
    _tg_post(f"{base}/sendVideo", {"chat_id": TELEGRAM_CHAT_ID, "caption": f"🎬 {story['title']} ({dur:.1f}s) | Card: {story.get('card_type')}", "supports_streaming": "true"}, ("video", mp4_path), 180)
    _tg_post(f"{base}/sendPhoto", {"chat_id": TELEGRAM_CHAT_ID, "caption": "🖼️ IG Cover Frame"}, ("photo", cover_path), 60)
    b1, b8 = story["beats"][0]["hinglish_sub"], story["beats"][7]["hinglish_sub"]
    clues = "\n".join(f"• {c}" for c in story.get("clues", []))
    kit = (
        f"🔁 [KAHAANI LOOP v6 — COPY-PASTE KIT]\n\n"
        f"🔄 Loop QA:\n• End -> {b8}\n• 0:00 -> {b1}\n\n"
        f"🕵️ Clues:\n{clues}\n\n"
        f"📋 INSTAGRAM CAPTION:\n{story['caption']}\n\n"
        f"📌 PINNED COMMENT (30s baad pin kar):\n{story['pinned_comment']}"
    )
    _tg_post(f"{base}/sendMessage", {"chat_id": TELEGRAM_CHAT_ID, "text": kit}, timeout=30)
    print("[ok] Sent Video + Cover + Kit to Telegram")


def main():
    print(f"=== Kahaani Loop v6 | {NOW_IST.strftime('%Y-%m-%d %H:%M IST')} ===")
    story = build_story()
    mp4, cover, dur = render_video(story)
    send_telegram(mp4, cover, story, dur)
    hist = load_json(HISTORY_FILE, [])
    hist.append({"date": NOW_IST.strftime("%Y-%m-%d"), "title": story["title"], "setting": story.get("setting", ""), "card_type": story.get("card_type", "")})
    save_json(HISTORY_FILE, hist[-60:])
    print(f"[DONE] {story['title']} ({dur:.1f}s)")


if __name__ == "__main__":
    main()
