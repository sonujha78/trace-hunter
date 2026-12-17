# Incident 2: Retry storm and cascading failure

## Symptom
Checkout (`POST /api/orders`) fails for every request. Gateway returns 504 after 5 s.
Payments itself looks healthy (its own spans take ~70 ms).

## Detect
- k6 checkout test: p95 = 5.04 s, 100% failed requests.
- Grafana "Service Overview (RED)": gateway latency and error rate jump together.

## Investigate
1. Grafana > Explore > Tempo, TraceQL:
   `{ resource.service.name="gateway" && name="POST /api/orders" && duration > 4s }`
2. Open the slow trace:
   - gateway gives up at 5.03 s (error), but orders keeps working until 8.06 s.
   - orders called payments 4 times (1 + 3 retries), each attempt timed out at ~2 s.
   - payments spans are short: the delay is in the network path, not in payments.
3. Each retry repeats the charge call, so a real system risks duplicate charges
   and multiplies load on an already struggling dependency.

## Root cause
Retry budget (4 attempts x 2 s = 8 s) is longer than the caller's timeout (5 s),
no backoff, no jitter, no circuit breaker. Orders wastes capacity on requests
the client has already abandoned.

## Fix
- Bounded retries: 1 retry, 1 s timeout (worst case ~2.1 s, below gateway 5 s).
- Exponential backoff with jitter between attempts.
- Circuit breaker: after 5 consecutive failures, fail fast for 10 s (HTTP 503).

Result under the same fault: p95 5.04 s -> 35 ms, worst case 2.2 s.

## Recovery check
After removing the fault, breaker closes by itself: 0% errors, p95 ~105 ms.

## Prevention
- Rule: total retry time must be lower than the upstream timeout.
- Idempotency keys on payment calls.
- Alert on error rate, not only latency (fast failures pass a latency gate).
- Alert on retry ratio and circuit-breaker state.

## Reproduce
    ./incidents/02-retry-storm/break.sh
    ./loadtests/run.sh checkout.js
    ./incidents/02-retry-storm/fix.sh
    curl -X DELETE localhost:8474/proxies/payments/toxics/slow
    ./incidents/02-retry-storm/reset.sh
