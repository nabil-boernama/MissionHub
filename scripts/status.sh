#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_DIR="$ROOT_DIR/.runtime"

echo "=========================================="
echo " MissionHub Service Status"
echo "=========================================="

if [[ -f "$RUNTIME_DIR/mode" ]]; then
    printf 'Mode: %s\n\n' "$(cat "$RUNTIME_DIR/mode")"
fi

for service in backend proxy ros2 frontend; do
    pid_file="$RUNTIME_DIR/$service.service.pid"

    if [[ -f "$pid_file" ]]; then
        pid="$(cat "$pid_file")"

        if [[ "$pid" =~ ^[0-9]+$ ]] \
            && kill -0 "$pid" 2>/dev/null; then
            printf '%-12s RUNNING (PID %s)\n' "$service" "$pid"
        else
            printf '%-12s STOPPED\n' "$service"
        fi
    else
        printf '%-12s NOT STARTED\n' "$service"
    fi
done

echo ""

if curl -fsS --max-time 5 \
    http://127.0.0.1:8002/ready >/dev/null 2>&1; then
    echo "API readiness: READY"
else
    echo "API readiness: UNAVAILABLE"
fi

if curl -fsS --max-time 3 \
    http://127.0.0.1:5173 >/dev/null 2>&1; then
    echo "Dashboard: AVAILABLE"
else
    echo "Dashboard: UNAVAILABLE"
fi

echo ""
echo "Logs: $RUNTIME_DIR/logs"
echo "=========================================="
