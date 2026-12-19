# Runbook: SeriesGrowthSpike (ticket)

**Meaning:** Prometheus head series grew by more than 2000 in 10 minutes.

1. `curl -s localhost:9090/api/v1/status/tsdb`
2. Look at `seriesCountByMetricName` and `labelValueCountByLabelName`.
3. The label with the most unique values is the culprit (for example `user_id`).
4. Drop it in the Collector (`transform` processor), then fix the code.
