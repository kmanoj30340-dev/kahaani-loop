import base64
import datetime
import json
import math
import os
import re
import subprocess
import time
import urllib.parse
import wave
from pathlib import Path

import requests
from PIL import Image

GEMINI_KEY = os.environ["GEMINI_API_KEY"].strip()
TG_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"].strip()

WORK = Path("work")
WORK.mkdir(exist_ok=True)
HEADERS = {"Content-Type": "application/json"}

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
NOW_IST = datetime.datetime.now(IST)
WEEKDAY = NOW_IST.strftime("%A")


def gemini_text(prompt: str) -> str:
    models = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.95,
            "responseMimeType": "application/json",
        },
    }
    for m in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
        r = requests.post(url, headers=HEADERS, json=payload, timeout=90)
        if r.status_code == 200:
            data = r.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]
        print(f"[warn] text model {m} failed: {r.status_code} {r.text[:200]}")
    raise RuntimeError("All Gemini text models failed.")


def generate_story() -> dict:
    mode = "SINGLE_LOOP"
    if WEEKDAY == "Saturday":
        mode = "WEEKEND_PART_1"
    elif WEEKDAY == "Sunday":
        mode = "WEEKEND_PART_2"

    prompt = f"""
You are the lead showrunner for 'Kahaani Loop' (@kahaaniloop), an Indian Hindi psychological & time-loop micro-thriller 2D anime Reels channel.
Today is {NOW_IST.strftime('%Y-%m-%d')} ({WEEKDAY}). Mode: {mode}.

RULES (STRICT):
1. Genre: Hyper-local Indian psychological / time-loop / eerie-reality micro-thriller (e.g., hostel room, late-night Indian train, WhatsApp/call glitch, PG flatmate secret, CCTV/mirror anomaly, exam night). NO cliché haunted bungalow, NO Pink Elephant/Stroop tricks, NO boring moral lessons.
2. Language: Natural, gripping spoken Hinglish/Hindi in Devanagari OR clean Roman-Hindi (prefer Devanagari for crisp Hindi TTS pronunciation) — 75 to 95 spoken words total (~35 to 42 seconds when narrated).
3. SEAMLESS LOOP MECHANIC (CRITICAL):
   - Line 1 (0:00) MUST have a double meaning: sounds normal at 0:02, hits with a chilling new meaning after the twist.
   - Plant 1 subtle, fair-play hidden visual/audio clue in beat 1 or 2.
   - ZERO outro, ZERO 'follow for more', ZERO 'comment karo'.
   - The FINAL line MUST grammatically and sonically flow directly back into Line 1 (e.g., ending on '...aur isiliye—' or a callback phrase that completes into Line 1).
4. VISUALS: Exactly 8 scenes. Visual style: atmospheric modern 2D Japanese anime thriller cinematography, crisp cel-shaded line art, moody shadows, realistic Indian setting details (hostel fan, Indian railway berth, tube light, phone screen glow). NO text inside images, NO neon AI slop, NO generic glowing circles.
5. CAPTION & PINNED COMMENT:
   - Caption first line <= 115 chars (curiosity hook), followed by 4 niche hashtags (max 5).
   - Pinned comment: 12-20 words, non-cringe clue debate prompt (never beg for 'comment YES').

Return strict JSON with this schema:
{{
  "episode_title": "short punchy Hinglish title",
  "sub_genre": "e.g. Hostel Time-Loop Thriller",
  "opening_line_00": "exact first spoken sentence",
  "closing_bridge_line": "exact final spoken sentence that loops into opening_line_00",
  "hidden_clue": "brief note explaining the hidden clue for the creator",
  "hook_overlay_text": "3-5 bold Hinglish words shown at 0-3s for muted viewers",
  "beats": [
    {{
      "scene_id": 1,
      "spoken_hindi": "Devanagari Hindi sentence for TTS",
      "subtitle_hinglish": "short crisp Roman Hinglish subtitle (max 10 words)",
      "image_prompt": "detailed 2D dark anime thriller vertical 9:16 scene prompt, no text"
    }}
  ],
  "instagram_caption": "full ready caption with 4 hashtags",
  "pinned_comment": "ready non-cringe pinned comment"
}}
Make sure "beats" has EXACTLY 8 items.
"""
    raw = gemini_text(prompt)
    raw = re.sub(r"^```json\s*|\s*```$", "", raw.strip())
    story = json.loads(raw)
    assert len(story["beats"]) == 8, "Expected 8 beats"
    return story


