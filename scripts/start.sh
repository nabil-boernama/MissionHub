#!/usr/bin/env bash

set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_DIR="$ROOT_DIR/.runtime"
LOG_DIR="$RUNTIME_DIR/logs"

MODE="${1:-local}"

AWS_PROFILE_NAME="${MISSIONHUB_AWS_PROFILE:-academy-sandbox}"
REGION="${AWS_REGION:-us-east-1}"

declare -a CHILDREN=()

cd "$ROOT_DIR"

mkdir -p "$LOG_DIR"

log() {
    printf '[MissionHub] %s\n' "$*"
}

fail() {
    log "ERROR: $*"
    exit 1
}

require_command() {
    command -v "$1" >/dev/null 2>&1 \
        || fail "Missing command: $1"
}

if [[ "$MODE" != "local" && "$MODE" != "cloud" ]]; then
    fail "Mode must be local or cloud"
fi

require_command flock

# Prevent multiple MissionHub instances
exec 9>"$RUNTIME_DIR/startup.lock"

flock -n 9 || fail "MissionHub is already running"

cleanup() {
    trap - EXIT INT TERM

    log "Stopping MissionHub services"

    for pid in "${CHILDREN[@]}"; do
        kill -TERM -- "-$pid" 2>/dev/null || true
    done

    for _ in {1..5}; do
        local alive=0

        for pid in "${CHILDREN[@]}"; do
            if kill -0 -- "-$pid" 2>/dev/null; then
                alive=1
            fi
        done

        if [[ "$alive" == 0 ]]; then
            break
        fi

        sleep 1
    done

    for pid in "${CHILDREN[@]}"; do
        kill -KILL -- "-$pid" 2>/dev/null || true
        wait "$pid" 2>/dev/null || true
    done

    rm -f "$RUNTIME_DIR/supervisor.pid"
    rm -f "$RUNTIME_DIR/mode"
    rm -f "$RUNTIME_DIR/"*.service.pid

    log "MissionHub stopped"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Store PID and process start time
START_TIME="$(awk '{print $22}' "/proc/$$/stat")"

printf '%s %s\n' "$$" "$START_TIME" \
    > "$RUNTIME_DIR/supervisor.pid"

printf '%s\n' "$MODE" > "$RUNTIME_DIR/mode"

start_service() {
    local name="$1"
    shift

    log "Starting $name"

    setsid "$@" > "$LOG_DIR/$name.log" 2>&1 9>&- &

    local pid=$!

    CHILDREN+=("$pid")

    printf '%s\n' "$pid" \
        > "$RUNTIME_DIR/$name.service.pid"
}

wait_http() {
    local name="$1"
    local url="$2"

    for _ in {1..60}; do
        if curl -fsS --max-time 3 "$url" >/dev/null 2>&1; then
            log "$name is ready"
            return 0
        fi

        sleep 1
    done

    fail "$name failed readiness check. See $LOG_DIR"
}

aws_cli() {
    aws "$@" \
        --profile "$AWS_PROFILE_NAME" \
        --region "$REGION" \
        --no-cli-pager
}

local_aws() {
    env \
        -u AWS_SESSION_TOKEN \
        -u AWS_SECURITY_TOKEN \
        -u AWS_PROFILE \
        AWS_ACCESS_KEY_ID=localdev \
        AWS_SECRET_ACCESS_KEY=localdev \
        aws "$@" \
        --endpoint-url http://127.0.0.1:8001 \
        --region us-east-1 \
        --no-cli-pager
}

ensure_table() {
    local table="$1"
    local key="$2"

    if ! local_aws dynamodb describe-table \
        --table-name "$table" >/dev/null 2>&1; then

        log "Creating DynamoDB table: $table"

        local_aws dynamodb create-table \
            --table-name "$table" \
            --attribute-definitions "AttributeName=$key,AttributeType=S" \
            --key-schema "AttributeName=$key,KeyType=HASH" \
            --billing-mode PAY_PER_REQUEST >/dev/null
    fi

    local_aws dynamodb wait table-exists \
        --table-name "$table"
}

# ==========================================
# 1. Preflight validation
# ==========================================

log "Starting MissionHub in $MODE mode"

for cmd in uv npm aws curl setsid python3; do
    require_command "$cmd"
done

[[ -f /opt/ros/jazzy/setup.bash ]] \
    || fail "ROS 2 Jazzy not found"

[[ -f "$ROOT_DIR/ros2_ws/install/setup.bash" ]] \
    || fail "ROS workspace not built. Run colcon build first"

[[ -d "$ROOT_DIR/frontend/node_modules" ]] \
    || fail "Frontend dependencies missing. Run npm ci"

PORTS=(8002 5173)

if [[ "$MODE" == "local" ]]; then
    PORTS+=(8000)
fi

python3 - "${PORTS[@]}" <<'PY'
import socket
import sys

for value in sys.argv[1:]:
    port = int(value)

    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            sys.exit(f"Required port {port} is unavailable")
PY

# ==========================================
# 2. Backend configuration
# ==========================================

if [[ "$MODE" == "local" ]]; then
    require_command docker

    log "Starting DynamoDB Local"

    docker compose up -d

    database_ready=false

    for _ in {1..30}; do
        if local_aws dynamodb list-tables >/dev/null 2>&1; then
            database_ready=true
            break
        fi

        sleep 1
    done

    [[ "$database_ready" == true ]] \
        || fail "DynamoDB Local unavailable"

    ensure_table missionhub-missions mission_id
    ensure_table missionhub-robots robot_id

    export MISSIONHUB_API_URL="http://127.0.0.1:8000"

    start_service backend \
        env -u PYTHONPATH -u PYTHONHOME \
        DYNAMODB_ENDPOINT_URL=http://127.0.0.1:8001 \
        DYNAMODB_MISSIONS_TABLE=missionhub-missions \
        DYNAMODB_ROBOTS_TABLE=missionhub-robots \
        S3_RESULTS_BUCKET="" \
        uv run --locked --project backend \
        uvicorn app.main:app \
        --app-dir "$ROOT_DIR/backend" \
        --host 127.0.0.1 \
        --port 8000

    wait_http backend "$MISSIONHUB_API_URL/ready"

else
    log "Validating AWS credentials"

    aws_cli sts get-caller-identity >/dev/null

    FUNCTION_URL="$(aws lambda get-function-url-config \
        --function-name missionhub-api \
        --profile "$AWS_PROFILE_NAME" \
        --region "$REGION" \
        --query 'FunctionUrl' \
        --output text \
        --no-cli-pager)" \
        || fail "Failed to retrieve Lambda Function URL"

    FUNCTION_URL="${FUNCTION_URL%/}"

    [[ "$FUNCTION_URL" == https://* ]] \
        || fail "Invalid Lambda Function URL"

    export MISSIONHUB_API_URL="$FUNCTION_URL"

    [[ -d "$ROOT_DIR/ros2_ws/.deps" ]] \
        || fail "ROS 2 cloud dependencies missing"

    log "AWS Lambda endpoint discovered"
fi

export MISSIONHUB_MODE="$MODE"
export MISSIONHUB_AWS_PROFILE="$AWS_PROFILE_NAME"
export AWS_REGION="$REGION"

# MQTT broker configuration

if [[ "$MODE" == "local" ]]; then
    export MQTT_HOST=127.0.0.1
    export MQTT_PORT=1883
    export MQTT_TLS=false
    export MQTT_TOPIC_PREFIX=missionhub

    unset MQTT_ROBOT_USERNAME
    unset MQTT_ROBOT_PASSWORD
    unset MQTT_GATEWAY_USERNAME
    unset MQTT_GATEWAY_PASSWORD
    unset MQTT_CA_FILE

else
    MQTT_ENV_FILE="$HOME/.config/missionhub/mqtt.env"

    [[ -r "$MQTT_ENV_FILE" ]] \
        || fail "Missing MQTT configuration: $MQTT_ENV_FILE"

    set -a

    # MQTT credentials are stored outside the repository.
    # shellcheck disable=SC1090
    source "$MQTT_ENV_FILE"

    set +a

    log "MQTT cloud configuration loaded"
fi

log "MQTT broker: $MQTT_HOST:$MQTT_PORT"

export MISSIONHUB_ROBOT_ID="${MISSIONHUB_ROBOT_ID:-robot-001}"
export MISSIONHUB_ROBOT_NAME="${MISSIONHUB_ROBOT_NAME:-Vayuastra-01}"

# ==========================================
# 3. Dashboard proxy
# ==========================================

start_service proxy \
    env -u PYTHONPATH -u PYTHONHOME \
    uv run --locked --project backend \
    python scripts/dashboard-proxy.py

wait_http proxy "http://127.0.0.1:8002/ready"

# ==========================================
# 4. ROS 2 simulation
# ==========================================

# Variables must expand inside the child Bash process.
# shellcheck disable=SC2016
start_service ros2 \
    bash -c '
        set -e

        source /opt/ros/jazzy/setup.bash
        source ros2_ws/install/setup.bash

        export PYTHONPATH="$PWD/ros2_ws/.deps:${PYTHONPATH:-}"

        python3 -c "import rclpy; import paho.mqtt.client"

        if [[ "$MISSIONHUB_MODE" == "cloud" ]]; then
            python3 -c "import boto3"
        fi

        exec ros2 launch missionhub_agent simulation.launch.py
    '

# ==========================================
# 5. Frontend
# ==========================================

start_service frontend \
    npm --prefix frontend run dev -- \
        --host 127.0.0.1 \
        --port 5173 \
        --strictPort

wait_http frontend "http://127.0.0.1:5173"

# ==========================================
# 6. Application summary
# ==========================================

printf '\n'
printf '==========================================\n'
printf ' MissionHub services started\n'
printf '==========================================\n'
printf ' Mode      : %s\n' "$MODE"
printf ' Dashboard : http://127.0.0.1:5173\n'
printf ' Proxy     : http://127.0.0.1:8002\n'
printf ' Logs      : %s\n' "$LOG_DIR"
printf '==========================================\n'
printf ' Press Ctrl+C to stop all application services\n'
printf '\n'

# Monitor application processes
while true; do
    for pid in "${CHILDREN[@]}"; do
        if ! kill -0 "$pid" 2>/dev/null; then
            fail "A service exited unexpectedly. Check logs."
        fi
    done

    sleep 2
done
