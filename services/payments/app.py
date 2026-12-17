import logging
import os
import random
import time

from fastapi import FastAPI, HTTPException

app = FastAPI(title="payments")
log = logging.getLogger("payments")
logging.getLogger().setLevel(logging.INFO)

BASE_LATENCY_MS = int(os.getenv("PAYMENT_LATENCY_MS", "50"))
FAIL_RATE = float(os.getenv("PAYMENT_FAIL_RATE", "0"))


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.post("/charge")
def charge(order_id: int, amount: float):
    time.sleep((BASE_LATENCY_MS + random.randint(0, 20)) / 1000)
    if random.random() < FAIL_RATE:
        log.error("payment failed order_id=%s amount=%s", order_id, amount)
        raise HTTPException(status_code=502, detail="payment provider error")
    log.info("payment ok order_id=%s amount=%s", order_id, amount)
    return {"order_id": order_id, "amount": amount, "status": "charged"}
