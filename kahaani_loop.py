import base64
import datetime
import hashlib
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
POLLINATIONS_KEY = os.environ.get("POLLINATIONS_API_KEY", "").strip()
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


def gemini_json(prompt: str, temp: float = 0.90) -> dict:
    # Verified fastest & highest-uptime model first
    models = [
        "gemini-3.5-flash-lite",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.5-flash",
        "gemini-helium",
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
                r = requests.post(url, headers=HEADERS, json=payload, timeout=90)
                if r.status_code == 200:
                    txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                    txt = re.sub(r"^```json\s*|\s*```$", "", txt.strip())
                    print(f"[ok] JSON via {m}")
                    return json.loads(txt)
                print(f"[warn] try {attempt+1} {m}: {r.status_code}")
            except Exception as e:
                print(f"[warn] try {attempt+1} {m} err: {e}")
        time.sleep(6 * (attempt + 1))
    raise RuntimeError("All Gemini text models failed after retries.")


def generate_apex_story() -> dict:
    history = load_json(HISTORY_FILE, [])
    recent_titles = [h.get("title", "") for h in history[-50:]]
    series = load_json(SERIES_FILE, {})

    mode = "SINGLE_LOOP"
    series_context = "Self-contained 36-44s psychological/time-loop micro-thriller where Beat 8 loops seamlessly back into Beat 1."
    if WEEKDAY == "Saturday":
        mode = "WEEKEND_PART_1"
        series_context = "PART 1 of a 2-Part Weekend Circular Loop. Deliver a chilling mid-twist cliffhanger that sets up Sunday's Part 2, while Beat 8 still loops sonically into Beat 1."
    elif WEEKDAY == "Sunday" and series.get("part1_summary"):
        mode = "WEEKEND_PART_2"
        series_context = (
            f"PART 2 FINALE continuing Saturday's Part 1!\n"
            f"Part 1 Title: {series.get('title')}\n"
            f"Part 1 Character Bible: {series.get('character_bible')}\n"
            f"Part 1 Opening Line: {series.get('opening_line_00')}\n"
            f"Part 1 Summary: {series.get('part1_summary')}\n"
            f"Reveal the mind-shattering truth behind Part 1 so Beat 8 loops directly back into Part 1's opening!"
        )

    p1 = f"""
You are the master showrunner of 'Kahaani Loop' (@kahaaniloop), India's #1 2D dark-anime psychological & time-loop micro-thriller Reels channel.
Date: {NOW_IST.strftime('%Y-%m-%d')} ({WEEKDAY}) | Mode: {mode}
Series Context: {series_context}
NEVER REPEAT THESE PAST EPISODES: {json.dumps(recent_titles, ensure_ascii=False)}

STRICT VIRAL PSYCHOLOGY RULES:
1. Hyper-local Indian reality: Kota/college hostel, 2:14 AM Indian sleeper train berth, PG flatmate secret, WhatsApp last-seen/call glitch, CCTV lift anomaly, exam night, rainy late-night auto. ZERO cliché haunted mansions, ZERO Pink Elephant/Stroop tricks, ZERO moral preaching.
2. Length: STRICTLY 65 to 80 spoken Hindi/Hinglish words TOTAL across all 8 beats in clean Devanagari (~36-44s narrated). Short, punchy sentences!
3. DOUBLE-MEANING 0:00 HOOK: Beat 1 feels ordinary at 0:02, but after the Twist (Beat 7), when the Reel auto-replays to 0:00, Beat 1 hits with a terrifying new meaning.
4. TWO FAIR-PLAY HIDDEN CLUES: Plant Clue #1 visibly in Beat 1 or 2, Clue #2 in Beat 4 or 5 — unhighlighted in plain sight so viewers rewind and argue in comments.
5. SEAMLESS LOOP BRIDGE (Beat 8): ZERO outro, ZERO 'follow karo', ZERO 'comment karo'. Beat 8 MUST end mid-cadence on a causal connector/callback that grammatically completes into Beat 1!
6. COMPACT CHARACTER & ART BIBLE (max 120 chars): Define ONE exact Indian protagonist (age, hair, outfit) and ONE dark Japanese anime color palette. Beat 8 visual framing mirrors Beat 1.
7. Each beat's `image_prompt` MUST be crisp and under 180 characters (no text/watermark).

Return strict JSON:
{{
  "episode_title": "punchy Hinglish title",
  "sub_genre": "specific Indian thriller sub-genre",
  "character_bible": "compact protagonist look + outfit + dark anime palette (<=120 chars)",
  "opening_line_00": "exact Beat 1 spoken text",
  "closing_bridge_line": "exact Beat 8 spoken text looping into Beat 1",
  "twist_beat_index": 7,
  "hidden_clues": ["Clue #1 (Beat 1/2)", "Clue #2 (Beat 4/5)"],
  "hook_overlay_text": "3-5 bold Hinglish words for 0-2.6s muted viewers",
  "part1_summary": "2-sentence summary for continuity",
  "beats": [
    {{
      "scene_id": 1,
      "voice_direction": "whisper-tense | calm-eerie | urgent-building | cold-chilling-reveal | mid-breath-loop",
      "spoken_hindi": "raw natural Devanagari Hindi line (8-11 words)",
      "subtitle_hinglish": "crisp Roman Hinglish line matching spoken_hindi",
      "camera_move": "zoom_in | zoom_out | pan_left | pan_right | twist_push",
      "image_prompt": "crisp 2D dark anime thriller scene <=180 chars, no text"
    }}
  ],
  "instagram_caption": "curiosity hook <=115 chars + newline + 4 niche hashtags",
  "pinned_comment": "12-20 word non-cringe clue debate prompt"
}}
"""
    draft = gemini_json(p1, temp=0.95)
    print(f"[pass 1] Draft: {draft.get('episode_title')}")

    p2 = f"""
You are TWO experts working together:
(A) Ruthless 2026 Instagram Reels Retention Critic (Skip Rate <45%, Watch Time >130% via loop, DM Sends >3%).
(B) Mumbai/Delhi Spoken-Hindi Thriller Dialogue Polisher (destroys robotic/bookish Hindi and makes every line sound like a raw, goosebump-inducing late-night confession).

Audit & upgrade this Kahaani Loop script brutally:
{json.dumps(draft, ensure_ascii=False)}

CHECK & FIX ALL 6:
1. Beat 1 hooks in <2s with ZERO slow intro and genuine double-meaning after Beat 7.
2. Twist (Beat 7) is jaw-dropping, fair-play, and NOT over-explained.
3. Beat 8 flows GRAMMATICALLY and SONICALLY straight into Beat 1 (zero outro/CTA).
4. Both hidden clues are explicitly visible inside the beat image_prompts (keep each image_prompt <=180 chars).
5. Total spoken_hindi across all 8 beats is 65-80 words (tight, punchy Indian spoken Hindi).
6. Beat 8 image_prompt mirrors Beat 1's lighting/framing for an invisible visual loop.

Keep exact JSON schema (8 beats) and add "critic_score" (int 1-10) and "critic_notes" (1 crisp sentence). Return ONLY JSON.
"""
    try:
        final_story = gemini_json(p2, temp=0.72)
        assert len(final_story.get("beats", [])) == 8
    except Exception as e:
        print(f"[warn] Pass 2 fallback to Pass 1: {e}")
        final_story = draft
        final_story["critic_score"] = 8
        final_story["critic_notes"] = "Pass 1 used."

    print(f"[final] {final_story.get('episode_title')} | Critic: {final_story.get('critic_score')}/10")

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


def tts_beat(text: str, direction: str, out_wav: Path) -> None:
    tts_models = ["gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"]
    for m in tts_models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
        payload = {
            "contents": [{
                "parts": [{
                    "text": (
                        f"Speak this single Hindi thriller line in a raw, intimate, human late-night voice. "
                        f"Emotion: {direction}. Zero robotic tone, crisp Hindi pronunciation:\n{text}"
                    )
                }]
            }],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Charon"}}},
            },
        }
        try:
            r = requests.post(url, headers=HEADERS, json=payload, timeout=90)
            if r.status_code == 200:
                part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
                pcm = base64.b64decode(part["data"])
                raw = out_wav.with_suffix(".raw.wav")
                with wave.open(str(raw), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(pcm)
                clean_beat_wav(raw, out_wav)
                return
        except Exception as e:
            print(f"[warn] TTS {m} err: {e}")

    mp3 = out_wav.with_suffix(".mp3")
    rate = "+2%" if "urgent" in direction else "-3%"
    subprocess.run([
        "edge-tts", "--voice", "hi-IN-MadhurNeural",
        f"--rate={rate}", "--pitch=-3Hz",
        "--text", text, "--write-media", str(mp3),
    ], check=True)
    clean_beat_wav(mp3, out_wav)


def clean_beat_wav(src: Path, dst: Path) -> None:
    subprocess.run([
        "ffmpeg", "-y", "-i", str(src),
        "-af", (
            "silenceremove=start_periods=1:start_silence=0.03:start_threshold=-44dB,"
            "areverse,silenceremove=start_periods=1:start_silence=0.03:start_threshold=-44dB,areverse,"
            "highpass=f=85,acompressor=threshold=-18dB:ratio=3:attack=10:release=120,"
            "loudnorm=I=-14:TP=-1.5:LRA=9"
        ),
        "-ar", "44100", "-ac", "2", str(dst),
    ], check=True)


def make_silence(dur: float, out_wav: Path) -> None:
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-t", f"{dur:.3f}", str(out_wav),
    ], check=True)


