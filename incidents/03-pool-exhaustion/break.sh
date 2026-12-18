#!/usr/bin/env bash
# Tiny DB pool (2) and queries that hold a connection for 200 ms.
set -euo pipefail
cd "$(dirname "$0")/../.."
export DB_POOL_SIZE=2 DB_HOLD_MS=200
docker compose -f deploy/compose/docker-compose.yml up -d --build orders
echo "Incident 3 started: pool size 2, each query holds a connection 200 ms."
