# AWS Academy Sandbox Deployment

## 1. Overview

MissionHub uses a hybrid deployment strategy to accommodate
the IAM restrictions of AWS Academy Sandbox.

The supporting infrastructure is provisioned using AWS
CloudFormation, while the initial Lambda function is
created through the AWS Management Console.

Subsequent application deployments are automated using
a Bash deployment script.

## 2. Deployment Architecture

| Component | Deployment Method |
|---|---|
| S3 deployment bucket | AWS CLI |
| DynamoDB | CloudFormation |
| CloudWatch Log Group | CloudFormation |
| Lambda function | AWS Console |
| Lambda execution role | AWS Console (LabRole) |
| Lambda Function URL | AWS Console |
| Lambda code updates | Automated deployment script |
| Cloud smoke tests | Python script |

## 3. Prerequisites

- AWS Academy Sandbox access
- AWS CLI
- Python 3.12
- uv
- Bash
- zip
- OpenSSL
- An AWS CLI profile named `academy-sandbox`

All AWS resources must be deployed in `us-east-1`.

## 4. Initial Infrastructure Setup

Recommended: run `./scripts/bootstrap-sandbox.sh` from the repository root and follow its interactive instructions. The manual outline below is a reference; the current bootstrap script is authoritative for both S3 buckets, both DynamoDB tables and Lambda configuration.

Initial setup is required whenever a new Sandbox session
starts and previous resources are no longer available.

### 4.1. Verify AWS Credentials

Use the credentials provided by the AWS Academy portal.

```bash
aws sts get-caller-identity \
  --profile academy-sandbox \
  --region us-east-1
```

### 4.2. Create Deployment Bucket

```bash
ACCOUNT_ID=$(aws sts get-caller-identity \
  --profile academy-sandbox \
  --query Account \
  --output text)

BUCKET_NAME="missionhub-deployments-${ACCOUNT_ID}"

aws s3api create-bucket \
  --bucket "$BUCKET_NAME" \
  --profile academy-sandbox \
  --region us-east-1
```

Verify that all S3 Block Public Access settings are enabled:

```bash
aws s3api get-public-access-block \
  --bucket "$BUCKET_NAME" \
  --profile academy-sandbox \
  --region us-east-1
```

All four settings must be `true`.

### 4.3. Provision Supporting Infrastructure

```bash
aws cloudformation deploy \
  --template-file infrastructure/sandbox.yaml \
  --stack-name missionhub-stack \
  --parameter-overrides ProjectName=missionhub \
  --profile academy-sandbox \
  --region us-east-1 \
  --no-fail-on-empty-changeset
```

The stack provisions:

- DynamoDB tables: `missionhub-missions` and `missionhub-robots`
- CloudWatch log group: `/aws/lambda/missionhub-api`

### 4.4. Create Lambda Function

Open the AWS Lambda Console using the AWS Academy portal.

Create a function with the following configuration:

| Setting | Value |
|---|---|
| Function name | missionhub-api |
| Runtime | Python 3.12 |
| Architecture | x86_64 |
| Execution role | Existing LabRole |
| Memory | 256 MB |
| Timeout | 30 seconds |
| Handler | app.handler.handler |
| VPC | Disabled |

Configure the following environment variables:

| Variable | Value |
|---|---|
| APP_NAME | MissionHub |
| APP_VERSION | 0.1.0 |
| APP_ENV | production |
| APP_DEBUG | false |
| DYNAMODB_MISSIONS_TABLE | missionhub-missions |
| DYNAMODB_ROBOTS_TABLE | missionhub-robots |
| S3_RESULTS_BUCKET | missionhub-results-<account-id> |

Do not configure static AWS credentials or a local
DynamoDB endpoint in Lambda.

### 4.5. Configure Function URL

Create a Lambda Function URL using:

- Authentication: AWS_IAM
- Invoke mode: BUFFERED
- CORS: Disabled

Anonymous invocation must remain disabled.

## 5. Automated Application Deployment

Once the infrastructure is available, execute:

```bash
./scripts/deploy-sandbox.sh
```

The deployment pipeline performs:

1. Prerequisite validation.
2. AWS credential validation.
3. Infrastructure and security checks.
4. Ruff linting.
5. Pytest automated tests.
6. Lambda-compatible package building.
7. SHA-256 artifact identification.
8. Encrypted S3 artifact upload.
9. Lambda code update.
10. Deployment package integrity verification.
11. Cloud smoke testing.

The script isolates Python execution from external
PYTHONPATH and PYTHONHOME settings.

## 6. Cloud Smoke Testing

To verify an existing deployment independently:

```bash
uv run --project backend python scripts/smoke-test-cloud.py
```

If an external Python environment such as ROS 2 is active,
run the command with PYTHONPATH and PYTHONHOME unset.

Expected responses:

| Endpoint | HTTP Status |
|---|---|
| GET / | 200 |
| GET /health | 200 |
| GET /ready | 200 |
| GET /docs | 200 |
| GET /openapi.json | 200 |
| GET /nonexistent | 404 |

## 7. CloudFormation Templates

### validation.yaml

Initial CloudFormation feasibility experiment.

### template.yaml

Full serverless infrastructure template intended for AWS
environments with sufficient IAM permissions.

Full provisioning has not been successfully completed
in AWS Academy Sandbox.

### sandbox.yaml

Validated infrastructure template compatible with the
tested AWS Academy Sandbox permissions.

## 8. Known Sandbox Restrictions

Full CloudFormation deployment was unsuccessful due to
different IAM permissions between the CLI and Console
identities.

- CLI identity: denied iam:PassRole for LabRole.
- Console identity: denied dynamodb:CreateTable.

The hybrid deployment strategy uses the officially
provided access methods without modifying IAM policies.

## 9. Security Considerations

- Lambda Function URL uses AWS_IAM authentication.
- Requests are authenticated using AWS Signature Version 4.
- Deployment artifacts use S3 server-side encryption.
- S3 Block Public Access must remain enabled.
- Lambda uses an existing execution role.
- AWS credentials must never be committed to Git.
- CloudWatch logs are configured with seven-day retention.

## 10. Current Limitations

- Initial Lambda provisioning requires manual setup.
- Sandbox resources are temporary.
- Automatic rollback is not yet implemented.
- Production-grade CI/CD is not yet implemented.
- LabRole is a Sandbox-provided role, not a dedicated
  least-privilege production execution role.
- Full infrastructure provisioning requires additional
  IAM permissions.

## 11. Run and clean up

Use `./scripts/start-cloud.sh` after completing local setup in the root README. See [cleanup](cleanup.md) after recording evidence.
