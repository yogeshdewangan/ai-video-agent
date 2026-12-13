import json
import subprocess
import sys
import uuid
from pathlib import Path

def run(*args):
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",*map(str,args)],check=True)

def duration(path):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(path)],text=True).strip())

def generate(spec):
    from PIL import Image, ImageOps
    from dotenv import load_dotenv
    load_dotenv(override=True)
    w,h = (1920,1080) if spec.get("ratio")=="16:9" else (1080,1920)
    files = [Path(p).resolve() for p in spec["files"]]
    if not files or any(not p.is_file() for p in files):
        raise ValueError("Select existing media files")
    from services.restrictions import load, reserve_generation
    maximum = load()["CUSTOM_MAX_DURATION"]
    target = int(spec["duration"])
    if not 15 <= target <= maximum:
        raise ValueError("Duration must be 15–60 seconds")
    reserve_generation()
    root = Path(__file__).resolve().parent.parent
    out = root / "output" / ("custom_"+uuid.uuid4().hex[:12])
    out.mkdir(parents=True)
    script = spec.get("script","").strip()
    audio = None
    if script:
        from services.voice_service import VoiceService
        audio = out / "voice.mp3"
        VoiceService().generate(script,audio,language=spec.get("language"))
        actual = duration(audio)
        if actual > target + 10 or actual > maximum:
            raise ValueError(f"Narration is {actual:.1f}s; shorten script or increase duration")
        target = max(target,actual)
    per = target / len(files)
    clips = []
    for i,p in enumerate(files):
        print(f"Rendering media {i+1}/{len(files)}: {p.name}",flush=True)
        clip = out / f"clip_{i:03d}.mp4"
        if p.suffix.lower() in {".jpg",".jpeg",".png",".webp",".bmp"}:
            still = out / f"still_{i:03d}.png"
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((w,h))
                im.save(still)
            inputs = ["-loop","1","-framerate","30","-i",still]
        else:
            inputs = ["-stream_loop","-1","-i",p]
        run(*inputs,"-t",f"{per:.6f}","-map","0:v:0","-an","-vf",f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p","-c:v","libx264","-preset","fast","-crf","20",clip)
        clips.append(clip)
    listing = out / "concat.txt"
    listing.write_text("".join("file '"+p.name+"'\n" for p in clips),encoding="utf-8")
    final = out / "final_video.mp4"
    args = ["-f","concat","-safe","1","-i",listing]
    if audio:
        args += ["-i",audio,"-map","0:v:0","-map","1:a:0","-af","apad","-c:a","aac","-b:a","128k"]
    else:
        args += ["-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-map","0:v:0","-map","1:a:0","-c:a","aac"]
    run(*args,"-t",str(target),"-c:v","copy","-movflags","+faststart",final)
    from services.job_manager import JobManager
    JobManager().register_local_video(script[:100] or "Custom media",final)
    print("Custom video completed:",final,flush=True)
    return final

if __name__ == "__main__":
    generate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
