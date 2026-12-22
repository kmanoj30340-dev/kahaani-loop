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

LOCATIONS_POOL = [
    "Kota coaching hostel room at 2 AM during power cut",
    "Indian Railways 3AC coach midnight berth near foggy station",
    "Delhi Mukherjee Nagar narrow PG stairwell with flickering tubelight",
    "Empty metro last train compartment crossing Yamuna bridge at night",
    "Old apartment elevator stuck between floor 7 and 8 in monsoon rain",
    "Late-night highway dhaba washroom mirror in dense winter fog",
    "College library basement reading room after closing bell",
    "Small-town terrace water tank corner during 3 AM load-shedding",
    "Night shift BPO empty office floor with one glowing monitor",
    "Quiet Pune paying-guest balcony facing an empty opposite building",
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
                    last_err = f"{model} HTTP {r.status_code}: {r.text[:200]}"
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
    clean = re.sub(r"[^\w\s]", "", text.lower())
    return clean.split()[:n]


def build_story() -> dict:
    history = load_json(HISTORY_FILE, [])
    recent_titles = [h.get("title", "") for h in history[-20:]]
    recent_locs = [h.get("location", "") for h in history[-8:]]
    avail_locs = [loc for loc in LOCATIONS_POOL if loc not in recent_locs] or LOCATIONS_POOL
    chosen_loc = random.choice(avail_locs)
    mode, series = determine_mode()

    mode_rule = (
        "Standalone 8-beat self-contained psychological thriller loop (~36-42s total)."
        if mode == "standalone"
        else (
            "WEEKEND PART 1 of 2: Complete mini-loop that hooks into tomorrow's Part 2."
            if mode == "weekend_part1"
            else f"WEEKEND PART 2 of 2 concluding: {json.dumps(series, ensure_ascii=False)}. Must loop seamlessly back into Part 1."
        )
    )

    writer_prompt = f"""You are an elite Hindi psychological-thriller micro-drama director for Instagram Reels (@kahaaniloop).
Setting: {chosen_loc}
Mode: {mode_rule}
Avoid repeating these recent stories: {recent_titles}

STRICT RULES:
1. Exactly 8 beats (id 1 to 8). Total spoken Hindi script: 75 to 95 words total (9-12 words per beat).
2. NATURAL SPOKEN HINDI ONLY:
   - Write `hindi_line` in clean Devanagari Hindi (for crystal-clear TTS pronunciation) AND `hinglish_sub` in clean Roman Hinglish (exact same words).
   - ZERO awkward English words like "Voice" inside Hindi narration (use "awaaz"). Zero bookish grammar like "phusphuraya kaha".
3. TRUE SEAMLESS LOOP (CRITICAL):
   - Beat 1 opens cleanly with a double meaning revealed after the twist.
   - Beat 8 MUST end with a dangling Hindi connector flowing grammatically INTO Beat 1 WITHOUT repeating Beat 1's opening words.
   - Example: Beat 8 ends: "...aur agle hi pal meri aankh khuli, kyunki" -> loops straight into Beat 1: "Raat ke do baje, bistar ke neeche se mera phone baj raha tha."
   - NEVER repeat Beat 1's first 3 words inside Beat 8! ZERO outro/CTA.
4. TWO FAIR-PLAY HIDDEN VISUAL CLUES placed naturally in Beat 2 and Beat 5.
5. BEAT 7 IS THE SHOCKING TWIST REVEAL.
6. SHOT VARIETY & ZERO AI FACE-MERGE (CRITICAL):
   - Each beat MUST specify `shot_type`: `"OBJECT"` (pure environment/object close-up, NO character face) or `"CHARACTER"`.
   - At least 3 beats MUST be `"OBJECT"` (especially Beat 2 clue, Beat 3/5 detail, and Beat 7 twist visual reveal).
   - NEVER use front-facing character portrait twice in a row. Vary camera angles: wide room shot, over-the-shoulder, side profile, low-angle silhouette, top-down shot.
   - `character_bible` MUST lock ONE exact eye color (dark brown eyes), hair, and outfit in <=18 words.
   - Every `image_prompt` MUST be <=220 chars, describing concrete visuals only (zero text on screens, single phone max, never holding phone near mouth/face).
7. `top_hook`: 3-5 punchy Roman Hinglish words (max 28 chars) for 0:00-0:04 top hook banner.
8. `caption`: 1-line curiosity hook (<=105 chars) + newline + 4 niche hashtags (MAX 4).
9. `pinned_comment`: 1 short natural Hinglish clue-debate question. NEVER use internal words like "Beat 2", "Beat 5", "scene 3".

Return ONLY valid JSON:
{{
  "title": "Short Hinglish title",
  "location": "{chosen_loc}",
  "mode": "{mode}",
  "top_hook": "2 BAJE KHUD KA CALL?",
  "character_bible": "19yo Indian college boy, messy black hair, dark brown eyes, charcoal hoodie, slim build",
  "clues": ["Clue 1 visible detail", "Clue 2 visible detail"],
  "caption": "Hook line\\n\\n#KahaaniLoop #AnimeThriller #HindiThriller #HorrorReels",
  "pinned_comment": "Natural Hinglish debate question without beat numbers",
  "beats": [
    {{
      "id": 1,
      "shot_type": "CHARACTER",
      "emotion": "calm uneasy late-night tone",
      "hindi_line": "Pure spoken Devanagari Hindi sentence",
      "hinglish_sub": "Exact matching Roman Hinglish sentence",
      "image_prompt": "Wide shot of dark hostel room..."
    }}
  ]
}}"""

    draft = gemini_json(writer_prompt, temperature=0.9)

    critic_prompt = f"""You are a ruthless script & visual QA editor. Fix EVERY flaw in this JSON before production:
{json.dumps(draft, ensure_ascii=False)}

CHECK & FIX ALL 6 ITEMS:
1. LOOP CHECK: Read Beat 8 immediately followed by Beat 1. They must form ONE smooth Hindi sentence with ZERO repeated opening words. If Beat 8 repeats Beat 1's opening, REWRITE Beat 8 to end on a clean connector leading into Beat 1.
2. NATURAL HINDI: Remove awkward phrasing or unnecessary English words in `hindi_line`. Ensure `hinglish_sub` matches `hindi_line` word-for-word.
3. SHOT VARIETY: Verify at least 3 beats have `shot_type: "OBJECT"` (especially Beat 2 clue, Beat 3/5 detail, and Beat 7 twist visual). Ensure Beat 7 visually SHOWS the twist clearly.
4. ZERO GLITCH PROMPTS: No prompt puts a phone near a face/mouth or shows two phones. Keep every `image_prompt` <=220 chars, zero on-screen readable text.
5. PINNED COMMENT: Must NOT contain the word "Beat" or "beat" anywhere.
6. WORD COUNT: Each beat 8-13 words so total reel stays 35-44 seconds.

Return ONLY the corrected JSON with the exact same schema."""

    story = gemini_json(critic_prompt, temperature=0.45)

    beats = story.get("beats", [])
    if len(beats) != 8:
        raise ValueError(f"Expected 8 beats, got {len(beats)}")

    pc = story.get("pinned_comment", "")
    if re.search(r"\bbeat\s*\d+", pc, flags=re.I):
        story["pinned_comment"] = "Video dobara dekho — shuru aur beech mein 2 bade clues chhipe the. Kisne pakde?"

    b1_start = first_words(beats[0]["hinglish_sub"], 3)
    b8_start = first_words(beats[7]["hinglish_sub"], 3)
    if b1_start and b1_start == b8_start:
        print("[warn] Beat 8 repeated Beat 1 opening — auto-repairing Beat 8 connector")
        repair = gemini_json(
            f"Rewrite ONLY Beat 8 so it ends with a dangling Hindi connector flowing directly into Beat 1 WITHOUT repeating Beat 1's opening words.\n"
            f"Beat 1: {beats[0]['hindi_line']} ({beats[0]['hinglish_sub']})\n"
            f"Beat 7: {beats[6]['hindi_line']}\n"
            f"Old Beat 8: {beats[7]['hindi_line']}\n"
            f'Return JSON: {{"hindi_line": "...", "hinglish_sub": "..."}}',
            temperature=0.3,
        )
        beats[7]["hindi_line"] = repair["hindi_line"]
        beats[7]["hinglish_sub"] = repair["hinglish_sub"]

    return story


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
            "silenceremove=start_periods=1:start_duration=0.05:start_threshold=-42dB,"
            "areverse,silenceremove=start_periods=1:start_duration=0.05:start_threshold=-42dB,areverse,"
            "aresample=48000,aformat=sample_fmts=s16:channel_layouts=stereo",
            str(dst),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def gemini_tts_line(hindi_text: str, style_hint: str, out_wav: Path) -> bool:
    clean_text = hindi_text.strip()
    word_count = max(1, len(clean_text.split()))
    max_sane_sec = max(4.2, word_count * 0.72 + 2.2)

    for model in TTS_MODELS:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={GEMINI_API_KEY}"
        )
        part_variants = [
            {
                "text": clean_text,
                "speechMetadata": {
                    "style": f"natural late-night Hindi thriller narration, {style_hint}"
                },
            },
            {"text": clean_text},
        ]
        for part in part_variants:
            payload = {
                "contents": [{"role": "user", "parts": [part]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Charon"}}
                    },
                },
            }
            try:
                r = requests.post(url, json=payload, timeout=75)
                if r.status_code != 200:
                    continue
                data = r.json()
                parts = data["candidates"][0]["content"]["parts"]
                inline = next((p["inlineData"] for p in parts if "inlineData" in p), None)
                if not inline:
                    continue
                pcm = base64.b64decode(inline["data"])
                raw_wav = out_wav.with_suffix(".raw.wav")
                with wave.open(str(raw_wav), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(pcm)
                trim_silence_wav(raw_wav, out_wav)
                dur = ffprobe_duration(out_wav)
                if 1.0 <= dur <= max_sane_sec:
                    print(f"[ok] TTS {model} ({dur:.2f}s for {word_count}w)")
                    return True
                print(f"[warn] TTS sanity reject: {dur:.2f}s > {max_sane_sec:.2f}s max")
            except Exception as e:
                print(f"[warn] TTS {model} err: {e}")
    return False


async def _edge_tts_async(text: str, mp3_path: Path):
    import edge_tts

    comm = edge_tts.Communicate(text, voice="hi-IN-MadhurNeural", rate="-3%", pitch="-4Hz")
    await comm.save(str(mp3_path))


def synth_beat_audio(beat: dict, idx: int) -> tuple[Path, float]:
    out_wav = WORKDIR / f"beat_{idx:02d}.wav"
    text = beat["hindi_line"].strip()
    emotion = beat.get("emotion", "tense whisper")

    if not gemini_tts_line(text, emotion, out_wav):
        print(f"[fallback] Beat {idx} using edge-tts hi-IN-MadhurNeural")
        mp3 = WORKDIR / f"beat_{idx:02d}.mp3"
        asyncio.run(_edge_tts_async(text, mp3))
        trim_silence_wav(mp3, out_wav)

    dur = ffprobe_duration(out_wav)
    return out_wav, dur


def generate_scene_image(beat: dict, char_bible: str, episode_seed: int, out_jpg: Path, idx: int):
    shot_type = beat.get("shot_type", "CHARACTER").upper()
    scene_desc = beat["image_prompt"].strip()[:220]

    style_core = (
        "modern theatrical 2D Japanese anime psychological thriller still, "
        "crisp cel-shading, moody deep midnight shadows, subtle film grain, "
        "cinematic composition, no text, no subtitles, no watermarks"
    )

    if shot_type == "OBJECT":
        full_prompt = (
            f"{scene_desc}. Atmospheric close-up or environment shot, no portrait face. "
            f"{style_core}"
        )
    else:
        full_prompt = (
            f"{scene_desc}. Character: {char_bible}. "
            f"Clean anatomy, single device only if shown, never covering face. {style_core}"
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
Style: Hook,DejaVu Sans,58,&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,1.5,0,1,4,2,8,80,80,290,1
Style: Body,DejaVu Sans,62,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0.5,0,1,4.5,2,2,90,150,520,1
Style: Twist,DejaVu Sans,68,&H001CD2FF,&H000000FF,&H00000000,&H90000000,1,0,0,0,100,100,1.0,0,1,5,2,2,90,150,520,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]

    top_hook = story.get("top_hook", "").strip().upper()
    if top_hook:
        hook_end = min(4.2, timeline[0]["end"])
        lines.append(
            f"Dialogue: 1,0:00:00.00,{fmt_ass_time(hook_end)},Hook,,0,0,0,,{{\\fad(120,250)}}{top_hook}"
        )

    for item in timeline:
        words = item["hinglish_sub"].split()
        if not words:
            continue
        chunks = [" ".join(words[i : i + 3]) for i in range(0, len(words), 3)]
        span = max(0.4, item["speak_end"] - item["speak_start"])
        total_chars = sum(len(c) for c in chunks) or 1
        cur = item["speak_start"]
        style = "Twist" if item["id"] == 7 else "Body"
        for idx_c, chunk in enumerate(chunks):
            c_dur = span * (len(chunk) / total_chars)
            nxt = item["speak_end"] if idx_c == len(chunks) - 1 else cur + c_dur
            lines.append(
                f"Dialogue: 0,{fmt_ass_time(cur)},{fmt_ass_time(nxt)},{style},,0,0,0,,{{\\fad(50,50)}}{chunk}"
            )
            cur = nxt

    ass_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_beat_clip(img_path: Path, dur: float, beat_id: int, out_mp4: Path):
    frames = max(12, int(round(dur * FPS)))
    if beat_id == 7:
        zp = (
            f"scale=2160:-1,"
            f"zoompan=z='min(1.22,1.03+0.19*(on/{frames}))':"
            f"x='iw/2-(iw/zoom/2)+if(lt(on,18),sin(on*1.9)*14,0)':"
            f"y='ih/2-(ih/zoom/2)+if(lt(on,18),cos(on*2.3)*10,0)':"
            f"d={frames}:s={W}x{H}:fps={FPS}"
        )
    elif beat_id % 3 == 1:
        zp = (
            f"scale=2160:-1,"
            f"zoompan=z='1.0+0.14*(on/{frames})':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={W}x{H}:fps={FPS}"
        )
    elif beat_id % 3 == 2:
        zp = (
            f"scale=2160:-1,"
            f"zoompan=z='1.14-0.12*(on/{frames})':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={W}x{H}:fps={FPS}"
        )
    else:
        zp = (
            f"scale=2160:-1,"
            f"zoompan=z='1.12':"
            f"x='(iw-iw/zoom)*0.25+(iw-iw/zoom)*0.5*(on/{frames})':"
            f"y='ih/2-(ih/zoom/2)':"
            f"d={frames}:s={W}x{H}:fps={FPS}"
        )

    vf = f"{zp},vignette=PI/4.5,noise=alls=4:allf=u,format=yuv420p"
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

    timeline = []
    voice_clips = []
    video_clips = []
    cur_t = 0.0
    silence_drop_start = 0.0
    twist_hit_time = 0.0

    for i, beat in enumerate(story["beats"], start=1):
        img_path = WORKDIR / f"scene_{i:02d}.jpg"
        generate_scene_image(beat, char_bible, episode_seed, img_path, i)
        wav_path, speech_dur = synth_beat_audio(beat, i)

        pre_pad = 0.35 if i == 7 else 0.06
        post_pad = 0.08 if i == 8 else 0.14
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
    fade_out_start = max(0.0, total_dur - 0.14)

    filter_complex = (
        f"aevalsrc='0.14*sin(2*PI*48*t)+0.08*sin(2*PI*72*t)':s=48000:d={total_dur:.3f},"
        f"lowpass=f=140[drone];"
        f"aevalsrc='0.24*sin(2*PI*54*t)*(exp(-18*mod(t,0.95))+0.55*exp(-18*mod(t+0.72,0.95)))':s=48000:d={total_dur:.3f},"
        f"lowpass=f=125[hb];"
        f"[drone][hb]amix=inputs=2:normalize=0,"
        f"volume='if(between(t,{s0:.3f},{s1:.3f}),0,0.42)':eval=frame[bed_main];"
        f"aevalsrc='0.70*sin(2*PI*44*t)*exp(-3.4*t)':s=48000:d=1.4,"
        f"lowpass=f=105,adelay={int(round(s1*1000))}|{int(round(s1*1000))},"
        f"apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f}[boom];"
        f"[bed_main][boom]amix=inputs=2:normalize=0,aformat=channel_layouts=stereo[bg];"
        f"[0:a]loudnorm=I=-15:TP=-1.5:LRA=9,asplit=2[v_sc][v_mix];"
        f"[bg][v_sc]sidechaincompress=threshold=0.04:ratio=5:attack=15:release=220[bg_duck];"
        f"[v_mix][bg_duck]amix=inputs=2:normalize=0,"
        f"afade=t=in:st=0:d=0.05,afade=t=out:st={fade_out_start:.3f}:d=0.12,"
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
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 72)
    except Exception:
        font = ImageFont.load_default()
    title_txt = story.get("top_hook", story["title"]).upper()
    bbox = draw.textbbox((0, 0), title_txt, font=font)
    tw = bbox[2] - bbox[0]
    tx = max(40, (W - tw) // 2)
    ty = 340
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
        {"chat_id": TELEGRAM_CHAT_ID, "caption": f"🎬 {story['title']} ({dur:.1f}s) | {story['mode']}", "supports_streaming": "true"},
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
        f"🔁 [KAHAANI LOOP v4 — COPY-PASTE KIT]\n\n"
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
            "location": story["location"],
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
                "location": story["location"],
                "character_bible": story["character_bible"],
                "beat1": story["beats"][0]["hinglish_sub"],
                "beat8": story["beats"][7]["hinglish_sub"],
            },
        )
    elif story["mode"] == "weekend_part2":
        save_json(SERIES_FILE, {"active": False})


def main():
    print(f"=== Kahaani Loop v4 | {NOW_IST.strftime('%Y-%m-%d %H:%M IST')} ===")
    story = build_story()
    mp4, cover, dur = render_video(story)
    send_telegram(mp4, cover, story, dur)
    update_state(story)
    print(f"[DONE] {story['title']} ({dur:.1f}s)")


if __name__ == "__main__":
    main()
