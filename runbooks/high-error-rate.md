# Runbook: HighErrorRate (page)

**Meaning:** more than 5% of requests to a service return 5xx for 2 minutes.

1. Open Grafana "Service Overview (RED)" and find the service with errors.
2. Grafana > Explore > Tempo: `{ resource.service.name="<svc>" && status=error }`.
3. Open one failing trace: find the first span with an error.
4. Check logs for the same trace (Loki, `service_name="<svc>"`).
5. Typical causes: dependency slow (see incident 02), pool exhausted (incident 03), bad release.
6. Mitigate first (rollback, scale, fail fast), investigate after.
