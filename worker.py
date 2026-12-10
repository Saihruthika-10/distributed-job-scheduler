import json
import logging
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from psycopg2.extras import Json
from app.config import MAX_WORKERS, MAX_ATTEMPTS, QUEUE_NAME, SCHEDULER_POLL_SECONDS
from app.database import get_conn
from app.queue import client

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("scheduler")

def schedule_due_jobs():
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """WITH due AS (
                 SELECT job_id FROM jobs
                 WHERE status='scheduled' AND scheduled_at <= NOW()
                 ORDER BY scheduled_at
                 FOR UPDATE SKIP LOCKED LIMIT 100
               )
               UPDATE jobs j SET status='queued', updated_at=NOW()
               FROM due WHERE j.job_id=due.job_id
               RETURNING j.job_id"""
        )
        ids = [r["job_id"] for r in cur.fetchall()]
    for job_id in ids:
        client.rpush(QUEUE_NAME, json.dumps({"job_id": job_id}))

def execute_handler(name, payload):
    if payload.get("force_fail"):
        raise RuntimeError("Demo failure requested by payload.force_fail")
    if name == "welcome-email":
        return {"message": "Demo notification processed", "recipient": payload.get("email")}
    if name == "generate-report":
        return {"message": "Demo report generated", "report": payload.get("report", "default")}
    return {"message": "Demo task completed", "job_name": name}

def process_job(job_id):
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """UPDATE jobs SET status='running', attempts=attempts+1,
               started_at=NOW(), updated_at=NOW()
               WHERE job_id=%s AND status='queued' RETURNING *""", (job_id,)
        )
        job = cur.fetchone()
    if not job:
        return
    try:
        result = execute_handler(job["name"], job["payload"])
        with get_conn() as conn, conn.cursor() as cur:
            if job["recurrence_seconds"]:
                cur.execute(
                    """UPDATE jobs SET status='scheduled', result=%s, last_error=NULL,
                       scheduled_at=NOW() + (%s * INTERVAL '1 second'),
                       finished_at=NOW(), updated_at=NOW() WHERE job_id=%s""",
                    (Json(result), job["recurrence_seconds"], job_id),
                )
            else:
                cur.execute(
                    """UPDATE jobs SET status='completed', result=%s, last_error=NULL,
                       finished_at=NOW(), updated_at=NOW() WHERE job_id=%s""",
                    (Json(result), job_id),
                )
        log.info("Job %s completed", job_id)
    except Exception as exc:
        with get_conn() as conn, conn.cursor() as cur:
            next_status = "scheduled" if job["attempts"] < min(job["max_attempts"], MAX_ATTEMPTS) else "failed"
            cur.execute(
                """UPDATE jobs SET status=%s, last_error=%s,
                   scheduled_at=NOW() + INTERVAL '2 seconds',
                   updated_at=NOW(), finished_at=NOW() WHERE job_id=%s""",
                (next_status, str(exc), job_id),
            )
        log.warning("Job %s failed: %s", job_id, exc)

def scheduler_loop(stop_event):
    while not stop_event.is_set():
        try:
            schedule_due_jobs()
        except Exception:
            log.exception("Scheduler polling error")
        stop_event.wait(SCHEDULER_POLL_SECONDS)

def worker_loop(stop_event, executor):
    while not stop_event.is_set():
        try:
            item = client.blpop(QUEUE_NAME, timeout=1)
            if item:
                message = json.loads(item[1])
                executor.submit(process_job, int(message["job_id"]))
        except Exception:
            log.exception("Worker queue error")
            time.sleep(2)

def main():
    stop = threading.Event()
    executor = ProcessPoolExecutor(max_workers=MAX_WORKERS)
    scheduler = threading.Thread(target=scheduler_loop, args=(stop,), daemon=True)
    scheduler.start()
    log.info("Worker process pool started with %s processes", MAX_WORKERS)
    try:
        worker_loop(stop, executor)
    except KeyboardInterrupt:
        log.info("Shutting down")
    finally:
        stop.set()
        executor.shutdown(wait=True)

if __name__ == "__main__":
    main()
