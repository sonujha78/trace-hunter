#!/usr/bin/env bash
# Mitigation: bigger pool (20) and queueing with a 2 s wait instead of instant errors.
set -euo pipefail
cd "$(dirname "$0")/../.."
export DB_POOL_SIZE=20 DB_HOLD_MS=200 DB_ACQUIRE_TIMEOUT_S=2
docker compose -f deploy/compose/docker-compose.yml up -d --build orders
echo "Incident 3 mitigated: pool 20, queue timeout 2 s (slow query still present)."
