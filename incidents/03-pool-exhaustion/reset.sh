#!/usr/bin/env bash
# Restores default pool size and removes the slow query.
set -euo pipefail
cd "$(dirname "$0")/../.."
unset DB_POOL_SIZE DB_HOLD_MS
docker compose -f deploy/compose/docker-compose.yml up -d --build orders
echo "Incident 3 reset: defaults restored."
