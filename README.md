<div align="center">

  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="frontend/public/brand/logo-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="frontend/public/brand/logo-light.svg">
    <img alt="MissionHub" src="frontend/public/brand/logo-light.svg" width="320">
  </picture>

  <h3>Cloud-Based Autonomous Robot Mission Orchestration Platform</h3>

  <p>
    Manage, coordinate, and monitor autonomous robotic missions
    through a serverless cloud architecture.
  </p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python">
    <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
    <img src="https://img.shields.io/badge/React-61DAFB?style=flat-square&logo=react&logoColor=black" alt="React">
    <img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript">
    <img src="https://img.shields.io/badge/ROS_2-Jazzy-22314E?style=flat-square&logo=ros&logoColor=white" alt="ROS 2">
    <img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker">
  </p>

  <p>
    <img src="https://img.shields.io/badge/AWS_Lambda-FF9900?style=flat-square&logo=awslambda&logoColor=white" alt="AWS Lambda">
    <img src="https://img.shields.io/badge/DynamoDB-4053D6?style=flat-square&logo=amazondynamodb&logoColor=white" alt="DynamoDB">
    <img src="https://img.shields.io/badge/Amazon_S3-569A31?style=flat-square&logo=amazons3&logoColor=white" alt="Amazon S3">
    <img src="https://img.shields.io/badge/CloudWatch-FF4F8B?style=flat-square&logo=amazoncloudwatch&logoColor=white" alt="CloudWatch">
  </p>

  <p>
    <img src="https://img.shields.io/badge/Tests-48_passed-22C55E?style=flat-square" alt="48 tests passed">
    <img src="https://img.shields.io/badge/Architecture-Serverless-6366F1?style=flat-square" alt="Serverless">
    <img src="https://img.shields.io/badge/Version-0.1.0-64748B?style=flat-square" alt="Version">
  </p>

  <p>
    <a href="#features">Features</a> ·
    <a href="#architecture">Architecture</a> ·
    <a href="docs/deployment/aws-sandbox.md">Deployment</a> ·
    <a href="docs/testing/README.md">Testing</a>
  </p>

</div>

---

## Overview

MissionHub separates high-level mission coordination from robot
execution. Operators create, assign, and monitor missions through
a React dashboard, while a ROS 2 agent executes simulated missions
using an action server.

The serverless AWS backend manages mission state, robot availability,
and execution reports independently of the local processes.

> Developed as an individual Cloud Computing project at
> Universitas Gadjah Mada — Track C (Serverless Architecture).

## Dashboard

<div align="center">
  <img src="docs/testing/evidence/functional/FT-01-dashboard-overview.png"
       alt="MissionHub Operations Dashboard"
       width="100%">
  <sub>MissionHub Operations Dashboard running in AWS Cloud Mode.</sub>
</div>

## Features

- Mission CRUD, priority and mission parameters; assignment to compatible online robots.
- Mission lifecycle: pending → assigned → running → completed or failed. Pending missions can be edited or deleted.
- Robot registration, heartbeat-based availability, simulated battery and mission progress.
- Dashboard with search, status filters, light/dark/system themes and JSON report download.
- Local and AWS cloud modes; automated startup, deployment and testing.

## Architecture (as built)

![MissionHub architecture](docs/architecture/missionhub-architecture.svg)

[Editable Graphviz source](docs/architecture/missionhub-architecture.dot)

The dashboard and ROS 2 simulation run on the operator's computer. Vite forwards dashboard API calls to a loopback FastAPI proxy. Both the proxy and robot agent use the Python REST client to sign cloud requests using SigV4. Lambda Function URL authenticates requests with AWS_IAM; Mangum adapts requests to FastAPI running in Lambda. DynamoDB persists mission and robot records; S3 stores execution reports; CloudWatch records Lambda invocations. The dashboard polls every three seconds (subject to request completion). Low-level execution remains local. MQTT was independently validated but is not part of the deployed mission execution path.

| Service | Responsibility |
|---|---|
| AWS Lambda | Python 3.12 application compute |
| Lambda Function URL | IAM-authenticated HTTPS endpoint |
| DynamoDB | On-demand mission and robot tables |
| Amazon S3 | Deployment ZIP and mission JSON reports |
| CloudWatch | Invocation logs and runtime metrics |
| IAM | SigV4 authentication and LabRole execution permissions |
| CloudFormation | Supporting infrastructure provisioning |

**Trade-offs:** Lambda avoids operating an always-on server; DynamoDB supports durable key-based state and conditional updates; S3 separates artifacts from state records. Function URL replaces API Gateway due to Learner Lab restrictions. The hybrid deployment works around CLI `iam:PassRole` and console `dynamodb:CreateTable` restrictions using permitted interfaces. Polling is simpler than event delivery but introduces latency. The existing LabRole is not a production least-privilege role. No customer-managed VPC is used.

## Getting started

Prerequisites: Ubuntu 24.04, ROS 2 Jazzy (including colcon and rosdep), Python 3.12, uv, Node.js/npm, Docker Compose, AWS CLI v2, Bash, Git, curl, zip and OpenSSL. Install ROS dependencies using rosdep if missing.

