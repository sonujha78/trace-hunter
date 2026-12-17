#!/usr/bin/env bash
# Resilient settings: 1 retry, 1s timeout (worst case ~2.1s < gateway 5s), circuit breaker active.
set -euo pipefail
cd "$(dirname "$0")/../.."
export PAYMENT_RETRIES=1 PAYMENT_TIMEOUT_S=1
docker compose -f deploy/compose/docker-compose.yml up -d --build orders
echo "Incident 2 mitigated: bounded retries, backoff+jitter, circuit breaker."
