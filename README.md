# Distributed Job Scheduler

A portfolio project using **Python, FastAPI, PostgreSQL, Redis, and Docker**.

## Features
- REST APIs to create, list, inspect, cancel, retry, and delete jobs.
- PostgreSQL stores job data, status, attempts, timestamps, and results.
- Redis provides a queue between the scheduler and workers.
- Configurable concurrent worker process pool (default: 5 processes).
- Automatic retries for failed jobs (default maximum: 3 attempts).
- One-time scheduled jobs and recurring jobs (interval in seconds).
- Job statistics and dependency health endpoint.

## Run with Docker
Requirements: Docker Desktop or Docker Engine with Compose.

```bash
docker compose up --build
```

Open API documentation: http://localhost:8000/docs  
Health check: http://localhost:8000/health

## Example requests

Create an immediate job:
```bash
curl -X POST http://localhost:8000/jobs -H "Content-Type: application/json" -d '{"name":"welcome-email","payload":{"email":"demo@example.com"}}'
```

Create a recurring job every 60 seconds:
```bash
curl -X POST http://localhost:8000/jobs -H "Content-Type: application/json" -d '{"name":"sync-inventory","payload":{},"recurrence_seconds":60}'
```

List jobs:
```bash
curl http://localhost:8000/jobs
```

Other endpoints:
- `GET /jobs/{job_id}`
- `POST /jobs/{job_id}/cancel`
- `POST /jobs/{job_id}/retry`
- `DELETE /jobs/{job_id}`
- `GET /stats`
- `GET /health`

## Database schema
See `sql/schema.sql`. The `jobs` table uses a primary key, JSONB payload/result fields, status constraints, timestamps, retry counters, and indexes for due-job and status lookups.

## SQL examples

```sql
-- Jobs grouped by status
SELECT status, COUNT(*) AS job_count
FROM jobs
GROUP BY status;

-- Most recently failed jobs
SELECT job_id, name, attempts, last_error, updated_at
FROM jobs
WHERE status = 'failed'
ORDER BY updated_at DESC
LIMIT 10;

-- Average execution duration
SELECT ROUND(AVG(EXTRACT(EPOCH FROM (finished_at - started_at)))::numeric, 2)
       AS avg_duration_seconds
FROM jobs
WHERE status = 'completed'
  AND started_at IS NOT NULL
  AND finished_at IS NOT NULL;

-- Job types with the most retries
SELECT name, SUM(GREATEST(attempts - 1, 0)) AS retry_count
FROM jobs
GROUP BY name
ORDER BY retry_count DESC;
```

## Demo handlers
The worker includes sample `welcome-email` and `generate-report` handlers. They simulate work and do not send actual emails. Set `"force_fail": true` in a job payload to demonstrate retry behaviour.

## Project structure
```text
distributed-job-scheduler/
├── app/
│   ├── api.py
│   ├── config.py
│   ├── database.py
│   ├── queue.py
│   └── worker.py
├── sql/schema.sql
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Limitations
This is a portfolio/demo implementation, not a production-hardened scheduler. A production system should add authentication, idempotency, durable queue acknowledgements, dead-letter handling, metrics, and stronger transactional coordination between PostgreSQL and Redis.
