"""Conservative local publishing guard shared by all upload entry points."""
import os
import time
import sqlite3
import hashlib
import functools
import argparse
from datetime import datetime, timedelta
from pathlib import Path

class PublishingBlocked(RuntimeError):
    pass

class IndividualMediaError(RuntimeError):
    """Media-specific failure before publication; never automatically retry."""


def digest(file):
    with open(file, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def connect():
    path = Path(__file__).resolve().parent.parent / "database" / "publishing_safety.db"
    path.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(path, timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS attempts (platform TEXT, digest TEXT, ts REAL, state TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS approvals (platform TEXT, digest TEXT, PRIMARY KEY(platform,digest))")
    db.execute("CREATE TABLE IF NOT EXISTS pauses (platform TEXT PRIMARY KEY, until REAL)")
    db.execute("CREATE TABLE IF NOT EXISTS quota_wait (platform TEXT PRIMARY KEY, until REAL)")
    db.commit()
    return db

def platform_hold(platform, policy=None):
    """Read platform-wide holds before selecting or preparing another upload."""
    from services.restrictions import load
    policy = policy or load()
    prefix = platform.upper()
    now = time.time()
    today = datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0)
    tomorrow = (today+timedelta(days=1)).timestamp()
    with connect() as db:
        row = db.execute("SELECT until FROM pauses WHERE platform=?", (platform,)).fetchone()
        if row:
            if platform == "instagram":
                return "paused; verify account and explicitly resume (no fixed cooldown required)"
            return "paused; review account and explicitly resume; cooldown until " + str(datetime.fromtimestamp(row[0]))
        wait = db.execute("SELECT until FROM quota_wait WHERE platform=?", (platform,)).fetchone()
        if wait and wait[0] > now:
            return "official quota reached; recheck at " + str(datetime.fromtimestamp(wait[0]))
        count = db.execute("SELECT count(*) FROM attempts WHERE platform=? AND ts>=? AND ts<?",(platform,today.timestamp(),tomorrow)).fetchone()[0]
        last = db.execute("SELECT max(ts) FROM attempts WHERE platform=?",(platform,)).fetchone()[0]
    interval = 60 if os.getenv("REELZENTRIX_SCHEDULED_PUBLISH") == "1" else policy[prefix+"_MIN_UPLOAD_INTERVAL_SECONDS"]
    if platform != "instagram" and (count >= policy[prefix+"_DAILY_UPLOAD_LIMIT"] or now >= (today+timedelta(hours=23,minutes=50)).timestamp()):
        return "daily publishing limit/window reached; next eligible " + str(datetime.fromtimestamp(max(tomorrow,(last or 0)+interval)))
    if last is not None and now < last+interval:
        return "publishing interval reached; next eligible " + str(datetime.fromtimestamp(last+interval))
    return None

def guarded(platform):
    def decorate(fn):
        @functools.wraps(fn)
        def wrapped(self, video_file, *args, **kwargs):
            from services.restrictions import apply
            policy = apply()
            prefix = platform.upper()
            if os.getenv(prefix + "_PUBLISH_ALLOWED", "false").lower() != "true":
                raise PublishingBlocked(platform + ": publishing disabled by safety settings")
            limit = policy[prefix + "_DAILY_UPLOAD_LIMIT"]
            interval = 60 if os.getenv("REELZENTRIX_SCHEDULED_PUBLISH") == "1" else policy[prefix + "_MIN_UPLOAD_INTERVAL_SECONDS"]
            key = digest(video_file)
            now = time.time()
            today = datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0)
            with connect() as db:
                db.execute("BEGIN IMMEDIATE")
                if db.execute("SELECT 1 FROM pauses WHERE platform=?", (platform,)).fetchone():
                    raise PublishingBlocked(platform + ": paused; review account and explicitly resume")
                if db.execute("SELECT 1 FROM attempts WHERE platform=? AND digest=?", (platform,key)).fetchone():
                    raise PublishingBlocked("Video already attempted; verify remotely before any further action")
                count = db.execute("SELECT count(*) FROM attempts WHERE platform=? AND ts>=?", (platform,today.timestamp())).fetchone()[0]
                last = db.execute("SELECT max(ts) FROM attempts WHERE platform=?", (platform,)).fetchone()[0]
                if platform != "instagram" and now >= (today+timedelta(hours=23,minutes=50)).timestamp():
                    raise PublishingBlocked(platform + ": daily publishing window closed; next window " + str(today+timedelta(days=1)))
                if (platform != "instagram" and count >= limit) or (last is not None and now-last < interval):
                    retry = max((today+timedelta(days=1)).timestamp() if platform != "instagram" and count>=limit else now, (last or 0)+interval)
                    raise PublishingBlocked(platform + ": local publishing limit or interval reached; next eligible " + str(datetime.fromtimestamp(retry)))
                if platform == "instagram":
                    wait = db.execute("SELECT until FROM quota_wait WHERE platform=?", (platform,)).fetchone()
                    if wait and wait[0] > now:
                        raise PublishingBlocked("Instagram official quota reached; waiting for recheck")
                    quota = self.get_publishing_limit()["data"][0]
                    if int(quota["quota_usage"]) >= int(quota["config"]["quota_total"]):
                        db.execute("INSERT OR REPLACE INTO quota_wait VALUES (?,?)", (platform,time.time()+900))
                        db.commit()
                        raise PublishingBlocked("Instagram official quota exhausted; recheck in 15 minutes")
                    db.execute("DELETE FROM quota_wait WHERE platform=?", (platform,))
                db.execute("INSERT INTO attempts VALUES (?,?,?,?)", (platform,key,time.time(),"REVIEW"))
                db.execute("DELETE FROM approvals WHERE platform=? AND digest=?", (platform,key))
            try:
                result = fn(self, video_file, *args, **kwargs)
                if not result:
                    raise RuntimeError("Missing remote media ID")
                with connect() as db:
                    db.execute("UPDATE attempts SET state='COMPLETED' WHERE platform=? AND digest=?", (platform,key))
                return result
            except IndividualMediaError:
                with connect() as db:
                    db.execute("UPDATE attempts SET state='MEDIA_FAILED' WHERE platform=? AND digest=?", (platform,key))
                raise
            except Exception:
                with connect() as db:
                    db.execute("INSERT OR REPLACE INTO pauses VALUES (?,?)", (platform,time.time() if platform == 'instagram' else time.time()+policy['UPLOAD_COOLDOWN_HOURS']*3600))
                raise
        return wrapped
    return decorate

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["approve","resume","status"])
    parser.add_argument("platform", choices=["youtube","instagram"])
    parser.add_argument("file", nargs="?")
    args = parser.parse_args()
    with connect() as db:
        if args.action == "approve":
            if not args.file:
                parser.error("Provide the reviewed MP4 path")
            db.execute("INSERT OR IGNORE INTO approvals VALUES (?,?)",(args.platform,digest(args.file)))
            print("Approved exact video file. Review content, rights and disclosures before publishing.")
        elif args.action == "resume":
            row = db.execute("SELECT until FROM pauses WHERE platform=?", (args.platform,)).fetchone()
            if args.platform != "instagram" and row and row[0] > time.time():
                parser.error("Minimum 24-hour cooldown has not elapsed")
            db.execute("DELETE FROM pauses WHERE platform=?", (args.platform,))
            print("Pause cleared. Only resume after verifying account restrictions are resolved.")
        else:
            print("Attempts in last 24 hours:",db.execute("SELECT count(*) FROM attempts WHERE platform=? AND ts>?",(args.platform,time.time()-86400)).fetchone()[0])
            print("Paused:",bool(db.execute("SELECT 1 FROM pauses WHERE platform=?",(args.platform,)).fetchone()))

if __name__ == "__main__":
    main()
