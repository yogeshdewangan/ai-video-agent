from services.publishing_safety import PublishingBlocked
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
    policy = load()
    platforms = [p for p in ("youtube","instagram") if policy[p.upper()+"_PUBLISH_ALLOWED"]]
    print("Publishing destinations:", ", ".join(platforms) or "none", flush=True)
    for file in sorted(Path(folder).resolve().glob("*.mp4")):
        if STOP.exists(): break
        with file.open("rb") as stream:
            digest = hashlib.file_digest(stream,"sha256").hexdigest()
        for platform in platforms:
            if STOP.exists(): break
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
            except PublishingBlocked as e:
                print('Publishing safety hold:', str(e))
            except Exception as e:
                print("Upload failed; verify remote account before retry:",str(e))
            finally:
                if platform=="instagram" and publisher: publisher.close()
    db.close()
def main():
    mode = sys.argv[1]
    if mode=="Upload directory only":
        upload_directory(sys.argv[2])
        return
    from services.restrictions import local_timestamp
    from batch_runner import BatchVideoRunner
    runner = BatchVideoRunner()
    runner.job_manager.recover_interrupted_jobs()
    while not STOP.exists():
        runner.load_topics()
        job = runner.job_manager.get_next_job()
        if job is None:
            print("Waiting for topics. Next check:",local_timestamp(time.time()+runner.idle_interval),flush=True)
            wait(runner.idle_interval)
        else:
            retry_at = runner.process_job(job)
            delay = max(runner.interval,(retry_at or 0)-time.time())
            print('Next attempt:',local_timestamp(time.time()+delay),flush=True)
            wait(delay)
if __name__=="__main__":
    main()
