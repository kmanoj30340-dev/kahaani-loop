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
HISTORY_FILE = Path("history.json")
SERIES_FILE = Path("series_state.json")
HEADERS = {"Content-Type": "application/json"}

IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
NOW_IST = datetime.datetime.now(IST)
WEEKDAY = NOW_IST.strftime("%A")


def load_json(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def gemini_json(prompt: str, temp: float = 0.92) -> dict:
    models = [
        "gemini-helium",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash",
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash-lite",
    ]
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temp,
            "responseMimeType": "application/json",
        },
    }
    for attempt in range(3):
        for m in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
            try:
                r = requests.post(url, headers=HEADERS, json=payload, timeout=120)
                if r.status_code == 200:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    txt = re.sub(r"^```json\s*|\s*```$", "", txt.strip())
                    print(f"[ok] JSON generated via {m}")
                    return json.loads(txt)
                print(f"[warn] attempt {attempt+1} {m} failed: {r.status_code}")
            except Exception as e:
                print(f"[warn] attempt {attempt+1} {m} err: {e}")
        time.sleep(8 * (attempt + 1))
    raise RuntimeError("All Gemini text models failed after retries.")


def generate_and_critique_story() -> dict:
    history = load_json(HISTORY_FILE, [])
    recent_titles = [h.get("title", "") for h in history[-40:]]
    series = load_json(SERIES_FILE, {})

    mode = "SINGLE_LOOP"
    series_context = "Self-contained 36-42s psychological/time-loop micro-thriller where Beat 8 loops seamlessly back into Beat 1."
    if WEEKDAY == "Saturday":
        mode = "WEEKEND_PART_1"
        series_context = "PART 1 of a 2-Part Weekend Circular Loop. End on a shocking mid-twist cliffhanger that sets up Sunday's Part 2, while still looping Beat 8 sonically into Beat 1."
    elif WEEKDAY == "Sunday" and series.get("part1_summary"):
        mode = "WEEKEND_PART_2"
        series_context = (
            f"PART 2 (Finale) continuing Saturday's Part 1!\n"
            f"Part 1 Title: {series.get('title')}\n"
            f"Part 1 Character Bible: {series.get('character_bible')}\n"
            f"Part 1 Opening Line: {series.get('opening_line_00')}\n"
            f"Part 1 Summary: {series.get('part1_summary')}\n"
            f"Deliver the mind-shattering finale twist that reveals why Part 1 happened, looping straight back into Part 1's opening!"
        )

    writer_prompt = f"""
You are the elite showrunner for 'Kahaani Loop' (@kahaaniloop), India's most addictive 2D dark-anime psychological & time-loop micro-thriller Reels channel.
Date: {NOW_IST.strftime('%Y-%m-%d')} ({WEEKDAY}) | Mode: {mode}
Series Context: {series_context}
DO NOT REPEAT ANY OF THESE PAST TITLES/CONCEPTS: {json.dumps(recent_titles, ensure_ascii=False)}

PSYCHOLOGY & CRAFT MANDATES:
1. Hyper-local Indian reality (Kota/college hostel, late-night Indian sleeper train, PG flatmate, 2:14 AM WhatsApp/missed call glitch, CCTV elevator, exam night, rainy auto ride). ZERO cliché haunted bungalows, ZERO Pink Elephant/Stroop tricks, ZERO moral lessons.
2. Length: 82 to 100 spoken Hindi/Hinglish words in clean Devanagari (for expressive natural Hindi TTS, ~36-42s total). Raw conversational Indian thriller tone — NEVER textbook/robotic Hindi.
3. DOUBLE-MEANING 0:00 HOOK: Beat 1 sounds ordinary/relatable at 0:02, but after the Twist (Beat 7), when the Reel auto-loops to 0:00, Beat 1 hits with a horrifying/mind-bending new meaning.
4. TWO FAIR-PLAY HIDDEN CLUES: Plant Clue #1 visibly in Beat 1 or 2, Clue #2 in Beat 4 or 5 — unhighlighted in plain sight so viewers scrub back and argue in comments.
5. SEAMLESS LOOP BRIDGE (Beat 8): ZERO outro, ZERO 'follow karo', ZERO 'part 2'. Beat 8 MUST end mid-cadence on a causal connector or callback (e.g. '...aur tab se har raat—') that flows grammatically straight into Beat 1!
6. CHARACTER & ART BIBLE: Lock ONE consistent protagonist (age, face, hair, exact outfit) and ONE cohesive moody 2D Japanese anime thriller color palette. Frame 8's lighting/framing MUST mirror Frame 1 for an invisible visual loop.
7. Exact JSON schema (strictly 8 beats):
{{
  "episode_title": "punchy Hinglish title",
  "sub_genre": "specific Indian thriller sub-genre",
  "character_bible": "detailed locked visual description of protagonist + color palette + lighting style",
  "opening_line_00": "exact spoken text of Beat 1",
  "closing_bridge_line": "exact spoken text of Beat 8 looping into Beat 1",
  "twist_beat_index": 7,
  "hidden_clues": ["Clue #1 in Beat 1/2", "Clue #2 in Beat 4/5"],
  "hook_overlay_text": "3-5 bold Hinglish words for 0-2.8s muted scrollers",
  "part1_summary": "2-sentence summary for continuity",
  "beats": [
    {{
      "scene_id": 1,
      "spoken_hindi": "raw natural Devanagari Hindi line",
      "subtitle_hinglish": "crisp Roman Hinglish line matching spoken_hindi",
      "camera_move": "zoom_in | zoom_out | pan_left | pan_right | twist_push",
      "image_prompt": "detailed vertical 9:16 2D Japanese anime thriller scene (NO text, NO watermark), explicitly including hidden clue if this beat has one"
    }}
  ],
  "instagram_caption": "curiosity hook <=115 chars + newline + 4 specific niche hashtags",
  "pinned_comment": "12-20 word non-cringe clue debate prompt (no engagement-bait)"
}}
"""
    draft = gemini_json(writer_prompt, temp=0.95)
    print(f"[pass 1] Draft title: {draft.get('episode_title')}")

    critic_prompt = f"""
You are a ruthless viral-retention critic for Instagram Reels (2026 algorithm: Skip Rate <45%, Watch Time >120% via seamless loop, DM Sends >3%).
Audit this Kahaani Loop script draft brutally:
{json.dumps(draft, ensure_ascii=False)}

CHECKLIST:
1. Does Beat 1 hook in under 2 seconds with ZERO slow intro and genuine double-meaning after Beat 7?
2. Is the twist genuinely mind-blowing & retroactively coherent (NOT predictable or cheesy)?
3. Does Beat 8 flow GRAMMATICALLY and SONICALLY straight into Beat 1 with ZERO outro/CTA?
4. Are the 2 hidden clues actually embedded in the beat image_prompts?
5. Is spoken_hindi raw, tense, spoken Indian Hindi (80-100 words total across 8 beats)?

Score the draft 1-10. If score < 9 OR any flaw exists, REWRITE and UPGRADE the weak beats to a 10/10 masterpiece while keeping the exact same JSON schema + adding "critic_score" (int) and "critic_notes" (1 short sentence).
Return ONLY the upgraded JSON object with all original fields + "critic_score" + "critic_notes".
"""
    final_story = gemini_json(critic_prompt, temp=0.75)
    assert len(final_story.get("beats", [])) == 8, "Expected exactly 8 beats"
    print(f"[pass 2] Final title: {final_story.get('episode_title')} | Critic score: {final_story.get('critic_score')}/10")

    # Update persistent history & weekend series state
    history.append({
        "date": NOW_IST.strftime("%Y-%m-%d"),
        "mode": mode,
        "title": final_story["episode_title"],
        "sub_genre": final_story["sub_genre"],
    })
    save_json(HISTORY_FILE, history[-100:])

    if mode == "WEEKEND_PART_1":
        save_json(SERIES_FILE, {
            "date": NOW_IST.strftime("%Y-%m-%d"),
            "title": final_story["episode_title"],
            "character_bible": final_story["character_bible"],
            "opening_line_00": final_story["opening_line_00"],
            "part1_summary": final_story.get("part1_summary", ""),
        })
    elif mode == "WEEKEND_PART_2":
        save_json(SERIES_FILE, {})

    return final_story


