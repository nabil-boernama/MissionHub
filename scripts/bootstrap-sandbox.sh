#!/usr/bin/env bash

set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

PROFILE="${MISSIONHUB_AWS_PROFILE:-academy-sandbox}"
REGION="${AWS_REGION:-us-east-1}"
STACK="missionhub-stack"
FUNCTION="missionhub-api"

cd "$ROOT_DIR"

log() {
    printf '[Bootstrap] %s\n' "$*"
}

fail() {
    log "ERROR: $*"
    exit 1
}

aws_cli() {
    aws "$@" \
        --profile "$PROFILE" \
        --region "$REGION" \
        --no-cli-pager
}

confirm() {
    local answer
    read -r -p "$1 [y/N]: " answer
    [[ "$answer" =~ ^[Yy]$ ]]
}

pause() {
    read -r -p "Press Enter after completing the instructions..." _
}

command -v aws >/dev/null 2>&1 \
    || fail "AWS CLI is not installed"

printf '\n'
echo "=========================================="
echo " MissionHub — AWS Sandbox Bootstrap"
echo "=========================================="
printf '\n'

# ==========================================
# 1. Validate credentials
# ==========================================

log "Validating AWS credentials"

ACCOUNT_ID="$(aws_cli sts get-caller-identity \
    --query Account --output text)" \
    || fail "Update your AWS Academy credentials first"

RESULTS_BUCKET="missionhub-results-${ACCOUNT_ID}"
DEPLOYMENTS_BUCKET="missionhub-deployments-${ACCOUNT_ID}"

log "Account: $ACCOUNT_ID"
log "Region: $REGION"
log "Profile: $PROFILE"

# ==========================================
# 2. DynamoDB and CloudWatch
# ==========================================

printf '\n'
log "Checking supporting infrastructure"

if aws_cli dynamodb describe-table \
    --table-name missionhub-missions >/dev/null 2>&1 \
    && aws_cli dynamodb describe-table \
    --table-name missionhub-robots >/dev/null 2>&1 \
    && [[ "$(aws_cli logs describe-log-groups \
        --log-group-name-prefix "/aws/lambda/$FUNCTION" \
        --query "logGroups[?logGroupName=='/aws/lambda/$FUNCTION'].logGroupName" \
        --output text)" == "/aws/lambda/$FUNCTION" ]]; then

    log "DynamoDB tables and CloudWatch log group exist"

else
    log "Supporting infrastructure is missing or inaccessible"

    if confirm "Deploy supporting infrastructure using CloudFormation?"; then
        aws_cli cloudformation deploy \
            --template-file infrastructure/sandbox.yaml \
            --stack-name "$STACK" \
            --no-fail-on-empty-changeset
    else
        fail "Supporting infrastructure is required"
    fi
fi

for table in missionhub-missions missionhub-robots; do
    aws_cli dynamodb wait table-exists \
        --table-name "$table"

    log "Table ready: $table"
done

# ==========================================
# 3. Lambda manual bootstrap
# ==========================================

printf '\n'
log "Checking Lambda function"

while ! aws_cli lambda get-function \
    --function-name "$FUNCTION" >/dev/null 2>&1; do

    cat <<GUIDE

==========================================
 MANUAL STEP — CREATE LAMBDA FUNCTION
==========================================

Open AWS Management Console:

https://${REGION}.console.aws.amazon.com/lambda/home?region=${REGION}#/create/function

1. Select "Author from scratch".

2. Basic information:

   Function name : ${FUNCTION}
   Runtime       : Python 3.12
   Architecture  : x86_64

3. Expand "Change default execution role".

4. Select "Use an existing role".

5. Select LabRole.

6. Click "Create function".

The default placeholder code is sufficient.
The deployment script will upload the real application.

IMPORTANT:
Do not invoke or test the placeholder function yet.

==========================================

GUIDE

    pause
done

log "Lambda function exists"

# ==========================================
# 4. Lambda runtime configuration
# ==========================================

printf '\n'
log "Checking Lambda runtime configuration"

