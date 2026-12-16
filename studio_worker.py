from services.publishing_safety import PublishingBlocked, IndividualMediaError
import os
import sys
import time
import hashlib
import sqlite3
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(override=True)
STOP = Path(".studio-stop")
def wait(seconds):
    until = time.monotonic() + seconds
    while not STOP.exists() and time.monotonic() < until:
        time.sleep(0.5)
def upload_directory(folder):
    from publishers.youtube import YouTubePublisher
    from publishers.instagram import InstagramPublisher
    Path("database").mkdir(exist_ok=True)
    db = sqlite3.connect("database/studio_uploads.db")
    db.execute("CREATE TABLE IF NOT EXISTS uploads (digest TEXT, platform TEXT, status TEXT, media_id TEXT, PRIMARY KEY(digest,platform))")
    db.commit()
    from services.restrictions import load
    from services.publishing_safety import platform_hold
    held = set()
    policy = load()
    platforms = [p for p in ("youtube","instagram") if policy[p.upper()+"_PUBLISH_ALLOWED"]]
    print("Publishing destinations:", ", ".join(platforms) or "none", flush=True)
    for file in sorted(Path(folder).resolve().glob("*.mp4")):
        if STOP.exists(): break
        with file.open("rb") as stream:
            digest = hashlib.file_digest(stream,"sha256").hexdigest()
        for platform in platforms:
            if STOP.exists(): break
            if platform in held:
                continue
            hold = platform_hold(platform, policy)
            if hold:
                print(f'{platform}: {hold}; remaining files left untouched', flush=True)
                held.add(platform)
                continue
            if db.execute("SELECT 1 FROM uploads WHERE digest=? AND platform=?",(digest,platform)).fetchone():
                print("Already uploaded or needs review:",file.name,platform)
                continue
            publisher = None
            try:
                publisher = YouTubePublisher() if platform=="youtube" else InstagramPublisher()
                if platform=="instagram": publisher.verify_account()
                db.execute("INSERT INTO uploads VALUES (?,?,'UPLOAD_REVIEW',NULL)",(digest,platform))
                db.commit()
                if platform=="youtube":
                    media_id = publisher.upload(video_file=str(file),title=file.stem,description=file.stem,tags=[])
                else:
                    media_id = publisher.upload(video_file=str(file),caption=file.stem)
                if not media_id: raise RuntimeError("No media ID")
                db.execute("UPDATE uploads SET status='COMPLETED',media_id=? WHERE digest=? AND platform=?",(str(media_id),digest,platform))
                db.commit()
                print("Published",file.name,platform,media_id)
            except IndividualMediaError as e:
                print("Individual media failure; review required:", str(e), flush=True)
            except PublishingBlocked as e:
                if "official quota" in str(e):
                    db.execute("DELETE FROM uploads WHERE digest=? AND platform=? AND status='UPLOAD_REVIEW'", (digest,platform))
                    db.commit()
                print('Publishing safety hold:', str(e))
                held.add(platform)
            except Exception as e:
                print("Upload failed; verify remote account before retry:",str(e))
                held.add(platform)
            finally:
                if platform=="instagram" and publisher: publisher.close()
    db.close()
def main():
    mode = sys.argv[1]
    if mode=="Upload directory only":
        upload_directory(sys.argv[2])
        return
    from datetime import datetime, timedelta
    from services.restrictions import local_timestamp, load
    from services.publishing_safety import connect, platform_hold
    from batch_runner import BatchVideoRunner
    runner = BatchVideoRunner()
    runner.job_manager.recover_interrupted_jobs()
    generation_retry = 0
    last_schedule = {}
    print("Generate first, then publish on dynamic daily schedule (until 11:50 PM).", flush=True)
    while not STOP.exists():
        policy = load()
        runner.auto_publish = policy["YOUTUBE_PUBLISH_ALLOWED"]
        runner.instagram_auto_publish = policy["INSTAGRAM_PUBLISH_ALLOWED"]
        runner.load_topics()
        if time.time() >= generation_retry:
            job = runner.job_manager.next_generation_job()
            if job is not None:
                retry_at = runner.process_job(job, generate_only=True)
                if retry_at:
                    generation_retry = retry_at
                else:
                    continue
        if STOP.exists():
            break
        now = time.time()
        today = datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0)
        start = today.timestamp()
        end = (today + timedelta(hours=23,minutes=49)).timestamp()
        tomorrow = (today + timedelta(days=1)).timestamp()
        for platform in ("youtube","instagram"):
            if STOP.exists():
                break
            if not policy[platform.upper()+"_PUBLISH_ALLOWED"]:
                continue
            jobs = [j for j in runner.job_manager.get_all_jobs()
                    if j["status"] in ("GENERATED","PARTIAL")
                    and j["video_path"] and Path(j["video_path"]).is_file()
                    and j.get(platform+"_auto", 1) and j[platform+"_status"] == "PENDING" and not j[platform+"_id"]]
            if not jobs:
                continue
            if platform == "instagram":
                hold = platform_hold(platform, policy)
                if hold:
                    if last_schedule.get(platform) != hold:
                        print(f"{platform}: {hold}", flush=True)
                        last_schedule[platform] = hold
                    continue
                runner.process_job(jobs[0], only_platform=platform)
                last_schedule.pop(platform, None)
                continue
            with connect() as db:
                paused = db.execute("SELECT 1 FROM pauses WHERE platform=?", (platform,)).fetchone()
                count = db.execute("SELECT count(*) FROM attempts WHERE platform=? AND ts>=? AND ts<?",(platform,start,tomorrow)).fetchone()[0]
                last = db.execute("SELECT max(ts) FROM attempts WHERE platform=?",(platform,)).fetchone()[0]
            if paused:
                key = "paused"
                if last_schedule.get(platform) != key:
                    print(platform + ": publishing paused; review account and resume explicitly.",flush=True)
                    last_schedule[platform] = key
                continue
            remaining = min(len(jobs), max(0,policy[platform.upper()+"_DAILY_UPLOAD_LIMIT"]-count))
            now = time.time()
            if remaining == 0 or now > end:
                due = tomorrow
            elif last is None or last < start:
                due = max(now,(last or 0)+60)
            else:
                due = last + max(60,(end-last)/remaining)
                if due > end:
                    due = tomorrow
            if due > now:
                key = (int(due),remaining)
                if last_schedule.get(platform) != key:
                    print(f"{platform}: {len(jobs)} queued; {remaining} remaining today; next publishing: {local_timestamp(due)}",flush=True)
                    last_schedule[platform] = key
                continue
            print(f"{platform}: publishing queued job {jobs[0]['id']} ({remaining} remaining today)",flush=True)
            os.environ["REELZENTRIX_SCHEDULED_PUBLISH"] = "1"
            try:
                runner.process_job(jobs[0],only_platform=platform)
            finally:
                os.environ.pop("REELZENTRIX_SCHEDULED_PUBLISH",None)
            last_schedule.pop(platform,None)
        wait(30)
if __name__=="__main__":
    main()