def generate_tts(full_text: str, out_wav: Path) -> None:
    tts_models = ["gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"]
    for m in tts_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
        payload = {
            "contents": [{
                "parts": [{
                    "text": (
                        "Narrate this Indian psychological thriller in a low, intimate, tense, "
                        "raw human late-night storytelling voice. Natural pacing, crisp emotion on the twist, "
                        "zero robotic tone, and keep the final word flowing without dropping pitch so it loops seamlessly:\n"
                        + full_text
                    )
                }]
            }],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Charon"}}},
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
            print(f"[warn] TTS {m} failed: {r.status_code}")

    mp3_path = out_wav.with_suffix(".mp3")
    subprocess.run(
        [
            "edge-tts", "--voice", "hi-IN-MadhurNeural",
            "--rate=-3%", "--pitch=-3Hz",
            "--text", full_text, "--write-media", str(mp3_path),
        ],
        check=True,
    )
    subprocess.run(["ffmpeg", "-y", "-i", str(mp3_path), "-ar", "44100", "-ac", "1", str(out_wav)], check=True)
    print("[ok] TTS generated via edge-tts fallback")


def fit_vertical(img_path: Path) -> None:
    im = Image.open(img_path).convert("RGB")
    tw, th = 1080, 1920
    scale = max(tw / im.width, th / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    im.crop(((nw - tw) // 2, (nh - th) // 2, (nw + tw) // 2, (nh + th) // 2)).save(img_path, "PNG")


def generate_scene_image(prompt: str, char_bible: str, out_png: Path) -> None:
    full_prompt = (
        "Modern theatrical 2D Japanese anime psychological thriller film still (Makoto Shinkai / Satoshi Kon lighting), "
        "vertical 9:16 composition, crisp cel-shaded line art, deep cinematic shadows, authentic Indian urban/hostel details, "
        "STRICTLY NO text, NO subtitles, NO watermark, NO neon AI slop. "
        f"Consistent Character & Art Bible: {char_bible}. "
        f"Scene action: {prompt}"
    )
    img_models = ["gemini-3.1-flash-lite-image", "gemini-2.5-flash-image"]
    for m in img_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
        payload = {
            "contents": [{"parts": [{"text": full_prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }
        r = requests.post(url, headers=HEADERS, json=payload, timeout=120)
        if r.status_code == 200:
            for p in r.json()["candidates"][0]["content"]["parts"]:
                if "inlineData" in p:
                    out_png.write_bytes(base64.b64decode(p["inlineData"]["data"]))
                    fit_vertical(out_png)
                    return
        print(f"[warn] image model {m} failed: {r.status_code}")

    enc = urllib.parse.quote(full_prompt)
    url = f"https://image.pollinations.ai/prompt/{enc}?width=1080&height=1920&nologo=true&model=flux"
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    out_png.write_bytes(r.content)
    fit_vertical(out_png)


def get_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(path),
    ])
    return float(out.decode().strip())


def ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_kinetic_ass(beats: list, durations: list, hook_text: str, twist_idx: int, ass_path: Path) -> None:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,DejaVu Sans,60,&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,5,3,2,90,140,610,1
Style: Twist,DejaVu Sans,66,&H0038B6FF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,5,3,2,90,140,610,1
Style: Hook,DejaVu Sans,62,&H00E8F0FF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,5,3,8,90,140,300,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    clean_hook = hook_text.replace("\n", " ").upper()
    lines.append(f"Dialogue: 1,0:00:00.00,0:00:02.70,Hook,,0,0,0,,{clean_hook}\n")

    t = 0.0
    for idx, (b, d) in enumerate(zip(beats, durations), 1):
        words = b["subtitle_hinglish"].replace("\n", " ").split()
        chunks = [" ".join(words[i:i + 3]) for i in range(0, len(words), 3)] or [""]
        chunk_d = d / len(chunks)
        style = "Twist" if idx == twist_idx else "Sub"
        ct = t
        for ch in chunks:
            lines.append(f"Dialogue: 0,{ass_time(ct)},{ass_time(ct + chunk_d)},{style},,0,0,0,,{ch}\n")
            ct += chunk_d
        t += d
    ass_path.write_text("".join(lines), encoding="utf-8")


def camera_filter(move: str, frames: int) -> str:
    if move == "zoom_out":
        z = "if(eq(on,1),1.14,max(zoom-0.0009,1.0))"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif move == "pan_left":
        z = "1.10"
        x, y = f"max(0,(iw-iw/zoom)*(1-on/{frames}))", "ih/2-(ih/zoom/2)"
    elif move == "pan_right":
        z = "1.10"
        x, y = f"min(iw-iw/zoom,(iw-iw/zoom)*(on/{frames}))", "ih/2-(ih/zoom/2)"
    elif move == "twist_push":
        z = "min(zoom+0.0018,1.22)"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    else:
        z = "min(zoom+0.0009,1.14)"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"

    return (
        f"scale=1080:1920,zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s=1080x1920:fps=30,"
        "eq=contrast=1.07:saturation=1.06,vignette=PI/4.2,noise=alls=4:allf=t+u,format=yuv420p"
    )


def build_soundscape(total_dur: float, twist_time: float, out_wav: Path) -> None:
    drone = WORK / "drone.wav"
    riser = WORK / "riser.wav"
    boom = WORK / "boom.wav"

    # Continuous eerie sub-drone (no resolving end chord -> loops cleanly)
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=52:duration={total_dur:.3f}",
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.07:duration={total_dur:.3f}",
        "-filter_complex", "[0:a]volume=0.11,lowpass=f=130[s];[1:a]lowpass=f=220,volume=0.14[n];[s][n]amix=inputs=2:duration=shortest",
        "-ar", "44100", "-ac", "2", str(drone),
    ], check=True)

    # 2.8s thriller tension riser
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "aevalsrc=sin(2*PI*(110+210*pow(t/2.8,2))*t)*(t/2.8)*0.16:d=2.8:s=44100",
        "-ar", "44100", "-ac", "2", str(riser),
    ], check=True)

    # 1.2s cinematic sub-bass boom on twist reveal
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "aevalsrc=sin(2*PI*(95*exp(-3.2*t)+28)*t)*exp(-3.4*t)*0.75:d=1.2:s=44100",
        "-ar", "44100", "-ac", "2", str(boom),
    ], check=True)

    riser_ms = max(0, int((twist_time - 3.15) * 1000))
    boom_ms = max(0, int(twist_time * 1000))
    sil_start = max(0.0, twist_time - 0.35)
    sil_end = twist_time

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(drone), "-i", str(riser), "-i", str(boom),
        "-filter_complex",
        f"[0:a]volume=enable='between(t,{sil_start:.3f},{sil_end:.3f})':volume=0[d];"
        f"[1:a]adelay={riser_ms}|{riser_ms}[r];"
        f"[2:a]adelay={boom_ms}|{boom_ms}[b];"
        f"[d][r][b]amix=inputs=3:duration=first:dropout_transition=0",
        "-ar", "44100", "-ac", "2", str(out_wav),
    ], check=True)