aws_cli lambda get-function-configuration \
    --function-name "$FUNCTION" \
    --query '{
        Runtime:Runtime,
        Architecture:Architectures,
        Handler:Handler,
        Memory:MemorySize,
        Timeout:Timeout,
        Role:Role
    }' \
    --output table

cat <<GUIDE

Required Lambda configuration:

  Runtime      : python3.12
  Architecture : x86_64
  Handler      : app.handler.handler
  Memory       : 256 MB
  Timeout      : 30 seconds
  Role         : LabRole

Console:
https://${REGION}.console.aws.amazon.com/lambda/home?region=${REGION}#/functions/${FUNCTION}

GUIDE

if confirm "Apply handler, memory and timeout settings using AWS CLI?"; then
    if aws_cli lambda update-function-configuration \
        --function-name "$FUNCTION" \
        --handler app.handler.handler \
        --memory-size 256 \
        --timeout 30 >/dev/null; then

        aws_cli lambda wait function-updated \
            --function-name "$FUNCTION"

        log "Lambda runtime settings updated"

    else
        log "CLI configuration update failed"
        log "Apply the settings manually in Lambda Console"
        pause
    fi
else
    log "Ensure the runtime settings match the required values"
fi

# ==========================================
# 5. Function URL
# ==========================================

printf '\n'
log "Checking Lambda Function URL"

while true; do
    FUNCTION_URL="$(aws lambda get-function-url-config \
    --function-name "$FUNCTION" \
    --profile "$PROFILE" \
    --region "$REGION" \
    --query 'FunctionUrl' \
    --output text \
    --no-cli-pager)" || FUNCTION_URL=""

