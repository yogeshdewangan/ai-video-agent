import json
import math
import hashlib
import os
import subprocess
import sys
import uuid
from pathlib import Path

def run(*args, cwd=None):
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",*map(str,args)],check=True,cwd=cwd)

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
    auto = spec.get("auto_duration", True)
    if not 15 <= target <= maximum:
        raise ValueError(f"Duration must be 15–{maximum} seconds")
    script = spec.get('script', '').strip()
    captions = bool(spec.get('captions', False))
    brand = ' '.join(str(spec.get('brand_name', '')).split()) if spec.get('brand_enabled') else ''
    if captions and not script:
        raise ValueError('Captions require a narration script')
    if spec.get('brand_enabled') and not 1 <= len(brand) <= 40:
        raise ValueError('Enter a brand name of 1–40 characters')
    reserve_generation()
    root = Path(__file__).resolve().parent.parent
    out = root / "output" / ("custom_"+uuid.uuid4().hex[:12])
    out.mkdir(parents=True)
    script = spec.get("script","").strip()
    audio = None
    if script:
        from services.voice_service import VoiceService
        audio = out / "voice.mp3"
        cache = root / "database" / "custom_voice_cache"
        cache.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(json.dumps([script, spec.get("language"), sorted((k,v) for k,v in os.environ.items() if k.startswith("ELEVENLABS_") and "KEY" not in k)], ensure_ascii=False).encode()).hexdigest()
        cached = cache / (key + ".mp3")
        import shutil
        print(f"Estimated narration: {len(script.split()) / 2:.0f}s (approximate)", flush=True)
        if cached.is_file() and cached.stat().st_size:
            shutil.copyfile(cached, audio)
            print("Reusing cached narration", flush=True)
        else:
            VoiceService().generate(script,audio,language=spec.get("language"))
            if duration(audio) > 0:
                temp = cache / (key + "." + uuid.uuid4().hex + ".tmp")
                shutil.copyfile(audio, temp)
                temp.replace(cached)
        actual = duration(audio)
        if not math.isfinite(actual) or actual <= 0:
            raise ValueError("Invalid narration duration")
        if auto:
            target = max(15, math.ceil(actual))
        elif actual > target and actual <= target * 1.10:
            adjusted = out / "voice_adjusted.mp3"
            run("-i", audio, "-af", f"atempo={actual / target:.6f}", adjusted)
            audio = adjusted
            target = max(target, math.ceil(duration(audio)))
        elif actual > target:
            raise ValueError(f"Narration is {actual:.1f}s; choose Auto Duration or increase duration")
        if target > maximum:
            raise ValueError(f"Narration requires {target}s; configured maximum is {maximum}s. Cached voice can be reused.")
        print(f"Final target duration: {target}s", flush=True)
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
    filters = []
    if captions:
        import shutil
        font_dir = out / "fonts"
        font_dir.mkdir(exist_ok=True)
        for font in (root / "assets" / "fonts").rglob("*"):
            if font.suffix.lower() in (".ttf", ".otf"):
                shutil.copyfile(font, font_dir / font.name)
        words = script.split()
        groups = [words[i:i+6] for i in range(0,len(words),6)]
        spoken = min(target, duration(audio))
        def stamp(seconds):
            ms = round(seconds * 1000)
            return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"
        lines = []
        offset = 0
        for i, group in enumerate(groups, 1):
            start = spoken * offset / len(words)
            offset += len(group)
            end = spoken * offset / len(words)
            lines.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{' '.join(group)}\n")
        (out / "captions.srt").write_text("\n".join(lines), encoding="utf-8")
        font_name = "Noto Sans Devanagari" if spec.get("language") == "Hindi" else "Arial"
        filters.append(f"subtitles=captions.srt:fontsdir=fonts:force_style='FontName={font_name},FontSize=18,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H80000000,BackColour=&H80000000,BorderStyle=3,Outline=2,Shadow=0,Alignment=2,MarginV=48,MarginL=24,MarginR=24'")
        print("Adding narration captions (estimated timing)", flush=True)
    if brand:
        (out / "brand.txt").write_text(brand, encoding="utf-8")
        size = min(42, max(20, int(w * 0.65 / max(1, len(brand)) / 0.65)))
        filters.append(f"drawtext=font=Arial:textfile=brand.txt:expansion=none:fontsize={size}:fontcolor=white:box=1:boxcolor=black@0.45:boxborderw=8:x=w-tw-45:y=80")
        print("Adding top-right brand watermark", flush=True)
    if filters:
        args += ["-vf", ",".join(filters), "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p"]
    else:
        args += ["-c:v", "copy"]
    run(*args,"-t",str(target),"-movflags","+faststart",final,cwd=out)
    from services.job_manager import JobManager
    platforms = [p for p in ("youtube", "instagram") if spec.get("auto_"+p, False)]
    manager = JobManager()
    job_id = manager.register_local_video(script[:100] or "Custom media",final,auto_platforms=platforms)
    print("Custom video completed:",final,flush=True)
    if platforms and job_id:
        try:
            from batch_runner import BatchVideoRunner
            from services.publishing_safety import platform_hold
            runner = BatchVideoRunner()
            policy = load()
            for p in platforms:
                if not policy[p.upper()+"_PUBLISH_ALLOWED"]:
                    print(f"{p}: queued; publishing disabled in Restrictions", flush=True)
                    continue
                hold = platform_hold(p, policy)
                if hold:
                    print(f"{p}: queued; {hold}", flush=True)
                    continue
                job = manager.get_job(job_id)
                runner.publish_platform(job, p, str(final), runner.metadata(job["topic"], str(final)))
                print(f"{p}: {manager.get_job(job_id)[p+'_status']}", flush=True)
            job = manager.get_job(job_id)
            # Keep unselected destinations available for explicit manual publishing.
            manager.update_status(job_id, "PARTIAL" if any(job[p+"_status"] != "PENDING" for p in platforms) else "GENERATED")
        except Exception as error:
            print(f"Automatic publishing could not finish ({type(error).__name__}); generated video preserved.", flush=True)
    return final

if __name__ == "__main__":
    generate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