def generate_tts(full_text: str, out_wav: Path) -> None:
    tts_models = ["gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"]
    for m in tts_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": (
                                "Narrate this Hindi thriller story in a tense, gripping, "
                                "natural human storytelling voice with slight dramatic pauses, "
                                "zero robotic tone, and steady continuous ending cadence:\n"
                                + full_text
                            )
                        }
                    ]
                }
            ],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {"voiceName": "Charon"}
                    }
                },
            },
        }
        r = requests.post(url, headers=HEADERS, json=payload, timeout=120)
        if r.status_code == 200:
            try:
                part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
                pcm = base64.b64decode(part["data"])
                with wave.open(str(out_wav), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(pcm)
                print(f"[ok] TTS generated via {m}")
                return
            except Exception as e:
                print(f"[warn] TTS parse failed for {m}: {e}")
        else:
            print(f"[warn] TTS {m} failed: {r.status_code} {r.text[:160]}")

    # Fallback: Microsoft Edge TTS (free, crisp Hindi neural voice)
    mp3_path = out_wav.with_suffix(".mp3")
    subprocess.run(
        [
            "edge-tts",
            "--voice",
            "hi-IN-MadhurNeural",
            "--rate=-4%",
            "--pitch=-2Hz",
            "--text",
            full_text,
            "--write-media",
            str(mp3_path),
        ],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp3_path), "-ar", "44100", "-ac", "1", str(out_wav)],
        check=True,
    )
    print("[ok] TTS generated via edge-tts fallback")


def generate_scene_image(prompt: str, out_png: Path) -> None:
    style = (
        "Modern theatrical 2D Japanese anime thriller movie frame, vertical 9:16 portrait, "
        "crisp cel-shaded line art, moody cinematic lighting, deep shadows, rich atmosphere, "
        "no text, no watermark, no speech bubbles. Scene: "
    )
    full_prompt = style + prompt

    img_models = ["gemini-3.1-flash-lite-image", "gemini-2.5-flash-image"]
    for m in img_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
        payload = {
            "contents": [{"parts": [{"text": full_prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }
        r = requests.post(url, headers=HEADERS, json=payload, timeout=120)
        if r.status_code == 200:
            parts = r.json()["candidates"][0]["content"]["parts"]
            for p in parts:
                if "inlineData" in p:
                    out_png.write_bytes(base64.b64decode(p["inlineData"]["data"]))
                    fit_vertical(out_png)
                    return
        print(f"[warn] image model {m} failed: {r.status_code}")

    # Fallback: Pollinations Flux
    enc = urllib.parse.quote(full_prompt)
    url = f"https://image.pollinations.ai/prompt/{enc}?width=1080&height=1920&nologo=true&model=flux"
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    out_png.write_bytes(r.content)
    fit_vertical(out_png)


def fit_vertical(img_path: Path) -> None:
    im = Image.open(img_path).convert("RGB")
    tw, th = 1080, 1920
    scale = max(tw / im.width, th / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    left = (nw - tw) // 2
    top = (nh - th) // 2
    im.crop((left, top, left + tw, top + th)).save(img_path, "PNG")


def get_duration(path: Path) -> float:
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
        ]
    )
    return float(out.decode().strip())


def ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_ass(beats: list, durations: list, hook_text: str, ass_path: Path) -> None:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,DejaVu Sans,54,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,90,140,620,1
Style: Hook,DejaVu Sans,64,&H0000E5FF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,5,3,8,90,140,310,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    clean_hook = hook_text.replace("\n", " ").upper()
    lines.append(f"Dialogue: 1,0:00:00.00,0:00:02.80,Hook,,0,0,0,,{clean_hook}\n")

    t = 0.0
    for b, d in zip(beats, durations):
        txt = b["subtitle_hinglish"].replace("\n", " ")
        lines.append(f"Dialogue: 0,{ass_time(t)},{ass_time(t + d)},Sub,,0,0,0,,{txt}\n")
        t += d
    ass_path.write_text("".join(lines), encoding="utf-8")


def render_video(story: dict) -> Path:
    full_hindi = " ".join(b["spoken_hindi"].strip() for b in story["beats"])
    raw_wav = WORK / "voice_raw.wav"
    clean_wav = WORK / "voice.wav"
    generate_tts(full_hindi, raw_wav)

    # Trim silence at start & end for a tight seamless loop
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_wav),
            "-af", "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.05:start_threshold=-45dB,areverse,loudnorm=I=-15:TP=-1.5:LRA=11",
            "-ar", "44100", "-ac", "2", str(clean_wav),
        ],
        check=True,
    )
    total_dur = get_duration(clean_wav)
    print(f"[ok] Clean voice duration: {total_dur:.2f}s")

    # Allocate per-scene duration proportional to word count
    weights = [max(4, len(b["spoken_hindi"].split())) for b in story["beats"]]
    w_sum = sum(weights)
    durations = [total_dur * (w / w_sum) for w in weights]

    clips = []
    for i, (b, dur) in enumerate(zip(story["beats"], durations), 1):
        img = WORK / f"scene_{i}.png"
        generate_scene_image(b["image_prompt"], img)
        time.sleep(1.5)

        clip = WORK / f"clip_{i}.mp4"
        frames = max(15, int(math.ceil(dur * 30)))
        zoom_expr = "min(zoom+0.0008,1.12)" if i % 2 == 1 else "if(eq(on,1),1.12,max(zoom-0.0008,1.0))"
        vf = (
            f"scale=1080:1920,zoompan=z='{zoom_expr}':"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,"
            f"eq=contrast=1.06:saturation=1.08,format=yuv420p"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-i", str(img),
                "-vf", vf, "-t", f"{dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-an",
                str(clip),
            ],
            check=True,
        )
        clips.append(clip)

    concat_txt = WORK / "concat.txt"
    concat_txt.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))

    raw_vid = WORK / "visuals.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_vid)],
        check=True,
    )

    # Synthesize seamless dark thriller drone BGM (no resolving end chord)
    bgm_wav = WORK / "bgm.wav"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"sine=frequency=55:duration={total_dur:.3f}",
            "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.08:duration={total_dur:.3f}",
            "-filter_complex", "[0:a]volume=0.10,lowpass=f=140[s];[1:a]lowpass=f=240,volume=0.14[n];[s][n]amix=inputs=2:duration=shortest",
            "-ar", "44100", "-ac", "2", str(bgm_wav),
        ],
        check=True,
    )

    ass_path = WORK / "subs.ass"
    write_ass(story["beats"], durations, story["hook_overlay_text"], ass_path)

    final_mp4 = WORK / "kahaani_loop_reel.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(raw_vid),
            "-i", str(clean_wav),
            "-i", str(bgm_wav),
            "-filter_complex",
            f"[0:v]ass={ass_path.as_posix()}[v];[1:a]volume=1.0[vo];[2:a]volume=0.35[bg];[vo][bg]amix=inputs=2:duration=first:dropout_transition=0[a]",
            "-map", "[v]", "-map", "[a]",
            "-t", f"{total_dur:.3f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(final_mp4),
        ],
        check=True,
    )
    return final_mp4


