#!/usr/bin/env bash
# Removes the latency and restores the default orders settings.
set -euo pipefail
cd "$(dirname "$0")/../.."
curl -s -X DELETE localhost:8474/proxies/payments/toxics/slow >/dev/null || true
unset PAYMENT_RETRIES PAYMENT_TIMEOUT_S
docker compose -f deploy/compose/docker-compose.yml up -d orders
echo "Incident 2 reset: payments healthy, orders defaults restored."
