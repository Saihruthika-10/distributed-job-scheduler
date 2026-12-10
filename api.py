from datetime import datetime, timezone
from typing import Any
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from psycopg2.extras import Json
from app.config import MAX_ATTEMPTS
from app.database import get_conn
from app.queue import client

app = FastAPI(title="Distributed Job Scheduler API", version="1.0.0")

class JobCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    payload: dict[str, Any] = Field(default_factory=dict)
    scheduled_at: datetime | None = None
    recurrence_seconds: int | None = Field(default=None, gt=0)
    max_attempts: int = Field(default=MAX_ATTEMPTS, ge=1, le=10)

def serialize(row):
    if row is None:
        return None
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in dict(row).items()}

@app.post("/jobs", status_code=201)
def create_job(data: JobCreate):
    scheduled = data.scheduled_at or datetime.now(timezone.utc)
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO jobs (name, payload, scheduled_at, recurrence_seconds, max_attempts)
               VALUES (%s, %s, %s, %s, %s) RETURNING *""",
            (data.name, Json(data.payload), scheduled, data.recurrence_seconds, data.max_attempts),
        )
        row = cur.fetchone()
    return serialize(row)

@app.get("/jobs")
def list_jobs(status: str | None = None, limit: int = Query(default=50, ge=1, le=200)):
    with get_conn() as conn, conn.cursor() as cur:
        if status:
            cur.execute("SELECT * FROM jobs WHERE status=%s ORDER BY created_at DESC LIMIT %s", (status, limit))
        else:
            cur.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT %s", (limit,))
        return [serialize(r) for r in cur.fetchall()]

@app.get("/jobs/{job_id}")
def get_job(job_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM jobs WHERE job_id=%s", (job_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(404, "Job not found")
    return serialize(row)

@app.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE jobs SET status='cancelled', updated_at=NOW()
               WHERE job_id=%s AND status IN ('scheduled','queued') RETURNING *""", (job_id,)
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(409, "Job not found or no longer cancellable")
    return serialize(row)

@app.post("/jobs/{job_id}/retry")
def retry_job(job_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE jobs SET status='scheduled', attempts=0, last_error=NULL,
               scheduled_at=NOW(), updated_at=NOW()
               WHERE job_id=%s AND status='failed' RETURNING *""", (job_id,)
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(409, "Only failed jobs can be retried")
    return serialize(row)

@app.delete("/jobs/{job_id}")
def delete_job(job_id: int):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM jobs WHERE job_id=%s RETURNING job_id", (job_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(404, "Job not found")
    return {"deleted_job_id": row["job_id"]}

@app.get("/stats")
def job_stats():
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT status, COUNT(*) AS count FROM jobs GROUP BY status ORDER BY status")
        rows = cur.fetchall()
    return {r["status"]: r["count"] for r in rows}

@app.get("/health")
def health():
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
        client.ping()
        return {"status": "ok", "postgres": "connected", "redis": "connected"}
    except Exception as exc:
        raise HTTPException(503, f"Dependency unavailable: {type(exc).__name__}")
