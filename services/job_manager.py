
import sqlite3

from pathlib import Path


class JobManager:

    def __init__(self):

        database_dir = Path("database")
        database_dir.mkdir(exist_ok=True)

        self.database = database_dir / "video_jobs.db"

        self.initialize()
        self.migrate()


    def connect(self):

        connection = sqlite3.connect(self.database)

        connection.row_factory = sqlite3.Row

        return connection


    def initialize(self):

        with self.connect() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS video_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT UNIQUE NOT NULL,
                    status TEXT DEFAULT 'PENDING',
                    video_path TEXT,
                    youtube_id TEXT,
                    error TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)


    def migrate(self):
        with self.connect() as connection:
            columns = {r[1] for r in connection.execute("PRAGMA table_info(video_jobs)")}
            for name in ("youtube_status", "instagram_status", "instagram_id", "instagram_container_id", "youtube_error", "instagram_error"):
                if name not in columns:
                    default = " DEFAULT 'PENDING'" if name.endswith("_status") else ""
                    connection.execute(f"ALTER TABLE video_jobs ADD COLUMN {name} TEXT{default}")
            for name in ("youtube_auto", "instagram_auto"):
                if name not in columns:
                    connection.execute(f"ALTER TABLE video_jobs ADD COLUMN {name} INTEGER DEFAULT 1")
            connection.execute("CREATE TABLE IF NOT EXISTS job_events (id INTEGER PRIMARY KEY, job_id INTEGER, kind TEXT, status TEXT, occurred_at TEXT DEFAULT CURRENT_TIMESTAMP)")
            connection.execute("UPDATE video_jobs SET youtube_status='COMPLETED' WHERE youtube_id IS NOT NULL AND youtube_id != ''")
            connection.execute("UPDATE video_jobs SET youtube_status='UPLOAD_REVIEW' WHERE status IN ('UPLOADING','UPLOAD_REVIEW','COMPLETED') AND youtube_id IS NULL AND youtube_status='PENDING'")

    def set_platform(self, job_id, platform, status, media_id=None, error=None, container_id=None):
        if platform not in ('youtube', 'instagram'):
            raise ValueError('Unknown platform')
        with self.connect() as connection:
            connection.execute(f"UPDATE video_jobs SET {platform}_status=?, {platform}_id=COALESCE(?, {platform}_id), {platform}_error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?", (status, media_id, error, job_id))
            if status in ('COMPLETED', 'FAILED', 'UPLOAD_REVIEW'):
                connection.execute("INSERT INTO job_events(job_id,kind,status) VALUES (?,?,?)", (job_id, platform, status))
            if platform == 'instagram' and container_id is not None:
                connection.execute('UPDATE video_jobs SET instagram_container_id=? WHERE id=?', (container_id, job_id))

    def claim_platform(self, job_id, platform):
        if platform not in ('youtube', 'instagram'):
            raise ValueError('Unknown platform')
        with self.connect() as connection:
            result = connection.execute(f"UPDATE video_jobs SET {platform}_status='UPLOADING', updated_at=CURRENT_TIMESTAMP WHERE id=? AND {platform}_status='PENDING' AND COALESCE({platform}_id,'')=''", (job_id,))
            return result.rowcount == 1

    def next_generation_job(self):
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM video_jobs WHERE status='PENDING' AND COALESCE(video_path,'')='' ORDER BY id LIMIT 1").fetchone()
            return dict(row) if row else None

    def get_job(self, job_id):
        with self.connect() as connection:
            return dict(connection.execute('SELECT * FROM video_jobs WHERE id=?', (job_id,)).fetchone())

    def queue_backfill(self, job_id):
        with self.connect() as connection:
            result = connection.execute("UPDATE video_jobs SET status='GENERATED' WHERE id=? AND video_path IS NOT NULL AND instagram_status='PENDING' AND status IN ('COMPLETED','LOCAL_COMPLETED','PARTIAL')", (job_id,))
            return result.rowcount

    def retry_platform(self, job_id, platform):
        if platform not in ('youtube', 'instagram'):
            raise ValueError('Unknown platform')
        with self.connect() as connection:
            result = connection.execute(f"UPDATE video_jobs SET status='GENERATED', {platform}_status='PENDING', {platform}_error=NULL WHERE id=? AND {platform}_status='FAILED' AND {platform}_id IS NULL AND video_path IS NOT NULL", (job_id,))
            return result.rowcount

    def add_topic(self, topic):

        with self.connect() as connection:

            connection.execute("""
                INSERT OR IGNORE INTO video_jobs (topic)
                VALUES (?)
            """, (topic,))


    def get_next_job(self):

        with self.connect() as connection:

            job = connection.execute("""
                SELECT * FROM video_jobs
                WHERE status IN ('PENDING', 'GENERATED')
                ORDER BY id
                LIMIT 1
            """).fetchone()

            return dict(job) if job else None


    def update_status(
        self,
        job_id,
        status,
        video_path=None,
        youtube_id=None,
        error=None
    ):

        with self.connect() as connection:

            old = connection.execute("SELECT video_path FROM video_jobs WHERE id=?", (job_id,)).fetchone()
            if status == 'GENERATED' and video_path and old and not old[0]:
                connection.execute("INSERT INTO job_events(job_id,kind,status) VALUES (?,'generation','COMPLETED')", (job_id,))
            if status == 'FAILED' and old and not old[0] and not video_path:
                connection.execute("INSERT INTO job_events(job_id,kind,status) VALUES (?,'generation','FAILED')", (job_id,))
            connection.execute("""
                UPDATE video_jobs
                SET status = ?,
                    video_path = COALESCE(?, video_path),
                    youtube_id = COALESCE(?, youtube_id),
                    error = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            """, (
                status,
                video_path,
                youtube_id,
                error,
                job_id
            ))


    def recover_interrupted_jobs(self):

        with self.connect() as connection:

            connection.execute("""
                UPDATE video_jobs
                SET status = 'PENDING'
                WHERE status = 'PROCESSING'
            """)

            connection.execute("""
                UPDATE video_jobs
                SET status = 'UPLOAD_REVIEW'
                WHERE status = 'UPLOADING'
            """)


            for platform in ('youtube', 'instagram'):
                connection.execute(f"UPDATE video_jobs SET {platform}_status='UPLOAD_REVIEW' WHERE {platform}_status='UPLOADING'")

    def register_local_video(self, topic, path, auto_platforms=None):
        path = str(Path(path).resolve())
        with self.connect() as connection:
            if connection.execute("SELECT 1 FROM video_jobs WHERE video_path=?", (path,)).fetchone():
                return
            result = connection.execute("INSERT INTO video_jobs(topic,status,video_path) VALUES (?, 'LOCAL_COMPLETED', ?)", (topic+" ["+Path(path).parent.name+"]",path))
            if auto_platforms is not None:
                connection.execute("UPDATE video_jobs SET youtube_auto=?, instagram_auto=?, status=? WHERE id=?", (int("youtube" in auto_platforms), int("instagram" in auto_platforms), "GENERATED" if auto_platforms else "LOCAL_COMPLETED", result.lastrowid))
            connection.execute("INSERT INTO job_events(job_id,kind,status) VALUES (?,'generation','COMPLETED')",(result.lastrowid,))
            return result.lastrowid

    def get_all_jobs(self):

        with self.connect() as connection:

            jobs = connection.execute("""
                SELECT * FROM video_jobs
                ORDER BY id
            """).fetchall()

            return [dict(job) for job in jobs]