def render_video(story: dict) -> tuple[Path, float]:
    full_hindi = " ".join(b["spoken_hindi"].strip() for b in story["beats"])
    raw_wav = WORK / "voice_raw.wav"
    clean_wav = WORK / "voice.wav"
    generate_tts(full_hindi, raw_wav)

    subprocess.run([
        "ffmpeg", "-y", "-i", str(raw_wav),
        "-af", "silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_silence=0.04:start_threshold=-45dB,areverse,loudnorm=I=-14:TP=-1.5:LRA=10",
        "-ar", "44100", "-ac", "2", str(clean_wav),
    ], check=True)
    total_dur = get_duration(clean_wav)
    print(f"[ok] Clean voice duration: {total_dur:.2f}s")

    weights = [max(4, len(b["spoken_hindi"].split())) for b in story["beats"]]
    w_sum = sum(weights)
    durations = [total_dur * (w / w_sum) for w in weights]

    twist_idx = int(story.get("twist_beat_index", 7))
    twist_idx = max(2, min(8, twist_idx))
    twist_time = sum(durations[:twist_idx - 1])

    char_bible = story.get("character_bible", "")
    clips = []
    for i, (b, dur) in enumerate(zip(story["beats"], durations), 1):
        img = WORK / f"scene_{i}.png"
        generate_scene_image(b["image_prompt"], char_bible, img)
        time.sleep(1.5)

        clip = WORK / f"clip_{i}.mp4"
        frames = max(15, int(math.ceil(dur * 30)))
        move = "twist_push" if i == twist_idx else b.get("camera_move", "zoom_in")
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(img),
            "-vf", camera_filter(move, frames), "-t", f"{dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an",
            str(clip),
        ], check=True)
        clips.append(clip)

    concat_txt = WORK / "concat.txt"
    concat_txt.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    raw_vid = WORK / "visuals.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(raw_vid)], check=True)

    sfx_bgm = WORK / "soundscape.wav"
    build_soundscape(total_dur, twist_time, sfx_bgm)

    ass_path = WORK / "subs.ass"
    write_kinetic_ass(story["beats"], durations, story["hook_overlay_text"], twist_idx, ass_path)

    final_mp4 = WORK / "kahaani_loop_reel.mp4"
    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(raw_vid), "-i", str(clean_wav), "-i", str(sfx_bgm),
        "-filter_complex",
        f"[0:v]ass={ass_path.as_posix()}[v];[1:a]volume=1.05[vo];[2:a]volume=0.45[bg];[vo][bg]amix=inputs=2:duration=first:dropout_transition=0[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{total_dur:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        str(final_mp4),
    ], check=True)
    return final_mp4, total_dur


