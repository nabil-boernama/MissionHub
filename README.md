# MissionHub

**Cloud-Based Autonomous Robot Mission Orchestration Platform**

AWS Cloud Computing — Individual Project | Track C (Serverless)

---

## Overview

MissionHub is designed to provide a centralized platform for creating, assigning, and monitoring missions across autonomous robotic systems. It aims to separate high-level mission coordination from robot-specific execution and low-level control.

Example use cases include warehouse inspection, environmental monitoring, and autonomous exploration. Operators will be able to define missions and monitor their execution through a dashboard, while robot agents will communicate with the backend to receive assignments and report status.

---

## Project Status

The Week 12 milestone focuses on architecture design and initial AWS infrastructure. The backend foundation has been deployed and tested in AWS Academy Sandbox. Mission CRUD, robot management, orchestration, the frontend, and robot simulation remain planned features.

| Component | Status |
|---|---|
| FastAPI starter application | Implemented |
| AWS Lambda and Mangum integration | Implemented |
| DynamoDB Local and Amazon DynamoDB connectivity | Implemented |
| Lambda Function URL with IAM authentication | Implemented |
| CloudWatch monitoring | Verified |
| Deployment ZIP build script | Implemented |
| CloudFormation DynamoDB provisioning | Feasibility validated |
| Mission CRUD API | Planned |
| Robot management and mission orchestration | Planned |
| Operator dashboard and virtual robot agents | Planned |
| S3 artifacts and SNS notifications | Planned |
| Full infrastructure and deployment automation | Planned |

---

## Architecture

![MissionHub serverless architecture](docs/architecture/missionhub-architecture.svg)

[Editable architecture diagram](docs/architecture/missionhub-architecture.drawio)

MissionHub uses a modular serverless backend. An authenticated HTTPS request reaches Lambda Function URL, which invokes AWS Lambda. Mangum adapts the Lambda HTTP event to an ASGI request for FastAPI. FastAPI accesses DynamoDB through Boto3, and Lambda publishes execution logs and runtime metrics to CloudWatch.

The selected Track C architecture uses Lambda Function URL instead of API Gateway because API Gateway access is restricted in the Sandbox. This alternative has been approved by the course lecturer.

### Security and network design

- HTTPS/TLS protects requests in transit.
- Lambda Function URL uses `AWS_IAM`; the current Python client signs requests using AWS Signature Version 4 (SigV4).
- Lambda uses the existing `LabRole` execution role and runtime-provided credentials to access DynamoDB.
- No customer-managed VPC, subnet, or NAT gateway is configured.
- AWS credentials and the local `.env` file must not be committed or included in deployment artifacts.
- Authentication for the planned browser dashboard and robot agents has not yet been finalized. Long-lived AWS credentials must not be embedded in client applications.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic Settings |
| Lambda adapter | Mangum |
| Cloud compute | AWS Lambda (x86_64) |
| HTTP endpoint | Lambda Function URL |
| Database | Amazon DynamoDB |
| AWS SDK | Boto3 / Botocore |
| Local development | Uvicorn, Docker Compose, DynamoDB Local |
| Testing and linting | Pytest, Moto, Ruff |
| Dependency management | uv |
| Observability | Amazon CloudWatch |
| Infrastructure as Code | AWS CloudFormation (validation only) |
| Planned frontend | React, TypeScript |
| Planned storage and notifications | Amazon S3, Amazon SNS |

---

## Data Model

The initial entity is `Mission`, stored in the `missionhub-missions` DynamoDB table using on-demand capacity and a string partition key, `mission_id`. No sort key is currently defined. The remaining attributes are part of the proposed application-level schema.

| Attribute | Type | Description |
|---|---|---|
| `mission_id` | String | Unique mission identifier; partition key |
| `name` | String | Mission name |
| `description` | String | Mission description |
| `mission_type` | String | Mission category |
| `status` | String | Mission lifecycle state |
| `priority` | Number | Mission scheduling priority |
| `parameters` | Map | Mission-specific configuration |
| `created_at` | String | UTC creation timestamp (ISO 8601) |
| `updated_at` | String | UTC last-update timestamp (ISO 8601) |

