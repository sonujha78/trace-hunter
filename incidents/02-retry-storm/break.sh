#!/usr/bin/env bash
# Payments becomes slow (3s latency via Toxiproxy) and orders retries 3 times.
set -euo pipefail
cd "$(dirname "$0")/../.."
curl -s -X DELETE localhost:8474/proxies/payments/toxics/slow >/dev/null || true
curl -s -X POST localhost:8474/proxies/payments/toxics \
  -d '{"name":"slow","type":"latency","stream":"downstream","attributes":{"latency":3000}}' >/dev/null
export PAYMENT_RETRIES=3 PAYMENT_TIMEOUT_S=2
docker compose -f deploy/compose/docker-compose.yml up -d orders
echo "Incident 2 started: payments +3000ms latency, orders retries=3."