printf '[Bootstrap] Detected URL: <%s>\n' "$FUNCTION_URL"

    if [[ "$FUNCTION_URL" == https://* ]]; then
        break
    fi

    cat <<GUIDE

==========================================
 MANUAL STEP — CREATE FUNCTION URL
==========================================

Open Lambda function:

https://${REGION}.console.aws.amazon.com/lambda/home?region=${REGION}#/functions/${FUNCTION}

1. Open the Configuration tab.
2. Select Function URL.
3. Click Create function URL.
4. Configure:

   Auth type   : AWS_IAM
   Invoke mode : BUFFERED
   CORS        : Disabled

5. Save the configuration.

Do not select Auth type NONE.

==========================================

GUIDE

    pause
done

AUTH_TYPE="$(aws_cli lambda get-function-url-config \
    --function-name "$FUNCTION" \
    --query AuthType --output text)"

INVOKE_MODE="$(aws_cli lambda get-function-url-config \
    --function-name "$FUNCTION" \
    --query InvokeMode --output text)"

[[ "$AUTH_TYPE" == "AWS_IAM" ]] \
    || fail "Function URL must use AWS_IAM authentication"

[[ "$INVOKE_MODE" == "BUFFERED" ]] \
    || fail "Function URL must use BUFFERED invoke mode"

log "Function URL ready"
log "$FUNCTION_URL"

# ==========================================
# 6. S3 results bucket
# ==========================================

printf '\n'
log "Checking S3 results bucket"

if ! aws_cli s3api head-bucket \
    --bucket "$RESULTS_BUCKET" >/dev/null 2>&1; then

    if confirm "Create S3 bucket $RESULTS_BUCKET?"; then

        if [[ "$REGION" == "us-east-1" ]]; then
            aws_cli s3api create-bucket \
                --bucket "$RESULTS_BUCKET"
        else
            aws_cli s3api create-bucket \
                --bucket "$RESULTS_BUCKET" \
                --create-bucket-configuration \
                    "LocationConstraint=$REGION"
        fi

        aws_cli s3api put-public-access-block \
            --bucket "$RESULTS_BUCKET" \
            --public-access-block-configuration \
            "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

        aws_cli s3api put-bucket-encryption \
            --bucket "$RESULTS_BUCKET" \
            --server-side-encryption-configuration \
            '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'

    else
        fail "Results bucket must be available"
    fi
fi

log "Results bucket exists: $RESULTS_BUCKET"

# ==========================================
# S3 deployment bucket
# ==========================================

printf '\n'
log "Checking S3 deployment bucket"

if ! aws_cli s3api head-bucket \
    --bucket "$DEPLOYMENTS_BUCKET" >/dev/null 2>&1; then

    if confirm "Create S3 bucket $DEPLOYMENTS_BUCKET?"; then

        if [[ "$REGION" == "us-east-1" ]]; then
            aws_cli s3api create-bucket \
                --bucket "$DEPLOYMENTS_BUCKET"
        else
            aws_cli s3api create-bucket \
                --bucket "$DEPLOYMENTS_BUCKET" \
                --create-bucket-configuration \
                    "LocationConstraint=$REGION"
        fi

        aws_cli s3api put-public-access-block \
            --bucket "$DEPLOYMENTS_BUCKET" \
            --public-access-block-configuration \
            "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

        aws_cli s3api put-bucket-encryption \
            --bucket "$DEPLOYMENTS_BUCKET" \
            --server-side-encryption-configuration \
            '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'

    else
        fail "Deployment bucket is required"
    fi
fi

aws_cli s3api head-bucket \
    --bucket "$DEPLOYMENTS_BUCKET"

log "Deployment bucket exists: $DEPLOYMENTS_BUCKET"

# ==========================================
# 7. Environment variables
# ==========================================

printf '\n'
log "Checking Lambda environment variables"

cat <<GUIDE

==========================================
 LAMBDA ENVIRONMENT VARIABLES
==========================================

Open Lambda Console:

Configuration > Environment variables > Edit

Ensure the following variables are configured:

APP_NAME                  = MissionHub
APP_VERSION               = 0.1.0
APP_ENV                   = production
APP_DEBUG                 = false
DYNAMODB_MISSIONS_TABLE   = missionhub-missions
DYNAMODB_ROBOTS_TABLE     = missionhub-robots
S3_RESULTS_BUCKET         = ${RESULTS_BUCKET}

Notes:
- Preserve any other existing application variables.
- Do not configure DYNAMODB_ENDPOINT_URL with a local URL.
- Do not enter AWS access keys or session tokens.
- Lambda uses LabRole credentials automatically.

==========================================

GUIDE

for pair in \
    "DYNAMODB_MISSIONS_TABLE=missionhub-missions" \
    "DYNAMODB_ROBOTS_TABLE=missionhub-robots" \
    "S3_RESULTS_BUCKET=$RESULTS_BUCKET"; do

    key="${pair%%=*}"
    expected="${pair#*=}"

    while true; do
        actual="$(aws_cli lambda get-function-configuration \
            --function-name "$FUNCTION" \
            --query "Environment.Variables.$key" \
            --output text)"

        if [[ "$actual" == "$expected" ]]; then
            log "$key: OK"
            break
        fi

        log "$key must be configured as $expected"
        pause
    done
done

# ==========================================
# 8. Summary
# ==========================================

printf '\n'
echo "=========================================="
echo " MissionHub Bootstrap Summary"
echo "=========================================="

printf ' Account           : %s\n' "$ACCOUNT_ID"
printf ' Region            : %s\n' "$REGION"
printf ' Lambda            : %s\n' "$FUNCTION"
printf ' Function URL      : %s\n' "$FUNCTION_URL"
printf ' Auth type         : %s\n' "$AUTH_TYPE"
printf ' Invoke mode       : %s\n' "$INVOKE_MODE"
printf ' Missions table    : missionhub-missions\n'
printf ' Robots table      : missionhub-robots\n'
printf ' Results bucket    : %s\n' "$RESULTS_BUCKET"
printf ' Deployment bucket : %s\n' "$DEPLOYMENTS_BUCKET"

echo "=========================================="
printf '\n'

log "Bootstrap checklist completed"
log "Application deployment and smoke tests are still required"

echo ""
echo "Next steps:"
echo "  ./scripts/deploy-sandbox.sh"
echo "  ./scripts/start-cloud.sh"
echo ""

