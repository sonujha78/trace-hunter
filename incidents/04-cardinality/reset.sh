#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
unset HIGH_CARDINALITY
docker compose -f deploy/compose/docker-compose.yml up -d --build gateway
docker compose -f deploy/compose/docker-compose.yml restart otel-collector
echo "Incident 4 reset: label removed, collector cache cleared."