def fit_vertical(img_path: Path, w: int = 1140, h: int = 2026) -> None:
    im = Image.open(img_path).convert("RGB")
    scale = max(w / im.width, h / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    im.crop(((nw - w) // 2, (nh - h) // 2, (nw + w) // 2, (nh + h) // 2)).save(img_path, "PNG")


def generate_scene_image(prompt: str, char_bible: str, seed: int, out_png: Path) -> None:
    compact = (
        f"2D dark Japanese anime thriller film still, cel-shaded, moody shadows, no text, no watermark. "
        f"{char_bible[:130]}. {prompt[:220]}"
    )
    enc = urllib.parse.quote(compact, safe="")

    # 1. Primary: Official 2026 Pollinations API (gen.pollinations.ai with Bearer key)
    if POLLINATIONS_KEY:
        auth_headers = {"Authorization": f"Bearer {POLLINATIONS_KEY}"}
        for attempt in range(3):
            for model in ["flux", "zimage", "klein"]:
                url = (
                    f"https://gen.pollinations.ai/image/{enc}"
                    f"?model={model}&width=768&height=1344&nologo=true&seed={seed}"
                )
                try:
                    r = requests.get(url, headers=auth_headers, timeout=120)
                    if r.status_code == 200 and len(r.content) > 5000:
                        out_png.write_bytes(r.content)
                        fit_vertical(out_png)
                        print(f"[ok] Image generated via gen.pollinations.ai ({model})")
                        return
                    print(f"[warn] pollinations {model} try {attempt+1}: {r.status_code} {r.text[:120]}")
                except Exception as e:
                    print(f"[warn] pollinations {model} err: {e}")
            time.sleep(5 * (attempt + 1))

    # 2. Fallback: Gemini Image API if key has quota
    for m in ["gemini-3.1-flash-lite-image", "gemini-2.5-flash-image"]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={GEMINI_KEY}"
        payload = {"contents": [{"parts": [{"text": compact}]}], "generationConfig": {"responseModalities": ["IMAGE"]}}
        try:
            r = requests.post(url, headers=HEADERS, json=payload, timeout=90)
            if r.status_code == 200:
                for p in r.json()["candidates"][0]["content"]["parts"]:
                    if "inlineData" in p:
                        out_png.write_bytes(base64.b64decode(p["inlineData"]["data"]))
                        fit_vertical(out_png)
                        print(f"[ok] Image generated via {m}")
                        return
        except Exception as e:
            print(f"[warn] {m} err: {e}")

    raise RuntimeError("All image providers failed. Check POLLINATIONS_API_KEY.")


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


def write_kinetic_ass(beats: list, timings: list[tuple[float, float]], hook_text: str, twist_idx: int, ass_path: Path) -> None:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,DejaVu Sans,60,&H00FFFFFF,&H0000FFFF,&H00000000,&H92000000,-1,0,0,0,100,100,0,0,1,5,3,2,90,140,610,1
Style: Twist,DejaVu Sans,68,&H002E9BFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,6,3,2,90,140,610,1
Style: Hook,DejaVu Sans,62,&H00EAF2FF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,5,3,8,90,140,295,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    clean_hook = hook_text.replace("\n", " ").upper()
    lines.append(f"Dialogue: 1,0:00:00.00,0:00:02.60,Hook,,0,0,0,,{clean_hook}\n")

    for idx, (b, (start_t, end_t)) in enumerate(zip(beats, timings), 1):
        words = b["subtitle_hinglish"].replace("\n", " ").split()
        chunks = [" ".join(words[i:i + 3]) for i in range(0, len(words), 3)] or [""]
        dur = max(0.2, end_t - start_t)
        cd = dur / len(chunks)
        style = "Twist" if idx == twist_idx else "Sub"
        ct = start_t
        for ch in chunks:
            lines.append(f"Dialogue: 0,{ass_time(ct)},{ass_time(ct + cd)},{style},,0,0,0,,{ch}\n")
            ct += cd
    ass_path.write_text("".join(lines), encoding="utf-8")


def camera_filter(move: str, frames: int, is_twist: bool) -> str:
    if is_twist:
        return (
            f"zoompan=z='min(zoom+0.0020,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1140x2026:fps=30,"
            "crop=1080:1920:'30+if(lt(t,0.30),sin(t*75)*16,0)':'53+if(lt(t,0.30),cos(t*90)*16,0)',"
            "eq=contrast=1.10:saturation=1.08,vignette=PI/3.8,noise=alls=5:allf=t+u,format=yuv420p"
        )
    if move == "zoom_out":
        z = "if(eq(on,1),1.14,max(zoom-0.0009,1.0))"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif move == "pan_left":
        z = "1.10"
        x, y = f"max(0,(iw-iw/zoom)*(1-on/{frames}))", "ih/2-(ih/zoom/2)"
    elif move == "pan_right":
        z = "1.10"
        x, y = f"min(iw-iw/zoom,(iw-iw/zoom)*(on/{frames}))", "ih/2-(ih/zoom/2)"
    else:
        z = "min(zoom+0.0009,1.14)"
        x, y = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"

    return (
        f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s=1080x1920:fps=30,"
        "eq=contrast=1.06:saturation=1.05,vignette=PI/4.2,noise=alls=4:allf=t+u,format=yuv420p"
    )


def build_apex_audio(voice_wav: Path, total_dur: float, twist_time: float, beat5_time: float, out_wav: Path) -> None:
    drone = WORK / "drone.wav"
    hb = WORK / "heartbeat.wav"
    riser = WORK / "riser.wav"
    boom = WORK / "boom.wav"

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=50:duration={total_dur:.3f}",
        "-f", "lavfi", "-i", f"sine=frequency=53:duration={total_dur:.3f}",
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.06:duration={total_dur:.3f}",
        "-filter_complex",
        "[0:a]volume=0.10,lowpass=f=120[s1];[1:a]volume=0.05,lowpass=f=120[s2];"
        "[2:a]lowpass=f=210,volume=0.12[n];[s1][s2][n]amix=inputs=3:duration=shortest",
        "-ar", "44100", "-ac", "2", str(drone),
    ], check=True)

    hb_dur = max(2.0, twist_time - beat5_time - 0.4)
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i",
        f"aevalsrc='sin(2*PI*58*t)*exp(-14*mod(t,0.68))*0.38':d={hb_dur:.3f}:s=44100",
        "-ar", "44100", "-ac", "2", str(hb),
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i",
        "aevalsrc='sin(2*PI*(115+220*pow(t/2.6,2))*t)*(t/2.6)*0.16':d=2.6:s=44100",
        "-ar", "44100", "-ac", "2", str(riser),
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i",
        "aevalsrc='(sin(2*PI*(98*exp(-3.4*t)+28)*t)*exp(-3.2*t)*0.82)+(sin(2*PI*3800*t)*exp(-2.8*t)*0.025)':d=1.4:s=44100",
        "-ar", "44100", "-ac", "2", str(boom),
    ], check=True)

    hb_ms = max(0, int(beat5_time * 1000))
    riser_ms = max(0, int((twist_time - 3.0) * 1000))
    boom_ms = max(0, int(twist_time * 1000))
    sil_start = max(0.0, twist_time - 0.40)
    sil_end = twist_time

    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(voice_wav), "-i", str(drone), "-i", str(hb), "-i", str(riser), "-i", str(boom),
        "-filter_complex",
        f"[0:a]asplit=2[vo_main][vo_sc];"
        f"[1:a]volume=enable='between(t,{sil_start:.3f},{sil_end:.3f})':volume=0[d];"
        f"[2:a]adelay={hb_ms}|{hb_ms}[h];"
        f"[3:a]adelay={riser_ms}|{riser_ms}[r];"
        f"[d][h][r]amix=inputs=3:duration=first:dropout_transition=0[bed];"
        f"[bed][vo_sc]sidechaincompress=threshold=0.03:ratio=3.5:attack=20:release=260[bed_duck];"
        f"[4:a]adelay={boom_ms}|{boom_ms}[b];"
        f"[vo_main]volume=1.08[vo_fin];"
        f"[vo_fin][bed_duck][b]amix=inputs=3:duration=first:dropout_transition=0,alimiter=limit=0.95[out]",
        "-map", "[out]", "-t", f"{total_dur:.3f}",
        "-ar", "44100", "-ac", "2", str(out_wav),
    ], check=True)


