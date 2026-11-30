#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_FILE="$ROOT_DIR/.runtime/supervisor.pid"

if [[ ! -f "$PID_FILE" ]]; then
    echo "MissionHub is not running"
    exit 0
fi

read -r pid start_time < "$PID_FILE"

if [[ ! "$pid" =~ ^[0-9]+$ || "$pid" -le 1 ]]; then
    echo "Invalid supervisor PID"
    exit 1
fi

if [[ ! -r "/proc/$pid/stat" ]]; then
    echo "MissionHub supervisor is not running"
    exit 0
fi

current_start_time="$(awk '{print $22}' "/proc/$pid/stat")"

if [[ "$current_start_time" != "$start_time" ]]; then
    echo "Stale PID file. Refusing to stop an unrelated process."
    exit 1
fi

echo "Stopping MissionHub..."

kill -TERM "$pid"

for _ in {1..15}; do
    if [[ ! -r "/proc/$pid/stat" ]]; then
        echo "MissionHub stopped"
        exit 0
    fi

    sleep 1
done

echo "Supervisor has not stopped yet. Check application logs."
exit 1
