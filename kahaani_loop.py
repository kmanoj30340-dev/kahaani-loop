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
from PIL import Image, ImageDraw, ImageFont

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"].strip()
POLLINATIONS_API_KEY = os.environ.get("POLLINATIONS_API_KEY", "").strip()
TELEGRAM_BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"].strip()

WORKDIR = Path("work")
WORKDIR.mkdir(exist_ok=True)
HISTORY_FILE = Path("history.json")
SERIES_FILE = Path("series_state.json")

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
WEEKDAY = NOW_IST.weekday()


def load_json(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default


def save_json(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def gemini_json(prompt: str, temperature: float = 0.85) -> dict:
    last_err = None
    for attempt in range(1, 4):
        for model in TEXT_MODELS:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent?key={GEMINI_API_KEY}"
            )
            payload = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "responseMimeType": "application/json",
                },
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
        time.sleep(attempt * 5)
    raise RuntimeError(f"All Gemini text models failed: {last_err}")


def determine_mode():
    series = load_json(SERIES_FILE, {"active": False})
    if WEEKDAY == 5:
        return "weekend_part1", None
    if WEEKDAY == 6 and series.get("active"):
        return "weekend_part2", series
    return "standalone", None


def first_words(text: str, n: int = 3) -> list[str]:
    return re.sub(r"[^\w\s]", "", text.lower()).split()[:n]


def validate_story(story: dict) -> list[str]:
    errs = []
    beats = story.get("beats", [])
    if len(beats) != 8:
        errs.append(f"Expected 8 beats, got {len(beats)}")
        return errs

    total_words = sum(len(b.get("hinglish_sub", "").split()) for b in beats)
    if total_words < 50 or total_words > 98:
        errs.append(f"Word count out of 30-35s range: {total_words} words")

    obj_count = sum(1 for b in beats if str(b.get("shot_type", "")).upper() == "OBJECT")
    if obj_count < 3:
        errs.append(f"Need >=3 OBJECT shots, got {obj_count}")

    b1_w = first_words(beats[0].get("hinglish_sub", ""), 3)
    b8_w = first_words(beats[7].get("hinglish_sub", ""), 3)
    if b1_w and b1_w == b8_w:
        errs.append("Beat 8 repeats Beat 1 opening words")

    banned = ["laash", "bhoot", "pret", "chudail", "haunted", "corpse", "ghost"]
    full_txt = " ".join(b.get("hinglish_sub", "").lower() for b in beats)
    for bw in banned:
        if bw in full_txt:
            errs.append(f"Banned cliche detected: {bw}")

    return errs


