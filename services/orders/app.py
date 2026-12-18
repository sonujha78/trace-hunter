import json
import logging
import os
import threading
import random
import time
from contextlib import contextmanager

import psycopg2
import redis
import requests
from fastapi import FastAPI, HTTPException
from opentelemetry import metrics
from opentelemetry.metrics import Observation
from opentelemetry.instrumentation.psycopg2 import Psycopg2Instrumentor
from psycopg2.pool import ThreadedConnectionPool

Psycopg2Instrumentor().instrument(skip_dep_check=True)

app = FastAPI(title="orders")
log = logging.getLogger("orders")
logging.getLogger().setLevel(logging.INFO)

DB_DSN = os.getenv("DB_DSN", "host=postgres dbname=shop user=shop password=shop")
POOL_SIZE = int(os.getenv("DB_POOL_SIZE", "10"))
DB_HOLD_MS = int(os.getenv("DB_HOLD_MS", "0"))
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
PAYMENTS_URL = os.getenv("PAYMENTS_URL", "http://payments:8000")
PAYMENT_TIMEOUT_S = float(os.getenv("PAYMENT_TIMEOUT_S", "2"))
PAYMENT_RETRIES = int(os.getenv("PAYMENT_RETRIES", "0"))
N_PLUS_ONE = os.getenv("N_PLUS_ONE", "false").lower() == "true"

RETRY_BACKOFF_S = float(os.getenv("RETRY_BACKOFF_S", "0.1"))
BREAKER_THRESHOLD = int(os.getenv("BREAKER_THRESHOLD", "5"))
BREAKER_COOLDOWN_S = float(os.getenv("BREAKER_COOLDOWN_S", "10"))
breaker = {"failures": 0, "opened_at": 0.0}

ACQUIRE_TIMEOUT_S = float(os.getenv("DB_ACQUIRE_TIMEOUT_S", "0"))
slots = threading.BoundedSemaphore(POOL_SIZE)
in_use = {"n": 0}
meter = metrics.get_meter("orders")
meter.create_observable_gauge(
    "db_pool_in_use", callbacks=[lambda options: [Observation(in_use["n"])]]
)
meter.create_observable_gauge(
    "db_pool_size", callbacks=[lambda options: [Observation(POOL_SIZE)]]
)

pool = None
cache = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)


@contextmanager
def db():
    queued = ACQUIRE_TIMEOUT_S > 0
    if queued and not slots.acquire(timeout=ACQUIRE_TIMEOUT_S):
        log.error("db pool busy, waited %ss", ACQUIRE_TIMEOUT_S)
        raise HTTPException(status_code=503, detail="database busy")
    conn = pool.getconn()
    in_use["n"] += 1
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)
        in_use["n"] -= 1
        if queued:
            slots.release()


@app.on_event("startup")
def startup():
    global pool
    for attempt in range(30):
        try:
            pool = ThreadedConnectionPool(1, POOL_SIZE, DB_DSN)
            break
        except psycopg2.OperationalError:
            log.warning("postgres not ready, retry %s", attempt)
            time.sleep(2)
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            """CREATE TABLE IF NOT EXISTS orders (
                 id SERIAL PRIMARY KEY, customer_id INT NOT NULL,
                 status TEXT NOT NULL DEFAULT 'new');
               CREATE TABLE IF NOT EXISTS order_items (
                 id SERIAL PRIMARY KEY, order_id INT NOT NULL REFERENCES orders(id),
                 sku TEXT NOT NULL, qty INT NOT NULL, price NUMERIC NOT NULL);"""
        )
        cur.execute("SELECT count(*) FROM orders")
        if cur.fetchone()[0] == 0:
            cur.execute(
                "INSERT INTO orders (customer_id, status) "
                "SELECT (random()*100)::int, 'paid' FROM generate_series(1,200)"
            )
            cur.execute(
                "INSERT INTO order_items (order_id, sku, qty, price) "
                "SELECT o.id, 'SKU-' || g, 1 + (random()*3)::int, round((random()*100)::numeric, 2) "
                "FROM orders o, generate_series(1,5) g"
            )
            log.info("seeded demo data")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/orders")
def list_orders(limit: int = 50):
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, customer_id, status FROM orders ORDER BY id LIMIT %s", (limit,))
        rows = cur.fetchall()
        if DB_HOLD_MS:
            cur.execute("SELECT pg_sleep(%s)", (DB_HOLD_MS / 1000,))
        orders = [{"id": r[0], "customer_id": r[1], "status": r[2], "items": []} for r in rows]
        if N_PLUS_ONE:
            for o in orders:
                cur.execute("SELECT sku, qty, price FROM order_items WHERE order_id = %s", (o["id"],))
                o["items"] = [{"sku": s, "qty": q, "price": float(p)} for s, q, p in cur.fetchall()]
        else:
            ids = [o["id"] for o in orders]
            cur.execute("SELECT order_id, sku, qty, price FROM order_items WHERE order_id = ANY(%s)", (ids,))
            by_id = {o["id"]: o for o in orders}
            for oid, s, q, p in cur.fetchall():
                by_id[oid]["items"].append({"sku": s, "qty": q, "price": float(p)})
    return orders


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    cached = cache.get(f"order:{order_id}")
    if cached:
        return json.loads(cached)
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, customer_id, status FROM orders WHERE id = %s", (order_id,))
        row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="order not found")
    order = {"id": row[0], "customer_id": row[1], "status": row[2]}
    cache.setex(f"order:{order_id}", 30, json.dumps(order))
    return order


def breaker_open() -> bool:
    if breaker["failures"] < BREAKER_THRESHOLD:
        return False
    if time.time() - breaker["opened_at"] >= BREAKER_COOLDOWN_S:
        breaker["failures"] = BREAKER_THRESHOLD - 1  # half-open: allow one trial
        return False
    return True


@app.post("/orders")
def create_order(customer_id: int, amount: float):
    with db() as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO orders (customer_id, status) VALUES (%s, 'pending') RETURNING id", (customer_id,))
        order_id = cur.fetchone()[0]
    if breaker_open():
        log.error("circuit open, failing fast order_id=%s", order_id)
        raise HTTPException(status_code=503, detail="payments unavailable (circuit open)")
    last_err = None
    for attempt in range(PAYMENT_RETRIES + 1):
        try:
            r = requests.post(
                f"{PAYMENTS_URL}/charge",
                params={"order_id": order_id, "amount": amount},
                timeout=PAYMENT_TIMEOUT_S,
            )
            r.raise_for_status()
            with db() as conn, conn.cursor() as cur:
                cur.execute("UPDATE orders SET status = 'paid' WHERE id = %s", (order_id,))
            breaker["failures"] = 0
            return {"order_id": order_id, "status": "paid"}
        except requests.RequestException as e:
            last_err = e
            log.warning("payment attempt %s failed order_id=%s err=%s", attempt, order_id, e)
            if attempt < PAYMENT_RETRIES:
                time.sleep(RETRY_BACKOFF_S * (2 ** attempt) * (0.5 + random.random()))
    breaker["failures"] += 1
    if breaker["failures"] >= BREAKER_THRESHOLD:
        breaker["opened_at"] = time.time()
    log.error("payment failed order_id=%s", order_id)
    raise HTTPException(status_code=502, detail=f"payment failed: {last_err}")
