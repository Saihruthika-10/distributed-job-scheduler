import time
import psycopg2
from psycopg2.extras import RealDictCursor
from app.config import DATABASE_URL

def get_conn():
    last_error = None
    for _ in range(20):
        try:
            return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
        except psycopg2.OperationalError as exc:
            last_error = exc
            time.sleep(1)
    raise last_error
