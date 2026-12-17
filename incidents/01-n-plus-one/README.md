# Incident 1: p99 latency regression after a release (N+1 query)

## Symptom
After a deploy, `GET /api/orders` p95 latency rises from ~63-79 ms to ~110 ms.
The k6 gate (`p(95)<100`) fails. No errors, only slower responses.

## Detect
- k6 threshold `http_req_duration p(95)<100` fails in CI.
- Grafana "Service Overview (RED)": p99 latency panel rises for `orders` and `gateway`.

## Investigate
1. Grafana > Explore > Tempo, TraceQL: `{ resource.service.name="gateway" && name="GET /api/orders" }`
2. Open a slow trace. Healthy trace: 7 spans. Broken trace: 208 spans.
3. Under `orders`, ~200 sequential `SELECT` spans appear, one per order.

## Root cause
The release fetched order items with one query per order (N+1) instead of one
batched query (`WHERE order_id = ANY(...)`).

## Fix
Rollback or fix the code to use the batched query (`./fix.sh`).
Result: p95 back to ~63 ms, trace back to a handful of spans.

## Prevention
- k6 latency gate in CI (p95 < 100 ms).
- Alert on p99 latency per service.
- Code review rule: no SQL inside loops; check span count per request in traces.

## Reproduce
    ./incidents/01-n-plus-one/break.sh
    ./loadtests/run.sh
    ./incidents/01-n-plus-one/fix.sh
