import hashlib
import sqlite3
from datetime import datetime, timezone

DB_PATH = "jobs.db"

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_hash TEXT UNIQUE NOT NULL,
                canonical_url TEXT NOT NULL,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT,
                description TEXT,
                score INTEGER DEFAULT 0,
                reason TEXT,
                tailored_note TEXT,
                status TEXT DEFAULT 'NEW',
                created_at TEXT NOT NULL
            )
        """)

def compute_hash(company: str, title: str, url: str) -> str:
    raw = f"{company.strip().lower()}|{title.strip().lower()}|{url.split('?')[0].strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def insert_job_if_new(job: dict) -> bool:
    job_hash = compute_hash(job["company"], job["title"], job["canonical_url"])
    now = datetime.now(timezone.utc).isoformat()
    try:
        with get_conn() as conn:
            conn.execute("""
                INSERT INTO jobs (job_hash, canonical_url, title, company, location, description, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                job_hash,
                job["canonical_url"],
                job["title"],
                job["company"],
                job.get("location", ""),
                job.get("description", ""),
                now
            ))
        return True
    except sqlite3.IntegrityError:
        return False

def get_jobs_by_status(status: str) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM jobs WHERE status = ?", (status,)).fetchall()
        return [dict(r) for r in rows]

def update_job_match(job_id: int, score: int, reason: str, tailored_note: str, status: str):
    with get_conn() as conn:
        conn.execute("""
            UPDATE jobs
            SET score = ?, reason = ?, tailored_note = ?, status = ?
            WHERE id = ?
        """, (score, reason, tailored_note, status, job_id))

def update_job_status(job_id: int, status: str):
    with get_conn() as conn:
        conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))
