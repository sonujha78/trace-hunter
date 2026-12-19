# Incident 4: High-cardinality metric label

## Symptom
Prometheus memory climbs and queries get slower after a feature release.
Nothing is "down", but the number of time series keeps growing.

## Detect
- `prometheus_tsdb_head_series`: 1519 -> 5125 within one 30 s load test.
- Alert idea: head series growth rate, and head series above a fixed budget.

## Investigate
Prometheus TSDB status (`/api/v1/status/tsdb`):
- Top metric by series count: `user_requests_total` = 3587 series
  (next metric: 224).
- Top label by unique values: `user_id` = 3587.
One label with unbounded values (a user id) creates one series per user.

## Root cause
A new counter in the gateway used `user_id` as a metric label. Every new user
creates a new time series. Cost grows with users, not with traffic.

## Fix
- Drop the label in the OpenTelemetry Collector (`transform` processor,
  `delete_key(attributes, "user_id")`). Active series: 3587 -> 1.
- Real fix in code: remove the label. Put user ids in traces or logs, which
  handle high cardinality, not in metrics.

## Prevention
- Collector-level guard rails (drop or allow-list labels).
- Review rule: metric labels must have a small, bounded set of values.
- Prometheus `sample_limit` / `label_limit` per scrape target.
- Alert on series growth and on head series budget.

## Reproduce
    ./incidents/04-cardinality/break.sh
    ./loadtests/run.sh cardinality.js
    curl -s localhost:9090/api/v1/status/tsdb
    ./incidents/04-cardinality/reset.sh
