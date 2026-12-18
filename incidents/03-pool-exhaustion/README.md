# Incident 3: Database connection pool exhaustion

## Symptom
Random HTTP 500 errors on `GET /api/orders` under load (about 40% of requests),
while database CPU is low and nothing looks "down".

## Detect
- k6: `http_req_failed` 39.4%, p95 ~290 ms.
- Grafana RED dashboard: error rate rises for `orders` and `gateway`.
- Metric `db_pool_in_use` stays at `db_pool_size`.

## Investigate
1. Orders logs: `psycopg2.pool.PoolError: connection pool exhausted`.
2. Traces: failing requests end quickly with an error before any SELECT span.
3. Pool metrics: in_use equals size (2 of 2) while concurrency is 5.

## Root cause
Pool of 2 connections, each request holds a connection for ~200 ms (slow query),
concurrency is 5. When the pool is empty the driver raises an error immediately
instead of waiting, so extra requests fail with 500.

## Fix
- Right-size the pool (2 -> 20), based on concurrency x query time.
- Queue with a bounded wait (2 s) and return 503 on timeout instead of a raw 500.
- Export `db_pool_in_use` and `db_pool_size` metrics.
Result: 0% errors under the same load.

## Prevention
- Alert when `db_pool_in_use / db_pool_size > 0.8` for 5 minutes.
- Find the slow query (this is the real fix): add index, or fix the query.
- Keep `pool size x app replicas` below PostgreSQL `max_connections`
  (use PgBouncer when replicas grow).
- Never hold a connection while calling other services.

## Reproduce
    ./incidents/03-pool-exhaustion/break.sh
    ./loadtests/run.sh
    ./incidents/03-pool-exhaustion/fix.sh
    ./incidents/03-pool-exhaustion/reset.sh
