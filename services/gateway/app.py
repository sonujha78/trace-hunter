import logging
import os

import requests
from fastapi import FastAPI, HTTPException
from opentelemetry import metrics

app = FastAPI(title="gateway")
log = logging.getLogger("gateway")
logging.getLogger().setLevel(logging.INFO)

ORDERS_URL = os.getenv("ORDERS_URL", "http://orders:8000")
UPSTREAM_TIMEOUT_S = float(os.getenv("UPSTREAM_TIMEOUT_S", "5"))
HIGH_CARDINALITY = os.getenv("HIGH_CARDINALITY", "false").lower() == "true"
user_requests = metrics.get_meter("gateway").create_counter("user_requests")


def forward(method: str, path: str, **kwargs):
    try:
        r = requests.request(method, f"{ORDERS_URL}{path}", timeout=UPSTREAM_TIMEOUT_S, **kwargs)
    except requests.RequestException as e:
        log.error("upstream error path=%s err=%s", path, e)
        raise HTTPException(status_code=504, detail="upstream timeout or unreachable")
    if r.status_code >= 400:
        raise HTTPException(status_code=r.status_code, detail=r.text)
    return r.json()


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/api/orders")
def list_orders(limit: int = 50, user_id: str = ""):
    attrs = {"route": "list_orders"}
    if HIGH_CARDINALITY and user_id:
        attrs["user_id"] = user_id
    user_requests.add(1, attrs)
    return forward("GET", "/orders", params={"limit": limit})


@app.get("/api/orders/{order_id}")
def get_order(order_id: int):
    return forward("GET", f"/orders/{order_id}")


@app.post("/api/orders")
def create_order(customer_id: int, amount: float):
    return forward("POST", "/orders", params={"customer_id": customer_id, "amount": amount})
