# Trace Hunter

**An observability and on-call debugging lab.** A small microservice system is broken in five realistic production ways. For each incident I detect it, investigate it with metrics, logs and traces, fix it, and add a guard so it does not come back.

Everything runs on one machine with Docker Compose. No Kubernetes.

[![CI](https://github.com/sonujha78/trace-hunter/actions/workflows/ci.yml/badge.svg)](https://github.com/sonujha78/trace-hunter/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 1. Why this project exists

Real DevOps work is rarely "set up a pipeline from scratch". It is "latency doubled after a release, find out why", "alerts fired all night", "Prometheus is out of memory", "payments is slow and everything else fell over".

Most tutorials teach tools. This project trains the actual on-call skill: **go from a symptom to a root cause in minutes, using telemetry**, and then make the system safer.

## 2. What it does

| Part | What it is |
|---|---|
| Sample system | 3 services (gateway, orders, payments) with PostgreSQL and Redis |
| Telemetry | OpenTelemetry traces, metrics and logs, all through one Collector |
| Backends | Tempo (traces), Loki (logs), Prometheus (metrics), Grafana (UI), Alertmanager |
| Fault injection | Toxiproxy (network latency) and feature flags in the services |
| Load and gates | k6 scripts with latency thresholds |
| Incidents | 5 labs, each with `break.sh`, `fix.sh` or `reset.sh`, and a runbook |
| CI | GitHub Actions: lint, config validation, image scan, end-to-end smoke test |

## 3. Architecture

```mermaid
flowchart LR
  K6[k6 load test] --> GW[gateway]
  GW --> OR[orders]
  OR --> TP[Toxiproxy]
  TP --> PAY[payments]
  OR --> PG[(PostgreSQL)]
  OR --> RD[(Redis)]

  GW -- OTLP --> COL[OpenTelemetry Collector]
  OR -- OTLP --> COL
  PAY -- OTLP --> COL

  COL -- traces, tail sampling --> TEMPO[Tempo]
  COL -- logs --> LOKI[Loki]
  COL -- metrics --> PROM[Prometheus]

  PROM --> AM[Alertmanager]
  TEMPO --> GRAF[Grafana]
  LOKI --> GRAF
  PROM --> GRAF
```

**Request path:** `client -> gateway -> orders -> (PostgreSQL, Redis, Toxiproxy -> payments)`.
Toxiproxy sits between orders and payments so I can add latency on demand.

**Telemetry path:** every service sends OTLP to the Collector. The Collector samples traces, removes dangerous metric labels, and routes each signal to its backend. Grafana links them together (metric to trace, trace to logs).

## 4. The debugging method used in every incident

```mermaid
flowchart TD
  A[Alert or failed load test] --> B[Grafana RED dashboard: which service, since when]
  B --> C[Tempo: open a slow or failing trace]
  C --> D[Find the span that explains the time or error]
  D --> E[Loki: logs of the same service]
  E --> F[Root cause]
  F --> G[Mitigate first]
  G --> H[Permanent fix + guard + runbook]
```

## 5. The five incidents

All numbers below were measured on this repo, on a single Ubuntu machine.

### Incident 1: latency regression after a release (N+1 query)

- **Symptom:** `GET /api/orders` p95 goes from about 63-80 ms to about 113 ms. No errors.
- **Detect:** the k6 gate `p(95)<100` fails.
- **Investigate:** a healthy trace has 7 spans. The broken trace has **208 spans**: about 200 sequential `SELECT` spans under `orders`, one per order.
- **Root cause:** items were loaded with one query per order instead of one batched query.
- **Fix and guard:** batched query (`WHERE order_id = ANY(...)`), k6 latency gate, review rule "no SQL inside loops".
- Runbook: `incidents/01-n-plus-one/README.md`

### Incident 2: retry storm and cascading failure

- **Symptom:** every checkout fails. p95 = **5.04 s**, **100%** failed. The gateway returns 504.
- **Investigate:** one trace shows the gateway giving up at 5.03 s while `orders` keeps working until **8.06 s**. Orders called payments **4 times** (1 + 3 retries), each timing out at about 2 s. The payments spans themselves are short (about 70 ms): the delay is in the network path.
- **Root cause:** retry budget (4 x 2 s) is longer than the caller's timeout (5 s), no backoff, no jitter, no circuit breaker. Each retry also repeats the charge call (duplicate charge risk).
- **Fix:** 1 retry, 1 s timeout, exponential backoff with jitter, circuit breaker (5 failures, 10 s cooldown, fail fast with 503).
- **Result under the same fault:** p95 **5.04 s -> 35 ms**. After the fault is removed the breaker closes by itself: **0% errors**, no restart.
- Runbook: `incidents/02-retry-storm/README.md`

### Incident 3: database connection pool exhaustion

- **Symptom:** random HTTP 500 under load, **39.4%** of requests fail, p95 about 291 ms. Database CPU is low.
- **Investigate:** logs show `PoolError: connection pool exhausted`. Pool size is 2, concurrency is 5, each query holds a connection for 200 ms.
- **Root cause:** an exhausted pool raises an error immediately instead of waiting.
- **Fix:** right-size the pool (20), bounded queue wait (2 s) with a clean 503 on timeout, and new metrics `db_pool_in_use` and `db_pool_size`.
- **Result:** errors **39.4% -> 0%**.
- Runbook: `incidents/03-pool-exhaustion/README.md`

### Incident 4: high-cardinality metric label

- **Symptom:** Prometheus series count explodes after a "harmless" release.
- **Investigate:** `/api/v1/status/tsdb` shows `user_requests_total` with **3587 series** (the next metric has 224) and the label `user_id` with **3587 unique values**. Head series went from 1519 to 5125 in one 30 s test.
- **Root cause:** a metric label with unbounded values creates one series per user.
- **Fix:** drop the label in the Collector (`transform` processor), then remove it in code. Active series **3587 -> 1**.
- Runbook: `incidents/04-cardinality/README.md`

### Incident 5: telemetry cost and alert noise

- **Tail sampling** in the Collector: keep all error traces, keep all traces slower than 500 ms, keep 5% of the rest. With 200 healthy requests: **200 traces stored before, 7 after** (about 96% less storage).
- **Symptom-based alerts:** `HighErrorRate` (page), `HighLatencyP99`, `DbPoolSaturated`, `SeriesGrowthSpike` (tickets). Each alert links to a runbook in `runbooks/`.
- **Alertmanager:** grouping by alert and service, and inhibition (a `page` alert mutes `ticket` alerts of the same service).
- Notes: `incidents/05-tail-sampling-alerts/README.md`

## 6. Quick start

Requirements: Docker with the Compose plugin, about 5 GiB of free RAM.

```bash
git clone https://github.com/sonujha78/trace-hunter.git
cd trace-hunter
make up
```

| What | URL |
|---|---|
| Gateway (API) | http://localhost:8080 |
| Grafana (no login) | http://localhost:3000 |
| Prometheus | http://localhost:9090 |
| Alertmanager | http://localhost:9094 |
| Toxiproxy API | http://localhost:8474 |

Smoke test:

```bash
curl -s -X POST "localhost:8080/api/orders?customer_id=5&amount=20"
curl -s "localhost:8080/api/orders?limit=2"
```

Run a baseline load test (inside the Compose network):

```bash
./loadtests/run.sh            # orders.js, healthy p95 about 60-80 ms
./loadtests/run.sh checkout.js
```

Stop everything: `make down`

## 7. Run an incident yourself

```bash
# Incident 1
./incidents/01-n-plus-one/break.sh
./loadtests/run.sh
./incidents/01-n-plus-one/fix.sh

# Incident 2
./incidents/02-retry-storm/break.sh
./loadtests/run.sh checkout.js
./incidents/02-retry-storm/fix.sh
curl -X DELETE localhost:8474/proxies/payments/toxics/slow
./incidents/02-retry-storm/reset.sh

# Incident 3
./incidents/03-pool-exhaustion/break.sh
./loadtests/run.sh
./incidents/03-pool-exhaustion/fix.sh
./incidents/03-pool-exhaustion/reset.sh

# Incident 4
./incidents/04-cardinality/break.sh
./loadtests/run.sh cardinality.js
curl -s localhost:9090/api/v1/status/tsdb
./incidents/04-cardinality/reset.sh
```

Useful Tempo (TraceQL) queries in Grafana > Explore:

```text
{ resource.service.name="gateway" && name="GET /api/orders" }
{ resource.service.name="gateway" && name="POST /api/orders" && duration > 4s }
{ resource.service.name="gateway" && status=error }
```

## 8. Repository layout

```text
trace-hunter/
  services/{gateway,orders,payments}/   FastAPI services, OpenTelemetry instrumented
  deploy/compose/                        docker-compose.yml
  deploy/otel/                           Collector: sampling, label guard, routing
  deploy/{tempo,loki,prometheus,alertmanager,toxiproxy}/
  deploy/grafana/provisioning/           datasources and RED dashboard
  incidents/01..05/                      break, fix and reset scripts + runbook per incident
  loadtests/                             k6 scripts with thresholds
  runbooks/                              one runbook per alert
  .github/workflows/ci.yml               lint, validate, scan, smoke test
  Makefile  LICENSE  README.md
```

## 9. CI

| Job | What it checks |
|---|---|
| lint | pre-commit: whitespace, YAML, yamllint |
| validate | `docker compose config`, `promtool check rules`, Collector `validate` |
| scan | builds each service image and scans it with Trivy (HIGH and CRITICAL, report only) |
| smoke | starts the whole stack and creates a paid order through the gateway |

## 10. Key design decisions

- **OpenTelemetry Collector in the middle.** Services only know OTLP. Sampling, label dropping and routing change in one place, without redeploying apps.
- **Tail sampling instead of head sampling.** The decision is made after the trace is complete, so errors and slow traces are always kept. Trade-off: the Collector keeps spans in memory for `decision_wait`, so memory must be sized.
- **Symptom-based alerts.** Alert on errors and latency that users feel, not on CPU. Every alert has a runbook.
- **Fail fast.** Bounded retries plus a circuit breaker protect the caller and the dependency.
- **Latency gates are not enough.** During Incident 2 requests failed quickly and still passed the latency gate. Error rate needs its own alert.

## 11. What I learned (interview talking points)

- How to go from a metric spike to a trace to a log line in a couple of minutes.
- Why retries need a budget: total retry time must be lower than the upstream timeout.
- Why a pool can fail with low database CPU, and how to size pools against `max_connections`.
- How label cardinality affects Prometheus memory, and where to enforce limits.
- Why tail sampling saves cost without losing the traces you need during an incident.
- How to write alerts that point to user impact, with grouping and inhibition.

## 12. License

MIT. See [LICENSE](LICENSE).