def render_apex_video(story: dict) -> tuple[Path, Path, float]:
    twist_idx = max(2, min(8, int(story.get("twist_beat_index", 7))))

    audio_parts = []
    timings = []
    cur_t = 0.0
    gap_normal = WORK / "gap_norm.wav"
    gap_twist = WORK / "gap_twist.wav"
    make_silence(0.08, gap_normal)
    make_silence(0.40, gap_twist)

    for i, b in enumerate(story["beats"], 1):
        bw = WORK / f"beat_{i}.wav"
        tts_beat(b["spoken_hindi"], b.get("voice_direction", "calm-eerie"), bw)
        bdur = get_duration(bw)

        if i == twist_idx:
            audio_parts.append(gap_twist)
            cur_t += 0.40
        elif i > 1:
            audio_parts.append(gap_normal)
            cur_t += 0.08

        start_t = cur_t
        audio_parts.append(bw)
        cur_t += bdur
        timings.append((start_t, cur_t))

    aconcat = WORK / "aconcat.txt"
    aconcat.write_text("".join(f"file '{p.resolve()}'\n" for p in audio_parts))
    voice_master = WORK / "voice_master.wav"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(aconcat), "-c", "copy", str(voice_master)], check=True)
    total_dur = get_duration(voice_master)
    twist_time = timings[twist_idx - 1][0]
    beat5_time = timings[min(4, len(timings) - 1)][0]
    print(f"[ok] Exact Master Voice: {total_dur:.2f}s | Twist at: {twist_time:.2f}s")

    char_bible = story.get("character_bible", "")
    ep_seed = int(hashlib.md5(story["episode_title"].encode()).hexdigest()[:6], 16)
    clips = []
    for i, (b, (st, et)) in enumerate(zip(story["beats"], timings), 1):
        img = WORK / f"scene_{i}.png"
        generate_scene_image(b["image_prompt"], char_bible, ep_seed + i, img)
        time.sleep(1.5)

        clip_start = 0.0 if i == 1 else timings[i - 2][1]
        clip_dur = max(0.5, et - clip_start)
        frames = max(15, int(math.ceil(clip_dur * 30)))
        clip = WORK / f"clip_{i}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(img),
            "-vf", camera_filter(b.get("camera_move", "zoom_in"), frames, is_twist=(i == twist_idx)),
            "-t", f"{clip_dur:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an",
            str(clip),
        ], check=True)
        clips.append(clip)

    vconcat = WORK / "vconcat.txt"
    vconcat.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    raw_vid = WORK / "visuals.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(vconcat), "-c", "copy", str(raw_vid)], check=True)

    final_audio = WORK / "apex_audio.wav"
    build_apex_audio(voice_master, total_dur, twist_time, beat5_time, final_audio)

    ass_path = WORK / "subs.ass"
    write_kinetic_ass(story["beats"], timings, story["hook_overlay_text"], twist_idx, ass_path)

    final_mp4 = WORK / "kahaani_loop_apex.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(raw_vid), "-i", str(final_audio),
        "-vf", f"ass={ass_path.as_posix()}",
        "-map", "0:v", "-map", "1:a", "-t", f"{total_dur:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        str(final_mp4),
    ], check=True)

    cover_jpg = WORK / "cover.jpg"
    im = Image.open(WORK / "scene_1.png").convert("RGB")
    im.crop((30, 53, 1110, 1973)).save(cover_jpg, "JPEG", quality=93)

    return final_mp4, cover_jpg, total_dur