Proposed example:

```json
{
  "mission_id": "MSN-001",
  "name": "Warehouse Inspection",
  "description": "Inspect warehouse area A",
  "mission_type": "inspection",
  "status": "pending",
  "priority": 1,
  "parameters": {"target_area": "A"},
  "created_at": "2026-11-26T12:00:00Z",
  "updated_at": "2026-11-26T12:00:00Z"
}
```

---

## API Design

### Implemented infrastructure endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application information |
| GET | `/health` | Application liveness |
| GET | `/ready` | DynamoDB table readiness (200 or 503) |
| GET | `/docs` | Swagger UI HTML |
| GET | `/openapi.json` | OpenAPI schema |

### Planned Mission CRUD endpoints

| Method | Endpoint | Operation | Proposed success status |
|---|---|---|---|
| POST | `/missions` | Create a mission | 201 |
| GET | `/missions/{mission_id}` | Read a mission | 200 |
| PATCH | `/missions/{mission_id}` | Update a mission | 200 |
| DELETE | `/missions/{mission_id}` | Delete a mission | 204 |
| GET | `/missions` | List missions | 200 |

These CRUD routes are design specifications for subsequent development, not implemented endpoints in the Week 12 starter code.

---

## Repository Structure

```text
missionhub/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── dynamodb.py
│   │   ├── modules/missions/   # Reserved for mission domain
│   │   ├── handler.py          # Lambda entry point
│   │   └── main.py             # FastAPI application
│   ├── tests/
│   ├── pyproject.toml
│   └── uv.lock
├── docs/architecture/
├── infrastructure/
│   └── validation.yaml         # CloudFormation feasibility template
├── scripts/
│   ├── build-lambda.sh
│   └── smoke-test-cloud.py
├── frontend/                   # Planned
├── simulator/                  # Planned
├── compose.yaml
├── .env.example
└── README.md
```

Empty directories may not appear in a fresh Git clone.

---

## Getting Started

### Prerequisites

- Python 3.12
- uv
- Docker Engine and Docker Compose
- AWS CLI v2
- Git

From the repository root:

```bash
cp .env.example .env
cd backend
uv sync --locked
cd ..
docker compose up -d dynamodb-local
```

DynamoDB Local is exposed only on `127.0.0.1:8001`; FastAPI uses port `8000`.

On a newly created volume, if DynamoDB logs report `unable to open database file` and the data directory is owned by root, repair ownership before continuing. The UID/GID below matches the image used during development; verify it with `docker exec missionhub-dynamodb id` if using another image version.

```bash
docker exec -u 0 missionhub-dynamodb chown -R 1000:1000 /home/dynamodblocal/data
docker compose restart dynamodb-local
```

### Provision the local table

The following helper uses dummy credentials and explicitly targets the local endpoint. It does not use AWS Sandbox credentials.

```bash
local_dynamodb() {
  env -u AWS_PROFILE -u AWS_SESSION_TOKEN \
    AWS_ACCESS_KEY_ID=localdev \
    AWS_SECRET_ACCESS_KEY=localdev \
    AWS_EC2_METADATA_DISABLED=true \
    NO_PROXY=localhost,127.0.0.1 \
    aws dynamodb "$@" \
    --endpoint-url http://127.0.0.1:8001 \
    --region us-east-1 --no-cli-pager
}

local_dynamodb list-tables

# Run create-table only if missionhub-missions does not already exist.
local_dynamodb create-table \
  --table-name missionhub-missions \
  --attribute-definitions AttributeName=mission_id,AttributeType=S \
  --key-schema AttributeName=mission_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST

local_dynamodb wait table-exists --table-name missionhub-missions
```

### Run the backend

```bash
cd backend
uv run uvicorn app.main:app --reload
```

