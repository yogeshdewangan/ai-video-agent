"""Pixabay cartoon media with local CPU animation and narration."""
import json
import os
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
import requests
from dotenv import load_dotenv
from services.custom_media import run, duration

ROOT = Path(__file__).resolve().parent.parent

def estimate(seconds, animated):
    scenes = (seconds + 5) // 6
    return max(5, (seconds + 1) // 2)

def generate(spec):
    load_dotenv(ROOT / ".env", override=True)
    from anthropic import Anthropic
    from services.voice_service import VoiceService
    from services.restrictions import reserve_generation
    w,h = (1920,1080) if spec.get("ratio")=="16:9" else (1080,1920)
    composition = "landscape" if w>h else "vertical"
    seconds, animated = int(spec["duration"]), int(spec["animated"])
    if not 15 <= seconds <= 90 or not 0 <= animated <= 3:
        raise ValueError("Invalid duration or animated scene count")
    if estimate(seconds, animated) > float(spec["budget"]):
        raise ValueError("Estimated cost exceeds selected budget")
    if not all(os.getenv(k) for k in ("PIXABAY_API_KEY","ANTHROPIC_API_KEY","ELEVENLABS_API_KEY","ELEVENLABS_VOICE_ID")):
        raise ValueError("Configure PIXABAY_API_KEY, Claude and ElevenLabs credentials in Settings")
    from services.media_service import MediaService
    media_service = MediaService()
    reserve_generation()
    out = ROOT / "output" / ("animation_" + uuid.uuid4().hex[:12])
    out.mkdir(parents=True)
    count = (seconds + 5) // 6
    print("Planning original animated story", flush=True)
    response = Anthropic(max_retries=0).messages.create(
        model=os.getenv("CLAUDE_MODEL","claude-sonnet-4-6").removeprefix("anthropic/"),
        max_tokens=3000,
        messages=[{"role":"user","content":f"""Create an original fictional cartoon story suitable for existing stock illustrations, no branded characters.
Visual style: {spec.get("style","Block-style cartoon")}.
Topic: {spec['topic'][:1000]}
Language: {spec['language']}. Duration: {seconds} seconds. Exactly {count} scenes.
Return only JSON object with character_description (English, consistent appearance) and scenes array.
Each scene has narration (short spoken line in requested language), image_prompt (English, short Pixabay search keywords, 2-5 words including cartoon subject), motion_prompt (English, alternative short Pixabay cartoon search keywords).
Keep each spoken line short enough for about {seconds/count:.1f} seconds. No markdown."""}])
    raw = "".join(b.text for b in response.content if b.type == "text").strip()
    if raw.startswith("```"):
        raw = raw.split("\n",1)[1].rsplit("```",1)[0]
    plan = json.loads(raw)
    scenes = plan["scenes"]
    if len(scenes) != count or any(not all(isinstance(s.get(k),str) and s[k].strip() for k in ("narration","image_prompt","motion_prompt")) for s in scenes):
        raise ValueError("Invalid story plan")
    if sum(len(s["narration"]) for s in scenes) > 1800:
        raise ValueError("Narration exceeds budget assumptions")
    (out/"plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
    selected = []
    used = set()
    for i, scene in enumerate(scenes):
        print(f"Finding Pixabay cartoon media for scene {i+1}/{count}",flush=True)
        queries = list(dict.fromkeys([scene["image_prompt"][:100],scene["motion_prompt"][:100]]))
        candidates = []
        for query in queries:
            if i < animated:
                candidates = media_service.search_videos(query,video_type="animation")
            if not candidates:
                candidates = media_service.search_photos(query,image_type="illustration")
            if candidates:
                break
        if not candidates:
            raise RuntimeError(f"No suitable Pixabay cartoon media for scene {i+1}; try a simpler story or style.")
        asset = next((a for a in candidates if (a.media_type,a.asset_id) not in used),candidates[0])
        used.add((asset.media_type,asset.asset_id))
        media_path = Path(media_service.download(asset,out))
        selected.append((asset,media_path))
    (out/"media_sources.json").write_text(json.dumps([{"source":a.source_url,"creator":a.creator,"tags":a.tags} for a,p in selected],ensure_ascii=False,indent=2),encoding="utf-8")
    voice = VoiceService()
    clips = []
    per = seconds / count
    for i, scene in enumerate(scenes):
        print(f"Generating scene {i+1}/{count}",flush=True)
        audio = out/f"voice_{i:03d}.mp3"
        voice.generate(scene["narration"],audio,language=spec["language"])
        print("Checking narration duration", flush=True)
        length = max(per,duration(audio)+0.2)
        if length > per+3:
            raise ValueError("Narration too long for scene")
        asset, media = selected[i]
        print(f"Using Pixabay {asset.media_type}: {asset.asset_id}",flush=True)
        if asset.media_type == "video":
            inputs = ["-stream_loop","-1","-i",media]
            vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps=30,setsar=1"
        else:
            inputs = ["-loop","1","-framerate","30","-i",media]
            vf = f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},zoompan=z='min(zoom+0.0005,1.12)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps=30,setsar=1"
        clip = out/f"clip_{i:03d}.mp4"
        print("Assembling scene with FFmpeg", flush=True)
        run(*inputs,"-i",audio,"-map","0:v:0","-map","1:a:0","-vf",vf,"-af","apad","-t",str(length),"-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-ac","2",clip)
        clips.append(clip)
    listing = out/"concat.txt"
    listing.write_text("".join("file '"+p.name+"'\n" for p in clips),encoding="utf-8")
    final = out/"final_video.mp4"
    run("-f","concat","-safe","1","-i",listing,"-c","copy","-movflags","+faststart",final)
    from services.job_manager import JobManager
    JobManager().register_local_video(spec["topic"][:100],final)
    print("Animation completed:",final,flush=True)

if __name__ == "__main__":
    try:
        generate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
    except Exception as exc:
        message = str(exc)
        for name, value in os.environ.items():
            if value and any(part in name for part in ("KEY", "TOKEN", "SECRET")):
                message = message.replace(value, "[REDACTED]")
        print("Animation failed:", type(exc).__name__, message, flush=True)
        sys.exit(1)
