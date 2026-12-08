import sqlite3

from pathlib import Path


database = Path("database/video_jobs.db")

if not database.is_file():
    raise FileNotFoundError(database)

with sqlite3.connect(database) as connection:

    result = connection.execute("""
        UPDATE video_jobs
        SET status = 'PENDING',
            error = NULL,
            updated_at = CURRENT_TIMESTAMP
        WHERE status = 'FAILED'
          AND youtube_id IS NULL
    """)

    print(
        f"Reset {result.rowcount} failed jobs"
    )