import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://scheduler:schedulerpass@localhost:5432/scheduler")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "5"))
MAX_ATTEMPTS = int(os.getenv("MAX_ATTEMPTS", "3"))
SCHEDULER_POLL_SECONDS = float(os.getenv("SCHEDULER_POLL_SECONDS", "2"))
QUEUE_NAME = "job_queue"