def build_story() -> dict:
    history = load_json(HISTORY_FILE, [])
    recent_30 = [
        f"{h.get('setting', h.get('location', ''))} | {h.get('twist_type', h.get('title', ''))}"
        for h in history[-30:]
    ]
    mode, series = determine_mode()

    mode_note = (
        "Standalone 30-34s self-contained psychological loop."
        if mode == "standalone"
        else (
            "WEEKEND PART 1 of 2: Complete mini-loop that hooks into tomorrow's Part 2."
            if mode == "weekend_part1"
            else f"WEEKEND PART 2 of 2 concluding: {json.dumps(series, ensure_ascii=False)}. Must loop smoothly back to Part 1's opening."
        )
    )

    master_prompt = f"""You are a master Hinglish psychological micro-thriller writer for @kahaaniloop (2D anime Reels, Indian Gen Z).
Mode: {mode_note}

Write ONE original 30-34s story in exactly 8 beats (~3.5-4s each), 65 to 85 spoken words TOTAL.

CORE RULES (NON-NEGOTIABLE):
1. Beat 1: A startling, specific, relatable claim at 0:00 (e.g., "Aap galat seat pe so rahe ho." / "Koi roz raat meri Maggi kha raha hai." / "Do saal se wo har message padhta hai, reply nahi karta."). ZERO setup, weather, rain, or greetings.
2. Setting: Everyday Indian life (3AC train, Delhi PG, Rajiv Chowk metro, Kota hostel, exam night, WhatsApp chat, college library, late-night cab, office shift). STRICTLY ZERO ghosts, corpses, gore, blood, self-harm, or haunted places.
3. Plant 2 concrete, visible, fair-play clues between Beats 2-6.
4. Beat 7: ONE sharp, logical, mind-bending reveal that completely flips what Beat 1 meant (makes viewers DM friends "bhai end dekh!" and re-watch from 0:00). No dreams or supernatural excuses.
5. Beat 8: End mid-sentence on a dangling Hindi connector that flows grammatically INTO Beat 1 WITHOUT repeating Beat 1's opening words!
6. FLAWLESS SPOKEN HINDI & SPELLING:
   - Write `hindi_line` in 100% grammatically accurate Devanagari Hindi (check gender agreement like "मेरे फोन की", correct numbers "सातवीं" not "साठवीं", "कान" not "कण", "आकर" not "आकार") for crystal-clear TTS.
   - Write `hinglish_sub` as exact matching natural spoken Roman Hinglish (short punchy lines, zero bookish words, zero vague filler like "kuch ajeeb kaha").
7. VISUAL DISCIPLINE:
   - Each beat has `shot_type`: `"OBJECT"` (pure object/environment close-up, ZERO character face) or `"CHARACTER"`.
   - At least 3 beats MUST be `"OBJECT"` (including the 2 clues and/or Beat 7 reveal object).
   - Never two consecutive face close-ups. Vary angles: wide shot, over-the-shoulder, side profile, silhouette, top-down.
   - `character_bible`: Lock 1 exact eye color (dark brown eyes), hair, and outfit in <=16 words.
   - Every `visual_prompt` <=200 chars, concrete visuals only, zero text/letters on screens, single phone max, never phone near mouth.
8. `narrator_gender`: `"male"` or `"female"` matching the protagonist's Hindi verb endings.
9. `top_hook`: 3-5 punchy Roman Hinglish words (max 26 chars) for 0:00-0:03.5 top banner.
10. `caption`: 1-line curiosity hook (<=105 chars) + newline + 4 niche hashtags (MAX 4).
11. `pinned_comment`: 1 short natural Hinglish clue-debate question. NEVER mention "Beat" or "scene number".
12. Do NOT reuse settings or twist types from these recent episodes: {recent_30}

Draft 3 ideas silently; pick the single sharpest, most surprising, fair-play one.

Return ONLY valid JSON:
{{
  "title": "Short Hinglish title",
  "setting": "Specific Indian setting",
  "twist_type": "Short 3-5 word twist category",
  "mode": "{mode}",
  "narrator_gender": "male",
  "top_hook": "GALAT SEAT PE KAUN?",
  "character_bible": "20yo Indian college girl, messy dark ponytail, dark brown eyes, olive hoodie",
  "clues": ["Visible clue 1", "Visible clue 2"],
  "loop_sentence": "Beat 8 ending + Beat 1 opening read as one sentence",
  "caption": "Hook line\\n\\n#KahaaniLoop #AnimeThriller #HindiStories #PlotTwist",
  "pinned_comment": "Natural Hinglish clue debate question",
  "beats": [
    {{
      "id": 1,
      "shot_type": "CHARACTER",
      "hindi_line": "Pure Devanagari Hindi (8-11 words)",
      "hinglish_sub": "Exact matching Roman Hinglish",
      "visual_prompt": "Concrete 2D anime shot description <=200 chars"
    }}
  ]
}}"""

    for attempt in range(1, 4):
        draft = gemini_json(master_prompt, temperature=0.88)
        critic_prompt = f"""You are a ruthless Kahaani Loop script & visual QA editor. Audit and polish this JSON:
{json.dumps(draft, ensure_ascii=False)}

FIX ALL ISSUES:
1. LOOP CHECK: Beat 8 + Beat 1 MUST read as ONE smooth grammatical Hindi sentence with ZERO repeated opening words.
2. CLICHE CHECK: Zero ghosts, corpses, blood, or vague lines ("kuch ajeeb kaha"). Twist must be 100% logical and flip Beat 1's meaning.
3. HINDI SPELLING & GENDER: Verify Devanagari `hindi_line` matches `narrator_gender` and has zero typos ("सातवीं", "कान", "आकर", "मेरे फोन की"). `hinglish_sub` must match word-for-word.
4. VISUALS: >=3 beats have `shot_type: "OBJECT"`. Every `visual_prompt` literally matches what `hinglish_sub` describes. Keep <=200 chars, zero readable text on screens.
5. PINNED COMMENT: Zero mention of "Beat" or "scene".
6. TOTAL WORDS: Keep 65-85 words across 8 beats for tight 30-35s pacing.

Return ONLY the corrected JSON with the exact same schema."""

        story = gemini_json(critic_prompt, temperature=0.4)
        errs = validate_story(story)
        if not errs:
            pc = story.get("pinned_comment", "")
            if re.search(r"\bbeat\s*\d+|\bscene\s*\d+", pc, flags=re.I):
                story["pinned_comment"] = "Shuru ke 10 second dobara dekho — dono clues wahi the. Kisne pehli baar mein pakde?"
            print(f"[ok] Story passed all validators on try {attempt}: {story['title']}")
            return story
        print(f"[warn] Story try {attempt} failed validation: {errs}")

    raise RuntimeError(f"Story failed validation after 3 tries: {errs}")


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def trim_silence_wav(src: Path, dst: Path):
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-af",
            "silenceremove=start_periods=1:start_duration=0.04:start_threshold=-42dB,"
            "areverse,silenceremove=start_periods=1:start_duration=0.04:start_threshold=-42dB,areverse,"
            "aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo",
            str(dst),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def gemini_tts_line(hindi_text: str, voice_name: str, out_wav: Path) -> bool:
    clean_text = hindi_text.strip()
    word_count = max(1, len(clean_text.split()))
    max_sane_sec = max(4.5, word_count * 0.85 + 2.5)

    for model in TTS_MODELS:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={GEMINI_API_KEY}"
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": clean_text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice_name}}
                },
            },
        }
        for attempt in range(1, 3):
            try:
                r = requests.post(url, json=payload, timeout=75)
                if r.status_code == 429:
                    print(f"[warn] TTS {model} 429 rate-limit, waiting 10s...")
                    time.sleep(10)
                    continue
                if r.status_code != 200:
                    print(f"[warn] TTS {model} HTTP {r.status_code}: {r.text[:160]}")
                    break
                data = r.json()
                parts = data["candidates"][0]["content"]["parts"]
                inline = next((p["inlineData"] for p in parts if "inlineData" in p), None)
                if not inline:
                    break
                pcm = base64.b64decode(inline["data"])
                raw_wav = out_wav.with_suffix(".raw.wav")
                with wave.open(str(raw_wav), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(pcm)
                trim_silence_wav(raw_wav, out_wav)
                dur = ffprobe_duration(out_wav)
                if 0.8 <= dur <= max_sane_sec:
                    print(f"[ok] Gemini TTS {model}/{voice_name} ({dur:.2f}s for {word_count}w)")
                    time.sleep(4.0)
                    return True
                print(f"[warn] TTS sanity reject: {dur:.2f}s > {max_sane_sec:.2f}s")
            except Exception as e:
                print(f"[warn] TTS {model} err: {e}")
                time.sleep(4)
    return False


async def _edge_tts_async(text: str, gender: str, mp3_path: Path):
    import edge_tts

    voice = "hi-IN-SwaraNeural" if gender == "female" else "hi-IN-MadhurNeural"
    comm = edge_tts.Communicate(text, voice=voice, rate="+2%", pitch="-2Hz")
    await comm.save(str(mp3_path))


def synth_beat_audio(beat: dict, gender: str, idx: int) -> tuple[Path, float]:
    out_wav = WORKDIR / f"beat_{idx:02d}.wav"
    text = beat["hindi_line"].strip()
    voice_name = "Kore" if gender == "female" else "Charon"

    if not gemini_tts_line(text, voice_name, out_wav):
        print(f"[fallback] Beat {idx} using edge-tts ({gender})")
        mp3 = WORKDIR / f"beat_{idx:02d}.mp3"
        asyncio.run(_edge_tts_async(text, gender, mp3))
        trim_silence_wav(mp3, out_wav)

    return out_wav, ffprobe_duration(out_wav)


def generate_scene_image(beat: dict, char_bible: str, episode_seed: int, out_jpg: Path, idx: int):
    shot_type = beat.get("shot_type", "CHARACTER").upper()
    scene_desc = beat.get("visual_prompt", "").strip()[:210]

    style_core = (
        "modern theatrical 2D Japanese anime psychological drama still, "
        "Makoto Shinkai and Erased lighting, crisp cel-shading, moody realistic Indian urban night colors, "
        "cinematic framing, no text, no subtitles, no watermarks, "
        "no hearts, no sparkles, no glowing particles, no romance effects"
    )

    if shot_type == "OBJECT":
        full_prompt = (
            f"{scene_desc}. Detailed atmospheric close-up or environment shot, no character portrait face. "
            f"{style_core}"
        )
    else:
        full_prompt = (
            f"{scene_desc}. Character: {char_bible}. "
            f"Clean human anatomy, single device max if shown, never covering face. {style_core}"
        )

    encoded = urllib.parse.quote(full_prompt[:460], safe="")
    headers = {"Authorization": f"Bearer {POLLINATIONS_API_KEY}"} if POLLINATIONS_API_KEY else {}

    for model in ["flux", "zimage", "klein"]:
        for attempt in range(1, 4):
            seed = episode_seed + idx * 17 + attempt
            url = (
                f"https://gen.pollinations.ai/image/{encoded}"
                f"?model={model}&width={IMG_W}&height={IMG_H}&nologo=true&seed={seed}"
            )
            try:
                r = requests.get(url, headers=headers, timeout=90)
                if r.status_code == 200 and len(r.content) > 12000:
                    raw = WORKDIR / f"scene_{idx:02d}.raw"
                    raw.write_bytes(r.content)
                    im = Image.open(raw).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
                    im.save(out_jpg, "JPEG", quality=93)
                    print(f"[ok] Image {idx} ({shot_type}) via {model}")
                    return
                print(f"[warn] img {idx} {model} try {attempt}: HTTP {r.status_code}")
            except Exception as e:
                print(f"[warn] img {idx} {model} try {attempt} err: {e}")
            time.sleep(attempt * 3)

    raise RuntimeError(f"Failed to generate image for beat {idx}")


def fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - math.floor(sec)) * 100))
    if cs >= 100:
        s += 1
        cs = 0
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass_subtitles(story: dict, timeline: list[dict], ass_path: Path):
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Hook,DejaVu Sans,52,&H001CD2FF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,1.2,0,1,4,2,8,80,80,255,1
Style: Body,DejaVu Sans,60,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0.5,0,1,4.5,2,2,90,150,515,1
Style: Twist,DejaVu Sans,66,&H001CD2FF,&H000000FF,&H00000000,&H90000000,1,0,0,0,100,100,0.8,0,1,5,2,2,90,150,515,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]

    top_hook = story.get("top_hook", "").strip().upper()
    if top_hook:
        hook_end = min(3.6, timeline[0]["end"])
        lines.append(
            f"Dialogue: 1,0:00:00.00,{fmt_ass_time(hook_end)},Hook,,0,0,0,,{{\\fad(100,220)}}{top_hook}"
        )

    for item in timeline:
        words = item["hinglish_sub"].split()
        if not words:
            continue
        chunks = [" ".join(words[i : i + 3]) for i in range(0, len(words), 3)]
        span = max(0.35, item["speak_end"] - item["speak_start"])
        total_chars = sum(len(c) for c in chunks) or 1
        cur = item["speak_start"]
        style = "Twist" if item["id"] == 7 else "Body"
        for idx_c, chunk in enumerate(chunks):
            c_dur = span * (len(chunk) / total_chars)
            nxt = item["speak_end"] if idx_c == len(chunks) - 1 else cur + c_dur
            lines.append(
                f"Dialogue: 0,{fmt_ass_time(cur)},{fmt_ass_time(nxt)},{style},,0,0,0,,{{\\fad(45,45)}}{chunk}"
            )
            cur = nxt

    ass_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_beat_clip(img_path: Path, dur: float, beat_id: int, out_mp4: Path):
    frames = max(12, int(round(dur * FPS)))
    if beat_id == 7:
        zp = (
            f"scale=2160:-1,"
            f"zoompan=z='min(1.22,1.03+0.19*(on/{frames}))':"
            f"x='iw/2-(iw/zoom/2)+if(lt(on,15),sin(on*1.9)*12,0)':"
            f"y='ih/2-(ih/zoom/2)+if(lt(on,15),cos(on*2.3)*8,0)':"
            f"d={frames}:s={W}x{H}:fps={FPS}"
        )
    elif beat_id % 3 == 1:
        zp = (
            f"scale=2160:-1,"
            f"zoompan=z='1.0+0.15*(on/{frames})':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={W}x{H}:fps={FPS}"
        )
    elif beat_id % 3 == 2:
        zp = (
            f"scale=2160:-1,"
            f"zoompan=z='1.15-0.13*(on/{frames})':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={W}x{H}:fps={FPS}"
        )
    else:
        zp = (
            f"scale=2160:-1,"
            f"zoompan=z='1.13':"
            f"x='(iw-iw/zoom)*0.22+(iw-iw/zoom)*0.56*(on/{frames})':"
            f"y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={W}x{H}:fps={FPS}"
        )

    vf = f"{zp},vignette=PI/4.8,noise=alls=4:allf=u,format=yuv420p"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(img_path),
            "-vf",
            vf,
            "-t",
            f"{dur:.3f}",
            "-r",
            str(FPS),
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "21",
            "-an",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def render_video(story: dict) -> tuple[Path, Path, float]:
    episode_seed = random.randint(10000, 999999)
    char_bible = story["character_bible"]
    gender = str(story.get("narrator_gender", "male")).lower()

    timeline = []
    voice_clips = []
    video_clips = []
    cur_t = 0.0
    silence_drop_start = 0.0
    twist_hit_time = 0.0

    for i, beat in enumerate(story["beats"], start=1):
        img_path = WORKDIR / f"scene_{i:02d}.jpg"
        generate_scene_image(beat, char_bible, episode_seed, img_path, i)
        wav_path, speech_dur = synth_beat_audio(beat, gender, i)

        pre_pad = 0.30 if i == 7 else 0.05
        post_pad = 0.06 if i == 8 else 0.11
        clip_dur = pre_pad + speech_dur + post_pad

        if i == 7:
            silence_drop_start = cur_t
            twist_hit_time = cur_t + pre_pad

        padded_wav = WORKDIR / f"beat_pad_{i:02d}.wav"
        delay_ms = int(round(pre_pad * 1000))
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(wav_path),
                "-af",
                f"adelay={delay_ms}|{delay_ms},apad=whole_dur={clip_dur:.3f}",
                "-t",
                f"{clip_dur:.3f}",
                "-ar",
                "48000",
                "-ac",
                "2",
                str(padded_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        voice_clips.append(padded_wav)

        clip_mp4 = WORKDIR / f"clip_{i:02d}.mp4"
        render_beat_clip(img_path, clip_dur, i, clip_mp4)
        video_clips.append(clip_mp4)

        timeline.append(
            {
                "id": i,
                "start": cur_t,
                "end": cur_t + clip_dur,
                "speak_start": cur_t + pre_pad,
                "speak_end": cur_t + pre_pad + speech_dur,
                "hinglish_sub": beat["hinglish_sub"],
            }
        )
        cur_t += clip_dur

    total_dur = cur_t

    vlist = WORKDIR / "vlist.txt"
    vlist.write_text("\n".join(f"file '{c.resolve()}'" for c in video_clips), encoding="utf-8")
    raw_video = WORKDIR / "raw_video.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(vlist), "-c", "copy", str(raw_video)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    alist = WORKDIR / "alist.txt"
    alist.write_text("\n".join(f"file '{c.resolve()}'" for c in voice_clips), encoding="utf-8")
    voice_track = WORKDIR / "voice_full.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(alist), "-c", "copy", str(voice_track)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    bed_wav = WORKDIR / "bed.wav"
    s0 = max(0.0, silence_drop_start)
    s1 = max(s0 + 0.05, twist_hit_time)
    fade_out_start = max(0.0, total_dur - 0.12)

    filter_complex = (
        f"aevalsrc='0.12*sin(2*PI*52*t)+0.07*sin(2*PI*78*t)':s=48000:d={total_dur:.3f},"
        f"lowpass=f=145[drone];"
        f"aevalsrc='0.18*sin(2*PI*56*t)*(exp(-18*mod(t,0.92))+0.50*exp(-18*mod(t+0.70,0.92)))':s=48000:d={total_dur:.3f},"
        f"lowpass=f=125[hb];"
        f"[drone][hb]amix=inputs=2:normalize=0,"
        f"volume='if(between(t,{s0:.3f},{s1:.3f}),0,0.38)':eval=frame[bed_main];"
        f"aevalsrc='0.65*sin(2*PI*46*t)*exp(-3.6*t)':s=48000:d=1.3,"
        f"lowpass=f=110,adelay={int(round(s1*1000))}|{int(round(s1*1000))},"
        f"apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f}[boom];"
        f"[bed_main][boom]amix=inputs=2:normalize=0,aformat=channel_layouts=stereo[bg];"
        f"[0:a]loudnorm=I=-15:TP=-1.5:LRA=9,asplit=2[v_sc][v_mix];"
        f"[bg][v_sc]sidechaincompress=threshold=0.04:ratio=5:attack=15:release=200[bg_duck];"
        f"[v_mix][bg_duck]amix=inputs=2:normalize=0,"
        f"afade=t=in:st=0:d=0.04,afade=t=out:st={fade_out_start:.3f}:d=0.10,"
        f"alimiter=limit=0.95[outa]"
    )

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(voice_track),
            "-filter_complex",
            filter_complex,
            "-map",
            "[outa]",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(bed_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    ass_path = WORKDIR / "subs.ass"
    build_ass_subtitles(story, timeline, ass_path)

    final_mp4 = WORKDIR / "kahaani_loop_final.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(raw_video),
            "-i",
            str(bed_wav),
            "-vf",
            f"ass={ass_path}",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "21",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(final_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cover_jpg = WORKDIR / "cover.jpg"
    im = Image.open(WORKDIR / "scene_01.jpg").convert("RGB")
    draw = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 68)
    except Exception:
        font = ImageFont.load_default()
    title_txt = story.get("top_hook", story["title"]).upper()
    bbox = draw.textbbox((0, 0), title_txt, font=font)
    tw = bbox[2] - bbox[0]
    tx = max(40, (W - tw) // 2)
    ty = 310
    for ox in (-4, 0, 4):
        for oy in (-4, 0, 4):
            draw.text((tx + ox, ty + oy), title_txt, font=font, fill=(0, 0, 0))
    draw.text((tx, ty), title_txt, font=font, fill=(255, 220, 60))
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
    _tg_post(
        f"{base}/sendVideo",
        {
            "chat_id": TELEGRAM_CHAT_ID,
            "caption": f"🎬 {story['title']} ({dur:.1f}s) | {story['mode']}",
            "supports_streaming": "true",
        },
        ("video", mp4_path),
        timeout=180,
    )
    _tg_post(
        f"{base}/sendPhoto",
        {"chat_id": TELEGRAM_CHAT_ID, "caption": "🖼️ IG Cover Frame"},
        ("photo", cover_path),
        timeout=60,
    )
    b1 = story["beats"][0]["hinglish_sub"]
    b8 = story["beats"][7]["hinglish_sub"]
    clues = "\n".join(f"• {c}" for c in story.get("clues", []))
    kit = (
        f"🔁 [KAHAANI LOOP v5 — COPY-PASTE KIT]\n\n"
        f"🔄 Loop QA:\n• End -> {b8}\n• 0:00 -> {b1}\n\n"
        f"🕵️ Hidden Clues:\n{clues}\n\n"
        f"📋 INSTAGRAM CAPTION:\n{story['caption']}\n\n"
        f"📌 PINNED COMMENT (30s baad pin kar):\n{story['pinned_comment']}"
    )
    _tg_post(f"{base}/sendMessage", {"chat_id": TELEGRAM_CHAT_ID, "text": kit}, timeout=30)
    print("[ok] Sent Video + Cover + Kit to Telegram")


def update_state(story: dict):
    history = load_json(HISTORY_FILE, [])
    history.append(
        {
            "date": NOW_IST.strftime("%Y-%m-%d"),
            "title": story["title"],
            "setting": story.get("setting", ""),
            "twist_type": story.get("twist_type", ""),
            "mode": story["mode"],
        }
    )
    save_json(HISTORY_FILE, history[-60:])

    if story["mode"] == "weekend_part1":
        save_json(
            SERIES_FILE,
            {
                "active": True,
                "title": story["title"],
                "setting": story.get("setting", ""),
                "character_bible": story["character_bible"],
                "beat1": story["beats"][0]["hinglish_sub"],
                "beat8": story["beats"][7]["hinglish_sub"],
            },
        )
    elif story["mode"] == "weekend_part2":
        save_json(SERIES_FILE, {"active": False})


def main():
    print(f"=== Kahaani Loop v5 | {NOW_IST.strftime('%Y-%m-%d %H:%M IST')} ===")
    story = build_story()
    mp4, cover, dur = render_video(story)
    send_telegram(mp4, cover, story, dur)
    update_state(story)
    print(f"[DONE] {story['title']} ({dur:.1f}s)")


if __name__ == "__main__":
    main()
