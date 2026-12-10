import json
import redis
from app.config import REDIS_URL, QUEUE_NAME

client = redis.Redis.from_url(REDIS_URL, decode_responses=True)

def enqueue(job_id: int) -> None:
    client.rpush(QUEUE_NAME, json.dumps({"job_id": job_id}))
