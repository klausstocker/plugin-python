#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo 'Usage: bash start-circuit.sh [deployment-directory]'
    echo 'Default directory: /opt/letto/docker/compose/letto'
    echo 'Requires docker-service-plugincircuit.yml and .env in that directory.'
}

case "${1:-}" in
    --help|-h) usage; exit 0 ;;
    -*) usage >&2; exit 1 ;;
esac
if (( $# > 1 )); then usage >&2; exit 1; fi

deployment_dir="${1:-/opt/letto/docker/compose/letto}"
cd -- "$deployment_dir"
for file in docker-service-plugincircuit.yml .env; do
    if [[ ! -f "$file" ]]; then
        echo "Missing $PWD/$file" >&2
        exit 1
    fi
done

compose=(docker compose --env-file .env -f docker-service-plugincircuit.yml)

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

echo 'Checking the Circuit JavaScript exports in both LeTTo volumes...'
if ! "${compose[@]}" exec -T circuitplugin python - <<'PY'
import os
from filecmp import cmp
from pathlib import Path

source = Path(os.environ["RESOURCE_DIR"]) / "plugins" / "Circuit"
targets = (
    Path(os.environ["letto_pathPlugins"]) / "Circuit",
    Path(os.environ["letto_pathImages"]) / "plugins" / "Circuit",
)
jointjs = sorted((source / "vendor").glob("joint-*.min.js"))
if not jointjs:
    raise SystemExit(f"No JointJS file found in {source / 'vendor'}")

for script in [source / "CircuitScript.js", source / "CircuitConfigScript.js", *jointjs]:
    for target in targets:
        exported = target / script.relative_to(source)
        if not script.is_file() or not exported.is_file() or not cmp(script, exported, shallow=False):
            raise SystemExit(f"Missing or outdated Circuit export: {exported}")
PY
then
    echo 'Circuit is running, but the LeTTo resource export check failed.' >&2
    show_service_status
    exit 1
fi

"${compose[@]}" ps circuitplugin
echo 'Circuit is healthy and its JavaScript exports match the image.'
