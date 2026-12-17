#!/usr/bin/env bash
# Simulates a bad release: orders starts doing one SQL query per order (N+1).
set -euo pipefail
cd "$(dirname "$0")/../.."
export N_PLUS_ONE=true
docker compose -f deploy/compose/docker-compose.yml up -d orders
echo "Incident 1 started: N+1 queries enabled in orders."
