#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo 'Usage: bash start-circuit.sh [deployment-directory]'
    echo 'Default directory: /opt/letto/docker/compose/letto'
    echo 'Requires docker-service-plugincircuit.yml in that directory. Compose reads .env if present.'
}

case "${1:-}" in
    --help|-h) usage; exit 0 ;;
    -*) usage >&2; exit 1 ;;
esac
if (( $# > 1 )); then usage >&2; exit 1; fi

deployment_dir="${1:-/opt/letto/docker/compose/letto}"
cd -- "$deployment_dir"
compose=(docker compose -f docker-service-plugincircuit.yml)

show_service_status() {
    "${compose[@]}" ps --all circuitplugin || true
    "${compose[@]}" logs --tail 80 circuitplugin || true
}

docker info >/dev/null
"${compose[@]}" config --quiet
echo 'Pulling the configured Circuit image:'
"${compose[@]}" config --images
"${compose[@]}" pull circuitplugin

if ! docker network inspect nw-letto >/dev/null 2>&1; then
    docker network create nw-letto
fi

echo 'Starting Circuit and waiting for the container health check...'
if ! "${compose[@]}" up -d --no-build --pull never --force-recreate \
    --wait --wait-timeout 180 circuitplugin; then
    echo 'Circuit failed to start or timed out.' >&2
    show_service_status
    exit 1
fi

"${compose[@]}" ps circuitplugin
echo 'Circuit is healthy.'