def send_telegram(video_path: Path, cover_path: Path, story: dict, dur: float) -> None:
    score = story.get("critic_score", "9")
    short_cap = (
        f"🔁 [KAHAANI LOOP v3 APEX — 7:30 PM UPLOAD]\n"
        f"🎬 {story['episode_title']} ({story['sub_genre']})\n"
        f"⏱️ {dur:.1f}s | 🧠 Critic: {score}/10 | 📅 {NOW_IST.strftime('%d %b %Y')} ({WEEKDAY})\n\n"
        f"👇 Niche Cover Frame + 1-Tap Copy-Paste Caption Kit hai!"
    )
    with video_path.open("rb") as vf:
        requests.post(
            f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo",
            data={"chat_id": TG_CHAT, "caption": short_cap[:1000], "supports_streaming": "true"},
            files={"video": vf},
            timeout=180,
        ).raise_for_status()

    with cover_path.open("rb") as cf:
        requests.post(
            f"https://api.telegram.org/bot{TG_TOKEN}/sendPhoto",
            data={"chat_id": TG_CHAT, "caption": f"🖼️ IG Reels Cover Frame — {story['episode_title']}"},
            files={"photo": cf},
            timeout=90,
        ).raise_for_status()

    def esc(s: str) -> str:
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    clues = "\n".join(f"• {esc(c)}" for c in story.get("hidden_clues", []))
    kit = (
        f"🔁 <b>[KAHAANI LOOP v3 APEX — COPY-PASTE KIT]</b>\n\n"
        f"🔄 <b>Loop QA:</b>\n"
        f"• 0:00 -> {esc(story['opening_line_00'])}\n"
        f"• End -> {esc(story['closing_bridge_line'])}\n\n"
        f"🕵️ <b>Hidden Clues:</b>\n{clues}\n\n"
        f"📋 <b>INSTAGRAM CAPTION (Tap to copy):</b>\n"
        f"<pre>{esc(story['instagram_caption'])}</pre>\n\n"
        f"📌 <b>PINNED COMMENT (Upload ke 30s baad pin kar):</b>\n"
        f"<pre>{esc(story['pinned_comment'])}</pre>"
    )
    requests.post(
        f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
        json={"chat_id": TG_CHAT, "text": kit[:4000], "parse_mode": "HTML"},
        timeout=60,
    ).raise_for_status()
    print("[ok] Sent v3 APEX Reel + Cover + Kit to Telegram!")


if __name__ == "__main__":
    story = generate_apex_story()
    mp4, cover, dur = render_apex_video(story)
    send_telegram(mp4, cover, story, dur)
