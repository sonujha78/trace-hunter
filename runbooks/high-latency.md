# Runbook: HighLatencyP99 (ticket)

**Meaning:** p99 latency of a service is above 1 s for 5 minutes.

1. Compare p99 with the previous deploy time in Grafana.
2. Tempo: `{ resource.service.name="gateway" && duration > 1s }`.
3. Look at the span waterfall: many small sequential spans means N+1 (incident 01);
   one long span to a dependency means a slow downstream (incident 02).
4. Roll back the last release if the regression started at deploy time.