def send_telegram(video_path: Path, story: dict) -> None:
    short_cap = (
        f"🔁 [KAHAANI LOOP — 7:30 PM UPLOAD]\n"
        f"🎬 {story['episode_title']} ({story['sub_genre']})\n"
        f"📅 {NOW_IST.strftime('%d %b %Y')} ({WEEKDAY})\n\n"
        f"👇 Niche wala message se Caption + Pinned Comment 1-tap copy kar!"
    )
    with video_path.open("rb") as vf:
        r1 = requests.post(
            f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo",
            data={"chat_id": TG_CHAT, "caption": short_cap[:1000], "supports_streaming": "true"},
            files={"video": vf},
            timeout=180,
        )
        r1.raise_for_status()

    def esc(s: str) -> str:
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    kit = (
        f"🔁 <b>[KAHAANI LOOP — COPY-PASTE KIT]</b>\n\n"
        f"🔄 <b>Loop Check:</b>\n"
        f"• 0:00 → {esc(story['opening_line_00'])}\n"
        f"• End → {esc(story['closing_bridge_line'])}\n\n"
        f"🕵️ <b>Hidden Clue:</b> {esc(story['hidden_clue'])}\n\n"
        f"📋 <b>INSTAGRAM CAPTION (Tap to copy):</b>\n"
        f"<pre>{esc(story['instagram_caption'])}</pre>\n\n"
        f"📌 <b>PINNED COMMENT (Upload ke 30s baad pin kar):</b>\n"
        f"<pre>{esc(story['pinned_comment'])}</pre>"
    )
    r2 = requests.post(
        f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
        json={"chat_id": TG_CHAT, "text": kit[:4000], "parse_mode": "HTML"},
        timeout=60,
    )
    r2.raise_for_status()
    print("[ok] Sent video + copy-paste kit to Telegram!")


if __name__ == "__main__":
    story = generate_story()
    mp4 = render_video(story)
    send_telegram(mp4, story)
    
