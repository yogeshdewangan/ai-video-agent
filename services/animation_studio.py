"""Cloud-generated illustrations and selected motion clips; local CPU assembly."""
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
    return 18 + scenes * 3 + animated * 25

def fal(endpoint, payload):
    key = os.environ["FAL_KEY"]
    headers = {"Authorization": "Key " + key}
    def request(method, url, **kwargs):
        parsed = urlsplit(url)
        if parsed.scheme != "https" or parsed.hostname != "queue.fal.run":
            raise RuntimeError("Unexpected cloud queue URL")
        response = requests.request(method, url, headers=headers, timeout=60, allow_redirects=False, **kwargs)
        if not response.ok:
            raise RuntimeError("Cloud generation request failed: HTTP " + str(response.status_code))
        return response.json()
    job = request("POST", "https://queue.fal.run/" + endpoint, json=payload)
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        status = request("GET", job["status_url"])
        if status["status"] == "COMPLETED":
            return request("GET", job["response_url"])
        if status["status"] not in ("IN_QUEUE", "IN_PROGRESS"):
            raise RuntimeError("Cloud generation failed")
        time.sleep(5)
    raise RuntimeError("Cloud request timed out; provider may still charge.")

def download(url, path):
    if urlsplit(url).scheme != "https":
        raise RuntimeError("Invalid media URL")
    with requests.get(url, stream=True, timeout=90) as response:
        response.raise_for_status()
        size = 0
        with path.open("wb") as f:
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > 100 * 1024 * 1024:
                    raise RuntimeError("Media exceeds size limit")
                f.write(chunk)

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
    if not all(os.getenv(k) for k in ("FAL_KEY","ANTHROPIC_API_KEY","ELEVENLABS_API_KEY","ELEVENLABS_VOICE_ID")):
        raise ValueError("Configure FAL_KEY, Claude and ElevenLabs credentials in Settings")
    reserve_generation()
    out = ROOT / "output" / ("animation_" + uuid.uuid4().hex[:12])
    out.mkdir(parents=True)
    count = (seconds + 5) // 6
    print("Planning original animated story", flush=True)
    response = Anthropic(max_retries=0).messages.create(
        model=os.getenv("CLAUDE_MODEL","claude-sonnet-4-6").removeprefix("anthropic/"),
        max_tokens=3000,
        messages=[{"role":"user","content":f"""Create an original fictional block-style 3D cartoon story, no branded characters.
Topic: {spec['topic'][:1000]}
Language: {spec['language']}. Duration: {seconds} seconds. Exactly {count} scenes.
Return only JSON object with character_description (English, consistent appearance) and scenes array.
Each scene has narration (short spoken line in requested language), image_prompt (English, {composition} 3D scene), motion_prompt (English).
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
        print("Requesting FLUX scene image", flush=True)
        image = fal("fal-ai/flux/schnell",{"prompt": f"Original colorful block-style 3D cartoon, {composition} composition. "+plan["character_description"]+" "+scene["image_prompt"],"image_size":"landscape_16_9" if w>h else "portrait_16_9","num_images":1})
        still = out/f"scene_{i:03d}.jpg"
        download(image["images"][0]["url"],still)
        if i < animated:
            print("Requesting Kling animation", flush=True)
            video = fal("fal-ai/kling-video/v2.1/standard/image-to-video",{"image_url":image["images"][0]["url"],"prompt":scene["motion_prompt"],"duration":"5"})
            media = out/f"motion_{i:03d}.mp4"
            download(video["video"]["url"],media)
            inputs = ["-stream_loop","-1","-i",media]
            vf = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps=30,setsar=1"
        else:
            inputs = ["-loop","1","-framerate","30","-i",still]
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
