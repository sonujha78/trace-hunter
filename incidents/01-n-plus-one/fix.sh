#!/usr/bin/env bash
# Rolls back to the batched query (single SQL query for all items).
set -euo pipefail
cd "$(dirname "$0")/../.."
export N_PLUS_ONE=false
docker compose -f deploy/compose/docker-compose.yml up -d orders
echo "Incident 1 fixed: batched query restored."
