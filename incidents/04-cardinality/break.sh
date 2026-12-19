#!/usr/bin/env bash
# A "harmless" metric label (user_id) is shipped by the gateway.
set -euo pipefail
cd "$(dirname "$0")/../.."
export HIGH_CARDINALITY=true
docker compose -f deploy/compose/docker-compose.yml up -d --build gateway
echo "Incident 4 started: gateway exports user_id as a metric label."