```bash
cd backend && uv sync --locked && cd ..
npm --prefix frontend ci
uv pip install --python /usr/bin/python3 --target ros2_ws/.deps boto3 'paho-mqtt>=2,<3'
source /opt/ros/jazzy/setup.bash
(cd ros2_ws && colcon build --symlink-install)
./scripts/start-local.sh
```

Open http://127.0.0.1:5173. Create an inspection mission, assign it to Vayuastra-01 and observe completion. Local startup provisions DynamoDB tables and starts the local containers (including experimental Mosquitto). Use another terminal for `./scripts/status.sh` and `./scripts/stop.sh`. Local DynamoDB remains available after stopping application processes.

## AWS deployment

1. Start Learner Lab and configure temporary credentials in the `academy-sandbox` CLI profile outside the repository. Region: `us-east-1`.
2. Run `./scripts/bootstrap-sandbox.sh` and follow the guided Lambda console steps (existing LabRole, Python 3.12, x86_64, 256 MB, 30 s, handler `app.handler.handler`). Use AWS_IAM Function URL, BUFFERED invocation, CORS disabled.
3. Run `./scripts/deploy-sandbox.sh` if not already performed by bootstrap. This checks tests, packages code, uploads to S3, updates Lambda and validates the deployment.
4. The current experimental startup configuration expects `~/.config/missionhub/mqtt.env` for cloud mode. Configure it locally with your own EMQX endpoint, TLS CA path and separate robot/gateway credentials; never commit it. MQTT is not required by REST mission execution itself. For details see [deployment guide](docs/deployment/aws-sandbox.md).
5. Run `./scripts/start-cloud.sh` and open the dashboard. Verify Online / Cloud Mode. `status.sh` reports the local backend as NOT STARTED in cloud mode because Lambda is remote; verify API readiness instead.

For teardown see [cleanup instructions](docs/deployment/cleanup.md). Sandbox credentials and resources may expire; recreate infrastructure as needed.

## API endpoints

| Method | Endpoint | Operation |
|---|---|---|
| GET | `/`, `/health`, `/ready` | Service information, health, database readiness |
| GET | `/docs`, `/openapi.json` | API documentation and schema |
| GET / POST | `/missions` | List / create missions |
| GET / PATCH / DELETE | `/missions/{mission_id}` | Read / update / delete mission |
| GET / POST | `/robots` | List / register robots |
| GET | `/robots/{robot_id}` | Robot details |
| POST | `/robots/{robot_id}/heartbeat` | Update heartbeat |
| GET | `/robots/{robot_id}/mission` | Retrieve active mission |
| POST | `/missions/{mission_id}/assign` | Assign mission |
| POST | `/missions/{mission_id}/start` | Start assigned mission |
| POST | `/missions/{mission_id}/progress` | Report progress |
| POST | `/missions/{mission_id}/complete` | Complete mission |
| POST | `/missions/{mission_id}/fail` | Mark failed mission |
| GET / POST | `/missions/{mission_id}/report` | Retrieve / generate report |

The local proxy additionally exposes `GET /connection`. Cloud requests require IAM signing; do not expose the local proxy publicly. API schema is authoritative for request bodies.

## Storage and security

- `missionhub-missions`: partition key `mission_id`; mission parameters, state, assigned robot, progress, timestamps and result.
- `missionhub-robots`: partition key `robot_id`; capabilities, battery and heartbeat.
- `missionhub-results-<account-id>/missions/<mission-id>/result.json`: execution report.
- `missionhub-deployments-<account-id>`: deployment artifacts.
- HTTPS and SigV4, S3 Block Public Access and SSE-S3; local proxy keeps AWS credentials out of browser code. Conditional state updates prevent invalid transitions. Application-level multi-user authorization and robot-specific identities are not implemented.

## Testing and evidence

```bash
(cd backend && uv run python -m pytest -v && uv run ruff check .)
```

Final validation recorded **48 passing tests** and successful Ruff checks (two non-blocking deprecation warnings). The cloud inspection simulation completed at 100%, with a 60-second configured duration and 69 seconds between stored start and finish times. See [testing evidence index](docs/testing/README.md) for functional, persistence, security and recovery tests and [performance results](docs/testing/performance.md) for the benchmarks.

## Repository layout

- `backend/`: FastAPI, Lambda adapter, domain logic, tests and locked dependencies.
- `frontend/`: React/TypeScript/Vite dashboard and Prettier configuration.
- `ros2_ws/`: ROS 2 agent, simulated executor and action interface.
- `infrastructure/`: CloudFormation templates and experimental Mosquitto configuration.
- `scripts/`: startup, deployment, proxy, smoke tests and benchmarks.
- `benchmarks/`: measured JSON results.
- `docs/`: architecture, deployment instructions and testing evidence.

## Limitations and future work

Simulation only; no physical flight/control validation. REST polling remains the production path. Recovery tests cover temporary local process interruption and application restart, not regional AWS outages or mid-mission exactly-once recovery. MQTT client, event protocol and local/cloud broker smoke tests are experimental; MQTT gateway, durable acknowledgements, deduplication and WebSocket dashboard remain future work. SNS is not deployed.
