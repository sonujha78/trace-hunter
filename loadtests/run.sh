#!/usr/bin/env bash
# Runs the k6 load test inside the compose network.
set -euo pipefail
cd "$(dirname "$0")/.."
docker run --rm -i --network trace-hunter_default \
  -v "$PWD/loadtests:/scripts" \
  grafana/k6 run -e BASE_URL=http://gateway:8000 /scripts/${1:-orders.js}
