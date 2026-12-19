# Incident 5: Telemetry cost and alert noise

## Symptom
Trace storage grows with traffic, and on-call receives noisy alerts that
do not point to user impact.

## Fix 1: tail sampling in the Collector
Policies: keep every error trace, keep every trace slower than 500 ms,
keep 5% of the rest.
Measured with 200 healthy requests: 200 traces stored before, 7 after
(about 96% less storage). Errors and slow traces are still kept.
Trade-off: the Collector must hold spans in memory for `decision_wait`
(5 s here), so it needs memory sizing (`num_traces`, `memory_limiter`).

## Fix 2: symptom-based alerts with runbooks
- HighErrorRate (page): 5xx ratio above 5% for 2 minutes.
- HighLatencyP99 (ticket): p99 above 1 s for 5 minutes.
- DbPoolSaturated (ticket): pool use above 80% for 5 minutes.
- SeriesGrowthSpike (ticket): series growth above 2000 in 10 minutes.
Every alert has a `runbook` annotation (see `runbooks/`).

## Fix 3: Alertmanager routing
- Group by alert name and service, so one incident is one notification.
- Inhibition: when a `page` alert fires for a service, `ticket` alerts for
  the same service are muted.

## Prevention
- Alert on user symptoms (errors, latency), not on causes (CPU, memory).
- Every alert must have an owner and a runbook, otherwise delete it.
