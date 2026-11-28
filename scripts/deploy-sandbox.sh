#!/usr/bin/env bash

set -euo pipefail

# Isolate deployment from external Python environments
unset PYTHONPATH
unset PYTHONHOME

# ==========================================
# MissionHub Sandbox Deployment
# ==========================================

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT_DIR"

# Configuration
AWS_PROFILE="academy-sandbox"
AWS_REGION="us-east-1"

PROJECT_NAME="missionhub"
FUNCTION_NAME="${PROJECT_NAME}-api"
TABLE_NAME="${PROJECT_NAME}-missions"

PACKAGE_PATH="dist/missionhub-lambda.zip"

export AWS_PAGER=""

# ==========================================
# Helper Functions
# ==========================================

log() {
    printf '\n[INFO] %s\n' "$1"
}

success() {
    printf '[OK] %s\n' "$1"
}

fail() {
    printf '[ERROR] %s\n' "$1" >&2
    exit 1
}

aws_cli() {
    aws "$@" \
        --profile "$AWS_PROFILE" \
        --region "$AWS_REGION" \
        --no-cli-pager
}

# ==========================================
# 1. Verify Prerequisites
# ==========================================

log "Checking deployment prerequisites"

for cmd in aws uv sha256sum openssl; do
    command -v "$cmd" >/dev/null 2>&1 \
        || fail "Required command not found: $cmd"
done

success "All prerequisites available"

# ==========================================
# 2. Verify AWS Credentials
# ==========================================

log "Validating AWS credentials"

ACCOUNT_ID="$(aws_cli sts get-caller-identity \
    --query Account \
    --output text)"

BUCKET_NAME="${PROJECT_NAME}-deployments-${ACCOUNT_ID}"

success "AWS credentials are valid"

# ==========================================
# 3. Verify Infrastructure
# ==========================================

log "Checking deployment infrastructure"

aws_cli s3api head-bucket \
    --bucket "$BUCKET_NAME"

PUBLIC_ACCESS_BLOCK="$(aws_cli s3api get-public-access-block \
    --bucket "$BUCKET_NAME" \
    --query 'PublicAccessBlockConfiguration.[BlockPublicAcls,IgnorePublicAcls,BlockPublicPolicy,RestrictPublicBuckets]' \
    --output text)"

[[ "$PUBLIC_ACCESS_BLOCK" == $'True\tTrue\tTrue\tTrue' ]] \
    || fail "S3 Block Public Access is not fully enabled"

TABLE_STATUS="$(aws_cli dynamodb describe-table \
    --table-name "$TABLE_NAME" \
    --query 'Table.TableStatus' \
    --output text)"

[[ "$TABLE_STATUS" == "ACTIVE" ]] \
    || fail "DynamoDB table is not active"

FUNCTION_STATE="$(aws_cli lambda get-function-configuration \
    --function-name "$FUNCTION_NAME" \
    --query State \
    --output text)"

[[ "$FUNCTION_STATE" == "Active" ]] \
    || fail "Lambda function is not active"

AUTH_TYPE="$(aws_cli lambda get-function-url-config \
    --function-name "$FUNCTION_NAME" \
    --query AuthType \
    --output text)"

[[ "$AUTH_TYPE" == "AWS_IAM" ]] \
    || fail "Lambda Function URL is not secured with AWS_IAM"

success "Deployment infrastructure is ready"

# ==========================================
# 4. Code Quality
# ==========================================

log "Running Ruff code quality checks"

(
    cd backend
    uv run --locked ruff check .
)

success "Code quality checks passed"

# ==========================================
# 5. Automated Tests
# ==========================================

log "Running automated tests"

(
    cd backend
    uv run --locked python -m pytest -v
)

success "Automated tests passed"

# ==========================================
# 6. Build Lambda Package
# ==========================================

log "Building Lambda deployment package"

bash scripts/build-lambda.sh

[[ -s "$PACKAGE_PATH" ]] \
    || fail "Deployment package is missing or empty"

success "Lambda deployment package built"

# ==========================================
# 7. Generate Artifact Hash
# ==========================================

log "Generating deployment artifact hash"

ARTIFACT_HASH="$(sha256sum "$PACKAGE_PATH" | cut -d ' ' -f 1)"

ARTIFACT_KEY="lambda/${ARTIFACT_HASH}.zip"

LOCAL_CODE_SHA="$(openssl dgst -sha256 -binary "$PACKAGE_PATH" \
    | openssl base64 -A)"

success "Artifact hash generated"

# ==========================================
# 8. Upload Artifact to S3
# ==========================================

log "Uploading deployment artifact to S3"

aws_cli s3 cp \
    "$PACKAGE_PATH" \
    "s3://${BUCKET_NAME}/${ARTIFACT_KEY}" \
    --sse AES256

success "Deployment artifact uploaded"

# ==========================================
# 9. Update Lambda Function
# ==========================================

log "Updating Lambda function code"

aws_cli lambda update-function-code \
    --function-name "$FUNCTION_NAME" \
    --s3-bucket "$BUCKET_NAME" \
    --s3-key "$ARTIFACT_KEY" \
    --query '{
        FunctionName:FunctionName,
        CodeSize:CodeSize,
        LastUpdateStatus:LastUpdateStatus
    }' \
    --output json

log "Waiting for Lambda update completion"

aws_cli lambda wait function-updated \
    --function-name "$FUNCTION_NAME"

success "Lambda code updated"

# ==========================================
# 10. Verify Deployment
# ==========================================

log "Verifying deployed Lambda package"

REMOTE_CODE_SHA="$(aws_cli lambda get-function-configuration \
    --function-name "$FUNCTION_NAME" \
    --query CodeSha256 \
    --output text)"

[[ "$LOCAL_CODE_SHA" == "$REMOTE_CODE_SHA" ]] \
    || fail "Deployed Lambda package hash does not match"

success "Deployment package integrity verified"

# ==========================================
# 11. Cloud Smoke Tests
# ==========================================

log "Running cloud smoke tests"

uv run --locked --project backend \
    python scripts/smoke-test-cloud.py

success "Cloud smoke tests passed"

# ==========================================
# Deployment Summary
# ==========================================

printf '\n'
printf '==========================================\n'
printf ' MissionHub Deployment Successful\n'
printf '==========================================\n'
printf ' Function : %s\n' "$FUNCTION_NAME"
printf ' Region   : %s\n' "$AWS_REGION"
printf ' Artifact : %s\n' "$ARTIFACT_KEY"
printf ' Status   : SUCCESS\n'
printf '==========================================\n'
