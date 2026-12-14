"""Persistent desktop policy; managed settings take precedence over dotenv."""
import json
import os
import sqlite3
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "database" / "restrictions.json"
FIELDS = {
    "BATCH_VIDEO_DURATION": (25,20,25),
    "BATCH_INTERVAL_SECONDS": (300,0,86400),
    "BATCH_IDLE_SECONDS": (300,10,86400),
    "GENERATION_DAILY_LIMIT": (20,1,1000),
    "CUSTOM_MAX_DURATION": (300,15,300),
    "YOUTUBE_DAILY_UPLOAD_LIMIT": (2,1,10),
    "INSTAGRAM_DAILY_UPLOAD_LIMIT": (2,1,10),
    "YOUTUBE_MIN_UPLOAD_INTERVAL_SECONDS": (21600,60,86400),
    "INSTAGRAM_MIN_UPLOAD_INTERVAL_SECONDS": (21600,60,86400),
    "UPLOAD_COOLDOWN_HOURS": (24,24,168),
}
FLAGS = ("YOUTUBE_PUBLISH_ALLOWED","INSTAGRAM_PUBLISH_ALLOWED")

def validate(values):
    result = {}
    for key,(default,low,high) in FIELDS.items():
        value = int(values.get(key,default))
        if not low <= value <= high:
            raise ValueError(f"{key}: expected {low}–{high}")
        result[key] = value
    for key in FLAGS:
        value = values.get(key,False)
        if not isinstance(value,bool):
            raise ValueError(f"{key}: expected boolean")
        result[key] = value
    return result

def load():
    return validate(json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {})

def save(values):
    values = validate(values)
    FILE.parent.mkdir(exist_ok=True)
    temp = FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(values,indent=2),encoding="utf-8")
    temp.replace(FILE)

def apply():
    values = load()
    for key,value in values.items():
        os.environ[key] = str(value).lower()
    os.environ["VIDEO_DURATION"] = str(values["BATCH_VIDEO_DURATION"])
    return values

def local_timestamp(ts):
    return datetime.fromtimestamp(ts).astimezone().strftime("%d %b %Y %I:%M:%S %p %Z (UTC%z)")

class GenerationBlocked(RuntimeError):
    def __init__(self, count, limit, retry_at, reason='Daily limit reached'):
        self.retry_at = retry_at
        super().__init__(f"Today's generation attempts: {count}/{limit}. {reason}. Next eligible attempt: {local_timestamp(retry_at)}")

def reserve_generation():
    limit = load()["GENERATION_DAILY_LIMIT"]
    FILE.parent.mkdir(exist_ok=True)
    with sqlite3.connect(FILE.parent / "generation_safety.db",timeout=30) as db:
        db.execute("CREATE TABLE IF NOT EXISTS attempts(ts REAL)")
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        today = datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0)
        start = today.timestamp()
        next_day = (today + timedelta(days=1)).timestamp()
        count = db.execute("SELECT count(*) FROM attempts WHERE ts>=? AND ts<?",(start,next_day)).fetchone()[0]
        if now >= (today + timedelta(hours=23,minutes=50)).timestamp():
            raise GenerationBlocked(count,limit,next_day,reason='Daily generation window closed (11:50 PM)')
        if count >= limit:
            raise GenerationBlocked(count,limit,next_day)
        db.execute("INSERT INTO attempts VALUES (?)",(now,))
    print(f"Today's generation attempts: {count+1}/{limit} (includes failed attempts). Daily reset: {local_timestamp(next_day)}",flush=True)