def send_telegram(video_path: Path, story: dict, dur: float) -> None:
    score = story.get("critic_score", "9")
    short_cap = (
        f"🔁 [KAHAANI LOOP v2 — 7:30 PM UPLOAD]\n"
        f"🎬 {story['episode_title']} ({story['sub_genre']})\n"
        f"⏱️ {dur:.1f}s | 🧠 Critic Score: {score}/10 | 📅 {NOW_IST.strftime('%d %b %Y')} ({WEEKDAY})\n\n"
        f"👇 Niche message se Caption + Pinned Comment 1-tap copy kar!"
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
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    clues = "\n".join(f"• {esc(c)}" for c in story.get("hidden_clues", []))
    kit = (
        f"🔁 <b>[KAHAANI LOOP v2 — COPY-PASTE KIT]</b>\n\n"
        f"🔄 <b>Loop QA:</b>\n"
        f"• 0:00 -> {esc(story['opening_line_00'])}\n"
        f"• End -> {esc(story['closing_bridge_line'])}\n\n"
        f"🕵️ <b>Hidden Clues:</b>\n{clues}\n\n"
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
    print("[ok] Sent v2 BEAST reel + kit to Telegram!")


if __name__ == "__main__":
    story = generate_and_critique_story()
    mp4, dur = render_video(story)
    send_telegram(mp4, story, dur)