In a separate terminal:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
```

Swagger UI: <http://127.0.0.1:8000/docs>

---

## Testing

From the `backend` directory:

```bash
uv run ruff check .
uv run python -m pytest -v
```

Week 12 validation recorded nine passing automated tests and a successful Ruff check. Tests cover Lambda event routing, application liveness, DynamoDB readiness using Moto, and HTTP error handling. Two non-blocking dependency deprecation warnings were observed.

---

## AWS Deployment Plan

Target environment: AWS Academy Sandbox, `us-east-1`. The Sandbox removes cloud resources and data at session termination. Local source code, lockfiles, build scripts, and documentation are retained for reproducible deployment.

### 1. Authenticate

Start a new authorized Sandbox session and configure its current credentials in a named AWS CLI profile. Never commit credentials.

```bash
aws configure --profile academy-sandbox
aws sts get-caller-identity --profile academy-sandbox
```

### 2. Provision DynamoDB

```bash
aws dynamodb create-table \
  --table-name missionhub-missions \
  --attribute-definitions AttributeName=mission_id,AttributeType=S \
  --key-schema AttributeName=mission_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --profile academy-sandbox --region us-east-1 --no-cli-pager

aws dynamodb wait table-exists \
  --table-name missionhub-missions \
  --profile academy-sandbox --region us-east-1
```

Skip table creation if it already exists.

### 3. Build the Lambda package

From the repository root:

```bash
./scripts/build-lambda.sh
python3 -m zipfile -t dist/missionhub-lambda.zip
```

The script exports locked production dependencies, installs Python 3.12 x86_64 Linux-compatible wheels, and packages the application at the ZIP root. Development dependencies and the local `.env` are excluded.

### 4. Configure and deploy Lambda

Create the function through AWS Console and upload `dist/missionhub-lambda.zip`.

| Setting | Value |
|---|---|
| Function name | `missionhub-api` |
| Runtime | Python 3.12 |
| Architecture | x86_64 |
| Handler | `app.handler.handler` |
| Execution role | Existing `LabRole` |
| Memory | 256 MB |
| Timeout | 30 seconds |
| Region | `us-east-1` |

Set these Lambda environment variables:

```dotenv
APP_NAME=MissionHub
APP_VERSION=0.1.0
APP_ENV=production
APP_DEBUG=false
DYNAMODB_MISSIONS_TABLE=missionhub-missions
```

Do not set `DYNAMODB_ENDPOINT_URL` in Lambda. The AWS SDK must use the cloud endpoint and runtime-provided credentials. AWS region and credentials are provided by the Lambda runtime.

Create a Function URL with `AWS_IAM` authentication, `BUFFERED` invocation mode, and CORS disabled.

### 5. Validate deployment

From the repository root:

```bash
uv run --project backend python scripts/smoke-test-cloud.py
```

The script discovers the Function URL and signs requests using the `academy-sandbox` profile. Expected result: six passing HTTP checks, including `/ready` and an expected 404 for an unknown route. View logs and metrics in Lambda → Monitor or CloudWatch.

The Week 12 deployment achieved six passing cloud smoke tests, zero Lambda execution errors and zero throttles in the captured monitoring interval. The observed readiness response confirmed connectivity to the cloud DynamoDB table. Mission CRUD is not covered by these tests because it is not yet implemented.

### 6. Future deployment automation

`infrastructure/validation.yaml` was successfully used to provision a temporary DynamoDB table through CloudFormation. The validation stack was subsequently deleted. A full infrastructure template, S3 artifact staging, and automated provisioning/redeployment remain planned. The current deployment plan uses the tested manual configuration and reusable build and smoke-test scripts.

---

## Roadmap

- [x] Backend and serverless infrastructure foundation
- [x] DynamoDB integration and readiness checks
- [x] Lambda packaging and initial cloud deployment
- [x] Cloud connectivity testing and monitoring
- [x] CloudFormation feasibility test
- [ ] Full infrastructure deployment automation
- [ ] Mission CRUD and domain logic
- [ ] Robot registration and mission orchestration
- [ ] Virtual robot simulation and telemetry
- [ ] Operator dashboard and client authentication
- [ ] S3 artifact storage and SNS notifications

